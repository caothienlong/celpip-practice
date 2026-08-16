# Test Status Overview

## 📊 Current Status

Tests 1-10 are complete for both Reading and Listening. Every test follows the same
shape, so the part breakdown below applies to all of them.

**Reading** — 38 questions, 57 minutes total
| Part | Title | Questions | Time |
|------|-------|-----------|------|
| 1 | Reading Correspondence | 11 | 16.5 min |
| 2 | Reading to Apply a Diagram | 8 | 12 min |
| 3 | Reading for Information | 9 | 13.5 min |
| 4 | Reading for Viewpoints | 10 | 15 min |

**Listening** — 38 questions
| Part | Title | Questions | Media | UI |
|------|-------|-----------|-------|-----|
| 1 | Listening to Problem Solving | 8 | audio | 3 sub-parts, one question at a time, 30s timer |
| 2 | Daily Life Conversation | 5 | audio | one question at a time, 30s timer |
| 3 | Listening for Information | 6 | audio | one question at a time, 30s timer |
| 4 | Listening to a News Item | 5 | audio | inline dropdowns, skip-to-questions |
| 5 | Listening to a Discussion | 8 | **video** | inline dropdowns, skip-to-questions |
| 6 | Listening for Viewpoints | 6 | audio | inline dropdowns, skip-to-questions |

Reading content came from OCR of the practice books; listening content was parsed
from the SET 1-5 question and transcript PDFs, with media hosted on Cloudinary.

---

## 📈 Progress Summary

### Reading
| Test | Parts Complete | Status | Progress |
|------|----------------|--------|----------|
| Test 1 | 4/4 | ✅ Complete | ████████████ 100% |
| Test 2 | 4/4 | ✅ Complete | ████████████ 100% |
| Test 3 | 4/4 | ✅ Complete | ████████████ 100% |
| Test 4 | 4/4 | ✅ Complete | ████████████ 100% |
| Test 5 | 4/4 | ✅ Complete | ████████████ 100% |
| Test 6 | 4/4 | ✅ Complete | ████████████ 100% |
| Test 7 | 4/4 | ✅ Complete | ████████████ 100% |
| Test 8 | 4/4 | ✅ Complete | ████████████ 100% |
| Test 9 | 4/4 | ✅ Complete | ████████████ 100% |
| Test 10 | 4/4 | ✅ Complete | ████████████ 100% |

**Reading Total:** 40/40 parts complete (100%)

### Listening
| Test | Parts Complete | Status | Progress |
|------|----------------|--------|----------|
| Test 1-10 | 6/6 each | ✅ Complete (JSON + audio/video) | ████████████ 100% |

**Listening Total:** 60/60 parts complete (100%)

### Overall
- **Reading:** 40/40 parts (380 questions) ✅
- **Listening:** 60/60 parts (380 questions) ✅
- **Writing:** Not started
- **Speaking:** Not started

### Tests 11-20
Source material is in `pdftotext/` (`READING 6-10.pdf`, `LISTENING 6-10.pdf`).

| | Reading | Listening |
|---|---|---|
| Test 11 | ✅ Complete (4/4 parts, answer keys verified) | ⬜ Not started |
| Tests 12-20 | ⬜ Not started | ⬜ Not started |

Both books follow the same two-tests-per-SET layout as SETs 1-5, so SET 6 → tests
11-12 through SET 10 → tests 19-20, and the listening book embeds its own
transcripts. Run `scripts/map_source_pdf.py` for the page boundary map.

Two things to know before authoring:

- **The reading book is only half text.** Every passage carrying a drop-down —
  Part 1's response, Part 2's email, Part 3's statements, Part 4's comment — is an
  embedded image and needs OCR. `pdftotext` alone silently yields a part with no
  response passage. Recipe in `docs/ADDING_TESTS.md`.
- **The source has holes.** 25 listening and 11 reading gaps are tracked in
  `docs/SOURCE_GAPS.md` — mostly Part 1 question blocks that were never printed.
  Author what has complete data and leave the gaps recorded; do not invent them.
  Regenerate with `scripts/audit_source_gaps.py`.

The open dependency is listening media: tests 11-20 need 270 audio/video files
(27 per test) uploaded to Cloudinary. Reading has no media dependency.

