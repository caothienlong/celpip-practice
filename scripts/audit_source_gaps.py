#!/usr/bin/env python3
"""
Audit a CELPIP source PDF for content the book simply does not print.

`map_source_pdf.py` answers "where is everything?". This answers "what is
missing?", which is a different and easier-to-get-wrong question — the gaps were
miscounted twice by hand before this script existed.

Three failure modes are reported:

  1. Missing question block — the printed "Question N of M" block is absent, so
     the four options are lost. Part 1 questions are spoken rather than printed,
     so the page is the only source of the options.
  2. Blank answer key — the answer key prints the "... - QN" label but no value
     under it. Note that map_source_pdf.py counts these as present, because it
     only matches the label line.
  3. Duplicate question number — the same "Question N of M" is printed twice.
     This is a mislabel to renumber, not a hole, and must not be counted as one.

Usage:
    python scripts/audit_source_gaps.py "pdftotext/LISTENING 6-10.pdf" --first-test 11
    python scripts/audit_source_gaps.py "pdftotext/LISTENING 6-10.pdf" --first-test 11 \
        --markdown docs/SOURCE_GAPS.md

Exits 1 if any gap is found, 0 if the book is complete.

Requires the `pdftotext` binary (poppler): brew install poppler
"""

import argparse
import re
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))

from map_source_pdf import (  # noqa: E402
    EXPECTED_QUESTIONS,
    SET_RE,
    TRANSCRIPT_RE,
    build_map,
    detect_skill,
    extract_pages,
)

# The books print questions two different ways, and only some parts use each.
# Listening parts 1-3 (the one-question-at-a-time UI) head each block with
# "Question N of M"; listening parts 4-6 and all reading parts use a bare
# numbered stem followed by bulleted options. Looking for only the first form
# reports every part of the second kind as 100% missing.
QUESTION_RE = re.compile(r'^Question (\d+) of (\d+)\b')
NUMBERED_STEM_RE = re.compile(r'^(\d+)\.(?:\s|$)')
# Page furniture that must not be mistaken for an answer key value.
FOOTER_RE = re.compile(r'^(?:Complied by|Source: Celipip)')
PAGE_NUM_RE = re.compile(r'^\d+$')
PART_HEADER_RE = re.compile(r'^Practice Test \d - (?:Listening|Reading) Part \d:')


def scan_parts(pages, skill, first_test):
    """
    Walk the whole book once and bucket every question block and answer key into
    the part it belongs to. Returns {(test, part): {...}}.

    Attribution is by position in the line stream, split at the "Practice Test N -
    <Skill> Part M:" headers — deliberately NOT by page. Consecutive parts share
    boundary pages here: a part's opening page still carries the previous part's
    answer keys, and its closing page already carries the next part's questions.
    Slicing by page therefore both invents holes and steals questions, which is
    how earlier hand counts came out inflated.
    """
    skill_label = skill.capitalize()
    part_header_re = re.compile(rf'^Practice Test (\d) - {skill_label} Part (\d):')
    answer_key_re = re.compile(rf'^{skill_label} Part (\d): .* - Q(\d+)\s*(.*)$')
    expected = EXPECTED_QUESTIONS[skill]

    regions = {}
    set_order = []
    current_set = None
    in_transcript = False
    current_key = None
    # An answer key value can sit on the label's own line or on the lines below it.
    pending_key = None
    pending_value = ''

    def close_pending():
        nonlocal pending_key, pending_value
        if pending_key is not None and current_key is not None:
            q_num, page, labelled_part = pending_key
            value = ' '.join(pending_value.split())
            if value:
                # First printing wins; a later region never overwrites a value.
                regions[current_key]['key_values'].setdefault(
                    q_num, (value, labelled_part))
            else:
                regions[current_key]['blank_keys'].append((q_num, page))
        pending_key = None
        pending_value = ''

    for page_num, page in enumerate(pages, start=1):
        for raw_line in page.splitlines():
            line = raw_line.strip()

            match = SET_RE.match(line)
            if match:
                close_pending()
                current_set = match.group(1)
                if current_set not in set_order:
                    set_order.append(current_set)
                in_transcript = False
                continue

            if TRANSCRIPT_RE.match(line):
                # Transcripts restate the content in prose; counting questions
                # inside them would double every part.
                close_pending()
                in_transcript = True
                current_key = None
                continue

            match = part_header_re.match(line)
            if match and current_set is not None:
                close_pending()
                in_transcript = False
                test_num = (first_test + set_order.index(current_set) * 2
                            + (int(match.group(1)) - 1))
                part = int(match.group(2))
                current_key = (test_num, part)
                regions.setdefault(current_key, {
                    'headed': [], 'numbered': [], 'blank_keys': [], 'keys': set(),
                    'key_values': {},
                    'first_page': page_num, 'last_page': page_num,
                })
                continue

            if in_transcript or current_key is None:
                continue

            region = regions[current_key]
            region['last_page'] = page_num

            match = answer_key_re.match(line)
            if match:
                close_pending()
                # The printed part label is kept because these books sometimes
                # print one part's key block inside another part's pages. Callers
                # need to know the two disagree rather than trust either blindly.
                pending_key = (int(match.group(2)), page_num, int(match.group(1)))
                pending_value = match.group(3)
                region['keys'].add(int(match.group(2)))
                continue

            if not line or FOOTER_RE.match(line) or PAGE_NUM_RE.match(line):
                continue

            match = QUESTION_RE.match(line)
            if match:
                close_pending()
                region['headed'].append(
                    (int(match.group(1)), int(match.group(2)), page_num))
                continue

            match = NUMBERED_STEM_RE.match(line)
            if match:
                number = int(match.group(1))
                # Bare "N." is a loose pattern — a stray numbered line in the
                # instructions would otherwise register as a question. Only
                # numbers inside the part's expected range can be one.
                if 1 <= number <= expected[current_key[1]]:
                    close_pending()
                    region['numbered'].append((number, page_num))
                    continue

            if pending_key is not None:
                pending_value += ' ' + line

    close_pending()
    return regions


