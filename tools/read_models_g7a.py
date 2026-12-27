#!/usr/bin/env python3
"""Stage 5b: the per-unit answer-model tables.

    python3 tools/read_models_g7a.py --book g08s1c [--from 107 --to 123]

Each unit prints a two-column table: the exercise name on the left, its answers on the right,
separated by "·" ("1 a (clown) · 2 b (aquarium)"). A long run wraps under an empty left cell,
and on some pages the answers sit slightly above their label, so every answer line is matched
to the nearest label on its page - which is how the page reads - rather than to whichever
label happened to come before it.

Writes build/<book>/models.raw.json:
    {"unit": "Unit 1", "label": "Vocabulary Ex. A", "answers": {"1": "a (clown)", ...}}
"""
import argparse, json, re

UNIT = re.compile(r'^Unit\s+(\d+)\s*[—:-]\s*(.+?)\s*:\s*Answer Models')
WELCOME = re.compile(r'^Welcome\s*[—:-].*Answer Models', re.I)
TRANS = re.compile(r'^(Listening transcript|Model writing|Examiner notes)', re.I)
# a matching task prints its answers as pairs with a dash ("1–e · 2–g"); everything else
# separates the number from its answer with a space. The dash form is not allowed to swallow
# a number inside an answer ("at 4.30"), so the separator must follow the number at once.
ANS = re.compile(r'(?:^|[\s·])(\d{1,2})(?:\s*[–—-]\s*|\s+)([^·]+)')

def _open_paren(collected):
    if not collected:
        return False
    t = ' '.join(x[1] for x in collected[-2:])
    return t.count('(') > t.count(')')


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
    ap.add_argument('--from', dest='lo', type=int, default=107)
    ap.add_argument('--to', dest='hi', type=int, default=141)
    a = ap.parse_args()

    pages = json.load(open('build/%s/lines.json' % a.book))
    rows, unit = [], None
    for p in pages:
        n = p['n']
        if n < a.lo or n > a.hi:
            continue
        labels, answers = [], []
        for ln in sorted(p['lines'], key=lambda l: (l['y'], l['x0'])):
            if ln['y'] >= 675:
                continue
            t = ln['text'].strip()
            if not t:
                continue
            m = UNIT.match(t)
            if m:
                unit = 'Unit %s' % m.group(1)
                continue
            if WELCOME.match(t):
                unit = 'Welcome'
                continue
            if TRANS.match(t):
                continue
            if unit is None:
                continue
            if ln['x0'] < 120 and not re.match(r'^\d', t):
                row = {'unit': unit, 'label': re.sub(r'\s+', ' ', t), 'page': n, 'answers': {}}
                rows.append(row)
                labels.append((ln['y'], row))
            elif ln['x0'] >= 120 and (ANS.search(t) or _open_paren(answers)):
                # an answer that wraps does not start with a number ("city leaves at 9.30 a.m.
                # — timetable ...) · 3–d (We are"), so it is taken while the run above it is
                # still inside a bracket
                answers.append((ln['y'], t))
        last_row = None
        for y, t in answers:
            if not labels:
                continue
            cont = last_row is not None and list(last_row['answers'].values()) and \
                list(last_row['answers'].values())[-1].count('(') > \
                list(last_row['answers'].values())[-1].count(')')
            # a wrapped continuation belongs to the row its answer started in, not to whichever
            # label happens to sit nearest the line
            row = last_row if cont else min(labels, key=lambda l: (abs(l[0] - y), -l[0]))[1]
            last_row = row
            vals = list(row['answers'].values())
            if vals and vals[-1].count('(') > vals[-1].count(')'):
                k = list(row['answers'])[-1]
                joined = (row['answers'][k] + ' ' + t).strip(' ·')
                # once the bracket closes, anything after it is a new answer
                cut = joined.find(')', joined.find('('))
                if cut > 0:
                    row['answers'][k] = joined[:cut + 1]
                    rest = joined[cut + 1:]
                    row['answers'].update(parse_run(rest))
                else:
                    row['answers'][k] = joined
                continue
            row['answers'].update(parse_run(t))

    # a label that wraps ("(cloze)", "(odd one out)") belongs to the row above it
    merged = []
    for r in rows:
        prev_open = bool(merged) and merged[-1]['unit'] == r['unit'] and \
            merged[-1]['label'].count('(') > merged[-1]['label'].count(')')
        # a wrapped label's tail is short ("one out)", "×7)", "pp. 10–12)"); anything longer is
        # the next section, and merging it would swallow that section's answers
        if re.match(r'^[(×)]|^pp\.', r['label']) and merged and merged[-1]['unit'] == r['unit']:
            merged[-1]['label'] = (merged[-1]['label'] + ' ' + r['label']).strip()
            merged[-1]['answers'].update(r['answers'])
        else:
            merged.append(r)
    # "Keep Practising E-F" prints two exercises in one cell, each starting at 1
    split = []
    for r in merged:
        if not r['answers']:
            continue
        split.append(r)
    json.dump(split, open('build/%s/models.raw.json' % a.book, 'w'), ensure_ascii=False, indent=1)
    tot = sum(len(r['answers']) for r in split)
    print('%s: %d answer rows, %d answers -> build/%s/models.raw.json' % (a.book, len(split), tot, a.book))
    for r in split[:10]:
        print('  %-8s %-26s n=%-3d %s' % (r['unit'], r['label'][:26], len(r['answers']), list(r['answers'].items())[:2]))

if __name__ == '__main__':
    main()
