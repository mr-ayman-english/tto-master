#!/usr/bin/env python3
"""Stage 5 for the Grade 7A answer models: read the printed keys out of the back matter.

    python3 tools/read_keys_g7a.py --book g07s1c [--from 123 --to 141]

Writes build/<book>/keys.raw.json: a list of blocks, each one printed answer run.

    {"page": 123, "unit": "Welcome", "section": "1 Vocabulary Exercises",
     "part": "Exercise A", "answers": {"1": "b (Where)", "2": "b (first-aid kit)"}}

The book prints "Exercise A: 1. b (Where) 2. b (first-aid kit) ...". A choice answer is the
letter with the word it stands for in brackets; a typed answer is the word itself. Nothing
is guessed: an answer run that does not start at 1 is kept as printed and reported.
"""
import argparse, json, re

SEC = re.compile(r'^(?:Unit\s+(\d+)\s*[—:-]\s*(.+?)|(Welcome))\s*[—:]\s*(?:The WOW! Team\s*·\s*)?Answer Models', re.I)
SUB = re.compile(r'^(\d{1,2})\s+([A-Za-z][^—:]{2,40}?)\s*[—:]\s*Answers?\b')
PART = re.compile(r'^(Exercise\s+[A-G]|Extra\s+[A-G]|Listening\s+\d|Part\s+[A-D]|Text\s+\d|'
                  r'Vocabulary|Grammar|Reading|Listening|Speaking|Writing|Keep Practising\s*[—:-]\s*\w+'
                  r'|★\s*Challenge|Unit Quiz|Exam\s+\w+(?:\s+Text\s+\d+)?'
                  r'|(?:Listening|Vocabulary|Grammar|Reading)\s*\(\d+\))\s*'
                  r'(?:\((?:cloze|notes)\))?\s*:\s*(.*)$')
NUM = re.compile(r'(\d{1,2})\.\s*')

def split_answers(text):
    """'1. b (Where) 2. b (first-aid kit)' -> {'1': 'b (Where)', '2': 'b (first-aid kit)'}"""
    out, pos = {}, None
    for m in NUM.finditer(text):
        if pos is not None:
            out[pos[0]] = text[pos[1]:m.start()].strip(' .;')
        pos = (m.group(1), m.end())
    if pos is not None:
        out[pos[0]] = text[pos[1]:].strip(' .;')
    return out

def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--book', required=True)
    ap.add_argument('--from', dest='lo', type=int, default=123)
    ap.add_argument('--to', dest='hi', type=int, default=141)
    a = ap.parse_args()

    pages = json.load(open('build/%s/lines.json' % a.book))
    blocks, unit, section, cur = [], 'Welcome', None, None
    for p in pages:
        n = p['n']
        if n < a.lo or n > a.hi:
            continue
        # the footer sits at ~689; an answer run wraps onto a last line at ~664, so the
        # cutoff has to clear the wrap without swallowing the page furniture
        for ln in [l for l in p['lines'] if l['y'] < 676]:
            t = ln['text'].strip()
            m = SEC.match(t)
            if m:
                unit = ('Unit %s' % m.group(1)) if m.group(1) else 'Welcome'
                section, cur = None, None
                continue
            if re.match(r'^★\s*Challenge\s*[—:-]\s*Answers', t):
                section, cur = '★ Challenge', None
                continue
            m = SUB.match(t)
            if m and not PART.match(t):
                section = m.group(2).strip()
                cur = None
                continue
            m = PART.match(t)
            if m:
                cur = {'page': n, 'unit': unit, 'section': section,
                       'part': re.sub(r'\s+', ' ', m.group(1)), 'answers': split_answers(m.group(2))}
                blocks.append(cur)
                # a second part can start on the same line ("Part A: 1 b ... Part B (cloze): 1 a
                # ..."); without this its answers are parsed into Part A and overwrite its own
                m2 = re.search(r'\bPart\s+([A-D])\s*(?:\([^)]*\))?\s*:\s*', m.group(2))
                if m2:
                    cur['answers'] = split_answers(m.group(2)[:m2.start()])
                    cur = {'page': n, 'unit': unit, 'section': section,
                           'part': 'Part %s' % m2.group(1),
                           'answers': split_answers(m.group(2)[m2.end():])}
                    blocks.append(cur)
                continue
            # a bare answer run under a section heading (★ Challenge prints its answers
            # with no "part:" prefix at all)
            if section and cur is None and re.match(r'^\d{1,2}\.\s', t):
                cur = {'page': n, 'unit': unit, 'section': section, 'part': section,
                       'answers': split_answers(t)}
                blocks.append(cur)
                continue
            # a wrapped continuation of the answers above: it may start with a number, or
            # pick up inside a bracket the line above left open ("False (gloves, seeds" /
            # "and a water tank) 6. True")
            if cur is not None:
                last = list(cur['answers'].values())[-1] if cur['answers'] else ''
                open_paren = last.count('(') > last.count(')')
                starts_run = bool(re.match(r'^[\d(]', t))
                picks_up = open_paren or (t[:1].islower() and bool(re.search(r'\d{1,2}\.\s', t)))
                if starts_run or picks_up:
                    # a second numbered text inside one run is its own part ("Text 2: 1. b ...")
                    m2 = re.search(r'\bText\s+(\d)\s*:\s*', t)
                    if m2:
                        cur['answers'].update(split_answers(t[:m2.start()]))
                        cur = {'page': n, 'unit': unit, 'section': section,
                               'part': 'Text %s' % m2.group(1),
                               'answers': split_answers(t[m2.end():])}
                        blocks.append(cur)
                        continue
                    more = split_answers(t)
                    if more:
                        cur['answers'].update(more)

    json.dump(blocks, open('build/%s/keys.raw.json' % a.book, 'w'), ensure_ascii=False, indent=1)
    tot = sum(len(b['answers']) for b in blocks)
    print('%s: %d answer blocks, %d answers -> build/%s/keys.raw.json' % (a.book, len(blocks), tot, a.book))
    for b in blocks[:14]:
        print('  p%-3d %-9s %-28s %-18s n=%d %s' % (b['page'], b['unit'], (b['section'] or '')[:28],
              b['part'][:18], len(b['answers']), list(b['answers'].items())[:2]))

if __name__ == '__main__':
    main()
