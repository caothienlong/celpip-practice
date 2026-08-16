#!/usr/bin/env python3
"""
Cross-check the `answer` index in every authored part against the answer key
printed in the source PDF.

`validate_test_data.py` proves an index is *in range*. This proves it is *right* —
an off-by-one answer is valid JSON, renders perfectly in the browser, and is only
discoverable by going back to the book. It is the single highest-value check on
authored content, so it should not live in a scratch file.

Usage:
    # One test
    python scripts/check_answer_keys.py 11 --skill reading \\
        --pdf "pdftotext/READING 6-10.pdf" --first-test 11

    # A range, using the default source book for the skill
    python scripts/check_answer_keys.py 11-20 --skill listening

    # Everything authored so far, both skills
    python scripts/check_answer_keys.py

Exits 1 if any answer disagrees with the book, 0 if they all match.

Requires the `pdftotext` binary (poppler): brew install poppler
"""

import argparse
import difflib
import json
import re
import sys
import unicodedata
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))

from audit_source_gaps import scan_parts  # noqa: E402
from map_source_pdf import EXPECTED_QUESTIONS, extract_pages  # noqa: E402
from validate_test_data import (  # noqa: E402
    DATA_DIR,
    REPO_ROOT,
    discover_tests,
    parse_test_spec,
)

# Books covering tests 11-20. Tests 1-10 came from the SET 1-5 books, which are
# laid out the same way, so --pdf accepts those too.
DEFAULT_PDFS = {
    'reading': 'pdftotext/READING 6-10.pdf',
    'listening': 'pdftotext/LISTENING 6-10.pdf',
}

# Reading Part 3 answers are printed as a bare paragraph letter, not option text.
LETTER_ANSWER_RE = re.compile(r'^([A-E])\.?$')

# Thresholds for accepting a near-match caused by a typo in the source book.
FUZZY_CUTOFF = 0.92
FUZZY_MARGIN = 0.10


def normalise(text):
    """Fold the cosmetic differences between the book and the JSON"""
    text = unicodedata.normalize('NFKD', text)
    # Curly quotes appear in the PDF but are often typed straight in the JSON.
    text = text.replace('’', "'").replace('‘', "'")
    text = text.replace('“', '"').replace('”', '"')
    text = text.replace('–', '-').replace('—', '-')
    text = ' '.join(text.split()).strip().lower()
    return text.rstrip('.').strip()


def collect_questions(data):
    """
    Flatten a part file's questions, keyed by id.

    `sections` is the authoritative view for both skills — listening Part 1 also
    mirrors its questions into `sub_parts`, and validate_test_data.py already
    checks the two agree.
    """
    questions = {}
    for section in data.get('sections', []):
        for question in section.get('questions', []):
            if question.get('id') is not None:
                questions[question['id']] = question
    return questions


def match_answer(key_text, options):
    """
    Return the option index the book's answer text refers to, or None.

    Falls back to prefix matching because the PDF truncates a few long options.
    """
    match = LETTER_ANSWER_RE.match(key_text.strip())
    if match:
        index = ord(match.group(1)) - ord('A')
        return index if index < len(options) else None

    target = normalise(key_text)
    normalised = [normalise(option) for option in options]

    if target in normalised:
        return normalised.index(target)

    prefixes = [
        i for i, option in enumerate(normalised)
        if option.startswith(target) or target.startswith(option)
    ]
    # Only trust a prefix match when it is unambiguous.
    if len(prefixes) == 1:
        return prefixes[0]

    # The books contain occasional typos ("situtation" for "situation") that make
    # an otherwise identical option fail an exact match. Accept a very close
    # single match, but never a merely-similar one — two options in the same
    # question are often near-identical by design, and picking between them
    # wrongly is exactly the bug this script exists to catch.
    scores = [difflib.SequenceMatcher(None, target, option).ratio()
              for option in normalised]
    ranked = sorted(range(len(scores)), key=lambda i: scores[i], reverse=True)
    best = ranked[0]
    runner_up = scores[ranked[1]] if len(ranked) > 1 else 0.0
    if scores[best] >= FUZZY_CUTOFF and scores[best] - runner_up >= FUZZY_MARGIN:
        return best

    return None


