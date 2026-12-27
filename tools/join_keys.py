#!/usr/bin/env python3
"""Stage 5b: attach each printed answer to the item it belongs to.

    python3 tools/join_keys.py --book g07s2

Reads exercises.raw.json (stage 2) and keys.json (stage 5), writes items_keyed.json.

A question page and the answer table name the same exercise differently:
    question page:  "Exercise A. Choose the correct answer."   (under "2 Vocabulary Exercises")
    answer table:   "Vocabulary Ex. A"
So the family comes from the numbered section the exercise sits under, and the letter from the
exercise's own heading. Anything that does not match is reported with its two labels rather than
guessed, because a wrong key is worse than a missing one.
"""
import argparse, json, os, re

FAMILIES = ('Vocabulary', 'Grammar', 'Listening', 'Reading')

def unit_starts(pages):
    starts = {}
    for p in pages:
        m = re.match(r'\s*UNIT\s+(\d+)', p['text'])
        if m and m.group(1) not in starts:
            starts[m.group(1)] = p['n']
    return starts

def unit_of(page, starts):
    best = None
    for u, s in starts.items():
        if page >= s and (best is None or s > starts[best]):
            best = u
    return best

def letter_of(heading):
    m = re.match(r'(?:Exercise\s+|Extra\s+)?([A-F])[\.\s]', heading)
    return m.group(1) if m else None

def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--book', required=True)
    a = ap.parse_args()
    ex = json.load(open(os.path.join('build', a.book, 'exercises.raw.json')))
    keys = json.load(open(os.path.join('build', a.book, 'keys.json')))
    pages = json.load(open(os.path.join('build', a.book, 'pages.json')))
    starts = unit_starts(pages)

    key_rows = {}
    for k in keys:
        m = re.match(r'Unit\s+(\d+)', k['title'])
        if m:
            key_rows[m.group(1)] = {r['section']: r for r in k['rows']}

    out, cur = [], {}
    unmapped = []
    for e in ex:
        u = unit_of(e['page'], starts)
        if e['kind'] == 'section' and u:
            for f in FAMILIES:
                if f.lower() in e['heading'].lower():
                    cur[u] = f
            continue
        if not e['items']:
            continue
        fam = next((f for f in FAMILIES if f.lower() in e['heading'].lower()), None) or cur.get(u)
        let = letter_of(e['heading'])
        row = None
        rows = key_rows.get(u, {})
        if fam == 'Listening' and re.match(r'^Listening\s+\d', e['heading']):
            n = re.match(r'^Listening\s+(\d)', e['heading']).group(1)
            row = rows.get('Listening ' + n)
        elif fam and let:
            for sec, r in rows.items():
                if sec.startswith(fam) and re.search(r'\bEx\.\s*' + let + r'\b', sec):
                    row = r
                    break
        elif fam == 'Reading':
            for sec, r in rows.items():
                if sec.startswith('Reading'):
                    row = r
                    break
        if not row:
            unmapped.append((e['page'], e['heading'], u, fam, let))
            out.append(dict(e, unit=u, family=fam, letter=let, key_row=None, keyed_items=[]))
            continue
        by_n = {}
        for ans in row['answers']:
            if ans.get('n'):
                by_n[ans['n']] = ans
        keyed = []
        for it in e['items']:
            ans = by_n.get(it['n'])
            if ans:
                keyed.append({'n': it['n'], 'letter': ans.get('letter'), 'text': ans.get('text')})
        out.append(dict(e, unit=u, family=fam, letter=let, key_row=row['section'], keyed_items=keyed))

    path = os.path.join('build', a.book, 'items_keyed.json')
    json.dump(out, open(path, 'w'), ensure_ascii=False, indent=1)

    total = sum(len(e['items']) for e in out)
    keyed = sum(len(e['keyed_items']) for e in out)
    partial = [e for e in out if e['key_row'] and len(e['keyed_items']) < len(e['items'])]
    print('%s: %d items, %d with a printed key (%.0f%%), %d exercises mapped'
          % (a.book, total, keyed, 100.0 * keyed / total if total else 0,
             sum(1 for e in out if e['key_row'])))
    if partial:
        print('mapped but short of keys (look at these pages):')
        for e in partial[:8]:
            print('   p%-4d %-46s %d/%d' % (e['page'], e['heading'][:46], len(e['keyed_items']), len(e['items'])))
    if unmapped:
        print('no key row found (question label -> no matching answer label):')
        for p, h, u, f, l in unmapped[:12]:
            print('   p%-4d u%-3s %-6s %-3s %s' % (p, u, f, l, h[:52]))

if __name__ == '__main__':
    main()
