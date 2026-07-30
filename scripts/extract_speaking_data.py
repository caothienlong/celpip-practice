#!/usr/bin/env python3
"""
Extract CELPIP Speaking task prompts from ``pdftotext/SPEAKING TEST 1-5.pdf``
and emit one JSON file per task into ``data/test_N/speaking/partM.json``.

PDF layout (5 sets × 2 practice tests × 8 tasks = 80 tasks total) maps to the
existing test slots as follows:

    Set 1, Practice Test 1 -> Test 1
    Set 1, Practice Test 2 -> Test 2
    Set 2, Practice Test 1 -> Test 3
    ...
    Set 5, Practice Test 2 -> Test 10

The script is idempotent — re-running it overwrites the generated JSON files
but never touches anything else. Existing handwritten files for tests that are
*not* listed in ``--tests`` are left untouched.

Usage:
    python scripts/extract_speaking_data.py                  # all 10 tests
    python scripts/extract_speaking_data.py --tests 1        # Test 1 only
    python scripts/extract_speaking_data.py --tests 1 2 3    # subset
    python scripts/extract_speaking_data.py --dry-run        # print, don't write

Requirements:
    pdftotext (poppler) must be on PATH.
"""

import argparse
import json
import re
import shutil
import subprocess
import sys
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parent.parent
PDF_PATH = REPO_ROOT / "pdftotext" / "SPEAKING TEST 1-5.pdf"
DATA_DIR = REPO_ROOT / "data"

# Per-task metadata — title/timings follow standard CELPIP guidelines and
# match what is already advertised in templates/test_detail.html.
TASK_META = {
    1: {
        "title": "Giving Advice",
        "preparation_time": 30,
        "response_time": 90,
        "instructions": (
            "Read the situation, then advise the person. You have 30 seconds "
            "to prepare and 90 seconds to speak."
        ),
        "tips": [
            "Open with one clear recommendation.",
            "Give two concrete reasons supported by short examples.",
            "Speak directly to the person (use 'you').",
            "Finish with a polite closing line, e.g. 'Hope this helps!'",
        ],
    },
    2: {
        "title": "Talking about a Personal Experience",
        "preparation_time": 30,
        "response_time": 60,
        "instructions": (
            "Talk about a personal experience that matches the prompt. You have "
            "30 seconds to prepare and 60 seconds to speak."
        ),
        "tips": [
            "Pick a single, specific memory — not a general topic.",
            "Cover who/what/when/where briefly, then focus on why it mattered.",
            "Use past-tense narrative ('I went…', 'we decided…').",
            "End with a short reflection on the takeaway.",
        ],
    },
    3: {
        "title": "Describing a Scene",
        "preparation_time": 30,
        "response_time": 60,
        "instructions": (
            "Describe what is happening in the picture so that someone who "
            "cannot see it understands the scene. You have 30 seconds to "
            "prepare and 60 seconds to speak."
        ),
        "tips": [
            "Start with the overall scene (location, who is there).",
            "Move from foreground to background, or left to right.",
            "Use present continuous: 'A man is holding…', 'two children are…'.",
            "Mention 5–7 distinct details — actions, objects, expressions.",
        ],
    },
    4: {
        "title": "Making Predictions",
        "preparation_time": 30,
        "response_time": 60,
        "instructions": (
            "Look at the picture and predict what will most probably happen "
            "next. You have 30 seconds to prepare and 60 seconds to speak."
        ),
        "tips": [
            "Briefly describe the current scene, then move to predictions.",
            "Use future forms: 'is going to…', 'will probably…', 'might…'.",
            "Justify each prediction with what you see in the picture.",
            "Give at least two distinct predicted outcomes.",
        ],
    },
    5: {
        "title": "Comparing and Persuading",
        "preparation_time": 60,
        "response_time": 60,
        "instructions": (
            "Choose ONE of the two options shown, then persuade the listener "
            "that your choice is the better one. You have 60 seconds to "
            "prepare and 60 seconds to speak."
        ),
        "tips": [
            "State your choice clearly in the first sentence.",
            "Give 2–3 reasons that directly compare your option to the other.",
            "Address one likely objection ('I know it costs more, but…').",
            "Close with a confident recommendation.",
        ],
    },
    6: {
        "title": "Dealing with a Difficult Situation",
        "preparation_time": 60,
        "response_time": 60,
        "instructions": (
            "Choose ONE of the two scenarios. Speak directly to the person "
            "described. You have 60 seconds to prepare and 60 seconds to speak."
        ),
        "tips": [
            "Pick the side you can defend most easily.",
            "Acknowledge the other person's feelings before explaining yours.",
            "Be polite but firm — use softeners like 'I understand, but…'.",
            "Suggest a next step or compromise to close on a positive note.",
        ],
    },
    7: {
        "title": "Expressing Opinions",
        "preparation_time": 30,
        "response_time": 90,
        "instructions": (
            "State your opinion on the question and support it with reasons. "
            "You have 30 seconds to prepare and 90 seconds to speak."
        ),
        "tips": [
            "Give a one-sentence opinion at the start ('I think that…').",
            "Support it with 2–3 reasons, each backed by a brief example.",
            "Use linking phrases: 'firstly', 'on the other hand', 'overall'.",
            "Restate your opinion in the conclusion.",
        ],
    },
    8: {
        "title": "Describing an Unusual Situation",
        "preparation_time": 30,
        "response_time": 60,
        "instructions": (
            "Describe what you see in detail to someone who cannot see it. "
            "You have 30 seconds to prepare and 60 seconds to speak."
        ),
        "tips": [
            "Start by saying who you are speaking to and why.",
            "Describe the scene/object using size, colour, shape and position.",
            "Explain why it is unusual or important.",
            "End with a clear question or request to the listener.",
        ],
    },
}

