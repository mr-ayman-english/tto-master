# Where the books stand, and what is still wrong

Written 2026-12-27, after a night spent driving the gate counts down. Read this before
touching the readers: most of the time went into changes that improved one book and quietly
broke another, and the only thing that caught them was re-measuring all three books after
every step.

## Rebuild and measure

    sh tools/build_all.sh g07s1c     # also g07s2c, g08s1c

The page ranges per book are inside that script and they matter. The item reader run past the
last content page reads the answer-model tables as if they were exercises; that produced
nineteen phantom sections in Grade 8 Semester 1 in one run, and the coverage gate caught it.

## The gates

`tools/gates.py` holds fourteen. Three were added after a defect reached a student's screen:
unmarkable questions, answer outside its options, and the answer that is not one of its own
options. A gate is never lowered to make a book pass; when a check turns out to be too broad,
narrow it and say so in the commit.

## The three books (main, 2026-12-27)

| book | items | keyed | unmarkable | wrong answer | coverage |
|------|-------|-------|------------|--------------|----------|
| g07s1c | 462 | 98% | 12 | 3 | 98% |
| g07s2c | 358 | 96% | 15 | 5 | 96% |
| g08s1c | 451 | 98% | 6 | 2 | 98% |

(Measured 2026-12-28 early. Semester 2 also has three matching-task items that fail the
out-of-range gate, and its 15 include three more from the same matching exercise.)

## What is still wrong, by shape

1. **Matching tasks** ("★ CHALLENGE — Matching halves"): beginnings in the left column,
   endings a-h in the right. Each item currently gets whichever ending sat nearest it, so the
   exercise cannot be answered. Fixed on branch `wip/matching-halves` (the printed endings as
   every item's options, and the printed pairs "1–e · 2–g" parsed). Not merged because the
   same change moves answers in books whose answer tables wrap differently: with it, Grade 7
   S2 improves to 13 unmarkable but Grade 8 S1 goes 8 to 10.
2. **Sections split into several app entries that share one printed answer row** (the Unit
   Quiz above all): the first part's answers land on every part.
3. **The extra practice exams** print their own marking pages, which this pipeline does not
   read yet; keying them from the unit exam's parts is what produces the remaining wrong
   answers in exams.
4. **Exam part assignment.** The printed exam has five parts and their lengths differ:
   Listening 10, Vocabulary 5, Grammar 5, Reading Text 1 (7), Reading Text 2 (8). The app holds
   them as five entries whose order in the list is not the print order (a page can list Exam 3
   before Exam 2). Numbering overlap fits every part equally, so it is the wrong signal;
   length plus page order is the right one. Tried ranking entries by page and it made two books
   worse; the safe half that stayed is "+2 when a part answers exactly as many items as the
   entry has". Doing this properly means writing down, per book, which printed part belongs to
   which entry, from the printed page - not inferring it from geometry.

   Two dead ends, recorded so they are not repeated: ranking entries by page and the first
   item's number changes nothing (every part starts at 1), and the y coordinate that would
   separate two parts sharing a page is in items.raw.json but not in items.keyed.json, which is
   what the join reads for the finished book. Read the y from items.raw.json, or write the
   mapping down by hand.

   Tried properly (print order by page then first item's y, which is in items.raw.json): it
   fixed wrong answers - 9 -> 7, 16 -> 13 - and raised unkeyed ones, 15 -> 19 and 10 -> 15, for
   a worse total. The reason is one layer deeper: the printed part rows themselves are wrong.
   The exam's Listening row holds answers 1-9 and is missing 10, and its Vocabulary row holds a
   stray 10, because a wrapped answer line lands on whichever label is nearest rather than in
   the row it belongs to. Fix that assignment (row bands, not nearest label) and the print-order
   mapping will pay off. That is the next thing to do, and it is the last one I know of.

   Tried the row-band assignment on its own and together with print order. All four
   combinations measured; none beat the state below. Band alone: 24 / 20 / 36. Band plus print
   order: 26 / 29 / 41. Nearest label plus print order: 26 / 33 / 28. Nearest label alone, which
   is what ships: 24 / 26 / 26 (wrong + unkeyable, in book order). The geometry rules trade one
   book against another every time, which is the sign that the answer is not a better rule but
   a written-down mapping per book, checked against the printed page.
5. **A wrapped answer row** ("... · 3" then "True · 4 ...") is read only when the next line
   starts with a number. Lines continuing inside an open bracket are handled; the general case
   is not.

## Rules that came out of tonight

- Re-measure all three books after every reader change. One change took a book from 98% to
  92% and was reverted the same run.
- A wrong key is worse than a missing one: an unkeyed question shows on the screen, a wrong
  key tells a student their right answer is wrong.
- Never invent a key. If the printed page does not answer the question, the gate counts it.

## Repo note (2026-12-27)

The working clone at /workspace/tto was corrupted mid-run (loose git objects would not
inflate, so `git commit` and `git push` failed with "not a valid object"). Nothing was lost:
origin held every commit. The clone was thrown away and re-cloned; if a run finds a clone whose
git objects will not inflate, re-clone rather than repair, and re-run `tools/build_all.sh` for
each book to regenerate the build outputs.
