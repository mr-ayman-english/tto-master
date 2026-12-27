#!/usr/bin/env python3
"""Stage 5d for Grade 7A: the answer keys of the five mock exams.

    python3 tools/read_exam_keys.py --book g07s1c [--from 142 --to 157]

The back matter prints, per exam, "MOCK EXAM n — ANSWERS (Total: 40 marks)", then a section
name in the left column and its answers in the right column separated by middle dots
("1. C · 2. D · 3. E"). The name and its answers are not always on the same line: a wrapped
key can put an answer above or below its label, so each answer line is matched to the nearest
label on its page, which is how the page reads.

Writes build/<book>/exam-keys.json.
"""
import argparse, json, re

HEAD = re.compile(r'^MOCK EXAM\s+(\d+)\s*[—-]\s*ANSWERS')
NAME = re.compile(r'^(Listening\s+\d|Grammar/Vocab|Reading\s+\d|Writing)\b')
ANS = re.compile(r'(\d{1,2})\.\s*([^·]+)')
STOP = re.compile(r'^Listening transcripts')

def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--book', required=True)
    ap.add_argument('--from', dest='lo', type=int, default=142)
    ap.add_argument('--to', dest='hi', type=int, default=157)
    a = ap.parse_args()
    pages = {p['n']: p['lines'] for p in json.load(open('build/%s/lines.json' % a.book))}

    exams, cur = [], None
    for pg in range(a.lo, a.hi + 1):
        labels, answers = [], []
        for ln in sorted(pages.get(pg, []), key=lambda l: (l['y'], l['x0'])):
            t = ln['text'].strip()
            if not t:
                continue
            m = HEAD.match(t)
            if m:
                cur = {'exam': int(m.group(1)), 'sections': []}
                exams.append(cur)
                continue
            if STOP.match(t):
                cur = None
                continue
            if cur is None:
                continue
            nm = NAME.match(t)
            if nm and ln['x0'] < 160:
                sec = {'name': nm.group(1), 'answers': {}}
                cur['sections'].append(sec)
                labels.append((ln['y'], sec))
                rest = t[nm.end():]
                for mm in ANS.finditer(rest):
                    sec['answers'][mm.group(1)] = mm.group(2).strip(' ·.')
                continue
            if re.match(r'^Keep Practising', t) and ln['x0'] < 160:
                labels.append((ln['y'], None))      # its answers are not part of the exam
                continue
            if ANS.search(t) and ln['x0'] >= 150:
                answers.append((ln['y'], t))
        # attach each answer line to the nearest label on this page
        for y, t in answers:
            if not labels:
                continue
            best = min(labels, key=lambda l: (abs(l[0] - y), -l[0]))
            if best[1] is None:
                continue
            for mm in ANS.finditer(t):
                v = mm.group(2).strip(' ·.')
                if v:
                    best[1]['answers'][mm.group(1)] = v
            tail = re.search(r'(\d{1,2})\.\s*$', t)
            if tail:
                best[1]['pending'] = tail.group(1)

    # a key split across two lines ("… 9." then "get · 10. our")
    for e in exams:
        for s in e['sections']:
            s.pop('pending', None)
    json.dump(exams, open('build/%s/exam-keys.json' % a.book, 'w'), ensure_ascii=False, indent=1)
    print('%s: %d exams' % (a.book, len(exams)))
    for e in exams:
        print('  exam %d: %s' % (e['exam'], ', '.join('%s=%d' % (s['name'], len(s['answers'])) for s in e['sections'])))

if __name__ == '__main__':
    main()
