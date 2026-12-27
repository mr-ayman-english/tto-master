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
| g07s1c | 462 | 98% | 18 | 12 | 98% |
| g07s2c | 358 | 96% | 16 | 26 | 96% |
| g08s1c | 451 | 98% | 8 | 20 | 98% |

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
4. **A wrapped answer row** ("... · 3" then "True · 4 ...") is read only when the next line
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
