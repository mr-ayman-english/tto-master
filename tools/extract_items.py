#!/usr/bin/env python3
"""Stage 2 for the Grade 7A print layout: headings, numbered items, a./b. options.

    python3 tools/extract_items.py --book g07s1c [--from 4 --to 122]

Reads build/<book>/lines.json (word boxes rebuilt into lines) and writes
build/<book>/items.raw.json. The Grade 7A book prints its blanks as a run of
underscores, so the blank arrives with the sentence and keeps its place; where the
book prints a rule instead of underscores the gap between the words is wide, and
BLANK_GAP points are inserted there, which is where the printed line sits.

Every entry names its page, its heading, and each item's number, stem and options.
Nothing is invented: an item with no stem is reported as it stands.
"""
import argparse, json, re

HEAD = [
    ('unit',    re.compile(r'^Unit\s+(\d+)\s*[—:-]\s*(.+)$')),
    ('section', re.compile(r'^(\d{1,2})\s+(Vocabulary Exercises|Vocabulary|Listening|Reading|Grammar|Speaking|Writing|Unit Quiz)\b(.*)$')),
    ('exercise',re.compile(r'^Exercise\s+([A-G])\b\s*[—.:-]?\s*(.*)$')),
    ('extra',   re.compile(r'^Extra\s+([A-G])\b\s*[—.:-]?\s*(.*)$')),
    ('listen',  re.compile(r'^Listening\s+(\d)\b\s*[—.:-]?\s*(.*)$')),
    ('challenge',re.compile(r'^★\s*(CHALLENGE|Challenge)\b(.*)$')),
    ('quiz',    re.compile(r'^Unit\s+\d+\s+Exam\b(.*)$')),
    # the unit exam's own parts print as their own headings, each numbering from 1. Without
    # this they run on under the section heading above them ("8 Unit Quiz") and the app shows
    # the exam's Listening and Reading screens as more of the quiz.
    ('exampart',re.compile(r'^(Listening|Vocabulary|Grammar|Reading)\s*(?:[—–-]\s*Text\s*\d)?\s*\(\s*\d+\s*marks?\s*\)', re.I)),
    # a quiz's own parts print as "Part A — ...", "Part A2 — ...", "Part B — ..." and each
    # numbers from 1. Read as part of the block above them, the second and third parts were
    # lost: the app showed the quiz's first part twice and no third part at all.
    ('part',    re.compile(r'^Part\s+([A-Z]\d?)\s*[—–-]\s*(.*)$')),
    ('mock',    re.compile(r'^MOCK EXAM\s+(\d+)\b(.*)$')),
    ('end',     re.compile(r'^\[\s*End of (Unit|Welcome) Exam\s*\]')),
]
WORD = re.compile(r'^W\s*O\s*R\s*D\s*B\s*A\s*N\s*K\b\s*(.*)$')
ITEM = re.compile(r'^(\d{1,2})[.)]\s+(.*)$')
NUMONLY = re.compile(r'^(\d{1,2})[.)]$')
OPT = re.compile(r'^([a-d])[.)(]\s*(.*)$')
BLANK_GAP = 22.0     # points between two words on one line where the book printed a rule

def blankify(text):
    # the book prints its blanks three ways: underscores, a dot leader, and a wide gap
    text = re.sub(r'_{2,}', '_______', text)
    text = re.sub(r'[\u2026]{2,}', '_______', text)          # …… leader
    text = re.sub(r'(?:\.\s*){4,}', '_______', text)        # . . . . leader
    return text

