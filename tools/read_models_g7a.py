#!/usr/bin/env python3
"""Stage 5b for Grade 7A: the per-unit answer-model tables.

    python3 tools/read_models_g7a.py --book g07s1c [--from 127 --to 141]

Each unit prints a two-column table: the exercise name on the left, its answers on the
right, separated by "·" ("1 a (clown) · 2 b (aquarium)"). A long run wraps onto the next
line under an empty left column. Writes build/<book>/models.raw.json:

    {"unit": "Unit 1", "label": "Vocabulary Ex. A", "answers": {"1": "a (clown)", ...}}
"""
import argparse, json, re

UNIT = re.compile(r'^Unit\s+(\d+)\s*[—:-]\s*(.+?)\s*:\s*Answer Models')
TRANS = re.compile(r'^(Listening transcript|Model writing|Examiner notes)', re.I)
ANS = re.compile(r'(\d{1,2})\s+([^·]+)')

def parse_run(text):
    out = {}
    for m in ANS.finditer(text):
        v = m.group(2).strip(' ·.')
        if v:
            out[m.group(1)] = v
    return out

def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--book', required=True)
    ap.add_argument('--from', dest='lo', type=int, default=127)
    ap.add_argument('--to', dest='hi', type=int, default=141)
    a = ap.parse_args()

    pages = json.load(open('build/%s/lines.json' % a.book))
    rows, unit, cur = [], None, None
    for p in pages:
        n = p['n']
        if n < a.lo or n > a.hi:
            continue
        lines = sorted([l for l in p['lines'] if l['y'] < 660], key=lambda l: (l['y'], l['x0']))
        for ln in lines:
            t = ln['text'].strip()
            m = UNIT.match(t)
            if m:
                unit = 'Unit %s' % m.group(1); cur = None
                continue
            if TRANS.match(t):
                cur = None
                continue
            # the table's left column starts at the page's left margin; an answers cell
            # starts well to the right of it
            left = ln['x0'] < 120
            if left and not re.match(r'^\d', t):
                if unit is None:
                    continue
                cur = {'unit': unit, 'label': re.sub(r'\s+', ' ', t), 'page': n, 'answers': {}, 'raw': ''}
                rows.append(cur)
            elif cur is not None:
                cur['raw'] = (cur.get('raw', '') + ' ' + t).strip()
                cur['answers'].update(parse_run(t))
    # a label that wraps ("(cloze)", "(odd one out)") belongs to the row above it
    merged = []
    for r in rows:
        if r['label'].startswith('(') and merged and merged[-1]['unit'] == r['unit']:
            merged[-1]['label'] = (merged[-1]['label'] + ' ' + r['label']).strip()
            merged[-1]['answers'].update(r['answers'])
        else:
            merged.append(r)
    # "Keep Practising E–F" prints two exercises in one cell, each starting at 1:
    # split them at their letter markers instead of letting the second overwrite the first
    split = []
    for r in merged:
        if not r['answers']:
            continue
        marks = list(re.finditer(r'\b([A-G]):\s', r.get('raw', '')))
        if len(marks) >= 2:
            for i, m in enumerate(marks):
                seg = r['raw'][m.end(): marks[i + 1].start() if i + 1 < len(marks) else len(r['raw'])]
                split.append({'unit': r['unit'], 'label': 'Keep Practising %s' % m.group(1),
                              'page': r['page'], 'answers': parse_run(seg)})
        else:
            split.append(r)
    rows = split
    json.dump(rows, open('build/%s/models.raw.json' % a.book, 'w'), ensure_ascii=False, indent=1)
    tot = sum(len(r['answers']) for r in rows)
    print('%s: %d answer rows, %d answers -> build/%s/models.raw.json' % (a.book, len(rows), tot, a.book))
    for r in rows[:16]:
        print('  %-7s %-24s n=%-3d %s' % (r['unit'], r['label'][:24], len(r['answers']), list(r['answers'].items())[:2]))

if __name__ == '__main__':
    main()