def audit(pages, tests, skill, first_test):
    """Walk every part and collect its gaps. Returns a list of finding dicts."""
    expected = EXPECTED_QUESTIONS[skill]
    regions = scan_parts(pages, skill, first_test)
    findings = []

    for test_num in sorted(tests):
        for part in sorted(expected):
            region = regions.get((test_num, part))
            if region is None:
                findings.append({
                    'test': test_num, 'part': part, 'question': None,
                    'kind': 'missing part', 'page': None,
                    'detail': 'no "Practice Test N - ... Part M:" header found',
                })
                continue

            first_page = region['first_page']
            last_page = region['last_page']
            headed = region['headed']
            numbered = region['numbered']
            blank_keys = region['blank_keys']

            # Prefer the "Question N of M" form where the part uses it, since its
            # printed total is authoritative; otherwise fall back to bare stems.
            if headed:
                questions = [(num, page) for num, _total, page in headed]
                count = max(total for _num, total, _page in headed)
            else:
                questions = numbered
                count = expected[part]

            if not questions:
                # Report this once rather than as N separate holes. In the reading
                # book whole question blocks are embedded images with no text
                # layer, which is a documented extraction problem, not a gap.
                findings.append({
                    'test': test_num, 'part': part, 'question': None,
                    'kind': 'no printed questions found',
                    'page': f'{first_page}-{last_page}',
                    'detail': 'no question text on these pages — likely an embedded '
                              'image needing OCR, see ADDING_TESTS.md',
                })
                continue

            seen = set()
            duplicates = []
            for num, page in questions:
                if num in seen:
                    duplicates.append((num, page))
                seen.add(num)

            for num in range(1, count + 1):
                if num not in seen:
                    findings.append({
                        'test': test_num, 'part': part, 'question': num,
                        'kind': 'missing question block',
                        'page': f'{first_page}-{last_page}',
                        'detail': 'options not printed; reconstruct from transcript',
                    })

            for num, page in duplicates:
                findings.append({
                    'test': test_num, 'part': part, 'question': num,
                    'kind': 'duplicate question number', 'page': page,
                    'detail': f'"Question {num} of {count}" printed twice — '
                              'renumber the second block, this is not a hole',
                })

            for num, page in blank_keys:
                findings.append({
                    'test': test_num, 'part': part, 'question': num,
                    'kind': 'blank answer key', 'page': page,
                    'detail': 'answer key label printed with no value',
                })

            # A label that is absent entirely, as opposed to present but empty.
            for num in range(1, count + 1):
                if num not in region['keys']:
                    findings.append({
                        'test': test_num, 'part': part, 'question': num,
                        'kind': 'missing answer key',
                        'page': f'{first_page}-{last_page}',
                        'detail': 'no answer key entry printed for this question',
                    })

            if count != expected[part]:
                findings.append({
                    'test': test_num, 'part': part, 'question': None,
                    'kind': 'unexpected question count',
                    'page': f'{first_page}-{last_page}',
                    'detail': f'book says {count} questions, project expects '
                              f'{expected[part]}',
                })

    findings.sort(key=lambda f: (f['test'], f['part'], f['question'] or 0))
    return findings


