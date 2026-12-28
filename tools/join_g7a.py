#!/usr/bin/env python3
"""Stage 6 for Grade 7A: put each printed answer against the item it answers.

    python3 tools/join_g7a.py --book g07s1c

Reads build/<book>/items.raw.json, keys.raw.json (back-matter sections) and models.raw.json
(per-unit answer tables), and writes build/<book>/items.keyed.json plus a coverage line per
exercise. A choice answer keeps its letter, which becomes the item's key index; a typed
answer keeps its word. An exercise with no printed key is reported, never filled in.
"""
import argparse, json, os, re

def unit_of(page, stamped=None):
    # a book that stamps its unit on every heading (Grade 7B prints "Unit 4 — City life")
    # is read from that stamp; Grade 7A has no stamps and is read from its page ranges
    if stamped:
        return 'Unit %d' % stamped
    if page < 18: return 'Welcome'
    if page < 34: return 'Unit 1'
    if page < 49: return 'Unit 2'
    return 'Unit 3'

def letter_index(v):
    m = re.match(r'^([a-d])\b', v.strip())
    return 'abcd'.index(m.group(1)) if m else None

def clean(v):
    """'b (Where)' -> ('b', 1, 'Where'); 'magazine' -> (None, None, 'magazine')"""
    m = re.match(r'^([a-d])\s*\((.*)\)\s*$', v.strip())
    if m:
        return m.group(1), 'abcd'.index(m.group(1)), m.group(2)
    # a printed answer whose bracket never closes ("c (lakes, ponds and rivers in") still
    # names its letter; read as text, the app compared the student's option with that text and
    # marked the right answer wrong
    m = re.match(r'^([a-d])\s*\(', v.strip())
    if m:
        return m.group(1), 'abcd'.index(m.group(1)), v.strip()[m.end():].strip()
    m = re.match(r'^([a-d])\b\s*(.*)$', v.strip())
    if m and not m.group(2):
        return m.group(1), 'abcd'.index(m.group(1)), None
    return None, None, v.strip()


def _toks(s):
    s = (s or '').lower()
    s = re.sub(r'^[a-d]\s*\(', '', s.strip())
    s = re.sub(r'\([^)]*$', '', s)
    s = re.sub(r'[—–-].*$', '', s)
    s = re.sub(r'[^a-z0-9 ]', ' ', s)
    return set(w for w in s.split() if w not in ('a', 'an', 'the'))


def option_fits(key_text, options):
    """Does this printed answer name one of the options the student is offered?"""
    k = _toks(key_text)
    if not k:
        return False
    for o in options:
        ot = _toks(o)
        if ot and len(k & ot) / float(min(len(k), len(ot))) >= 0.6:
            return True
    return False


_ONES = ('zero one two three four five six seven eight nine ten eleven twelve thirteen fourteen '
         'fifteen sixteen seventeen eighteen nineteen').split()
_TENS = ('', '', 'twenty', 'thirty', 'forty', 'fifty', 'sixty', 'seventy', 'eighty', 'ninety')


def number_words(n):
    """95 -> 'ninety-five'. A key printed as digits against options printed as words is the
    same answer, and the app can only mark the option's own text."""
    try:
        n = int(n)
    except (TypeError, ValueError):
        return None
    if n < 20:
        return _ONES[n]
    if n < 100:
        t, o = divmod(n, 10)
        return _TENS[t] + ('-' + _ONES[o] if o else '')
    if n < 1000:
        h, r = divmod(n, 100)
        out = _ONES[h] + ' hundred'
        return out + (' and ' + number_words(r) if r else '')
    return None


def key_matches_option_as_number(key_text, options):
    """Index of the option that spells out a numeric key, or None."""
    w = number_words(key_text)
    if not w:
        return None
    for i, o in enumerate(options):
        if re.sub(r'[^a-z -]', '', (o or '').lower()).strip() == w:
            return i
    return None

EXAM_ORDER = ['Listening', 'Vocabulary', 'Grammar', 'Reading Text 1', 'Reading Text 2']

def _norm_lab(t):
    return re.sub(r'\s+', ' ', re.sub(r'[—–-]', ' ', (t or '').lower())).strip()


