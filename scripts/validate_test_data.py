#!/usr/bin/env python3
"""
Validate CELPIP test data JSON against the expected structure.

Usage:
    # Every test found in data/
    python scripts/validate_test_data.py

    # Specific tests
    python scripts/validate_test_data.py 11
    python scripts/validate_test_data.py 11-20
    python scripts/validate_test_data.py 1,5,11

    # One skill only
    python scripts/validate_test_data.py --skill listening

    # Also HTTP-check every listening audio/video URL (slow)
    python scripts/validate_test_data.py --check-media

    # Treat warnings (TODO placeholders, missing media URLs) as failures
    python scripts/validate_test_data.py --strict

Exit code is 0 when there are no errors, 1 otherwise.
"""

import argparse
import json
import re
import sys
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from urllib.error import HTTPError, URLError
from urllib.request import Request, urlopen

REPO_ROOT = Path(__file__).parent.parent
DATA_DIR = REPO_ROOT / 'data'
IMAGES_DIR = REPO_ROOT / 'static' / 'images'

DROPDOWN_RE = re.compile(r'__DROPDOWN_(\d+)__')

# Expected question count and option count per reading part.
READING_SPECS = {
    1: {'questions': 11, 'options': 4, 'type': 'correspondence'},
    2: {'questions': 8, 'options': 4, 'type': 'diagram'},
    3: {'questions': 9, 'options': 5, 'type': 'information'},
    4: {'questions': 10, 'options': 4, 'type': 'viewpoints'},
}

# Sections whose questions are answered through inline __DROPDOWN_N__ placeholders.
INLINE_DROPDOWN_SECTIONS = {'response_passage', 'diagram_email'}

LISTENING_SPECS = {
    1: {'questions': 8, 'layout': 'per_question_audio', 'media': 'audio'},
    2: {'questions': 5, 'layout': 'per_question_audio', 'media': 'audio'},
    3: {'questions': 6, 'layout': 'per_question_audio', 'media': 'audio'},
    4: {'questions': 5, 'layout': 'full_questions', 'media': 'audio'},
    5: {'questions': 8, 'layout': 'full_questions', 'media': 'video'},
    6: {'questions': 6, 'layout': 'full_questions', 'media': 'audio'},
}

PART1_SUB_PART_COUNT = 3


class Report:
    """Collects errors and warnings keyed by the file they came from"""

    def __init__(self):
        self.entries = []
        self.errors = 0
        self.warnings = 0
        self.files_checked = 0

    def error(self, location, message):
        self.entries.append(('ERROR', location, message))
        self.errors += 1

    def warn(self, location, message):
        self.entries.append(('WARN', location, message))
        self.warnings += 1

    def print_summary(self, check_media):
        by_location = {}
        for level, location, message in self.entries:
            by_location.setdefault(location, []).append((level, message))

        for location in sorted(by_location):
            print(f'\n{location}')
            for level, message in by_location[location]:
                marker = '✗' if level == 'ERROR' else '!'
                print(f'  {marker} {level}: {message}')

        print()
        print('=' * 70)
        media_note = '' if check_media else ' (media URLs not fetched; use --check-media)'
        print(f'{self.files_checked} files checked{media_note}')
        if self.errors or self.warnings:
            print(f'{self.errors} error(s), {self.warnings} warning(s)')
        else:
            print('No problems found')
        print('=' * 70)


# ============================================================================
# SHARED QUESTION CHECKS
# ============================================================================

def check_questions(questions, expected_count, location, report, expected_options=None,
                    require_audio=False):
    """Validate ids, options and answer indices for a flat list of questions"""
    if len(questions) != expected_count:
        report.error(location, f'expected {expected_count} questions, found {len(questions)}')

    ids = [q.get('id') for q in questions]
    if ids != list(range(1, len(questions) + 1)):
        report.error(location, f'question ids are not 1..{len(questions)}: {ids}')

    for question in questions:
        q_id = question.get('id', '?')
        options = question.get('options')

        if not isinstance(options, list) or len(options) < 2:
            report.error(location, f'Q{q_id}: needs at least 2 options')
            continue

        if expected_options and len(options) != expected_options:
            report.error(
                location,
                f'Q{q_id}: expected {expected_options} options, found {len(options)}',
            )

        blanks = [i for i, option in enumerate(options) if not str(option).strip()]
        if blanks:
            report.error(location, f'Q{q_id}: blank option(s) at index {blanks}')

        answer = question.get('answer')
        if not isinstance(answer, int):
            report.error(location, f'Q{q_id}: answer must be an integer, got {answer!r}')
        elif not 0 <= answer < len(options):
            report.error(
                location,
                f'Q{q_id}: answer index {answer} out of range for {len(options)} options',
            )

        text = str(question.get('text', ''))
        if not text.strip():
            report.error(location, f'Q{q_id}: empty question text')
        elif 'TODO' in text:
            report.warn(location, f'Q{q_id}: question text still a TODO placeholder')

        if any('TODO' in str(option) or str(option).startswith('Option ') for option in options):
            report.warn(location, f'Q{q_id}: options still placeholders')

        if require_audio and not question.get('audioUrl'):
            report.warn(location, f'Q{q_id}: missing audioUrl')


