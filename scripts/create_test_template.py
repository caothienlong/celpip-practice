#!/usr/bin/env python3
"""
Script to create test templates for CELPIP Reading and Listening tests

Usage:
    # One test, both skills
    python scripts/create_test_template.py 11

    # A range or list of tests
    python scripts/create_test_template.py 11-20
    python scripts/create_test_template.py 11,13,15

    # A single skill only
    python scripts/create_test_template.py 11-20 --skill listening

    # Pre-fill Cloudinary media URLs using the documented naming convention
    python scripts/create_test_template.py 11 --skill listening --media-urls

    # Part 1 sub-part question split (default 2,3,3)
    python scripts/create_test_template.py 11 --skill listening --part1-split 3,3,2

Existing files are never overwritten unless --force is passed.
"""

import argparse
import json
import os
from pathlib import Path

# Cloudinary account hosting the listening media. Only used by --media-urls.
CLOUDINARY_CLOUD_NAME = os.environ.get('CLOUDINARY_CLOUD_NAME', 'dga4ax7q2')

def create_part1_template(test_num):
    """Create Part 1: Reading Correspondence template"""
    return {
        "part": 1,
        "title": "Reading Correspondence",
        "type": "correspondence",
        "instructions": "Read the following message and answer the questions.",
        "sections": [
            {
                "section_type": "passage",
                "title": f"Message (Test {test_num})",
                "content": "TODO: Add the reading passage here.\n\nThis should be a letter or email from the PDF."
            },
            {
                "section_type": "questions",
                "instruction_text": "Questions 1-6: Choose the best option according to the information given in the message.",
                "question_format": "dropdown",
                "questions": [
                    {
                        "id": i,
                        "text": f"Question {i} text here",
                        "options": [
                            "Option A",
                            "Option B",
                            "Option C",
                            "Option D"
                        ],
                        "answer": 0
                    } for i in range(1, 7)
                ]
            },
            {
                "section_type": "response_passage",
                "title": "Response Message",
                "instruction_text": "Questions 7-11: Complete the response by filling in the blanks.",
                "content": "TODO: Add response message with __DROPDOWN_7__, __DROPDOWN_8__, __DROPDOWN_9__, __DROPDOWN_10__, __DROPDOWN_11__ placeholders.",
                "questions": [
                    {
                        "id": i,
                        "text": f"{i}.",
                        "options": [
                            "Option A",
                            "Option B",
                            "Option C",
                            "Option D"
                        ],
                        "answer": 0
                    } for i in range(7, 12)
                ]
            }
        ]
    }

def create_part2_template(test_num):
    """Create Part 2: Reading to Apply a Diagram template"""
    return {
        "part": 2,
        "title": "Reading to Apply a Diagram",
        "type": "diagram",
        "instructions": "Read the following email message about the diagram. Complete the email by filling in the blanks.",
        "sections": [
            {
                "section_type": "diagram_email",
                "diagram_image": f"part2_diagram.png",
                "email_title": "Email Message",
                "content": f"Subject: TODO - Add subject\nTo: TODO\nFrom: TODO\n\nTODO: Add email content with __DROPDOWN_1__, __DROPDOWN_2__, __DROPDOWN_3__, __DROPDOWN_4__, __DROPDOWN_5__ placeholders.",
                "questions": [
                    {
                        "id": i,
                        "text": f"{i}.",
                        "options": [
                            "Option A",
                            "Option B",
                            "Option C",
                            "Option D"
                        ],
                        "answer": 0
                    } for i in range(1, 6)
                ]
            },
            {
                "section_type": "questions",
                "instruction_text": "Using the drop-down menu, choose the best option.",
                "question_format": "dropdown",
                "questions": [
                    {
                        "id": i,
                        "text": f"Question {i} text here",
                        "options": [
                            "Option A",
                            "Option B",
                            "Option C",
                            "Option D"
                        ],
                        "answer": 0
                    } for i in range(6, 9)
                ]
            }
        ]
    }