def check_part(path, test_num, part_num, skill, region):
    """Compare one part file against its printed answer key. Returns findings."""
    findings = []
    location = str(path.relative_to(REPO_ROOT))

    try:
        data = json.loads(path.read_text(encoding='utf-8'))
    except json.JSONDecodeError as exc:
        return [(location, None, 'invalid JSON', str(exc))]

    questions = collect_questions(data)
    key_values = region.get('key_values', {}) if region else {}

    if not region:
        return [(location, None, 'no source pages',
                 f'no "Part {part_num}" header found for test {test_num} in the PDF')]

    for q_id in sorted(questions):
        question = questions[q_id]
        options = question.get('options') or []
        answer = question.get('answer')
        entry = key_values.get(q_id)

        if entry is None:
            # Tracked in docs/SOURCE_GAPS.md; not a mismatch.
            continue

        key_text, labelled_part = entry
        if labelled_part != part_num:
            # These books occasionally print one part's answer key inside another
            # part's pages (e.g. SET 1-5 test 1 Part 4). Comparing against it
            # would manufacture a page of false mismatches, so refuse to guess.
            findings.append((
                location, q_id, 'answer key unreliable',
                f'key block here is labelled "Part {labelled_part}" but sits in '
                f'Part {part_num} — verify this question by hand',
            ))
            continue
        if not isinstance(answer, int) or not 0 <= answer < len(options):
            findings.append((location, q_id, 'unusable answer index',
                             f'answer={answer!r} with {len(options)} options'))
            continue

        expected = match_answer(key_text, options)
        if expected is None:
            findings.append((
                location, q_id, 'answer key text not among options',
                f'book says {key_text!r}; options are {options}',
            ))
        elif expected != answer:
            findings.append((
                location, q_id, 'WRONG ANSWER',
                f'JSON says {answer} ({options[answer]!r}), '
                f'book says {expected} ({key_text!r})',
            ))

    return findings


def main():
    parser = argparse.ArgumentParser(
        description='Cross-check authored answer indices against the source PDF',
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog=__doc__,
    )
    parser.add_argument('tests', nargs='?',
                        help="Test number, range or list (e.g. 11, 11-20, 1,5,11). "
                             'Defaults to every test in data/.')
    parser.add_argument('--skill', choices=['reading', 'listening', 'both'],
                        default='both', help='Skill to check (default: both)')
    parser.add_argument('--pdf', metavar='PATH',
                        help='Source PDF. Defaults to the tests 11-20 book for the '
                             'skill; required when checking a single skill from '
                             'another book.')
    parser.add_argument('--first-test', type=int, default=11,
                        help="Test number that the book's first SET Practice Test 1 "
                             'becomes (default: 11)')
    args = parser.parse_args()

    test_numbers = parse_test_spec(args.tests) if args.tests else discover_tests()
    skills = ['reading', 'listening'] if args.skill == 'both' else [args.skill]

    if args.pdf and len(skills) > 1:
        sys.exit('ERROR: --pdf applies to one skill; pass --skill as well.')

    findings = []
    checked = 0
    skipped = []

    for skill in skills:
        pdf_path = args.pdf or DEFAULT_PDFS[skill]
        if not (REPO_ROOT / pdf_path).exists() and not Path(pdf_path).exists():
            skipped.append(f'{skill}: source PDF not found ({pdf_path})')
            continue

        pages = extract_pages(pdf_path)
        regions = scan_parts(pages, skill, args.first_test)

        for test_num in test_numbers:
            for part_num in sorted(EXPECTED_QUESTIONS[skill]):
                path = DATA_DIR / f'test_{test_num}' / skill / f'part{part_num}.json'
                if not path.exists():
                    continue
                region = regions.get((test_num, part_num))
                if region is None:
                    # Tests 1-10 are not in this book at all; say so once per skill
                    # rather than reporting every part as a failure.
                    skipped.append(
                        f'{skill} test {test_num}: not covered by {pdf_path}')
                    break
                checked += 1
                findings.extend(
                    check_part(path, test_num, part_num, skill, region))

    print(f'{checked} part file(s) cross-checked against the source PDF(s)')

    for note in dict.fromkeys(skipped):
        print(f'  - skipped {note}')

    print()
    if not findings:
        print('Every authored answer matches the printed answer key.')
        return 0

    print(f'{len(findings)} problem(s):')
    print()
    for location, q_id, kind, detail in findings:
        where = f'{location} Q{q_id}' if q_id is not None else location
        print(f'  {where}: {kind}')
        print(f'      {detail}')

    return 1


if __name__ == '__main__':
    sys.exit(main())