def check_dropdown_placeholders(section, location, report):
    """Every inline question needs a placeholder, and vice versa"""
    content = str(section.get('content', ''))
    placeholder_ids = {int(match) for match in DROPDOWN_RE.findall(content)}
    question_ids = {q.get('id') for q in section.get('questions', [])}

    missing = sorted(question_ids - placeholder_ids)
    if missing:
        report.error(
            location,
            f'no __DROPDOWN_N__ placeholder in content for question(s) {missing}',
        )

    orphaned = sorted(placeholder_ids - question_ids)
    if orphaned:
        report.error(
            location,
            f'__DROPDOWN_N__ placeholder(s) {orphaned} have no matching question',
        )


def check_content(section, location, report):
    """Flag empty or still-templated passage content"""
    content = str(section.get('content', ''))
    if not content.strip():
        report.error(location, f'section {section.get("section_type")}: empty content')
    elif 'TODO' in content:
        report.warn(location, f'section {section.get("section_type")}: content still a TODO')


# ============================================================================
# READING
# ============================================================================

def validate_reading_part(path, part_num, report):
    location = str(path.relative_to(REPO_ROOT))
    spec = READING_SPECS[part_num]

    try:
        data = json.loads(path.read_text(encoding='utf-8'))
    except json.JSONDecodeError as exc:
        report.error(location, f'invalid JSON: {exc}')
        return

    report.files_checked += 1

    if data.get('part') != part_num:
        report.error(location, f'"part" is {data.get("part")!r}, expected {part_num}')
    if data.get('type') != spec['type']:
        report.error(location, f'"type" is {data.get("type")!r}, expected {spec["type"]!r}')
    if not str(data.get('instructions', '')).strip():
        report.error(location, 'missing instructions')

    sections = data.get('sections')
    if not isinstance(sections, list) or not sections:
        report.error(location, 'missing sections')
        return

    all_questions = []
    for section in sections:
        section_type = section.get('section_type')

        if 'content' in section:
            check_content(section, location, report)

        if section_type in INLINE_DROPDOWN_SECTIONS:
            check_dropdown_placeholders(section, location, report)

        if section_type == 'diagram_email':
            diagram = section.get('diagram_image')
            if not diagram:
                report.error(location, 'diagram_email section missing diagram_image')
            else:
                test_dir = path.parent.parent.name
                image_path = IMAGES_DIR / test_dir / 'reading' / diagram
                if not image_path.exists():
                    report.error(
                        location,
                        f'diagram image not found: {image_path.relative_to(REPO_ROOT)}',
                    )

        all_questions.extend(section.get('questions', []))

    # Question ids run continuously across sections, so validate the merged list.
    check_questions(
        all_questions, spec['questions'], location, report,
        expected_options=spec['options'],
    )


# ============================================================================
# LISTENING
# ============================================================================

def collect_media_urls(data):
    """Return every non-empty audio/video URL in a listening part"""
    urls = []

    def walk(node):
        if isinstance(node, dict):
            for key, value in node.items():
                if key in ('audioUrl', 'passageAudioUrl', 'mediaUrl'):
                    if value:
                        urls.append(value)
                else:
                    walk(value)
        elif isinstance(node, list):
            for item in node:
                walk(item)

    walk(data)
    return urls