# Lines to drop from extracted prompt bodies. These appear repeatedly in the
# PDF as footers/page numbers and would otherwise pollute the JSON.
_FOOTER_PATTERNS = [
    re.compile(r"^Complied by Toan Lam\s*$", re.I),
    re.compile(r"^Source:\s*Celipip-General practice test.*$", re.I),
    re.compile(r"^\d{1,3}\s*$"),  # bare page numbers
    re.compile(r"^SPEAKING TEST \(SETS 1-5\)\s*$", re.I),
]

_SET_HEADER_RE = re.compile(r"^SET\s+(\d+)\s*$", re.I)
_TASK_HEADER_RE = re.compile(
    r"^Practice Test\s+(\d+)\s*-\s*Speaking Task\s+(\d+)\s*:\s*(.+?)\s*$",
    re.I,
)


def run_pdftotext(pdf_path: Path) -> str:
    """Run ``pdftotext`` (no -layout) and return the stdout as a single string."""
    if not pdf_path.is_file():
        raise FileNotFoundError(f"PDF not found: {pdf_path}")
    if shutil.which("pdftotext") is None:
        raise RuntimeError(
            "pdftotext is not on PATH. Install poppler "
            "(e.g. `brew install poppler` on macOS)."
        )
    result = subprocess.run(
        ["pdftotext", str(pdf_path), "-"],
        check=True,
        capture_output=True,
        text=True,
    )
    return result.stdout


def is_noise(line: str) -> bool:
    stripped = line.strip()
    if not stripped:
        return True
    return any(p.match(stripped) for p in _FOOTER_PATTERNS)


def normalize_body(raw_lines):
    """Join wrapped prompt lines into clean paragraphs.

    The PDF wraps mid-sentence, so we join lines with a single space but
    preserve paragraph breaks where the source uses a blank line.
    """
    paragraphs = []
    current: list[str] = []

    for line in raw_lines:
        if is_noise(line):
            if current:
                paragraphs.append(" ".join(current).strip())
                current = []
            continue
        current.append(line.strip())

    if current:
        paragraphs.append(" ".join(current).strip())

    # Drop empty paragraphs that may have slipped through.
    paragraphs = [p for p in paragraphs if p]
    return paragraphs


def split_prompt_and_context(task_num: int, paragraphs):
    """Split the cleaned body into ``(prompt, prompt_context)``.

    The PDF does not consistently separate logical sections with blank lines,
    so several adjacent lines (instructions, scenario, "Choose ONE…", etc.)
    end up in a single paragraph. We therefore operate on the *joined* body
    text and use targeted regexes to peel off non-prompt fragments.

    Heuristics per task:
      * Task 5: peel off the "Instructions / This task is made up of THREE
        parts: • Choose an option • Preparation time • Speaking" prefix and
        the trailing "If you do not choose an option..." sentence — both go
        into ``prompt_context``.
      * Task 6: split off "Choose ONE: / EITHER ... / OR ..." into context.
      * Task 7: drop the leading "Answer the following question." filler.
      * Everything else: full body is the prompt.
    """
    if not paragraphs:
        return "", ""

    # Join all body lines into one normalized string so heuristics can match
    # across the paragraph boundaries that the PDF accidentally introduces.
    body = " ".join(p.strip() for p in paragraphs).strip()
    body = re.sub(r"\s+", " ", body)

    if task_num == 5:
        # The boilerplate is always exactly: "Instructions / This task is made
        # up of THREE parts: • Choose an option • Preparation time • Speaking".
        # We match the three known labels explicitly to avoid a non-greedy
        # bullet-list regex chopping the next label mid-word.
        boilerplate_re = re.compile(
            r"^Instructions\s+This task is made up of THREE parts:\s*"
            r"[•\u2022]\s*Choose an option\s*"
            r"[•\u2022]\s*Preparation time\s*"
            r"[•\u2022]\s*Speaking\b\s*",
            re.UNICODE,
        )
        m = boilerplate_re.match(body)
        prefix = ""
        rest = body
        if m:
            prefix = m.group(0).strip()
            rest = body[m.end():].strip()

        suffix_re = re.compile(r"\s*If you do not choose an option.*$", re.I)
        sm = suffix_re.search(rest)
        suffix = ""
        if sm:
            suffix = sm.group(0).strip()
            rest = rest[: sm.start()].strip()

        context_parts = [p for p in (prefix, suffix) if p]
        return rest, "\n\n".join(context_parts)

    if task_num == 6:
        m = re.search(r"\s+(Choose ONE:.*)$", body)
        if m:
            return body[: m.start()].strip(), m.group(1).strip()
        return body, ""

    if task_num == 7:
        cleaned = re.sub(
            r"^Answer the following question\.\s*", "", body, flags=re.I
        ).strip()
        return cleaned, ""

    return body, ""