---

## 📁 File Structure

```
data/
├── test_1/ … test_10/       ✅ Complete
│   ├── reading/
│   │   ├── part1.json       Reading Correspondence      (11 questions)
│   │   ├── part2.json       Reading to Apply a Diagram   (8 questions)
│   │   ├── part3.json       Reading for Information      (9 questions)
│   │   └── part4.json       Reading for Viewpoints      (10 questions)
│   └── listening/
│       ├── part1.json       Problem Solving              (8 questions, audio, 3 sub-parts)
│       ├── part2.json       Daily Life Conversation      (5 questions, audio)
│       ├── part3.json       Listening for Information    (6 questions, audio)
│       ├── part4.json       News Item                    (5 questions, audio)
│       ├── part5.json       Discussion                   (8 questions, VIDEO)
│       └── part6.json       Viewpoints                   (6 questions, audio)
│
└── test_11/ … test_20/      ⬜ Not started
```

Every test has an identical shape, so the per-part question counts above hold for
all tests. Diagram images live in `static/images/test_N/reading/part2_diagram.png`;
listening audio and video are hosted on Cloudinary under `celpip/test_N/listening/`.

## 📚 Documentation

- **docs/ADDING_TESTS.md** - Guide for adding Reading content (incl. the OCR recipe)
- **docs/ADDING_LISTENING_TESTS.md** - Guide for adding Listening content
- **docs/SOURCE_GAPS.md** - Questions the source books never printed
- **docs/CONFIG_GUIDE.md** - Configuration options

---

## 🔧 Useful Commands

### Validate all test data:
```bash
# Structure, question counts, answer indices, dropdowns, diagram images
python scripts/validate_test_data.py

# Also confirm every listening audio/video URL is reachable
python scripts/validate_test_data.py --check-media

# A single test, failing on unfinished content too
python scripts/validate_test_data.py 11 --strict
```

### Scaffold a new test:
```bash
python scripts/create_test_template.py 11-20
```

### Check authored answers against the book:
```bash
# validate_test_data.py proves an index is in range; this proves it is right
python scripts/check_answer_keys.py 11 --skill reading
```

### Re-audit the source books for gaps:
```bash
python scripts/audit_source_gaps.py \
  "pdftotext/LISTENING 6-10.pdf" "pdftotext/READING 6-10.pdf" \
  --first-test 11 --markdown docs/SOURCE_GAPS.md
```

---

## 🎊 Status Summary

We now have:
- ✅ 10 complete Reading tests (40 parts, 380 questions)
- ✅ 10 complete Listening tests (60 parts, 380 questions)
- ✅ Sequential state machine (passage → 1 question at a time → next passage)
- ✅ Play-once audio, per-question timer, Practice + Test Mode for Listening
- ✅ Question-specific images, "Skip to Questions" on all parts, Cloudinary audio
- ✅ Reading Test 11 (source tooling proven end to end)
- ⬜ Tests 11-20 otherwise (source available; see `docs/SOURCE_GAPS.md`)
- ⬜ Writing and Speaking modules

---

## 📝 Test Content Notes

Topic summaries for every Listening test are in `docs/ADDING_LISTENING_TESTS.md`.
Reading topic notes so far:

### Test 1 - Complete ✅

**Parts:**
- Part 1: Greg's camping letter (11 questions) - Answer key verified ✅
- Part 2: Kids activities diagram (8 questions) - Answer key verified ✅  
- Part 3: Chewing gum passage (9 questions) - Answers: C, A, B, D, B, D, E, A, B
- Part 4: Climate change teaching (10 questions) - Debate about textbook perspectives

**Total:** 38 questions | 57 minutes | Status: Fully functional

---

### Test 2 - Complete ✅

**Parts:**
- Part 1: Janice's apple picking letter (11 questions) - Answer key verified ✅
- Part 2: Nursing jobs diagram (8 questions) - St. Patrick's Hospital vs Ridgeheight Manor
- Part 3: Gatineau Park passage (9 questions) - Answers: B, D, C, A, E, B, E, E, A
- Part 4: Kayaking ecotourism debate (10 questions) - Ocean vs River kayaking funding

**Total:** 38 questions | 57 minutes | Status: Fully functional

---

Last updated: August 16, 2026