def create_part3_template(test_num):
    """Create Part 3: Reading for Information template"""
    return {
        "part": 3,
        "title": "Reading for Information",
        "type": "information",
        "instructions": "Read the following passage and answer the questions. Decide which paragraph (A to D) has the information given in each statement. Select E if the information is not given in any of the paragraphs.",
        "sections": [
            {
                "section_type": "passage",
                "title": f"Reading Passage (Test {test_num})",
                "content": "A. TODO: Add paragraph A content here.\n\nB. TODO: Add paragraph B content here.\n\nC. TODO: Add paragraph C content here.\n\nD. TODO: Add paragraph D content here.",
                "note": "E. Not given in any of the above paragraphs."
            },
            {
                "section_type": "questions",
                "instruction_text": "Decide which paragraph, A to D, has the information given in each statement below. Select E if the information is not given in any of the paragraphs.",
                "question_format": "dropdown",
                "questions": [
                    {
                        "id": i,
                        "text": f"Statement {i} - TODO: Add statement text",
                        "options": [
                            "Paragraph A",
                            "Paragraph B",
                            "Paragraph C",
                            "Paragraph D",
                            "Not given (E)"
                        ],
                        "answer": 0
                    } for i in range(1, 10)
                ]
            }
        ]
    }

def create_part4_template(test_num):
    """Create Part 4: Reading for Viewpoints template"""
    return {
        "part": 4,
        "title": "Reading for Viewpoints",
        "type": "viewpoints",
        "instructions": "Read the following article from a website and answer the questions.",
        "sections": [
            {
                "section_type": "passage",
                "title": f"Article (Test {test_num})",
                "content": "TODO: Add article content here. This should be an opinion piece or article with different viewpoints."
            },
            {
                "section_type": "questions",
                "instruction_text": "Using the drop-down menu, choose the best option according to the information given on the website.",
                "question_format": "dropdown",
                "questions": [
                    {
                        "id": i,
                        "text": f"Question {i} text here",
                        "options": [
                            "Option A",
                            "Option B",
                            "Option C",
                            "Option D"
                        ],
                        "answer": 0
                    } for i in range(1, 6)
                ]
            },
            {
                "section_type": "response_passage",
                "title": "Website Comment",
                "instruction_text": "The following is a comment by a visitor to the website page. Complete the comment by choosing the best option to fill in each blank.",
                "content": "TODO: Add comment content with __DROPDOWN_6__, __DROPDOWN_7__, __DROPDOWN_8__, __DROPDOWN_9__, __DROPDOWN_10__ placeholders.",
                "questions": [
                    {
                        "id": i,
                        "text": f"{i}.",
                        "options": [
                            "Option A",
                            "Option B",
                            "Option C",
                            "Option D"
                        ],
                        "answer": 0
                    } for i in range(6, 11)
                ]
            }
        ]
    }

# ============================================================================
# LISTENING TEMPLATES
# ============================================================================

LISTENING_PARTS = {
    1: {
        'title': 'Listening to Problem Solving',
        'listening_type': 'audio',
        'layout': 'per_question_audio',
        'num_questions': 8,
        'instructions': (
            'You will hear a conversation in 3 sections. You will hear each section '
            'only once. After each section, you will hear 2 or 3 questions. You will '
            'hear the questions only once. Choose the best answer to each question.'
        ),
    },
    2: {
        'title': 'Listening to a Daily Life Conversation',
        'listening_type': 'audio',
        'layout': 'per_question_audio',
        'num_questions': 5,
        'instructions': (
            'You will hear a conversation followed by 5 questions. Listen to each '
            'question. You will hear the question only once. Choose the best answer '
            'to each question.'
        ),
    },
    3: {
        'title': 'Listening for Information',
        'listening_type': 'audio',
        'layout': 'per_question_audio',
        'num_questions': 6,
        'instructions': (
            'You will hear a conversation followed by 6 questions. Listen to each '
            'question. You will hear the question only once. Choose the best answer '
            'to each question.'
        ),
    },
    4: {
        'title': 'Listening to a News Item',
        'listening_type': 'audio',
        'layout': 'full_questions',
        'num_questions': 5,
        'instructions': (
            'You will hear a news item once. It is about 1.5 minutes long. Then 5 '
            'questions will appear. Choose the best way to complete each statement '
            'from the drop-down menu.'
        ),
    },
    5: {
        'title': 'Listening to a Discussion',
        'listening_type': 'video',
        'layout': 'full_questions',
        'num_questions': 8,
        'instructions': (
            'You will watch a 2-minute video. Then 8 questions will appear. Choose '
            'the best way to answer each question.'
        ),
    },
    6: {
        'title': 'Listening for Viewpoints',
        'listening_type': 'audio',
        'layout': 'full_questions',
        'num_questions': 6,
        'instructions': (
            'You will hear a report once. It is about 3 minutes long. Then 6 '
            'questions will appear. Choose the best way to answer each question '
            'from the drop-down menu.'
        ),
    },
}

