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
# a number inside a longer one is not an answer number: "2000 words" printed in a page's
# footer was read as answer "00", which gave its row one answer too many and knocked the
# whole exam part out of its slot
ANS = re.compile(r'(?<![\d.])(\d{1,2})(?!\d)\s+([^·]+)')

def _carries_on(collected):
    if not collected:
        return False
    last = collected[-1][1].strip()
    if re.search(r'(?:^|[\s·])\d{1,2}$', last):
        return True
    # a run that ends on its separator ("... · 5 It might be a baby panda. ·") has not ended
    if last.endswith('·'):
        return True
    return last.count('(') > last.count(')')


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
            if re.match(r'^Keys for every', t) or 'Full transcripts' in t:
                # the page's subtitle ("Keys for every exercise, the ★ Challenge, the Unit
                # Quiz and the Unit 1 Exam · Full transcripts ...") is furniture: read as a
                # row it is a row called "Challenge" whose one answer is "Exam", and it
                # overwrote the challenge's first answer
                continue
            if ln['x0'] < 120 and not re.match(r'^\d', t):
                # a heading that also carries its answers on the same line ("Exam Reading
                # Text 1 1 True · 2 True · 3 False ...") is a label plus a run, not a label
                m_ans = re.search(r'\s(?=\d{1,2}\s+[A-Za-z(★])', t[6:])
                head, tail = (t[:m_ans.start() + 6], t[m_ans.start() + 6:]) if m_ans else (t, '')
                row = {'unit': unit, 'label': re.sub(r'\s+', ' ', head), 'page': n, 'answers': {}}
                rows.append(row)
                labels.append((ln['y'], row))
                if tail and ANS.search(tail):
                    answers.append((ln['y'], tail))
            elif ln['x0'] >= 120 and (ANS.search(t) or _carries_on(answers)
                                      or t.count('(') > t.count(')')):
                # a line that continues the answer above it does not start with a number
                # ("explore" under "... · 10"), so it is taken while the line above is
                # still waiting for its answer
                answers.append((ln['y'], t))
        last_row = None
        for ai, (y, t) in enumerate(answers):
            if not labels:
                continue
            # a run that ended on a bare answer number ("... · 6") prints that answer on the
            # line below, which often sits level with a wrapped label ("(passive)") and was
            # being read as that label's answer instead of the one above it
            prev = answers[ai - 1][1].strip() if ai else ''
            prev_dangle = re.search(r'(?:^|[\s·])(\d{1,2})$', prev)
            # a line that begins mid-answer ("a hat and a camera · 10 a soft play centre")
            # continues the row above it; it does not belong to the nearest label, which is how
            # the exam's Listening row lost its tenth answer to the Vocabulary row below it
            mid = (not ANS.match(t)) and (
                (t[:1].islower() and '·' in t) or _carries_on(answers))
            # a row's own line: the label and its answers print on the same line, so a line
            # that sits exactly at a label belongs to it, whatever the row above looks like
            # (a section whose answers start with prose - "Accept might, may or could ..." -
            # was being read as the continuation of the row above it)
            same = [l for l in labels if abs(l[0] - y) <= 2.5]
            # the line above is unfinished (an open bracket, a bare answer number): this line
            # finishes it, even when it sits level with another row's label
            carry = _carries_on(answers[:ai])
            # the run above ended on its separator, so this line is its next answer even
            # though it starts with a number
            tail_dot = bool(ai) and answers[ai - 1][1].strip().endswith('·')
            # a line that opens with the run's separator ("· 6 If a bee stings you ...") is
            # the tail of the run above, even when it sits level with the next row's label
            starts_mid = t.lstrip().startswith('·')
            if tail_dot and last_row is not None:
                row = last_row
            elif (prev_dangle or carry or starts_mid) and last_row is not None and not ANS.match(t):
                row = last_row
            elif same:
                row = max(same, key=lambda l: l[0])[1]
            elif mid and last_row is not None:
                row = last_row
            else:
                row = min(labels, key=lambda l: (abs(l[0] - y), -l[0]))[1]
            last_row = row
            # a line that ended on its answer number ("... · 5") prints the answer below it
            m_dangle = re.search(r'(?:^|[\s·])(\d{1,2})$', row.get('_last', '').strip())
            if m_dangle and not ANS.match(t):
                kk = m_dangle.group(1)
                # the continuation can carry more than the one answer: "4" then
                # "could · would meet · 5 were · would invent" is answers 4 and 5
                m_next = re.search(r'\s(\d{1,2})\s', ' ' + t)
                head = t[:m_next.start()].strip(' ·') if m_next else t
                rest = t[m_next.start():].strip() if m_next else ''
                joined = (row['answers'].get(kk, '') + ' ' + head).strip(' ·')
                # once the bracket the answer opened is closed, whatever follows is the next
                # answer ("... · 5 False (Dad has had" is answer 4 closed, then answer 5)
                cut = joined.find(')', joined.find('('))
                if cut > 0:
                    row['answers'][kk] = joined[:cut + 1]
                    row['answers'].update(parse_run(joined[cut + 1:]))
                else:
                    row['answers'][kk] = joined
                if rest:
                    row['answers'].update(parse_run(rest))
            else:
                new = parse_run(t)
                # a plain answer that wraps ("... 2 She enjoyed herself at the" /
                # "adventure park.") starts with a small letter and has no number of its
                # own; it finishes the answer above it rather than starting a new one
                low = bool(t) and (t[0].islower() or t[0] in '([,;')
                k = row.get('_lastkey')
                if low and k and k in row['answers']:
                    if not new:
                        row['answers'][k] = (row['answers'][k] + ' ' + t).strip(' ·')
                    else:
                        m_head = re.search(r'\s(?=\d{1,2}\s)', ' ' + t)
                        head = t[:m_head.start()].strip(' ·') if m_head else ''
                        if head:
                            row['answers'][k] = (row['answers'][k] + ' ' + head).strip(' ·')
                        row['answers'].update(new)
                else:
                    row['answers'].update(new)
                if new:
                    row['_lastkey'] = list(new)[-1]
            row['_last'] = t
            row['_raw'] = (row.get('_raw', '') + ' ' + t).strip()

    # one cell can hold two exercises: "Extra A: 1 a (animator) ... · Extra B: 1 stage ..."
    # parses as five answers that the second exercise then overwrites. Split such a cell into
    # one row per printed letter.
    expanded = []
    for r in rows:
        raw = r.get('_raw', '')
        # a cell can also open a letter's block with a bracket instead of a colon ("Extra C
        # (sample offers — accept any ...)"); without a split there, that block's answers ran
        # into the block before it and overwrote them (the vocabulary answers of Extra F were
        # replaced by the sample replies of Extra C)
        raw = re.sub(r'Extra\s+([A-H])\s*\(', r'Extra \1: ', raw)
        parts = re.split(r'(?:^|\s·\s|\s)(?:Extra\s+)?([A-H])\s*:\s*', raw)
        if len(parts) >= 3:
            for i in range(1, len(parts) - 1, 2):
                letter, chunk = parts[i], parts[i + 1]
                base = re.sub(r'\s+[A-H](?:\s*[–-]\s*[A-H])?$', '', r['label']).strip()
                expanded.append({'unit': r['unit'], 'label': '%s %s' % (base, letter),
                                 'page': r['page'], 'answers': parse_run(chunk)})
            continue
        expanded.append(r)
    rows = expanded

    # a label that wraps ("(cloze)", "(odd one out)") belongs to the row above it
    merged = []
    for r in rows:
        # a wrapped label's tail can also be the item range ("Grammar/Vocab (Items" / "1–10)"),
        # and the answers that continue on that line belong to the row it wraps onto
        tail_range = re.match(r'^\d{1,2}\s*[–-]\s*\d{1,2}\)$', r['label'].strip())
        # a label that ends on a dash continues on the next line ("★ Challenge —" / "Hidden
        # Words"), and the answers printed against that line belong to the row above
        prev_dash = bool(merged) and merged[-1]['unit'] == r['unit'] and \
            merged[-1]['label'].rstrip().endswith(('—', '–', '-'))
        if (re.match(r'^[(×)]|^pp\.', r['label']) or tail_range or prev_dash) and merged \
                and merged[-1]['unit'] == r['unit']:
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