def parse_pdf_text(text: str):
    """Yield ``(set_num, practice_num, task_num, subtitle, paragraphs)`` tuples
    in document order."""
    lines = text.splitlines()

    current_set = None
    current_task = None  # tuple (set, practice, task, subtitle)
    buffer: list[str] = []

    def flush():
        if current_task is None:
            return None
        s, p, t, sub = current_task
        return (s, p, t, sub, normalize_body(buffer))

    for line in lines:
        m_set = _SET_HEADER_RE.match(line.strip())
        if m_set:
            if current_task is not None:
                yield flush()
                current_task = None
                buffer = []
            current_set = int(m_set.group(1))
            continue

        m_task = _TASK_HEADER_RE.match(line.strip())
        if m_task:
            if current_task is not None:
                yield flush()
                buffer = []
            practice = int(m_task.group(1))
            task = int(m_task.group(2))
            subtitle = m_task.group(3).strip()
            # SET 1 is the first set and is rendered without an explicit
            # "SET 1" header in some copies — default to 1 if missing.
            current_task = (current_set or 1, practice, task, subtitle)
            continue

        if current_task is not None:
            buffer.append(line)

    if current_task is not None:
        yield flush()


def build_task_json(set_num, practice_num, task_num, subtitle, paragraphs):
    meta = TASK_META[task_num]
    prompt, context = split_prompt_and_context(task_num, paragraphs)
    return {
        "part": task_num,
        "title": meta["title"],
        "type": "speaking",
        "instructions": meta["instructions"],
        "preparation_time": meta["preparation_time"],
        "response_time": meta["response_time"],
        "prompt": prompt,
        "prompt_context": context,
        "image_url": "",
        "tips": meta["tips"],
        "source": {
            "set": set_num,
            "practice_test": practice_num,
            "subtitle": subtitle,
        },
        "sections": [],
    }


def test_number_for(set_num: int, practice_num: int) -> int:
    """Set 1 / Practice 1 -> Test 1, Set 1 / Practice 2 -> Test 2, ..."""
    return (set_num - 1) * 2 + practice_num


def write_json(test_num: int, task_num: int, payload: dict, dry_run: bool):
    out_dir = DATA_DIR / f"test_{test_num}" / "speaking"
    out_path = out_dir / f"part{task_num}.json"
    if dry_run:
        print(f"[dry-run] would write {out_path}")
        return
    out_dir.mkdir(parents=True, exist_ok=True)
    with out_path.open("w", encoding="utf-8") as f:
        json.dump(payload, f, indent=2, ensure_ascii=False)
        f.write("\n")
    print(f"wrote {out_path.relative_to(REPO_ROOT)}")


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--tests",
        type=int,
        nargs="*",
        help="Only emit JSON for these test numbers (default: all 1-10).",
    )
    parser.add_argument(
        "--dry-run",
        action="store_true",
        help="Print actions without writing any files.",
    )
    args = parser.parse_args()

    allowed_tests = set(args.tests) if args.tests else None

    raw = run_pdftotext(PDF_PATH)
    extracted = list(parse_pdf_text(raw))

    if not extracted:
        print("error: no tasks found in PDF text", file=sys.stderr)
        return 1

    summary: dict[int, list[int]] = {}
    for set_num, practice_num, task_num, subtitle, paragraphs in extracted:
        if task_num not in TASK_META:
            print(
                f"warn: unknown task number {task_num} "
                f"(Set {set_num}, Practice {practice_num}) — skipping",
                file=sys.stderr,
            )
            continue
        test_num = test_number_for(set_num, practice_num)
        if allowed_tests is not None and test_num not in allowed_tests:
            continue
        payload = build_task_json(
            set_num, practice_num, task_num, subtitle, paragraphs
        )
        write_json(test_num, task_num, payload, args.dry_run)
        summary.setdefault(test_num, []).append(task_num)

    if not summary:
        print("warn: no JSON written — check --tests filter", file=sys.stderr)
        return 1

    print("\nSummary:")
    for test_num in sorted(summary):
        tasks = sorted(summary[test_num])
        missing = sorted(set(TASK_META) - set(tasks))
        line = f"  test_{test_num}: {len(tasks)} tasks ({tasks})"
        if missing:
            line += f" — MISSING {missing}"
        print(line)

    return 0


if __name__ == "__main__":
    raise SystemExit(main())
