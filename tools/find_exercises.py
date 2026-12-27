#!/usr/bin/env python3
"""Stage 2: find every exercise the book prints, its items and its options.

    python3 tools/find_exercises.py --book g07s2

Reads build/<book>/lines.json (word boxes rebuilt into lines), writes
build/<book>/exercises.raw.json. Each entry is one printed exercise:

    {"page": 5, "heading": "Exercise A. Choose the correct answer.", "kind": "grammar",
     "items": [{"n": 1, "stem": "...", "options": ["...","...","...","..."], "y": 97.0}]}

Nothing is invented. An exercise whose item numbers are not 1..n is reported as a gap so a
reader can look at that page, rather than being silently padded or dropped.
"""
import argparse, json, os, re

# every heading family this book uses, each one seen on a printed page before it was added
HEAD = [
    ('unit',       re.compile(r'^UNIT\s+\d')),
    ('section',    re.compile(r'^\d{1,2}\s+[A-Z][a-z]+$')),          # 1 Vocabulary / 6 Speaking / 8 Unit Quiz
    ('exercise',   re.compile(r'^Exercise\s+[A-Z]\b')),
    ('extra',      re.compile(r'^Extra\s+[A-Z]\b')),
    ('grammar',    re.compile(r'^[A-Z]\.\s+\S')),                    # A. used to — choose the correct answer.
    ('listening',  re.compile(r'^Listening\s+\d')),
    ('examend',    re.compile(r'^\[?\s*End of Unit Exam\s*\]?')),
    ('challenge',  re.compile(r'^★')),
]
ITEM = re.compile(r'^(\d{1,2})\s*[.)]\s*(.*)$')
NUMONLY = re.compile(r'^(\d{1,2})\s*[.)]?$')
OPT = re.compile(r'(?:^|\s)([a-d])[\)\x28]\s*')

DROP = ('A M I N U T E O F E N G L I S H', 'Grade 7B Mastery', 'The Curriculum Study Book',
        'Grade 7B English')

def kind_of(text):
    for k, rx in HEAD:
        if rx.match(text):
            return k
    return None

BACK = re.compile(r'^(MOCK EXAM \d+ — ANSWERS|Listening transcripts|Answer key|Answers)')

def is_back_matter(page):
    for l in page['lines'][:4]:
        if BACK.match(l['text'].strip()):
            return True
    return False

def content_lines(page):
    ls = [l for l in page['lines'] if l['text'].strip()]
    return [l for l in ls if not any(d in l['text'] for d in DROP)]

def parse_page(page):
    if is_back_matter(page):
        return []
    lines = content_lines(page)
    if not lines:
        return []
    left = min(l['x0'] for l in lines)
    heads = [i for i, l in enumerate(lines)
             if l['x0'] <= left + 16 and kind_of(l['text'].strip())]
    out = []
    for hi, i in enumerate(heads):
        end = heads[hi + 1] if hi + 1 < len(heads) else len(lines)
        body = lines[i + 1:end]
        items, gaps = [], []
        for j, l in enumerate(body):
            t = l['text'].strip()
            m = ITEM.match(t)
            if not m or l['x0'] > left + 45:
                continue
            stop = next((k for k in range(j + 1, len(body))
                         if (ITEM.match(body[k]['text'].strip()) or
                             NUMONLY.match(body[k]['text'].strip()))
                         and body[k]['x0'] <= left + 45), len(body))
            stem = m.group(2).strip()
            # A stem that wraps continues on the next line, but only in its own column:
            # a sidebar or the second option column sits at a different x and is not the stem.
            parts = [stem] if stem else []
            for k in range(j + 1, stop):
                t2 = body[k]['text'].strip()
                if OPT.match(' ' + t2):
                    break                      # the options start: the stem is finished
                if abs(body[k]['x0'] - l['x0']) > 12:
                    continue                   # another column (sidebar, second option column)
                parts.append(t2)
            stem = ' '.join(p for p in parts if p).strip()
            opts = []
            for k2 in range(j + 1, stop):
                parts = OPT.split(body[k2]['text'])
                for q in range(1, len(parts) - 1, 2):
                    v = parts[q + 1].strip()
                    if v:
                        opts.append(v)
            items.append({'n': int(m.group(1)), 'stem': stem, 'options': opts, 'y': l['y']})
        if items:
            nums = [it['n'] for it in items]
            if nums != list(range(1, len(nums) + 1)):
                gaps = nums
        out.append({'page': page['n'], 'heading': lines[i]['text'].strip(),
                    'kind': kind_of(lines[i]['text'].strip()), 'y': lines[i]['y'],
                    'items': items, 'numbering': gaps})
    return out

def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--book', required=True)
    a = ap.parse_args()
    pages = json.load(open(os.path.join('build', a.book, 'lines.json')))
    exs = []
    for p in pages:
        exs += parse_page(p)
    json.dump(exs, open(os.path.join('build', a.book, 'exercises.raw.json'), 'w'),
              ensure_ascii=False, indent=1)

    by_kind = {}
    for e in exs:
        by_kind[e['kind']] = by_kind.get(e['kind'], 0) + 1
    withitems = [e for e in exs if e['items']]
    print('%s: %d headings (%s)' % (a.book, len(exs),
          ', '.join('%s %d' % (k, v) for k, v in sorted(by_kind.items()))))
    print('%d with items, %d items total' % (len(withitems), sum(len(e['items']) for e in withitems)))
    bad = [e for e in exs if e['numbering']]
    print('numbering gaps (must be looked at by eye): %d' % len(bad))
    for e in bad[:15]:
        print('   p%-4d %-50s %s' % (e['page'], e['heading'][:50], e['numbering']))
    empty = [e for e in exs if not e['items'] and e['kind'] in ('exercise', 'grammar', 'extra')]
    print('question sections with no items found: %d' % len(empty))
    for e in empty[:10]:
        print('   p%-4d %s' % (e['page'], e['heading'][:70]))

if __name__ == '__main__':
    main()
