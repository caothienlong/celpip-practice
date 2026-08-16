#!/usr/bin/env python3
"""
Map the structure of a CELPIP source PDF: which pages hold which test and part,
and whether the answer keys are complete.

Run this before parsing a new source book. It replaces hand-measured page
boundary tables, which go stale and are only approximate.

Usage:
    python scripts/map_source_pdf.py "pdftotext/LISTENING 6-10.pdf" --first-test 11
    python scripts/map_source_pdf.py "pdftotext/READING 6-10.pdf" --first-test 11
    python scripts/map_source_pdf.py "pdftotext/LISTENING 6-10.pdf" --first-test 11 --json map.json

Each SET in these books holds two practice tests, so --first-test 11 means
SET 6 Practice Test 1 -> test 11, Practice Test 2 -> test 12, and so on.

Requires the `pdftotext` binary (poppler): brew install poppler
"""

import argparse
import json
import re
import shutil
import subprocess
import sys
from collections import defaultdict

# Questions per part, used to report answer-key gaps.
EXPECTED_QUESTIONS = {
    'reading': {1: 11, 2: 8, 3: 9, 4: 10},
    'listening': {1: 8, 2: 5, 3: 6, 4: 5, 5: 8, 6: 6},
}

# The first SET in a book is sometimes labelled "LISTENING SET 1" / "READING SET 1"
# rather than a bare "SET 1"; missing it would silently shift every test number.
SET_RE = re.compile(r'^(?:LISTENING |READING )?SET (\d+)$')
TEST_RE = re.compile(r'^TEST (\d+)$')
TRANSCRIPT_RE = re.compile(r'^TRANSCRIPT')


def extract_pages(pdf_path):
    """Return the PDF's text as a list of pages"""
    if not shutil.which('pdftotext'):
        sys.exit('ERROR: pdftotext not found. Install poppler (brew install poppler).')

    result = subprocess.run(
        ['pdftotext', str(pdf_path), '-'],
        capture_output=True, text=True, errors='replace',
    )
    if result.returncode != 0:
        sys.exit(f'ERROR: pdftotext failed: {result.stderr.strip()}')

    pages = result.stdout.split('\f')
    # pdftotext emits a trailing form feed, leaving an empty final element.
    if pages and not pages[-1].strip():
        pages.pop()
    return pages


def detect_skill(pages):
    """Guess whether this is a reading or listening book"""
    sample = '\n'.join(pages[:40])
    if 'Listening Part' in sample:
        return 'listening'
    if 'Reading Part' in sample:
        return 'reading'
    sys.exit('ERROR: could not detect skill; pass --skill explicitly.')


def build_map(pages, skill, first_test):
    """Walk the pages and record where each test, part and transcript starts"""
    skill_label = skill.capitalize()
    part_header_re = re.compile(
        rf'^Practice Test (\d) - {skill_label} Part (\d):'
    )
    answer_key_re = re.compile(rf'^{skill_label} Part (\d): .* - Q(\d+)')

    tests = {}
    set_order = []
    current_set = None
    in_transcript = False
    transcript_test = None
    answer_keys = defaultdict(set)
    # Answer key blocks print a part label that is occasionally wrong, so keys are
    # attributed to the part whose pages they sit on and mislabels are reported.
    current_test = None
    current_part = None
    mislabelled = []

    def test_number(set_label, test_in_set):
        return first_test + set_order.index(set_label) * 2 + (test_in_set - 1)

    for page_num, page in enumerate(pages, start=1):
        for raw_line in page.splitlines():
            line = raw_line.strip()

            match = SET_RE.match(line)
            if match:
                current_set = match.group(1)
                if current_set not in set_order:
                    set_order.append(current_set)
                in_transcript = False
                transcript_test = None
                continue

            if TRANSCRIPT_RE.match(line):
                in_transcript = True
                continue

            if current_set is None:
                continue

            # Inside a transcript block, "TEST n" switches which test's
            # transcript follows. Outside one it is just a SET cover label.
            match = TEST_RE.match(line)
            if match and in_transcript:
                transcript_test = test_number(current_set, int(match.group(1)))
                entry = tests.setdefault(transcript_test, {})
                entry.setdefault('transcript_page', page_num)
                continue

            match = part_header_re.match(line)
            if match:
                in_transcript = False
                num = test_number(current_set, int(match.group(1)))
                part = int(match.group(2))
                entry = tests.setdefault(num, {})
                entry['set'] = current_set
                entry.setdefault('parts', {}).setdefault(part, page_num)
                current_test, current_part = num, part
                continue

            match = answer_key_re.match(line)
            if match and not in_transcript and current_part is not None:
                labelled_part = int(match.group(1))
                q_num = int(match.group(2))
                answer_keys[(current_test, current_part)].add(q_num)
                if labelled_part != current_part:
                    mislabelled.append((current_test, current_part, labelled_part, page_num))

    return tests, answer_keys, mislabelled


