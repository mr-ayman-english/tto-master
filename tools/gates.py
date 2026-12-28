#!/usr/bin/env python3
"""Stage 7: the gates. A book that fails any of these does not ship.

    python3 tools/gates.py --book g07s1 [--data workbook/data/g07s1.json]

Each gate is a defect class that reached a student's screen at least once. A gate fails the book;
it is not a note. The exit code is the number of failing gates (0 = ready).
"""
import argparse, json, os, re, sys, unicodedata

BAR = re.compile(r'(?:(?<=\s)|^)\|+_*(?=\s|$)')
BLANK = '_______'

def gate_no_gap(data):
    """A fill-in item whose sentence has no blank: the blank is the question.

    A reading or quiz item asks a question ("Who learned about first aid?") or asks the
    student to judge a statement (True/False); neither needs a blank, and flagging them
    would train the gate to be ignored. Only completion items are checked.
    """
    ASK = ('reading', 'quiz', 'exam')
    bad = []
    for u in data['units']:
        for e in u['exercises']:
            if e.get('type') == 'study':
                continue
            shape = (e.get('shape') or '') + ' ' + (e.get('title') or '').lower()
            if any(w in shape for w in ASK):
                continue
            for it in e.get('items', []):
                s = it.get('stem') or ''
                opts = it.get('options') or []
                if [o.lower() for o in opts] == ['true', 'false']:
                    continue
                if s.rstrip().endswith('?'):
                    continue
                if not s or it.get('img') or '_' in s:
                    continue
                k = it.get('key')
                # choosing the right response to a prompt is not a gap-fill: its options are
                # whole sentences, and the blank would be the whole answer
                # an error-correction task prints a whole sentence and asks for the word to
                # change; the sentence is complete, so there is no blank to find
                if not opts and (s.rstrip().endswith('.') or s.rstrip().endswith('?')) and \
                        'challenge' in ((e.get('shape') or '') + (e.get('title') or '')).lower():
                    continue
                if opts and sum(1 for o in opts if ' ' in o) >= 2:
                    continue          # responses, not words to fill in
                # a sentence answer ("He has worked here since 2020") needs no printed blank;
                # a single-word or option answer does, because the blank is where it goes.
                single = isinstance(k, str) and k and ' ' not in k.strip()
                if single or isinstance(k, int) or e.get('shape') == 'inline-choice':
                    bad.append((e['id'], it['n'], s[:60]))
    return bad

def gate_no_stem(data):
    """An item with nothing to answer: no stem, no picture, no audio."""
    bad = []
    for u in data['units']:
        for e in u['exercises']:
            if e.get('type') == 'study':
                continue
            if e.get('passage') or e.get('wordbox') or e.get('img'):
                continue
            for it in e.get('items', []):
                if (it.get('stem') or '').strip() or it.get('img') or it.get('audio'):
                    continue
                bad.append((e['id'], it['n'], (e.get('shape') or '')[:18]))
    return bad

def gate_unkeyed(data):
    """A question the book answers but the app cannot: a choice or typed item in a scored
    exercise with no key at all. An open writing task and a study screen are not scored."""
    bad = []
    for u in data['units']:
        for e in u['exercises']:
            if e.get('type') in ('study', 'open') or not e.get('items'):
                continue
            if e.get('noKeyBook'):
                continue          # the book prints no answer for this section
            for it in e.get('items', []):
                if it.get('key') is None and not (it.get('key_text') or '').strip():
                    bad.append((e['id'], it['n'], (it.get('stem') or '')[:40]))
    return bad

def gate_key_not_an_option(data):
    """A choice item whose printed answer is not one of its own options.

    The student picks an option; the key is a word. If the word is not in the list, the app
    marks the right answer wrong, and no other gate sees it: the item has a key, the key is in
    range, the picture resolves. The comparison is tolerant of the ways the book annotates an
    answer ("a (are visiting — plan", "the mountains near Nizwa" against a truncated option).
    """
    def toks(s):
        s = unicodedata.normalize('NFKC', s or '').lower()
        s = re.sub(r'^[a-d]\s*\(', '', s.strip())      # the printed letter in front of an answer
        s = re.sub(r'\([^)]*$', '', s)                   # an unclosed annotation
        s = re.sub(r'[—–-].*$', '', s)                    # an annotation after a dash
        s = re.sub(r'[^a-z0-9 ]', ' ', s)
        return [w for w in s.split() if w not in ('a', 'an', 'the')]
    bad = []
    for u in data['units']:
        for e in u['exercises']:
            for it in e.get('items', []):
                opts = it.get('options') or []
                kt = (it.get('key_text') or '').strip()
                if len(opts) < 2 or not kt:
                    continue
                # a choice item is marked by its key index; when the printed bracket holds a
                # note rather than the option's words ("c (95)" against "ninety-five"), the
                # index still marks correctly and the note is not a wrong answer
                if isinstance(it.get('key'), int) and 0 <= it['key'] < len(opts) \
                        and re.fullmatch(r'\d{1,4}', kt.strip()):
                    continue
                k = set(toks(kt))
                if not k:
                    continue
                best = 0.0
                for o in opts:
                    ot = set(toks(o))
                    if not ot:
                        continue
                    best = max(best, len(k & ot) / float(min(len(k), len(ot))))
                if best < 0.6:
                    bad.append((e['id'], it['n'], kt[:30], ' | '.join(o[:20] for o in opts[:3])))
    return bad