DEFAULT_PART1_SPLIT = (2, 3, 3)


def media_url(test_num, filename, enabled):
    """Build a Cloudinary URL for a listening media file, or '' if disabled"""
    if not enabled:
        return ''
    return (
        f'https://res.cloudinary.com/{CLOUDINARY_CLOUD_NAME}/video/upload/'
        f'celpip/test_{test_num}/listening/{filename}'
    )


def blank_question(q_id, audio_url=None):
    """Create a placeholder listening question"""
    question = {'id': q_id}
    if audio_url is not None:
        question['audioUrl'] = audio_url
    question.update({
        'text': f'TODO: Question {q_id} text',
        'options': ['Option A', 'Option B', 'Option C', 'Option D'],
        'answer': 0,
    })
    return question


def create_listening_part1_template(test_num, split=DEFAULT_PART1_SPLIT, media=False):
    """Create Part 1 template: 3 sub-parts sharing a flat 8-question section"""
    if sum(split) != LISTENING_PARTS[1]['num_questions']:
        raise ValueError(
            f'Part 1 split {split} must sum to {LISTENING_PARTS[1]["num_questions"]}'
        )

    sub_parts = []
    q_id = 1
    for section_num, count in enumerate(split, start=1):
        questions = []
        for _ in range(count):
            questions.append(
                blank_question(q_id, media_url(test_num, f'p1-q{q_id}.m4a', media))
            )
            q_id += 1
        sub_parts.append({
            'id': f'1.{section_num}',
            'title': f'Section {section_num}',
            'passageAudioUrl': media_url(test_num, f'p1-{section_num}-pas.m4a', media),
            'imageUrl': '',
            'questions': questions,
        })

    # The flat sections list mirrors every sub-part question; the answer key page
    # reads this list while the listening UI walks sub_parts.
    flat_questions = [dict(q) for sp in sub_parts for q in sp['questions']]

    spec = LISTENING_PARTS[1]
    return {
        'part': 1,
        'title': spec['title'],
        'type': 'listening',
        'listening_type': spec['listening_type'],
        'instructions': spec['instructions'],
        'mediaType': 'audio',
        'imageUrl': '',
        'imageAlt': 'TODO: Describe the scene',
        'layout': spec['layout'],
        'context': 'TODO: You will hear a conversation between...',
        'sub_parts': sub_parts,
        'transcript': 'Section 1:\nTODO\n\nSection 2:\nTODO\n\nSection 3:\nTODO',
        'sections': [{'section_type': 'questions', 'questions': flat_questions}],
    }


def create_listening_part_template(test_num, part_num, media=False):
    """Create a template for listening Parts 2-6"""
    spec = LISTENING_PARTS[part_num]
    per_question_audio = spec['layout'] == 'per_question_audio'
    is_video = spec['listening_type'] == 'video'
    extension = 'mp4' if is_video else 'm4a'

    questions = []
    for q_id in range(1, spec['num_questions'] + 1):
        audio = (
            media_url(test_num, f'p{part_num}-q{q_id}.m4a', media)
            if per_question_audio else None
        )
        questions.append(blank_question(q_id, audio))

    return {
        'part': part_num,
        'title': spec['title'],
        'type': 'listening',
        'listening_type': spec['listening_type'],
        'instructions': spec['instructions'],
        'mediaType': spec['listening_type'],
        'mediaUrl': media_url(test_num, f'p{part_num}-pas.{extension}', media),
        'imageUrl': '',
        'imageAlt': 'TODO: Describe the scene',
        'layout': spec['layout'],
        'context': 'TODO: Describe what the candidate will hear',
        'transcript': 'TODO: Full transcript',
        'sections': [{'section_type': 'questions', 'questions': questions}],
    }


# ============================================================================
# FILE CREATION
# ============================================================================

REPO_ROOT = Path(__file__).parent.parent


def write_json(filepath, data, force=False):
    """Write a template, refusing to clobber existing content unless forced"""
    if filepath.exists() and not force:
        print(f"⊘ Skipped (exists): {filepath}")
        return False

    filepath.parent.mkdir(parents=True, exist_ok=True)
    with open(filepath, 'w', encoding='utf-8') as f:
        json.dump(data, f, indent=2, ensure_ascii=False)
    print(f"✓ Created: {filepath}")
    return True


