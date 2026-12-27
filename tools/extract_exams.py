#!/usr/bin/env python3
"""Stage 2c for Grade 7A: the five printed mock-exam papers.

    python3 tools/extract_exams.py --book g07s1c

Reads build/<book>/lines.json and build/<book>/exam-map.json, and writes
build/<book>/exams.raw.json: for each paper, its sections in order, and inside each section
the numbered items with their text. A listening item's picture options are recorded as the
three option cells to cut from the page (left/centre/right), not described in words.

Nothing is invented: a section whose items the reader cannot separate is written out whole,
so a person can look at the page instead of the app guessing.
"""
import argparse, json, re

SEC = re.compile(r'^(LISTENING\s+(\d)|GRAMMAR\s*/\s*VOCABULARY|READING\s+(\d)|WRITING\s+(\d))\b')
ITEM = re.compile(r'^(\d{1,2})\.\s*(.*)$')
FOOT = re.compile(r'^(ENGLISH, GRADE 7|2026/2027|Marker|SCORE)')
GAP = re.compile(r'^\((\d{1,2})\)$')
PICCOL = {0: 'A', 1: 'B', 2: 'C'}

def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--book', required=True)
    a = ap.parse_args()
    pages = {p['n']: p['lines'] for p in json.load(open('build/%s/lines.json' % a.book))}
    emap = json.load(open('build/%s/exam-map.json' % a.book))

    exams = []
    for em in emap:
        exam = {'exam': em['exam'], 'pages': [em['from'], em['to']], 'sections': []}
        cur = None
        for pg in range(em['from'], em['to'] + 1):
            for ln in sorted(pages.get(pg, []), key=lambda l: (l['y'], l['x0'])):
                t = ln['text'].strip()
                if not t or FOOT.match(t):
                    continue
                if 'SCORE' in t:
                    cur = None
                    continue
                m = SEC.match(t)
                if m:
                    cur = {'page': pg, 'heading': t[:80],
                           'kind': ('listening' if m.group(2) else
                                    'grammar' if t.startswith('GRAMMAR') else
                                    'reading' if m.group(3) else 'writing'),
                           'items': [], 'lines': [], 'piccols': []}
                    exam['sections'].append(cur)
                    continue
                if cur is None:
                    continue
                im = ITEM.match(t) if (cur and cur['kind'] != 'writing') else None
                if im:
                    cur['items'].append({'n': int(im.group(1)), 'text': im.group(2).strip(),
                                         'page': pg, 'y': ln['y']})
                    continue
                if t in ('A', 'B', 'C') and abs(ln['x0'] - 100) < 12 or t in ('A', 'B', 'C') and ln['x0'] < 460:
                    cur['piccols'].append({'label': t, 'x': ln['x0'], 'y': ln['y'], 'page': pg})
                    continue
                # the grammar/vocabulary cloze prints its three options in a row of cells
                # under each gap number (x ~ 48 / 203 / 358)
                if t.strip(' .()') and cur['kind'] in ('grammar', 'listening') and cur['items'] and len(t) < 60 and \
                        any(abs(ln['x0'] - x) < 14 for x in (47.7, 202.7, 357.7)):
                    it = cur['items'][-1]
                    it.setdefault('options', [])
                    it['options'].append(t)
                    continue
                cur['lines'].append(t)
        # a statement can print on the line under its number ("6." then "Each class can …")
        for sec in exam['sections']:
            if sec['kind'] == 'writing':
                continue
            for i, it in enumerate(sec['items']):
                if it['text'] or sec['kind'] == 'grammar':
                    continue          # a grammar gap's words live in the passage, not here
                nx = sec['items'][i + 1] if i + 1 < len(sec['items']) else None
                nxt = nx['y'] if nx and nx['page'] == it['page'] else 10 ** 6
                # a statement can also fall on the next page
                pool = pages.get(it['page'], [])
                if nx and nx['page'] != it['page']:
                    pool = pool + [dict(l, y=l['y'] + 1000) for l in pages.get(nx['page'], [])]
                    nxt = 10 ** 6
                cand = [l for l in pool
                        if l['y'] > it['y'] + 2 and l['y'] < nxt
                        and len(l['text'].strip()) > 12
                        and not l['text'].strip() in ('A', 'B', 'C', 'True', 'False')
                        and 'SCORE' not in l['text']
                        and not SEC.match(l['text'].strip())]
                if cand:
                    it['text'] = cand[0]['text'].strip()
        # a listening item's picture options sit between its question and the next question
        for sec in exam['sections']:
            if sec['kind'] != 'listening' or not sec['piccols']:
                continue
            for i, it in enumerate(sec['items']):
                below = [c for c in sec['piccols'] if c['page'] == it['page'] and c['y'] > it['y']]
                nxt = sec['items'][i + 1]['y'] if i + 1 < len(sec['items']) and sec['items'][i + 1]['page'] == it['page'] else 10 ** 6
                it['option_cells'] = [{'label': c['label'], 'x': c['x'], 'y': c['y']}
                                      for c in below if c['y'] < nxt]
        exams.append(exam)

    json.dump(exams, open('build/%s/exams.raw.json' % a.book, 'w'), ensure_ascii=False, indent=1)
    print('%s: %d exams' % (a.book, len(exams)))
    for e in exams:
        print('  exam %d: %s' % (e['exam'], ', '.join('%s(%d items)' % (s['heading'][:22], len(s['items'])) for s in e['sections'])))

if __name__ == '__main__':
    main()