def gate_bare_blank(data):
    """An item that is only a blank, in an exercise with no passage and no printed table,
    asks the student nothing: the question was a table or a picture the app does not show."""
    bad = []
    for u in data['units']:
        for e in u['exercises']:
            if e.get('passage') or e.get('img') or e.get('type') == 'study':
                continue
            for it in e.get('items', []):
                s = (it.get('stem') or '').strip()
                if s and len(s.strip('_ .')) < 6 and not it.get('img'):
                    bad.append((e['id'], it['n'], s[:20]))
    return bad

def gate_bar_artefact(data):
    bad = []
    for u in data['units']:
        for e in u['exercises']:
            for it in e.get('items', []):
                s = it.get('stem') or ''
                if BAR.search(s):
                    bad.append((e['id'], it['n'], s[:60]))
    return bad

def gate_repeated_options(data):
    """Five items in a row with identical options and no picture and no stem: nothing is asked."""
    bad = []
    for u in data['units']:
        for e in u['exercises']:
            items = e.get('items', [])
            if len(items) < 3:
                continue
            if not items[0].get('options'):
                continue          # a typed cloze has no options to repeat
            if all(not it.get('img') and not (it.get('stem') or '').strip() for it in items) \
               and all(it.get('options') == items[0].get('options') for it in items):
                bad.append((e['id'], e.get('shape'), len(items)))
    return bad

def gate_pictures(data, root):
    bad = []
    for u in data['units']:
        for e in u['exercises']:
            for it in e.get('items', []):
                p = it.get('img')
                if not p:
                    continue
                if not os.path.exists(os.path.join(root, p)):
                    bad.append((e['id'], it['n'], p))
    return bad

def gate_choice_key_is_an_option(data):
    """A multiple-choice item's answer must be the number of one of its options.

    A printed answer cut off at a line break ("c (lakes, ponds and rivers in") was stored as
    text, so the app compared the student's choice with a sentence and marked the right answer
    wrong.
    """
    bad = []
    for u in data['units']:
        for e in u['exercises']:
            for it in e.get('items', []):
                opts = it.get('options') or []
                k = it.get('key')
                if not opts or k is None:
                    continue
                if not isinstance(k, int) or k < 0 or k >= len(opts):
                    bad.append((e['id'], it['n'], str(k)[:40], len(opts)))
    return bad

def gate_keys_in_range(data):
    bad = []
    for u in data['units']:
        for e in u['exercises']:
            for it in e.get('items', []):
                k = it.get('key')
                opts = it.get('options') or []
                if isinstance(k, int) and opts and not (0 <= k < len(opts)):
                    bad.append((e['id'], it['n'], k, len(opts)))
    return bad

def gate_study_blocks(data):
    bad = []
    for u in data['units']:
        for e in u['exercises']:
            if e.get('type') == 'study' and not e.get('blocks'):
                bad.append((e['id'], (e.get('title') or '')[:50]))
    return bad

def gate_audio(data, root):
    """A listening exercise whose recording is not in the app is a screen with no sound."""
    bad = []
    for u in data['units']:
        for e in u['exercises']:
            if not e.get('audio'):
                continue
            path = e.get('audioUrl') or e.get('audioFile')
            if not path:
                bad.append((e['id'], e.get('page'), 'no recording attached'))
                continue
            if not os.path.exists(os.path.join(root, path)):
                bad.append((e['id'], e.get('page'), path))
    return bad

def gate_exams(data, qr_path):
    """The mock exams the book prints must be in the app. The book's answer models name them
    ("MOCK EXAM 1 — ANSWERS"), so the count is known even before the papers are extracted."""
    import re as _re
    book = os.path.join('build', os.path.basename(os.path.dirname(qr_path or '')), 'lines.json')
    if not qr_path or not os.path.exists(qr_path):
        return []
    src = os.path.join(os.path.dirname(qr_path), 'lines.json')
    if not os.path.exists(src):
        return []
    pages = json.load(open(src))
    printed = set()
    for p in pages:
        for ln in p['lines']:
            m = _re.match(r'^MOCK EXAM\s+(\d+)\s*[—-]\s*ANSWERS', ln['text'].strip())
            if m:
                printed.add(int(m.group(1)))
    shown = 0
    for u in data['units']:
        if 'mock' in (u.get('title') or '').lower() or 'mock' in (u.get('id') or '').lower():
            shown += 1
        for e in u['exercises']:
            if 'mock' in (e.get('title') or '').lower() or 'mock' in (e.get('id') or '').lower():
                shown += 1
    if printed and shown == 0:
        return [('all', '%d mock exams printed, none in the app' % len(printed))]
    return []