def audit_answer_keys(tests, answer_keys, skill):
    """Report any part whose answer key is incomplete"""
    expected = EXPECTED_QUESTIONS[skill]
    gaps = []
    for test_num in sorted(tests):
        for part, count in expected.items():
            have = answer_keys.get((test_num, part), set())
            missing = [q for q in range(1, count + 1) if q not in have]
            if missing:
                gaps.append((test_num, part, len(have), count, missing))
    return gaps


def main():
    parser = argparse.ArgumentParser(
        description='Map tests, parts and answer keys in a CELPIP source PDF',
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog=__doc__,
    )
    parser.add_argument('pdf', help='Path to the source PDF')
    parser.add_argument('--skill', choices=['reading', 'listening'],
                        help='Skill in this book (auto-detected if omitted)')
    parser.add_argument('--first-test', type=int, required=True,
                        help='Test number that the first SET\'s Practice Test 1 becomes')
    parser.add_argument('--json', metavar='PATH',
                        help='Also write the map as JSON')
    args = parser.parse_args()

    pages = extract_pages(args.pdf)
    skill = args.skill or detect_skill(pages)
    tests, answer_keys, mislabelled = build_map(pages, skill, args.first_test)

    if not tests:
        sys.exit('ERROR: no "Practice Test N - <Skill> Part M:" headers found. '
                 'Is this a scanned PDF with no text layer?')

    print(f'{args.pdf}')
    print(f'{len(pages)} pages | skill: {skill} | tests found: {len(tests)}')

    # Each SET should yield exactly two practice tests. Anything else means the
    # SET markers were not detected properly and the test numbering is suspect.
    per_set = defaultdict(list)
    for test_num, entry in tests.items():
        per_set[entry.get('set')].append(test_num)
    odd_sets = {s: sorted(nums) for s, nums in per_set.items() if len(nums) != 2}
    if odd_sets:
        print(f'! WARNING: expected 2 tests per SET, got {odd_sets}.')
        print('!          Check the SET cover labels; test numbering may be shifted.')
    print()

    expected_parts = sorted(EXPECTED_QUESTIONS[skill])
    header = 'Test  SET   ' + '  '.join(f'{"p" + str(p):>3}' for p in expected_parts)
    if skill == 'listening':
        header += '   transcript'
    print(header)
    print('-' * len(header))

    for test_num in sorted(tests):
        entry = tests[test_num]
        parts = entry.get('parts', {})
        cells = '  '.join(
            f'{parts.get(p, "-"):>3}' for p in expected_parts
        )
        row = f'{test_num:>4}  {entry.get("set", "?"):>3}   {cells}'
        if skill == 'listening':
            row += f'   {entry.get("transcript_page", "-"):>10}'
        print(row)

        missing_parts = [p for p in expected_parts if p not in parts]
        if missing_parts:
            print(f'      ! missing part header(s): {missing_parts}')

    print()
    gaps = audit_answer_keys(tests, answer_keys, skill)
    if gaps:
        print('Answer key gaps (reconstruct these from the transcript):')
        for test_num, part, have, want, missing in gaps:
            print(f'  test {test_num} part {part}: {have}/{want} — missing Q{missing}')
    else:
        print('Answer keys complete for every part.')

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

    if args.json:
        payload = {
            'pdf': str(args.pdf),
            'skill': skill,
            'pages': len(pages),
            'tests': {
                str(num): {
                    'set': entry.get('set'),
                    'parts': {str(p): page for p, page in sorted(entry.get('parts', {}).items())},
                    'transcript_page': entry.get('transcript_page'),
                    'answer_key_counts': {
                        str(p): len(answer_keys.get((num, p), set()))
                        for p in expected_parts
                    },
                }
                for num, entry in sorted(tests.items())
            },
        }
        with open(args.json, 'w', encoding='utf-8') as f:
            json.dump(payload, f, indent=2)
        print(f'\nWrote {args.json}')

    return 0


if __name__ == '__main__':
    sys.exit(main())
