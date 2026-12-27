#!/usr/bin/env python3
"""Stage 2: find each exercise on the page and count what it prints.

    python3 tools/find_exercises.py --book g07s2

Reads build/<book>/lines.json, writes build/<book>/exercises.raw.json:

    {"page": 10, "heading": "B. Present continuous for future plans - choose the correct answer.",
     "items": [{"n": 1, "stem": "We _______ a treasure hunt in the city tomorrow.",
                "options": ["does", "are doing", "is doing", "doing"], "y": 92.8}, ...]}

The heading is what the book prints, so a reader can always be traced back to a printed line.
Nothing is guessed: an exercise with no items is reported as empty rather than invented.
"""
import argparse, json, os, re

HEAD_RE = re.compile(r'^([A-Z]\.|Extra [A-Z]\.|\d+\s+[A-Z][a-z]+|Unit Quiz|\[ ?End of Unit Exam ?\]|★)')
ITEM_RE = re.compile(r'^(\d{1,2})\.\s+(.*)$')
OPT_SPLIT = re.compile(r'(?:^|\s)([a-d])[\)\(]\s*')

def parse_page(page):
    lines = [l for l in page['lines'] if l['text'].strip()]
    drop = ('A M I N U T E O F E N G L I S H', 'Grade 7B Mastery with Mr. Ayman',
            'The Curriculum Study Book')
    lines = [l for l in lines if not any(d in l['text'] for d in drop)]
    if not lines:
        return []
    left = min(l['x0'] for l in lines)
    heads = [i for i, l in enumerate(lines)
             if l['x0'] <= left + 4 and HEAD_RE.match(l['text'].strip())]
    out = []
    for hi, i in enumerate(heads):
        end = heads[hi + 1] if hi + 1 < len(heads) else len(lines)
        body = lines[i + 1:end]
        items = []
        for j, l in enumerate(body):
            m = ITEM_RE.match(l['text'].strip())
            if not m or l['x0'] > left + 4:
                continue
            stop = next((k for k in range(j + 1, len(body))
                         if ITEM_RE.match(body[k]['text'].strip()) and body[k]['x0'] <= left + 4),
                        len(body))
            opts = []
            for k in range(j + 1, stop):
                parts = OPT_SPLIT.split(body[k]['text'])
                for q in range(1, len(parts) - 1, 2):
                    val = parts[q + 1].strip()
                    if val:
                        opts.append(val)
            items.append({'n': int(m.group(1)), 'stem': m.group(2).strip(),
                          'options': opts, 'y': l['y']})
        out.append({'page': page['n'], 'heading': lines[i]['text'].strip(),
                    'y': lines[i]['y'], 'items': items})
    return out

def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--book', required=True)
    a = ap.parse_args()
    path = os.path.join('build', a.book, 'lines.json')
    pages = json.load(open(path))
    exs = []
    for p in pages:
        exs += parse_page(p)
    out = os.path.join('build', a.book, 'exercises.raw.json')
    json.dump(exs, open(out, 'w'), ensure_ascii=False, indent=1)

    withitems = [e for e in exs if e['items']]
    print('%s: %d headings, %d with numbered items, %d items total'
          % (a.book, len(exs), len(withitems), sum(len(e['items']) for e in withitems)))
    for e in withitems[:12]:
        n = len(e['items'])
        o = len(e['items'][0]['options'])
        print('  p%-4d %-55s %2d items, %d options' % (e['page'], e['heading'][:55], n, o))

if __name__ == '__main__':
    main()
