#!/usr/bin/env python3
"""Stage 5: read the printed answer models at the back of the book.

    python3 tools/read_keys.py --book g07s2

Reads build/<book>/lines.json, writes build/<book>/keys.json:

    {"page": 111, "unit": "Unit 4 — City life",
     "rows": [{"section": "Vocabulary Ex. A",
               "answers": [{"n": 1, "letter": "a", "text": "backpacker"}, ...]}, ...]}

The answer models are a two-column table (Section | Answers); a row's answers wrap onto further
lines in the right column. Nothing is inferred: a row that does not parse is kept as raw text so a
human can look at the printed page.
"""
import argparse, json, os, re

PAGE_RE = re.compile(r'^(Unit\s+\d+\s+—.*: Answer Models|MOCK EXAM\s+\d+\s+— ANSWERS)')
ANS_RE = re.compile(r'^(\d{1,2})\s*([a-d])?\s*(?:\((.*?)\))?\s*$')

def split_answers(text):
    out = []
    for part in re.split(r'\s*·\s*', text):
        part = part.strip()
        if not part:
            continue
        m = re.match(r'^(\d{1,2})\s*(?:([a-d])\b)?\s*(.*)$', part)
        if not m:
            out.append({'raw': part})
            continue
        rest = m.group(3).strip()
        body = rest
        paren = None
        if rest.startswith('(') and rest.endswith(')'):
            paren = rest[1:-1].strip()
            body = ''
        elif '(' in rest and rest.endswith(')'):
            paren = rest[rest.index('(') + 1:-1].strip()
            body = rest[:rest.index('(')].strip()
        out.append({'n': int(m.group(1)), 'letter': m.group(2) or None,
                    'text': paren if paren is not None else body})
    return out

def parse_page(page):
    lines = [l for l in page['lines'] if l['text'].strip()]
    if not lines or not PAGE_RE.match(lines[0]['text'].strip()):
        return None
    title = lines[0]['text'].strip()
    # the table header gives the column boundary; fall back to the widest gap in the first rows
    boundary = None
    for l in lines[:8]:
        if l['text'].strip().lower() == 'section':
            boundary = None
            for m in lines:
                if m['text'].strip().lower() == 'answers':
                    boundary = m['x0'] - 6
                    break
            break
    if boundary is None:
        # the mock-exam answer pages have no Section/Answers header: labels sit at ~42, answers at ~150
        boundary = 120.0 if title.startswith('MOCK EXAM') else 100.0
    rows, cur = [], None
    started = False
    for l in lines[1:]:
        t = l['text'].strip()
        if not started:
            if l['text'].strip().lower() == 'section':
                started = True
            continue
        if l['text'].strip().lower() == 'answers':
            continue
        if l['x0'] < boundary:
            if rows and (t.startswith('(') or t[:1].islower() or not rows[-1]['raw']):
                # the section label wrapped onto a second line ("Vocabulary Ex. C" / "(cloze)",
                # "★ Challenge (error-" / "spotting)")
                rows[-1]['section'] += ' ' + t
                cur = rows[-1]
            else:
                cur = {'section': t, 'raw': []}
                rows.append(cur)
        elif cur is not None:
            cur['raw'].append(t)
    for r in rows:
        joined = ' '.join(r.pop('raw'))
        r['answers'] = split_answers(joined)
        r['raw_text'] = joined
    return {'page': page['n'], 'title': title, 'rows': rows}

def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--book', required=True)
    a = ap.parse_args()
    pages = json.load(open(os.path.join('build', a.book, 'lines.json')))
    out = [k for k in (parse_page(p) for p in pages) if k]
    path = os.path.join('build', a.book, 'keys.json')
    json.dump(out, open(path, 'w'), ensure_ascii=False, indent=1)
    print('%s: %d answer pages -> %s' % (a.book, len(out), path))
    for k in out[:2]:
        print(' %s (p%d): %d sections' % (k['title'][:50], k['page'], len(k['rows'])))
        for r in k['rows'][:4]:
            print('    %-24s %s' % (r['section'][:24], r['raw_text'][:70]))

if __name__ == '__main__':
    main()