def validate_listening_part1_sub_parts(data, location, report):
    """Part 1 splits questions into 3 sub-parts that must mirror the flat list"""
    sub_parts = data.get('sub_parts')
    if not isinstance(sub_parts, list):
        report.error(location, 'Part 1 missing sub_parts')
        return

    if len(sub_parts) != PART1_SUB_PART_COUNT:
        report.error(
            location,
            f'expected {PART1_SUB_PART_COUNT} sub_parts, found {len(sub_parts)}',
        )

    expected_ids = [f'1.{i}' for i in range(1, len(sub_parts) + 1)]
    actual_ids = [sp.get('id') for sp in sub_parts]
    if actual_ids != expected_ids:
        report.error(location, f'sub_part ids are {actual_ids}, expected {expected_ids}')

    for sub_part in sub_parts:
        if not sub_part.get('passageAudioUrl'):
            report.warn(location, f'sub_part {sub_part.get("id")}: missing passageAudioUrl')
        if not sub_part.get('questions'):
            report.error(location, f'sub_part {sub_part.get("id")}: no questions')
        for question in sub_part.get('questions', []):
            if not question.get('audioUrl'):
                report.warn(location, f'Q{question.get("id")}: missing audioUrl')

    sub_part_questions = [q for sp in sub_parts for q in sp.get('questions', [])]
    sub_part_ids = [q.get('id') for q in sub_part_questions]
    if sorted(sub_part_ids) != list(range(1, len(sub_part_ids) + 1)):
        report.error(location, f'sub_part question ids are not contiguous: {sub_part_ids}')

    # The UI reads sub_parts while the answer key reads sections; a mismatch
    # means the two views of the same question would disagree.
    flat = {q.get('id'): q for s in data.get('sections', []) for q in s.get('questions', [])}
    for question in sub_part_questions:
        q_id = question.get('id')
        twin = flat.get(q_id)
        if twin is None:
            report.error(location, f'Q{q_id} is in sub_parts but missing from sections')
            continue
        if twin.get('answer') != question.get('answer'):
            report.error(
                location,
                f'Q{q_id}: answer differs between sub_parts '
                f'({question.get("answer")}) and sections ({twin.get("answer")})',
            )
        if twin.get('options') != question.get('options'):
            report.error(location, f'Q{q_id}: options differ between sub_parts and sections')
        if twin.get('text') != question.get('text'):
            report.warn(location, f'Q{q_id}: text differs between sub_parts and sections')


def validate_listening_part(path, part_num, report, media_urls):
    location = str(path.relative_to(REPO_ROOT))
    spec = LISTENING_SPECS[part_num]

    try:
        data = json.loads(path.read_text(encoding='utf-8'))
    except json.JSONDecodeError as exc:
        report.error(location, f'invalid JSON: {exc}')
        return

    report.files_checked += 1

    if data.get('part') != part_num:
        report.error(location, f'"part" is {data.get("part")!r}, expected {part_num}')
    if data.get('type') != 'listening':
        report.error(location, f'"type" is {data.get("type")!r}, expected "listening"')
    if data.get('layout') != spec['layout']:
        report.error(
            location,
            f'"layout" is {data.get("layout")!r}, expected {spec["layout"]!r}',
        )
    for key in ('listening_type', 'mediaType'):
        if data.get(key) != spec['media']:
            report.error(
                location,
                f'"{key}" is {data.get(key)!r}, expected {spec["media"]!r}',
            )

    if not str(data.get('instructions', '')).strip():
        report.error(location, 'missing instructions')

    transcript = str(data.get('transcript', ''))
    if not transcript.strip():
        report.warn(location, 'missing transcript')
    elif 'TODO' in transcript:
        report.warn(location, 'transcript still a TODO placeholder')

    sections = data.get('sections')
    if not isinstance(sections, list) or not sections:
        report.error(location, 'missing sections')
        return

    questions = [q for section in sections for q in section.get('questions', [])]
    # Part 1 carries its audio on sub_parts; the flat list is the answer-key view.
    check_questions(
        questions, spec['questions'], location, report,
        require_audio=(spec['layout'] == 'per_question_audio' and part_num != 1),
    )

    if part_num == 1:
        validate_listening_part1_sub_parts(data, location, report)
    else:
        media_url = data.get('mediaUrl')
        if not media_url:
            report.warn(location, 'missing mediaUrl')
        elif spec['media'] == 'video' and not media_url.endswith('.mp4'):
            report.error(location, f'video mediaUrl should end in .mp4: {media_url}')

    for url in collect_media_urls(data):
        media_urls.setdefault(url, set()).add(location)


# ============================================================================
# MEDIA REACHABILITY
# ============================================================================

