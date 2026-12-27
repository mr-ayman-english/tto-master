#!/usr/bin/env python3
"""Stage 5d for Grade 7A: the answer keys of the five mock exams.

    python3 tools/read_exam_keys.py --book g07s1c [--from 142 --to 157]

The back matter prints, per exam, "MOCK EXAM n — ANSWERS (Total: 40 marks)" and then one line
per section: the section name on the left, the answers on the right separated by middle dots
("1. A · 2. A · 3. B …"). Writes build/<book>/exam-keys.json:

    {"exam": 1, "sections": [{"name": "Listening 1", "answers": {"1": "A", ...}}]}
"""
import argparse, json, re

HEAD = re.compile(r'^MOCK EXAM\s+(\d+)\s*[—-]\s*ANSWERS')
NAME = re.compile(r'^(Listening\s+\d|Grammar/Vocab|Reading\s+\d|Writing)\b')
ANS = re.compile(r'(\d{1,2})\.\s*([^·]+)')

def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--book', required=True)
    ap.add_argument('--from', dest='lo', type=int, default=142)
    ap.add_argument('--to', dest='hi', type=int, default=157)
    a = ap.parse_args()
    pages = {p['n']: p['lines'] for p in json.load(open('build/%s/lines.json' % a.book))}
    exams, cur_exam, cur_sec = [], None, None
    for pg in range(a.lo, a.hi + 1):
        for ln in sorted(pages.get(pg, []), key=lambda l: (l['y'], l['x0'])):
            t = ln['text'].strip()
            if not t:
                continue
            m = HEAD.match(t)
            if m:
                cur_exam = {'exam': int(m.group(1)), 'sections': []}
                exams.append(cur_exam); cur_sec = None
                continue
            if re.match(r'^Listening transcripts', t):
                cur_exam, cur_sec = None, None
                continue
            if cur_exam is None:
                continue
            m = NAME.match(t)
            if m and ln['x0'] < 200:
                cur_sec = {'name': m.group(1), 'answers': {}}
                cur_exam['sections'].append(cur_sec)
                # some exams print the section name and its answers on one line
                rest = t[m.end():]
                for mm in ANS.finditer(rest):
                    cur_sec['answers'][mm.group(1)] = mm.group(2).strip(' ·.')
                continue
            if cur_sec is not None:
                for mm in ANS.finditer(t):
                    cur_sec['answers'][mm.group(1)] = mm.group(2).strip(' ·.')
    json.dump(exams, open('build/%s/exam-keys.json' % a.book, 'w'), ensure_ascii=False, indent=1)
    print('%s: %d exams' % (a.book, len(exams)))
    for e in exams:
        print('  exam %d: %s' % (e['exam'], ', '.join('%s=%d' % (s['name'], len(s['answers'])) for s in e['sections'])))

if __name__ == '__main__':
    main()