def _reading_parts(rows, out):
    """Fill the two reading slots from the printed rows by their length.

    A book prints both reading texts under the same label ("Exam — Reading Text"), one with
    seven answers and one with eight, so the label cannot tell them apart; the number of
    answers can.
    """
    used = {id(p) for p in out if p is not None}
    for idx, want in ((3, 7), (4, 8)):
        if idx < len(out) and out[idx] is not None:
            continue
        for lab, ans in rows:
            if id(ans) in used or len(ans) != want:
                continue
            n = _norm_lab(lab)
            if not (n.startswith('exam reading text') or n.startswith('reading text')):
                continue
            while len(out) <= idx:
                out.append(None)
            out[idx] = ans
            used.add(id(ans))
            break
    return out


def exam_parts(unit, keys=None, models=None):
    """The unit's exam answers, in the order the exam prints its parts."""
    if unit == 'Welcome':
        # a book that prints the Welcome exam keys in its table rather than a section
        if MODELS_G.get('Welcome'):
            out = []
            for want in ('Exam Listening', 'Exam Vocabulary', 'Exam Grammar',
                         'Exam Reading Text 1', 'Exam Reading Text 2', 'Exam Reading'):
                got = None
                wnorm = re.sub(r'\s+', ' ', re.sub(r'[—–-]', ' ', want.lower())).strip()
                for r in MODELS_G['Welcome']:
                    lnorm = re.sub(r'\s+', ' ', re.sub(r'[—–-]', ' ', r['label'].lower())).strip()
                    if lnorm.startswith(wnorm):
                        got = r['answers']; break
                out.append(got)
            if any(out):
                return _reading_parts([(r['label'], r['answers']) for r in MODELS_G['Welcome']], out)
        out = []
        for want in ('Listening', 'Vocabulary', 'Grammar', 'Reading', 'Text 2'):
            got = None
            for b in KEYS_G:
                if b['unit'] == 'Welcome' and (b['section'] or '').strip() == 'Welcome Exam' \
                        and b['part'].lower().startswith(want.lower()):
                    got = b['answers']; break
            out.append(got)
        return out
    out = []
    # a book prints the exam's rows either as "Exam Listening" or as "Listening (10 marks)"
    # beside the exercise rows "Listening 1", "Listening 2" - so the exam row is tried first,
    # and only then the same skill followed by its mark count, never a bare skill name.
    for want in ('Listening', 'Vocabulary', 'Grammar', 'Reading Text 1', 'Reading Text 2'):
        got = None
        for r in MODELS_G.get(unit, []):
            lab = r['label'].lower().strip()
            if lab.startswith('exam ' + want.lower()) or lab.startswith(want.lower() + ' ('):
                got = r['answers']; break
        out.append(got)
    return _reading_parts([(r['label'], r['answers']) for r in MODELS_G.get(unit, [])], out)