def gate_coverage(data, raw_path):
    """Every section the book prints must have a screen. A section the reader found and the
    app does not show is content the student is missing, which no other gate can see."""
    if not raw_path or not os.path.exists(raw_path):
        return []
    raw = json.load(open(raw_path))
    printed = [(e['page'], (e.get('heading') or '').strip()) for e in raw]
    shown = set()
    for u in data['units']:
        for e in u['exercises']:
            shown.add((e.get('page'), (e.get('title') or '').strip()))
            shown.add((e.get('page'), (e.get('heading') or '').strip()))
    missing = []
    for pg, head in printed:
        if not head:
            continue
        if any(p == pg and (h in head or head in h) for p, h in shown):
            continue
        missing.append((pg, head[:60]))
    return missing

def gate_keys_dropped(data):
    """A section whose keys were read from another section's row.

    The join drops a key that names none of its own options rather than tell a student their
    right answer is wrong; but a section that lost its keys this way is a section the reader
    got wrong, and it must not look clean. (It is also counted as unmarkable; this gate names
    the cause.)
    """
    bad = []
    for u in data['units']:
        for e in u['exercises']:
            if e.get('keysDropped'):
                bad.append((e['id'], e.get('page'), (e.get('title') or '')[:40], e['keysDropped']))
    return bad


def gate_parts(data, raw_path):
    """A quiz's printed parts ("Part A —", "Part A2 —", "Part B —") are screens.

    The Welcome quiz prints three parts and the app showed two: part B, a five-gap text with
    a word bank, had no screen at all. The coverage gate compares section headings, which the
    quiz has, so nothing noticed.
    """
    if not raw_path or not os.path.exists(raw_path):
        return []
    raw = json.load(open(raw_path))
    screens = []
    for u in data['units']:
        for e in u['exercises']:
            if e.get('items'):
                screens.append((e.get('page'), (e.get('title') or '').strip()))
    missing = []
    for e in raw:
        part = e.get('part') or (e.get('letter') if e.get('kind') == 'part' else None)
        if not part or not e.get('items'):
            continue
        # the screen for a part is titled after it ("Unit Quiz B")
        rx = re.compile(r'(?<![A-Za-z0-9])' + re.escape(str(part)) + r'$')
        if not any(pg == e['page'] and rx.search(t) for pg, t in screens):
            missing.append((e['page'], 'Part %s (%d items)' % (part, len(e['items']))))
    return missing

def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--book', required=True)
    ap.add_argument('--data')
    ap.add_argument('--root', default='.')
    ap.add_argument('--raw', help='build/<book>/items.raw.json, for the coverage gate')
    a = ap.parse_args()
    path = a.data or ('workbook/data/%s.json' % a.book)
    data = json.load(open(path))

    gates = [
        ('stem with no blank where the answer goes', gate_no_gap(data)),
        ('item with nothing to answer (no stem, picture or audio)', gate_no_stem(data)),
        ('bare blank with no table or picture behind it', gate_bare_blank(data)),
        ('bar artefact in a stem ("|__")', gate_bar_artefact(data)),
        ('items repeating options with no stem and no picture', gate_repeated_options(data)),
        ('picture that resolves to no file', gate_pictures(data, a.root)),
        ('answer key outside its options', gate_keys_in_range(data)),
        ('answer that is not one of its own options', gate_key_not_an_option(data)),
        ('multiple-choice answer that is not an option number', gate_choice_key_is_an_option(data)),
        ('question the book answers but the app cannot mark', gate_unkeyed(data)),
        ('section whose keys came from another section\'s row', gate_keys_dropped(data)),
        ('quiz part the book prints with no screen in the app', gate_parts(data, a.raw)),
        ('study screen with no blocks', gate_study_blocks(data)),
        ('section the book prints with no screen in the app', gate_coverage(data, a.raw)),
        ('listening exercise with no recording in the app', gate_audio(data, a.root)),
        ('mock exam the book prints with no exam in the app', gate_exams(data, a.raw)),
    ]
    failing = 0
    for name, bad in gates:
        if bad:
            failing += 1
            print('FAIL  %-52s %d' % (name, len(bad)))
            for b in bad[:6]:
                print('        ', b)
        else:
            print('ok    %s' % name)
    print('%s: %d failing gates' % (a.book, failing))
    sys.exit(failing)

if __name__ == '__main__':
    main()