def create_reading_templates(test_num, force=False):
    """Create all 4 reading parts for a test"""
    base_path = REPO_ROOT / 'data' / f'test_{test_num}' / 'reading'

    templates = {
        'part1.json': create_part1_template(test_num),
        'part2.json': create_part2_template(test_num),
        'part3.json': create_part3_template(test_num),
        'part4.json': create_part4_template(test_num),
    }

    created = 0
    for filename, template in templates.items():
        if write_json(base_path / filename, template, force):
            created += 1

    # Only touch the image folder when we actually scaffolded something, so a
    # re-run against an existing test leaves the tree completely untouched.
    if not created:
        return

    images_path = REPO_ROOT / 'static' / 'images' / f'test_{test_num}' / 'reading'
    images_path.mkdir(parents=True, exist_ok=True)

    readme_content = f"""# Test {test_num} - Reading Images

Place diagram images for Test {test_num} Reading tests here.

## Required Images

- `part2_diagram.png` - Diagram for Part 2

## How to Extract from PDF

1. Open the PDF for Test {test_num}
2. Navigate to Part 2 page with the diagram
3. Take a screenshot or use the selection tool
4. Save as `part2_diagram.png` in this folder
"""

    readme_path = images_path / 'README.md'
    if readme_path.exists() and not force:
        print(f"⊘ Skipped (exists): {readme_path}")
    else:
        with open(readme_path, 'w', encoding='utf-8') as f:
            f.write(readme_content)
        print(f"✓ Created: {readme_path}")


def create_listening_templates(test_num, split=DEFAULT_PART1_SPLIT, media=False,
                               force=False):
    """Create all 6 listening parts for a test"""
    base_path = REPO_ROOT / 'data' / f'test_{test_num}' / 'listening'

    write_json(
        base_path / 'part1.json',
        create_listening_part1_template(test_num, split, media),
        force,
    )
    for part_num in range(2, 7):
        write_json(
            base_path / f'part{part_num}.json',
            create_listening_part_template(test_num, part_num, media),
            force,
        )


def parse_test_spec(spec):
    """Parse '11', '11-20' or '11,13,15' into a sorted list of test numbers"""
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


def parse_split(spec):
    """Parse a Part 1 sub-part split like '3,3,2'"""
    split = tuple(int(part) for part in spec.split(','))
    if len(split) != 3:
        raise argparse.ArgumentTypeError('--part1-split needs exactly 3 numbers')
    if sum(split) != LISTENING_PARTS[1]['num_questions']:
        raise argparse.ArgumentTypeError('--part1-split must sum to 8')
    return split


def main():
    parser = argparse.ArgumentParser(
        description='Create CELPIP Reading and Listening test templates',
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog=__doc__,
    )
    parser.add_argument('tests', help="Test number, range ('11-20'), or list ('11,13')")
    parser.add_argument('--skill', choices=['reading', 'listening', 'both'],
                        default='both', help='Which skill to scaffold (default: both)')
    parser.add_argument('--part1-split', type=parse_split, default=DEFAULT_PART1_SPLIT,
                        help='Listening Part 1 sub-part question split (default: 2,3,3)')
    parser.add_argument('--media-urls', action='store_true',
                        help='Pre-fill Cloudinary media URLs instead of empty strings')
    parser.add_argument('--force', action='store_true',
                        help='Overwrite existing files (DESTROYS existing content)')
    args = parser.parse_args()

    try:
        test_numbers = parse_test_spec(args.tests)
    except ValueError:
        parser.error(f'Could not parse test spec: {args.tests!r}')

    if not test_numbers:
        parser.error('No test numbers given')

    for test_num in test_numbers:
        print(f"\n📝 Test {test_num}")
        if args.skill in ('reading', 'both'):
            create_reading_templates(test_num, args.force)
        if args.skill in ('listening', 'both'):
            create_listening_templates(
                test_num, args.part1_split, args.media_urls, args.force
            )

    print("\n✅ Templates created")
    print("\n📌 Next steps:")
    print("1. Replace every TODO with real content from the source PDFs")
    print("2. Set the correct 0-based answer index on every question")
    print("3. Add Part 2 diagram images to static/images/test_X/reading/")
    print("4. Validate: python scripts/validate_test_data.py <tests>")


if __name__ == '__main__':
    main()

