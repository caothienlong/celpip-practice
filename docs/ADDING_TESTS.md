# Adding Test Content Guide

## 📋 Status

Tests 1–10 are complete. Source material for tests 11–20 is in
`pdftotext/READING 6-10.pdf` (gitignored — large and copyrighted).

Adding a test needs no code changes: `data/test_N/` directories are auto-discovered
at request time, so a test appears on the home page as soon as its JSON exists.

## 🛠 Tooling

Map the source book first — page boundaries per test and part, plus an answer-key
audit:

```bash
python scripts/map_source_pdf.py "pdftotext/READING 6-10.pdf" --first-test 11
```

`READING 6-10.pdf` has complete answer keys for all 40 parts, but **only part of it
is machine-readable text — every passage that carries a drop-down is an embedded
image and needs OCR**. See [Extracting the content](#-extracting-the-content) below
before you start authoring. Measured part start pages:

| Test | SET | P1 | P2 | P3 | P4 |
|------|-----|----|----|----|----|
| 11 | 6 | 1 | 7 | 12 | 15 |
| 12 | 6 | 20 | 26 | 31 | 34 |
| 13 | 7 | 40 | 46 | 51 | 55 |
| 14 | 7 | 60 | 66 | 71 | 73 |
| 15 | 8 | 78 | 84 | 89 | 91 |
| 16 | 8 | 96 | 102 | 106 | 109 |
| 17 | 9 | 116 | 122 | 127 | 129 |
| 18 | 9 | 134 | 140 | 144 | 147 |
| 19 | 10 | 153 | 159 | 163 | 166 |
| 20 | 10 | 171 | 177 | 181 | 184 |

Part 2's diagram lives on the part's first page or two, which is where to crop
`part2_diagram.png` from.

```bash
# Scaffold the 4 reading part files (never overwrites existing files)
python scripts/create_test_template.py 11-20 --skill reading

# Validate structure, question counts, answer indices, dropdowns and diagram images
python scripts/validate_test_data.py 11-20 --skill reading

# Require finished content too (no TODO placeholders left)
python scripts/validate_test_data.py 11-20 --skill reading --strict
```

The validator catches the failure modes that are invisible in the browser —
out-of-range `answer` indices, `__DROPDOWN_N__` placeholders with no matching
question (and questions with no placeholder), wrong question counts, and missing
`part2_diagram.png` files.

## 🔤 Extracting the content

`READING 6-10.pdf` is **half text, half images**. Everything that is a plain block of
prose or a list of options extracts cleanly with `pdftotext`. Everything that carries a
drop-down — the Part 1 response, the Part 2 email, the Part 3 statements and the Part 4
comment — was pasted into the book as a screenshot and has **no text layer at all**.

Running `pdftotext` alone and not noticing this is the single easiest way to author a
part that looks finished but is missing its entire response passage.

Page numbers below are for **Test 11** (part start pages are in the table above; the same
layout repeats for every test, offset by that test's start page).

| Content | Test 11 page | How to extract |
|---|---|---|
| Part 1 main letter | 1–2 | `pdftotext` |
| Part 1 Q1–6 stems and options | 2–3 | `pdftotext` |
| **Part 1 response passage** (`__DROPDOWN_7..11__`) | **4** | **OCR** |
| Part 1 Q7–11 options | 4–5 | `pdftotext` |
| **Part 2 diagram** | **7** | **crop → `part2_diagram.png`** |
| **Part 2 email body** (`__DROPDOWN_1..5__`) | **8–9** | **OCR** |
| Part 2 Q1–8 options | 9–11 | `pdftotext` |
| Part 3 passage A–D | 12 | `pdftotext` |
| **Part 3 Q1–9 statements** | **13** | **OCR** |
| Part 4 article | 15 | `pdftotext` |
| Part 4 Q1–5 stems and options | 16–17 | `pdftotext` |
| **Part 4 comment passage** (`__DROPDOWN_6..10__`) | **17** | **OCR** |
| Part 4 Q6–10 options | 18 | `pdftotext` |
| Answer keys (all 4 parts) | 11, 14, 19 | `pdftotext` |

Some pages carry a screenshot that merely repeats question stems already present in the
text layer (Test 11 pages 2 and 16). Those are redundant — prefer the text layer, which
needs no proofreading.

### The OCR recipe

This is what Test 11 was authored with.

```bash
# 1. See what images a page actually holds (width/height tells you which is the passage)
pdfimages -list -f 4 -l 4 "pdftotext/READING 6-10.pdf"

# 2. Extract them as PNG
pdfimages -png -f 4 -l 4 "pdftotext/READING 6-10.pdf" /tmp/pg

# 3. OCR. --psm 6 ("assume a uniform block of text") is what suits these crops;
#    the default page-segmentation mode garbles the drop-down passages.
tesseract /tmp/pg-000.png - --psm 6
```

Install with `brew install poppler tesseract` (`poppler` provides `pdftotext`/`pdfimages`).

**Always proofread OCR output against the rendered page before pasting it into JSON.**
Tesseract reliably mangles two things in this book:

- the drop-down arrow glyph, which comes out as stray `v`, `¥`, `M`, `MM` or `i` — delete
  these and put a `__DROPDOWN_N__` placeholder where the numbered blank was;
- `|` for `I`, and hyphenation across line breaks (`home-\nmaintenance` → `homemaintenance`).

## 📁 Structure

```
data/
├── test_11/
│   └── reading/
│       ├── part1.json  ← 11 questions
│       ├── part2.json  ← 8 questions
│       ├── part3.json  ← 9 questions
│       └── part4.json  ← 10 questions
├── test_12/
└── ...
```

## ✏️ How to Fill In Content

### Step 1: Open a JSON file

```bash
# Example: Edit Test 2, Part 1
code data/test_2/reading/part1.json
# or
nano data/test_2/reading/part1.json
```

### Step 2: Find TODO markers

Look for lines starting with `"TODO:"`:

```json
{
  "content": "TODO: Add the reading passage here."
}
```

### Step 3: Replace with actual content

From your PDF, copy the passage and replace the TODO:

```json
{
  "content": "Dear John,\n\nThank you for your letter..."
}
```

### Step 4: Update questions

Replace placeholder question text:

**Before:**
```json
{
  "id": 1,
  "text": "Question 1 text here",
  "options": ["Option A", "Option B", "Option C", "Option D"],
  "answer": 0
}
```

**After:**
```json
{
  "id": 1,
  "text": "The writer is",
  "options": [
    "thanking someone for a gift.",
    "apologizing for being late.",
    "asking for advice.",
    "declining an invitation."
  ],
  "answer": 0
}
```

### Step 5: Update correct answers

Change the `"answer"` field to the correct option index (0-3):
- 0 = first option
- 1 = second option
- 2 = third option
- 3 = fourth option

## 📝 Part-Specific Instructions

### Part 1: Reading Correspondence

**Fill in:**
1. Main passage (letter/email)
2. Questions 1-6 text and options
3. Response passage with __DROPDOWN_X__ placeholders
4. Questions 7-11 options

**Example placeholder usage:**
```json
"content": "Dear Friend,\n\nI would love to __DROPDOWN_7__. I think we should __DROPDOWN_8__..."
```

### Part 2: Reading to Apply a Diagram

**Fill in:**
1. Email subject, to, from fields
2. Email content with __DROPDOWN_1__ through __DROPDOWN_5__
3. Questions 1-5 options (embedded in email)
4. Questions 6-8 text and options

**Add diagram image:**
```bash
# Copy diagram image
cp /path/to/diagram.png static/images/test_2/reading/part2_diagram.png
```

### Part 3: Reading for Information

**Fill in:**
1. Paragraph A content
2. Paragraph B content
3. Paragraph C content
4. Paragraph D content
5. All 9 statement questions

**Note:** Answers are 0-4 where:
- 0 = Paragraph A
- 1 = Paragraph B
- 2 = Paragraph C
- 3 = Paragraph D
- 4 = Not given (E)

### Part 4: Reading for Viewpoints

**Fill in:**
1. Article passage
2. Questions 1-5 text and options
3. Comment passage with __DROPDOWN_6__ through __DROPDOWN_10__
4. Questions 6-10 options

## 🔍 Quick Check Script

After filling in content, verify your JSON is valid:

```bash
# Check a specific file
python -m json.tool data/test_2/reading/part1.json

# Check all Test 2 files
for file in data/test_2/reading/*.json; do
    echo "Checking $file..."
    python -m json.tool "$file" > /dev/null && echo "✓ Valid" || echo "✗ Invalid"
done
```

## 📊 Progress Tracker

- [x] **Tests 1–10** — Complete (40 parts, 380 questions)
- [ ] **Tests 11–20** — Source in `pdftotext/READING 6-10.pdf`; not yet parsed

Rather than maintaining checkboxes by hand, ask the validator:

```bash
python scripts/validate_test_data.py --skill reading --strict
```

## 🎯 Tips

### For Text Content

1. **Line breaks**: Use `\n` for new lines
   ```json
   "content": "First paragraph.\n\nSecond paragraph."
   ```

2. **Quotes**: Escape quotes with backslash
   ```json
   "text": "She said, \"Hello\""
   ```

3. **Special characters**: Generally work fine in JSON
   ```json
   "text": "Cost: $50 (50% off!)"
   ```

### For Dropdowns

1. **Part 1 & 4 Response**: Use `__DROPDOWN_X__` where X is question ID
2. **Part 2 Email**: Use `__DROPDOWN_1__` through `__DROPDOWN_5__`
3. **Spacing**: Add spaces around dropdown for readability
   ```json
   "content": "I think __DROPDOWN_7__ is the best option."
   ```

### For Questions

1. **Keep it concise**: Question text should be brief
2. **Options**: Exactly 4 options for most, 5 for Part 3 (A-E)
3. **Answer index**: Double-check! 0 = first option
4. **Consistent format**: Follow Test 1 examples

## 🚀 After Filling In

1. **Validate**:
   ```bash
   python scripts/validate_test_data.py 11 --skill reading --strict
   ```

2. **Test in browser**:
   ```bash
   python app.py
   # Visit the URL printed on startup
   ```

3. **Commit on a feature branch** (never straight to `main`):
   ```bash
   git checkout -b feature/reading-test-11
   git add data/test_11/ static/images/test_11/
   git commit -m "feat: Add Test 11 Reading content"
   git push origin feature/reading-test-11
   ```

## 🆘 Common Issues

### JSON Syntax Error

**Problem:** Missing comma or bracket

**Solution:** Use a JSON validator or editor with syntax highlighting
```bash
python -m json.tool file.json
```

### Dropdown Not Showing

**Problem:** Wrong placeholder format

**Solution:** Use `__DROPDOWN_X__` (double underscore, all caps)

### Wrong Answer

**Problem:** Answer index is off by one

**Solution:** Remember: 0 = first option, not 1

## 📞 Need Help?

- Check `data/test_1/reading/` for examples
- See `docs/ARCHITECTURE.md` for data format details
- Run validation scripts to check JSON

## 🎉 When Complete

Once you've filled in all content:

1. All JSON files have real content (no TODO)
2. All answer indices are correct
3. All diagram images are added
4. Tests work in browser
5. Committed and pushed to GitHub

Completing tests 11–20 brings Reading to 20 tests / 80 parts / 760 questions.

