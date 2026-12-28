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

HEAD = re.compile(r'^(?:FINAL\s+)?MOCK EXAM\s+(\d+)\s*[—-]\s*(?:ANSWERS|MARKING GUIDE)')
NAME = re.compile(r'^(Listening\s+\d|Grammar\s*/\s*Vocab(?:ulary)?|Reading\s+\d|Writing)\b', re.I)
ANS = re.compile(r'(\d{1,2})\.\s*([^·]+)')
STOP = re.compile(r'^Listening transcripts')

def _dangling(collected):
    return bool(collected) and bool(re.search(r'(?:^|[\s·])\d{1,2}\.\s*$',
                                              collected[-1][1].strip()))


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--book', required=True)
    ap.add_argument('--from', dest='lo', type=int, default=142)
    ap.add_argument('--to', dest='hi', type=int, default=157)
    a = ap.parse_args()
    pages = {p['n']: p['lines'] for p in json.load(open('build/%s/lines.json' % a.book))}

    exams, cur = [], None
    carry = None      # a table can start at the foot of one page and continue on the next
    for pg in range(a.lo, a.hi + 1):
        labels, answers = [], []
        if carry is not None:
            labels.append((-1.0, carry))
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
                nm_name = re.sub(r'\s*/\s*', '/', nm.group(1))
                nm_name = re.sub(r'(?i)^listening', 'Listening', nm_name)
                nm_name = re.sub(r'(?i)^reading', 'Reading', nm_name)
                nm_name = re.sub(r'(?i)^writing', 'Writing', nm_name)
                nm_name = re.sub(r'(?i)^grammar.*', 'Grammar/Vocab', nm_name)
                sec = {'name': nm_name, 'answers': {}}
                cur['sections'].append(sec)
                labels.append((ln['y'], sec))
                rest = t[nm.end():]
                for mm in ANS.finditer(rest):
                    sec['answers'][mm.group(1)] = mm.group(2).strip(' ·.')
                # the label line can end on an answer number whose answer prints below it
                tail = re.search(r'(\d{1,2})\.\s*$', rest)
                if tail:
                    sec['pending'] = tail.group(1)
                continue
            if re.match(r'^Keep Practising', t) and ln['x0'] < 160:
                labels.append((ln['y'], None))      # its answers are not part of the exam
                continue
            if ln['x0'] >= 150 and (ANS.search(t) or _dangling(answers)):
                # an answer printed under its number ("... 5." then "Clean water") carries no
                # number of its own, so it is taken while the line above waits for one
                answers.append((ln['y'], t))
        # a marking guide prints a table: the question number in one column and the answer
        # in the next, on the same line
        byy = {}
        for ln in pages.get(pg, []):
            t = ln['text'].strip()
            if t:
                byy.setdefault(round(ln['y'], 1), []).append((ln['x0'], t))
        table_rows = []
        for y, cells in sorted(byy.items()):
            cells.sort()
            if len(cells) >= 2 and cells[0][0] < 100:
                # the number is usually alone in its cell, but a row can print it with its
                # answer ("10 True") when the answer is short
                m_num = re.match(r'^(\d{1,2})(?:\s+(\S.*))?$', cells[0][1])
                if not m_num:
                    continue
                if m_num.group(2):
                    table_rows.append((y, '%s. %s' % (m_num.group(1), m_num.group(2))))
                elif cells[1][1]:
                    table_rows.append((y, '%s. %s' % (m_num.group(1), cells[1][1])))
        # remember the last real label on this page: a table can run over onto the next
        real = [l for l in labels if l[0] >= 0]
        if real:
            carry = max(real, key=lambda l: l[0])[1]
        # a table row belongs to the section label printed above it, not the nearest one
        for y, t in table_rows:
            above = [l for l in labels if l[0] <= y + 1]
            if not above:
                continue
            sec = max(above, key=lambda l: l[0])[1]
            if sec is None:
                continue
            for mm in ANS.finditer(t):
                v = mm.group(2).strip(' ·.')
                if v:
                    sec['answers'][mm.group(1)] = v
        # attach each dotted-run answer line to the nearest label on this page
        prev_line = None
        for y, t in answers:
            if not labels:
                continue
            best = min(labels, key=lambda l: (abs(l[0] - y), -l[0]))
            if best[1] is None:
                continue
            sec = best[1]
            # a key split across two lines, with a section label printed between them:
            # "... 5." then the label, then "Clean water"
            if prev_line is not None and not re.match(r'^\s*\d', t):
                m_prev = re.search(r'(\d{1,2})\.\s*$', prev_line.strip())
                if m_prev:
                    lead = re.match(r'^([^·\d][^·]*)', t)
                    if lead:
                        sec['answers'].setdefault(m_prev.group(1), lead.group(1).strip(' .·'))
                        t = t[lead.end():]
            prev_line = t if prev_line is None or re.search(r'\d', t) else t
            # a key split across two lines: "... 8. best · 9." then "get · 10. our". The word
            # before the first middot on this line is answer 9's, printed below its number.
            pend = sec.pop('pending', None)
            if pend:
                lead = re.match(r'^([^·\d][^·]*)', t)
                if lead:
                    sec['answers'].setdefault(pend, lead.group(1).strip(' .·'))
                    t = t[lead.end():]
            for mm in ANS.finditer(t):
                v = mm.group(2).strip(' ·.')
                if v:
                    sec['answers'][mm.group(1)] = v
            tail = re.search(r'(\d{1,2})\.\s*$', t)
            if tail:
                sec['pending'] = tail.group(1)

    # the same section can be read twice (its label line and its table); keep the reading
    # that actually carries the answers, and merge rather than pick one
    for e in exams:
        merged = {}
        for s in e['sections']:
            cur = merged.setdefault(s['name'], {'name': s['name'], 'answers': {}})
            for k, v in s['answers'].items():
                if v and not cur['answers'].get(k):
                    cur['answers'][k] = v
        e['sections'] = [v for v in merged.values() if v['answers']]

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
