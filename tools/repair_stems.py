#!/usr/bin/env python3
"""Repair item stems against the printed book.

    python3 tools/repair_stems.py --book g07s1 --pdf "path/to/print.pdf" [--write]

Two defects this fixes, both seen on screen in Grade 7 Semester 1:

  1. A printed blank came out of the text layer as "|" or "|__", so the student reads
     "|__ my cousins tomorrow evening" instead of "_______ my cousins tomorrow evening".
  2. A printed blank vanished entirely, so the sentence reads "We to the 3D cinema tonight" -
     the blank is the whole question.

Rule 1 is a straight normalisation. Rule 2 is only applied when the printed page can be found for
that item: the stem's own words must appear on the page, and the printed line must carry a blank
where the stem has none. Nothing is invented; an item that cannot be matched is reported.
"""
import argparse, json, os, re, subprocess

BARS = re.compile(r'(?:(?<=\s)|^)\|+_*(?=\s|$)')
UNDER = re.compile(r'_{2,}')

def norm_blanks(s):
    s = BARS.sub('_______', s)
    s = UNDER.sub('_______', s)
    return re.sub(r'\s+', ' ', s).strip()

def pdf_lines(path):
    raw = subprocess.run(['pdftotext', '-layout', path, '-'],
                         check=True, capture_output=True, text=True).stdout
    out = []
    for i, page in enumerate(raw.split('\f'), start=1):
        for line in page.split('\n'):
            t = line.strip()
            if t:
                out.append((i, t))
    return out

def key_words(stem):
    w = re.findall(r"[A-Za-z']+", stem)
    return w[:5]

def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--book', required=True)
    ap.add_argument('--pdf', required=True)
    ap.add_argument('--write', action='store_true')
    a = ap.parse_args()

    path = 'workbook/data/%s.json' % a.book
    data = json.load(open(path))
    lines = pdf_lines(a.pdf)

    fixed_bars = fixed_lost = unresolved = 0
    samples = []
    for u in data['units']:
        for e in u['exercises']:
            for it in e.get('items', []):
                s = it.get('stem') or ''
                if not s or it.get('img'):
                    continue
                new = norm_blanks(s)
                if new != s:
                    it['stem'] = new
                    fixed_bars += 1
                    if len(samples) < 6:
                        samples.append((e['id'], it['n'], s[:60], new[:60]))
                    continue
                # rule 2: an English sentence with a word key and no blank anywhere
                if '_' in new or len(new) < 18:
                    continue
                if sum(c.isascii() for c in new) / len(new) < 0.85:
                    continue
                kw = key_words(new)
                if len(kw) < 4:
                    continue
                hit = None
                for _, t in lines:
                    lt = [w.lower() for w in re.findall(r"[A-Za-z']+", t)]
                    want = [w.lower() for w in kw]
                    i = 0
                    for w in lt:
                        if i < len(want) and w == want[i]:
                            i += 1
                    if i == len(want):
                        hit = t
                        break
                if not hit:
                    unresolved += 1
                    continue
                hit = norm_blanks(re.sub(r'^\d{1,2}[.)]\s*', '', hit))
                if '_______' in hit and '_______' not in new:
                    it['stem'] = hit
                    fixed_lost += 1
                    if len(samples) < 12:
                        samples.append((e['id'], it['n'], new[:60], hit[:60]))

    print('%s: %d stems repaired from bar artefacts, %d blanks recovered from the printed page, '
          '%d left unresolved (look at those by eye)' % (a.book, fixed_bars, fixed_lost, unresolved))
    for s in samples:
        print('   %-6s %-3s %r -> %r' % s)
    if a.write:
        json.dump(data, open(path, 'w'), ensure_ascii=False, indent=1)
        open(path, 'a').write('\n')
        print('written to', path)
    else:
        print('dry run: pass --write to save')

if __name__ == '__main__':
    main()