def head_url(url, timeout=15):
    """Return an error string if the URL is not reachable, else None"""
    request = Request(url, method='HEAD')
    try:
        with urlopen(request, timeout=timeout) as response:
            if response.status != 200:
                return f'HTTP {response.status}'
    except HTTPError as exc:
        return f'HTTP {exc.code}'
    except URLError as exc:
        return f'unreachable ({exc.reason})'
    except Exception as exc:  # noqa: BLE001 - a dev script should not die here
        return f'error ({exc})'
    return None


def check_media_reachable(media_urls, report, workers=12):
    """HEAD every collected media URL in parallel"""
    if not media_urls:
        return

    urls = sorted(media_urls)
    print(f'Checking {len(urls)} media URL(s)...')
    with ThreadPoolExecutor(max_workers=workers) as pool:
        results = list(pool.map(head_url, urls))

    for url, failure in zip(urls, results):
        if failure:
            for location in sorted(media_urls[url]):
                report.error(location, f'media {failure}: {url}')


# ============================================================================
# DRIVER
# ============================================================================

def parse_test_spec(spec):
    """Parse '11', '11-20' or '1,5,11' into a sorted list of test numbers"""
    tests = set()
    for chunk in spec.split(','):
        chunk = chunk.strip()
        if not chunk:
            continue
        if '-' in chunk:
            start, end = chunk.split('-', 1)
            tests.update(range(int(start), int(end) + 1))
        else:
            tests.add(int(chunk))
    return sorted(tests)


def discover_tests():
    """Every test_N directory in data/, sorted numerically"""
    tests = []
    for item in DATA_DIR.iterdir():
        if item.is_dir() and item.name.startswith('test_'):
            try:
                tests.append(int(item.name.split('_')[1]))
            except (ValueError, IndexError):
                continue
    return sorted(tests)


def validate_test(test_num, skills, report, media_urls):
    test_dir = DATA_DIR / f'test_{test_num}'
    if not test_dir.exists():
        report.error(f'data/test_{test_num}', 'test directory does not exist')
        return

    for skill, specs, validator in (
        ('reading', READING_SPECS, validate_reading_part),
        ('listening', LISTENING_SPECS, validate_listening_part),
    ):
        if skill not in skills:
            continue

        skill_dir = test_dir / skill
        if not skill_dir.exists():
            report.warn(f'data/test_{test_num}', f'no {skill} directory')
            continue

        for part_num in specs:
            path = skill_dir / f'part{part_num}.json'
            if not path.exists():
                report.error(
                    str(path.relative_to(REPO_ROOT)), 'file missing'
                )
                continue
            if skill == 'listening':
                validator(path, part_num, report, media_urls)
            else:
                validator(path, part_num, report)

        unexpected = sorted(
            p.name for p in skill_dir.glob('part*.json')
            if p.name not in {f'part{n}.json' for n in specs}
        )
        if unexpected:
            report.warn(
                f'data/test_{test_num}/{skill}',
                f'unexpected part file(s): {unexpected}',
            )


def main():
    parser = argparse.ArgumentParser(
        description='Validate CELPIP test data JSON structure',
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog=__doc__,
    )
    parser.add_argument('tests', nargs='?',
                        help="Test number, range ('11-20'), or list ('1,5'). "
                             'Defaults to every test in data/')
    parser.add_argument('--skill', choices=['reading', 'listening', 'both'],
                        default='both', help='Which skill to validate (default: both)')
    parser.add_argument('--check-media', action='store_true',
                        help='HTTP HEAD every listening media URL')
    parser.add_argument('--strict', action='store_true',
                        help='Treat warnings as failures')
    args = parser.parse_args()

    if args.tests:
        try:
            test_numbers = parse_test_spec(args.tests)
        except ValueError:
            parser.error(f'Could not parse test spec: {args.tests!r}')
    else:
        test_numbers = discover_tests()

    if not test_numbers:
        parser.error('No tests to validate')

    skills = {'reading', 'listening'} if args.skill == 'both' else {args.skill}

    report = Report()
    media_urls = {}

    print(f'Validating test(s) {", ".join(str(n) for n in test_numbers)} '
          f'[{", ".join(sorted(skills))}]')

    for test_num in test_numbers:
        validate_test(test_num, skills, report, media_urls)

    if args.check_media:
        check_media_reachable(media_urls, report)

    report.print_summary(args.check_media)

    failed = report.errors > 0 or (args.strict and report.warnings > 0)
    return 1 if failed else 0


if __name__ == '__main__':
    sys.exit(main())