def write_markdown(path, sources, command):
    """
    Write the tracked gap register that content authors work through.

    `sources` is a list of (pdf_path, skill, findings), one per book audited, so
    reading and listening share a single register.
    """
    total = sum(len(findings) for _pdf, _skill, findings in sources)
    lines = [
        '# Source Gaps',
        '',
        'Content that the source book does not print, and therefore cannot be',
        'authored faithfully from it. **Do not invent these** — leave the question',
        'out and tick it off here once you have resolved it by hand.',
        '',
        f'Generated by `{command}`. Regenerate after changing the source PDFs.',
        '',
        f'**{total} open gap(s)** across {len(sources)} source book(s).',
        '',
    ]

    for pdf_path, skill, findings in sources:
        lines += [
            f'## `{pdf_path}` ({skill})',
            '',
            f'{len(findings)} gap(s).',
            '',
        ]
        if not findings:
            lines += ['Every question and answer key is printed.', '']
            continue

        lines += [
            '| Test | Part | Q | Issue | Page | Notes | Status |',
            '|------|------|---|-------|------|-------|--------|',
        ]
        for f in findings:
            question = f['question'] if f['question'] is not None else '—'
            page = f['page'] if f['page'] is not None else '—'
            lines.append(
                f'| {f["test"]} | {f["part"]} | {question} | {f["kind"]} | '
                f'{page} | {f["detail"]} | open |'
            )
        lines.append('')

    lines += [
        '## How to resolve each kind',
        '',
        '**missing question block** — the four options were never printed. For',
        'listening, the transcript gives you the exchange the question is about, and',
        'the answer key (when not also blank) gives the correct option verbatim. The',
        'three distractors are not recoverable from the book and need a human',
        'decision.',
        '',
        '**blank answer key** / **missing answer key** — the value, or the whole',
        'entry, is not printed. Work the answer out from the transcript. Note that',
        '`map_source_pdf.py` counts a blank-valued label as present, because it only',
        'matches the label line.',
        '',
        '**duplicate question number** — nothing is missing; the book printed the',
        'same number twice. Renumber the second block in sequence.',
        '',
        '**no printed questions found** — the whole question block is an embedded',
        'image with no text layer. This is an extraction problem, not a source gap:',
        'OCR it following [ADDING_TESTS.md](ADDING_TESTS.md#-extracting-the-content).',
        '',
    ]

    Path(path).write_text('\n'.join(lines), encoding='utf-8')


def main():
    parser = argparse.ArgumentParser(
        description='Audit a CELPIP source PDF for unprinted questions and answer keys',
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog=__doc__,
    )
    parser.add_argument('pdf', nargs='+',
                        help='Path(s) to the source PDF(s). Pass both books to get '
                             'a single combined register.')
    parser.add_argument('--skill', choices=['reading', 'listening'],
                        help='Skill in these books (auto-detected if omitted)')
    parser.add_argument('--first-test', type=int, required=True,
                        help='Test number that the first SET\'s Practice Test 1 becomes')
    parser.add_argument('--markdown', metavar='PATH',
                        help='Also write the gap register as markdown')
    args = parser.parse_args()

    sources = []
    for pdf_path in args.pdf:
        pages = extract_pages(pdf_path)
        skill = args.skill or detect_skill(pages)
        tests, _answer_keys, mislabelled = build_map(pages, skill, args.first_test)

        if not tests:
            sys.exit(f'ERROR: {pdf_path}: no "Practice Test N - <Skill> Part M:" '
                     'headers found. Is this a scanned PDF with no text layer?')

        findings = audit(pages, tests, skill, args.first_test)
        sources.append((pdf_path, skill, findings))

        print(f'{pdf_path}')
        print(f'{len(pages)} pages | skill: {skill} | tests: {len(tests)}')
        print()

        if not findings:
            print('No gaps found — every question and answer key is printed.')
        else:
            print(f'{len(findings)} gap(s):')
            print()
            print(f'{"Test":>4}  {"Part":>4}  {"Q":>3}  {"Page":>7}  Issue')
            print('-' * 72)
            for f in findings:
                question = f['question'] if f['question'] is not None else '-'
                page = f['page'] if f['page'] is not None else '-'
                print(f'{f["test"]:>4}  {f["part"]:>4}  {question:>3}  {page:>7}  '
                      f'{f["kind"]}')
                print(f'{"":>25}{f["detail"]}')

        if mislabelled:
            print()
            print('Answer key blocks whose printed part label is wrong '
                  '(trust the page, not the label):')
            seen = set()
            for test_num, actual_part, labelled_part, page_num in mislabelled:
                key = (test_num, actual_part, labelled_part)
                if key in seen:
                    continue
                seen.add(key)
                print(f'  test {test_num} part {actual_part} (p{page_num}) '
                      f'is labelled "Part {labelled_part}"')
        print()

    if args.markdown:
        quoted = ' '.join(f'"{p}"' for p in args.pdf)
        command = (f'python scripts/audit_source_gaps.py {quoted} '
                   f'--first-test {args.first_test} --markdown {args.markdown}')
        write_markdown(args.markdown, sources, command)
        print(f'Wrote {args.markdown}')

    return 1 if any(findings for _pdf, _skill, findings in sources) else 0


if __name__ == '__main__':
    sys.exit(main())
