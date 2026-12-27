# TTO Master build pipeline

Everything that turns a print book (PDF) into the app's data lives here. It is in the repo on
purpose: a pipeline that lives only in one machine's workspace is a pipeline we lose.

Run the stages in order. Each stage reads the previous stage's output and writes its own file
under `build/<book>/`, so a stage can be re-run alone.

## Stages

| # | script | reads | writes | what it does |
|---|--------|-------|--------|--------------|
| 1 | `extract_text.py` | the print PDF | `build/<book>/pages.json` | one entry per page: the page number and its text, laid out as printed |
| 2 | `find_exercises.py` | `pages.json` | `build/<book>/exercises.raw.json` | finds each exercise by its printed title, its page and its item count |
| 3 | `read_items.py` | `exercises.raw.json` + PDF | `build/<book>/items.json` | pulls each item's stem, options and picture boxes out of the page |
| 4 | `cut_images.py` | `items.json` + PDF | `workbook/img/<book>/*` | cuts each picture at native resolution, no upscaling |
| 5 | `read_keys.py` | the answer pages at the back | `build/<book>/keys.json` | the printed answer key, mapped onto the items |
| 6 | `structure_study.py` | `pages.json` | `build/<book>/study.json` | the book's own explanation boxes, split into labelled blocks (Form / Examples / Use / Exam tip / reading skill / culture / pronunciation) |
| 7 | `gates.py` | everything above | `build/<book>/gates.json` | the build-failing checks (see below) |
| 8 | `assemble.py` | all of the above | `workbook/data/<book>.json` | the app's data file, in the shape `workbook/wb.js` expects |
| 9 | `build_site.py` | `workbook/data/<book>.json` + images + audio | `books.js`, `sw.js` FILES, `index.html` TOTAL | registers the book, refreshes the offline file list, bumps the asset version |

## Gates (a book is not "ready" until all of them are zero)

- `gates.py` fails a book when: an item has no key, an item's stem is clipped or empty, a picture
  question has fewer options than the book prints, an exercise has fewer items than its printed
  count, an image is missing from `workbook/img/<book>/`, a listening exercise has no audio file,
  a study screen has no blocks, or a page reference points outside the PDF.

## Rules the scripts must keep

- Pictures are cut at their native resolution and are never rendered above it in the app.
- Text comes from the book. No new explanations are written into a study screen.
- Every number the app shows (page, item count, marks) comes from the printed page.

## Sources

The print PDFs are not in the repo for every book; `tools/books.json` records where each one comes
from (channel Drive file id). `extract_text.py --pdf <path>` takes a local copy.

## Where the pipeline stands (27 Dec 2026)

- Stage 1 (`extract_text.py`) works: g07s2 -> `build/g07s2/pages.json`, 146 pages.
- Stage 1b (`extract_boxes.py`) works: word boxes rebuilt into lines, which is what keeps a two-column
  a) b) c) d) list from being interleaved. g07s2 -> `build/g07s2/lines.json`.
- Stage 2 (`find_exercises.py`) is v2. It knows every heading family this book uses: `UNIT 4`,
  numbered sections (`1 Vocabulary`, `6 Speaking`, `8 Unit Quiz`), `Exercise A.`, `Extra A.`,
  `A. used to — choose the correct answer`, `Listening 1 — ...`, `[ End of Unit Exam ]`, `★`.
  On g07s2: 82 headings, 41 with items, 176 items. The answer pages and the listening transcripts
  at the back are recognised and left out of the exercise list.
  Checked against the printed page 5 (Exercise A: 5 items, four options each, item 1's full
  sentence) - the parse and the page agree.
  Not done yet: the cloze passages (`Exercise C. Read the passage ... for each gap`, pages 5 and 21)
  where the gaps are numbered inside a paragraph rather than listed; they are reported as
  `items: []` rather than guessed.

- Stage 5 (`read_keys.py`) is v1: it reads the printed answer-model tables at the back
  (g07s2: 7 answer pages, 20 sections for Unit 4 alone, each answer with its printed letter and
  the word or phrase in brackets). Checked against printed page 111 - the parse and the page agree.
  The same tables carry the Unit Quiz and the exam keys, so exams get keys from the same reader.
  Not done yet: joining a section label ("Vocabulary Ex. C (cloze)") to the exercise it belongs to.