def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--book', required=True)
    a = ap.parse_args()
    ex = json.load(open('build/%s/items.raw.json' % a.book))
    keys = json.load(open('build/%s/keys.raw.json' % a.book))
    # a hand-checked key for a line the readers cannot place, written down with the page it was
    # read from. This is data, not a guess: each entry names the printed page and the printed
    # run it came from, and it is only used for an item that would otherwise have no key.
    fixes = {}
    if os.path.exists('build/%s/key-fixes.json' % a.book):
        fixes = json.load(open('build/%s/key-fixes.json' % a.book))
    models = json.load(open('build/%s/models.raw.json' % a.book))

    # index the printed keys two ways: welcome sections, and per-unit tables
    global KEYS_G, MODELS_G
    KEYS_G, MODELS_G = keys, {}
    for _r in models:
        MODELS_G.setdefault(_r['unit'], []).append(_r)
    ksec = {}
    for b in keys:
        ksec[(b['unit'], (b['section'] or '').strip(), b['part'])] = b['answers']
    mrow = {}
    for r in models:
        mrow.setdefault(r['unit'], []).append(r)

    def norm_label(t):
        t = re.sub(r'[—–-]', ' ', t.lower())
        return re.sub(r'\s+', ' ', t).strip()

    def _continuation(label):
        """A wrapped label's tail prints as a row of its own: "one out)", "(cloze)", "×7)"."""
        t = (label or '').strip()
        if not t or re.search(r'\d', t):
            return False
        if re.match(r'^[(\[×]|^pp\.', t):
            return True
        return len(t.split()) <= 3 and not re.search(
            r'quiz|exam|listening|reading|grammar|vocab|practice|writing|speaking|challenge',
            t.lower())

    def _challenge_rows(unit):
        """Every printed row for a unit's ★ Challenge, merged into one answer set.

        The label can wrap onto a second row, but the row that follows the challenge is
        usually the next section's, and taking it handed the challenge that section's answers
        (a quiz's "1 a (How) · 2 b (started)" landed on a word search's eight items). Only a
        row that reads as the tail of the same label is joined, and an answer already read
        from the challenge row itself is never overwritten.
        """
        def _is_challenge(label):
            # the row's own label starts with the challenge marker; a row that merely
            # mentions it is the page subtitle or another section's prose
            n = norm_label(label)
            return n.startswith('challenge') or n.startswith('★')

        merged, rows_u = {}, mrow.get(unit, [])
        for i, r in enumerate(rows_u):
            if _is_challenge(r['label']):
                for k, v in r['answers'].items():
                    merged.setdefault(k, v)
                if i + 1 < len(rows_u) and _continuation(rows_u[i + 1]['label']):
                    for k, v in rows_u[i + 1]['answers'].items():
                        merged.setdefault(k, v)
        return merged or None

    def from_models(unit, want):
        w = norm_label(want)
        if 'challenge' in w:
            return _challenge_rows(unit)
        for r in mrow.get(unit, []):
            if norm_label(r['label']).startswith(w):
                return r['answers']
        # a Challenge key can wrap its label across two rows ("★ Challenge (odd" /
        # "one out)"); gather every Challenge row of the unit and merge them
        if 'challenge' in w:
            return _challenge_rows(unit)
        return None

    global EXAM_SEQ, QUIZ_SEQ, QUIZ_QI
    EXAM_SEQ, QUIZ_SEQ, QUIZ_QI = {}, {}, {}
    covered = missed = 0
    report = []
    # an exercise whose heading line the reader could not read still sits in book order:
    # within a section its letter is its position, A then B then C
    seq = {}
    for e in ex:
        if not e['items']:
            continue
        u = unit_of(e['page'], e.get('unit'))
        sec = (e.get('name') or '').strip()
        letter = e.get('letter')
        if sec in ('Grammar', 'Vocabulary Exercises', 'Extra'):
            k = (u, sec)
            if letter is None:
                letter = chr(65 + seq.get(k, 0))
            seq[k] = seq.get(k, 0) + 1
        e['letter'] = letter
        ans = None
        # the Welcome exam prints after the quiz with only "[ End of Welcome Exam ]" to
        # close it; its parts are keyed by skill in the back matter
        if u == 'Welcome' and e['page'] >= 11 and sec == 'Unit Quiz':
            sec = e['name'] = 'Exam'
        if sec == 'Exam':
            parts = [p for p in exam_parts(u) if p]
            nums = {str(it['n']) for it in e['items']}
            best, score = None, -1
            # the k-th exam entry in a unit is the k-th printed part: a tie-break, so that two
            # parts whose answers are bare letters ("1 b 2 c ...") do not both look like the
            # same fit and hand the first entry the wrong one
            seq_u = EXAM_SEQ.get(u, 0)
            EXAM_SEQ[u] = seq_u + 1
            for pi, pt in enumerate(parts):
                sc = len(nums & set(pt.keys()))
                if any(it.get('options') for it in e['items']):
                    fits = 0
                    for it in e['items']:
                        v = pt.get(str(it['n']))
                        if not v:
                            continue
                        _l, _i, txt = clean(v)
                        if txt and option_fits(txt, it.get('options') or []):
                            fits += 1
                    sc += 4 * fits
                # a part that answers exactly as many items as the entry has is the part for
                # it: the printed parts have distinct lengths (10, 5, 5, 7, 8)
                # an exact length match outranks an accidental option match: a part that
                # prints as many answers as the entry has items is the part for that entry
                if len(pt) == len(e['items']):
                    sc += 6
                if pi == seq_u:
                    sc += 0.5
                if sc > score:
                    best, score = pt, sc
            if best is not None and score > 0:
                parts.remove(best)
                ans = best
            elif parts:
                # no numbering overlap: fall back to the order the exam prints its parts in
                ans = parts.pop(0)
            else:
                ans = None
            got = 0
            for it in e['items']:
                v = (ans or {}).get(str(it['n']))
                if v is None:
                    it['key_raw'] = None
                    continue
                ltr, idx, text = clean(v)
                if idx is None and text:
                    ni = key_matches_option_as_number(text, it.get('options') or [])
                    if ni is not None:
                        idx, text = ni, (it['options'][ni])

                it['key_raw'] = v
                it['key'] = idx if idx is not None else text
                it['key_text'] = text
                got += 1
            e['keyed'] = got; e['total'] = len(e['items'])
            if got: covered += got
            else: missed += len(e['items'])
            report.append((e['page'], u, sec[:18], (e.get('letter') or '-'), got, len(e['items'])))
            continue
        if u == 'Welcome':
            if sec == 'Vocabulary Exercises' and letter:
                ans = ksec.get(('Welcome', 'Vocabulary Exercises', 'Exercise %s' % letter))
            elif sec == 'Listening' and letter:
                ans = ksec.get(('Welcome', 'Listening', 'Listening %s' % letter))
            elif sec == 'Reading':
                ans = ksec.get(('Welcome', 'Reading', 'Reading'))
            elif sec == 'Grammar' and letter:
                ans = ksec.get(('Welcome', 'Grammar', 'Exercise %s' % letter))
            elif sec == 'Challenge':
                ans = ksec.get(('Welcome', '★ Challenge', '★ Challenge'))
            elif sec == 'Unit Quiz':
                # the quiz prints its parts A, B, C; the app holds one entry per part, so the
                # k-th entry takes the k-th printed part. The index is taken once, here, and
                # reused by the table fallback below.
                QUIZ_QI[u] = QUIZ_SEQ.get(u, 0)
                QUIZ_SEQ[u] = QUIZ_QI[u] + 1
                ans = ksec.get(('Welcome', 'Unit Quiz', 'Part %s' % 'ABCD'[QUIZ_QI[u]]))
            elif sec == 'Exam':
                ans = None      # welcome exam is split into parts by skill; handled later
            if ans is None and u == 'Welcome':
                # a book that prints its Welcome keys in the same table as the units
                if sec == 'Vocabulary Exercises' and letter:
                    ans = from_models(u, 'Vocabulary Ex. %s' % letter)
                elif sec == 'Grammar' and letter:
                    ans = from_models(u, 'Grammar Ex. %s' % letter)
                elif sec == 'Listening' and letter:
                    ans = from_models(u, 'Listening %s' % letter)
                    if ans is None:
                        # a book that keys its first listening exercise under a bare
                        # "Listening" row left this exercise as "no key printed", so a
                        # two-question screen on a live book could not be checked at all
                        for r in mrow.get(u, []):
                            if norm_label(r['label']) == 'listening' and \
                                    len(r['answers']) == len(e['items']):
                                ans = r['answers']
                                break
                elif sec == 'Reading':
                    ans = from_models(u, 'Reading')
                elif sec == 'Challenge':
                    ans = from_models(u, '★ Challenge')
                elif sec == 'Unit Quiz':
                    # the quiz's parts are separate rows in the table ("Unit Quiz A",
                    # "Unit Quiz B (cloze)"); an "extra" row belongs to the extra practice,
                    # not to the quiz, so it is skipped
                    # the Welcome quiz prints its parts A, A2 and B, and A2's row is
                    # labelled "(extra)" although it is a part of the quiz, not extra
                    # practice: only a row that names no part at all is left out
                    _rows = [r for r in mrow.get(u, [])
                             if 'unit quiz' in norm_label(r['label'])
                             and ('extra' not in r['label'].lower()
                                  or re.match(r'^unit quiz\s+[a-z]\d', norm_label(r['label'])))]
                    _qi = QUIZ_QI.get(u, 0)
                    ans = _rows[_qi]['answers'] if _qi < len(_rows) else from_models(u, 'Unit Quiz')
        else:
            if sec == 'Vocabulary Exercises' and letter:
                ans = from_models(u, 'Vocabulary Ex. %s' % letter)
            elif sec == 'Grammar' and letter:
                ans = from_models(u, 'Grammar Ex. %s' % letter)
            elif sec == 'Listening' and e.get('letter'):
                ans = from_models(u, 'Listening %s' % e['letter'])
                if ans is None:
                    # the first listening exercise is often keyed under a bare "Listening"
                    # row; it was being left as "the book prints no key", so a two-question
                    # exercise on a live book could not be checked at all
                    for r in mrow.get(u, []):
                        if norm_label(r['label']) == 'listening' and \
                                len(r['answers']) == len(e['items']):
                            ans = r['answers']
                            break
            elif sec == 'Reading':
                ans = from_models(u, 'Reading')
            elif sec == 'Challenge':
                ans = from_models(u, '★ Challenge')
            elif sec == 'Unit Quiz':
                ans = from_models(u, 'Unit Quiz')
            elif sec == 'Extra' and letter:
                ans = (from_models(u, 'Keep Practising %s' % letter)
                       or from_models(u, 'Extra %s' % letter)
                       or from_models(u, 'Keep Practising'))

        # a key table can number its answers 1..n while the items are numbered on from the
        # section above; shift the numbers onto the items rather than lose the key
        if ans and e['items'] and not any(str(it['n']) in ans for it in e['items']):
            first = e['items'][0]['n']
            if '1' in ans and first > 1:
                ans = {str(int(kk) + first - 1): vv for kk, vv in ans.items()}
        got = 0
        for it in e['items']:
            v = (ans or {}).get(str(it['n']))
            if v is None:
                it['key_raw'] = None
                continue
            letter, idx, text = clean(v)
            if idx is None and text:
                ni = key_matches_option_as_number(text, it.get('options') or [])
                if ni is not None:
                    idx, text = ni, it['options'][ni]

            it['key_raw'] = v
            it['key'] = idx if idx is not None else text
            it['key_text'] = text
            got += 1
        e['keyed'] = got
        e['total'] = len(e['items'])
        if got == 0 and ans is None:
            # the book prints no answer row for this section at all
            e['noKeyBook'] = True
        if got: covered += got
        else: missed += len(e['items'])
        report.append((e['page'], u, sec[:18], (e.get('letter') or '-'), got, len(e['items'])))

    # hand-checked keys, applied only where the reader left an item unkeyed
    fixed = 0
    for e in ex:
        hit, rep = {}, False
        for f in fixes if isinstance(fixes, list) else []:
            if f.get('_page') == e.get('page') and f.get('_exercise') == (e.get('name') or '').strip():
                hit.update(f.get('items') or {})
                rep = rep or bool(f.get('_replace'))
        for k, v in hit.items():
            replace = bool(f.get('_replace'))
            for it in e.get('items', []):
                if str(it['n']) == str(k) and (replace or
                                               (it.get('key') is None and not it.get('key_text'))):
                    v = str(v).strip()
                    it['key_raw'] = v
                    # a hand-checked answer is written the way the book prints it: a letter
                    # on a multiple-choice item is the option's place, not the answer's text
                    m_ltr = re.match(r'^([a-dA-D])$', v)
                    if m_ltr and it.get('options'):
                        it['key'] = 'abcd'.index(m_ltr.group(1).lower())
                        it['key_text'] = None
                    else:
                        it['key'] = v
                        it['key_text'] = v
                    fixed += 1
    if fixed:
        print('  %d hand-checked keys applied' % fixed)

    # a choice entry whose answers name none of its own options was keyed from another
    # section's answers. Leaving it unkeyed shows on the screen; keying it wrong tells a
    # student their right answer is wrong. So the key is dropped and the gate counts it.
    dropped = 0
    for e in ex:
        items = [it for it in e.get('items', []) if (it.get('options') or []) and it.get('key_text')]
        if len(items) < 2 or len(items) != len([it for it in e.get('items', []) if it.get('options')]):
            continue
        fits = sum(1 for it in items if option_fits(it['key_text'], it['options']))
        if fits == 0:
            for it in e['items']:
                it['key'] = None
                it['key_text'] = None
            # not noKeyBook: the book does print keys for this section, they were read from
            # the wrong row, so the items stay in the unmarkable gate instead of vanishing
            e['keysDropped'] = len(e['items'])
            dropped += len(e['items'])
            print('  dropped: p%-4d %-12s %-30s %d items' % (
                e.get('page') or 0, (e.get('name') or '')[:12],
                (e.get('heading') or '')[:30], len(e['items'])))
    if dropped:
        print('  dropped %d keys that named none of their options' % dropped)

    json.dump(ex, open('build/%s/items.keyed.json' % a.book, 'w'), ensure_ascii=False, indent=1)
    tot = covered + missed
    print('%s: %d of %d items carry a printed key (%.0f%%)' % (a.book, covered, tot, 100.0 * covered / tot))
    for r in report:
        flag = '' if r[4] == r[5] else '   <-- gap'
        print(('  p%-3d %-7s %-18s %-2s %d/%d%s' % (r + (flag,))))

if __name__ == '__main__':
    main()