def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--book', required=True)
    ap.add_argument('--from', dest='lo', type=int, default=3)
    ap.add_argument('--to', dest='hi', type=int, default=122)
    a = ap.parse_args()

    pages = json.load(open('build/%s/lines.json' % a.book))
    out, cur = [], None
    opt_xs = []          # where each option of the current item starts, for its wrapped tail
    sect, name, unit = None, None, None
    for p in pages:
        n = p['n']
        if n < a.lo or n > a.hi:
            continue
        lines = [l for l in p['lines'] if l['y'] < 675]      # drop the running footer
        lines.sort(key=lambda l: (l['y'], l['x0']))
        i = 0
        while i < len(lines):
            ln = lines[i]
            t = ln['text'].strip()
            kind = None
            for k, rx in HEAD:
                m = rx.match(t)
                if m:
                    kind = (k, m)
                    break
            if kind:
                k, m = kind
                if k == 'part' and cur is not None and not cur['items']:
                    # the part heading belongs to the section heading just read ("8 Unit
                    # Quiz"): it is the same screen, not a new one
                    cur['part'] = m.group(1)
                    cur['letter'] = m.group(1)
                    i += 1
                    continue
                if k == 'end':
                    cur = None
                    i += 1
                    continue
                if k == 'section':
                    sect, name = int(m.group(1)), m.group(2)
                if k == 'unit':
                    unit, sect, name = int(m.group(1)), None, m.group(2)
                cur = {'page': n, 'kind': k, 'heading': t[:160], 'items': [],
                       'section': sect, 'name': name, 'unit': unit, 'y0': ln['y']}
                if k in ('exercise', 'extra', 'listen', 'part'):
                    cur['letter'] = m.group(1)
                if k == 'challenge':
                    cur['section'], cur['name'] = None, 'Challenge'
                if k == 'extra':
                    cur['section'], cur['name'] = None, 'Extra'
                if k in ('quiz', 'mock', 'exampart'):
                    cur['section'], cur['name'] = None, 'Exam'
                out.append(cur)
                i += 1
                continue
            m = ITEM.match(t) or NUMONLY.match(t)
            if m and cur is not None:
                num = int(m.group(1))
                # the book starts a new exercise by going back to 1 without a heading line
                # we could read; that restart is the boundary, so split there rather than
                # merging two exercises into one list
                if cur['items'] and num <= max(it['n'] for it in cur['items']):
                    cur = {'page': n, 'kind': cur['kind'] + '_cont', 'heading': cur['heading'],
                           'items': [], 'section': cur.get('section'), 'name': cur.get('name'),
                           'letter': None, 'unit': cur.get('unit')}
                    out.append(cur)
                stem = (m.group(2) if m.lastindex and m.lastindex >= 2 else '') or ''
                it = {'n': num, 'stem': blankify(stem.strip()), 'options': [], 'page': n, 'y': ln['y']}
                # options printed on the same line as the item (a) b) c) d))
                if re.search(r'\s[a-d][.)]\s', it['stem']):
                    parts = re.split(r'\s(?=[a-d][.)]\s)', it['stem'])
                    it['stem'] = blankify(parts[0].strip())
                    it['options'] = [blankify(x[3:].strip()) for x in parts[1:]]
                cur['items'].append(it)
                opt_xs = []
                i += 1
                continue
            m = WORD.match(t.replace(' ', ' '))
            if m and cur is not None:
                cur['wordbox'] = [w.strip() for w in re.split(r'[·;]', m.group(1)) if w.strip()]
                i += 1
                continue
            # text between a heading and its first numbered item is the exercise's passage;
            # it is only kept when the items turn out to have no stems of their own (a cloze),
            # so an instruction line is not mistaken for a reading text
            if cur is not None and not cur['items'] and len(t) > 12 \
                    and not t.startswith(('Example', 'a.', 'b.', 'c.', 'd.')):
                cur.setdefault('pre', [])
                cur['pre'].append(t)
                i += 1
                continue
            if cur is not None and not cur['items']:
                cur.setdefault('body', [])
                cur['body'].append(t)
                i += 1
                continue
            m = OPT.match(t)
            if m and cur is not None and cur['items']:
                cur['items'][-1]['options'].append(blankify(m.group(2).strip()))
                opt_xs.append((ln['x0'], ln['y'], len(cur['items'][-1]['options']) - 1))
                i += 1
                continue
            # an option that wraps prints its tail on the next line with no letter of its own,
            # at the same left edge ("c. lakes, ponds and rivers in South" / "America"). The
            # app was showing the first line only, so the choice read "… in South".
            if cur is not None and cur['items'] and cur['items'][-1]['options'] and opt_xs \
                    and len(t) < 40 and not re.match(r'^[a-d][.)(]', t) \
                    and not re.match(r'^\d{1,2}[.)]', t):
                # the tail is a word ("America") or starts in small letters ("shopping
                # mall"); a heading or a sentence in capitals is not a tail
                # a tail never ends a sentence: "… should be clear and organised." is the
                # writing task's instruction, not the rest of an option
                tail_ok = ((len(t.split()) == 1 and not t.isupper()) or t[:1].islower()) \
                    and not t.endswith('.')
                # the tail is the very next line under its option, never a line further
                # down the page or on the next one
                near = [(abs(ln['x0'] - ox), -oi, oi) for ox, oy, oi in opt_xs
                        if abs(ln['x0'] - ox) <= 6 and 0 <= ln['y'] - oy <= 18]
                if near and tail_ok:
                    oi = min(near)[2]
                    opts = cur['items'][-1]['options']
                    opts[oi] = (opts[oi] + ' ' + t).strip()
                    i += 1
                    continue
            i += 1

    # a word-bank cloze prints its gaps inside the text (")1( ______") and no numbered
    # lines, so the reader sees a passage with no questions. Each gap becomes an item whose
    # stem is the sentence around it, and the printed bank is what the student fills it from.
    for ex in out:
        if ex['items'] or not ex.get('wordbox'):
            continue
        text = ' '.join(ex.get('pre') or [])
        if not re.search(r'\)\d{1,2}\(', text):
            continue
        text = re.sub(r'\)(\d{1,2})\(', r'(\1)', text)
        segs = re.split(r'\((\d{1,2})\)', text)
        for i in range(1, len(segs) - 1, 2):
            before = re.split(r'(?<=[.!?])\s+', segs[i - 1])[-1]
            after = re.sub(r'^\s*_{2,}\s*', '', segs[i + 1])
            after = re.split(r'(?<=[.!?])\s+', after)[0]
            ex['items'].append({'n': int(segs[i]),
                                'stem': re.sub(r'\s+', ' ', blankify((before + ' _______ ' + after).strip())),
                                'options': [], 'page': ex['page'], 'y': ex.get('y0', 0)})
        if ex['items']:
            # the passage ends with its last gap's sentence: what prints below it is the next
            # section's instruction line ("Total: 50 marks · Practice exam ..."), and it was
            # arriving inside the reading text
            marks = list(re.finditer(r'\(\d{1,2}\)', text))
            if marks:
                m_end = re.search(r'[.!?](?=\s|$)', text[marks[-1].end():])
                text = text[:marks[-1].end() + (m_end.end() if m_end else 0)]
            ex['passage'] = text
            ex['cloze'] = True

    # a typed item with no blank and no full stop ends where the book printed its rule
    # ("June comes after …"): the answer goes at the end, so the blank goes there
    for ex in out:
        for it in ex['items']:
            st = it['stem'].strip()
            if st and '_' not in st and not st.endswith(('.', '?', '!', ':')):
                it['stem'] = st + ' _______'
    # items keep their number order; report gaps rather than padding them
    for ex in out:
        nums = [it['n'] for it in ex['items']]
        ex['numbered_ok'] = nums == list(range(1, len(nums) + 1)) and len(nums) > 0
        if not ex.get('passage') and ex.get('pre') and any(not (it['stem'] or '').strip() for it in ex['items']):
            ex['passage'] = ' '.join(ex['pre'])
        if ex.get('body'):
            ex['body'] = [b for b in ex['body'] if len(b) > 2]
        if ex.get('passage'):
            pg = ' '.join(ex['passage']) if isinstance(ex['passage'], list) else ex['passage']
            pg = re.sub(r'\)(\d{1,2})\(', r'(\1)', pg)      # ")1(" -> "(1)"
            ex['passage'] = pg
    bypage = {p['n']: p['lines'] for p in pages}
    for ex in out:
        if ex.get('passage') or not any(not (it['stem'] or '').strip() for it in ex['items']):
            continue
        same = [it['y'] for it in ex['items'] if it.get('page') == ex['page']]
        if not same:
            continue
        first_y = min(same)
        above = [l['text'] for l in bypage.get(ex['page'], []) if l['y'] < first_y and len(l['text']) > 40]
        if above:
            ex['passage'] = re.sub(r'\)(\d{1,2})\(', r'(\1)', ' '.join(above[-8:]))

    json.dump(out, open('build/%s/items.raw.json' % a.book, 'w'), ensure_ascii=False, indent=1)
    tot = sum(len(e['items']) for e in out)
    print('%s: %d headings, %d items -> build/%s/items.raw.json' % (a.book, len(out), tot, a.book))
    for e in out[:25]:
        print('  p%-3d %-8s %-55s items=%d ok=%s' % (e['page'], e['kind'], e['heading'][:55], len(e['items']), e['numbered_ok']))

if __name__ == '__main__':
    main()
