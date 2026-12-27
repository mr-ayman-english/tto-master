#!/usr/bin/env python3
"""Stage 7b for Grade 7A: the five mock exams, as exam screens the app can mark.

    python3 tools/build_exams_g7a.py --book g07s1c --out build/g07s1c/exams.json

Joins each paper (build/<book>/exams.raw.json), its keys (exam-keys.json) and its listening
pictures (exam-images.json) into one unit per exam, in the app's shape: every item carries the
page it is printed on, its options and the key the book prints. A question the key cannot be
matched to is left without a key and reported, so the gate can refuse the book.
"""
import argparse, json, os, re

LETTERS = 'ABCDEF'

def norm(s):
    return re.sub(r'\s+', ' ', (s or '')).strip()

def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--book', required=True)
    ap.add_argument('--out', required=True)
    ap.add_argument('--audio-dir', default='audio/g07s1', help='where this book recordings live')
    a = ap.parse_args()
    exams = json.load(open('build/%s/exams.raw.json' % a.book))
    keys = {e['exam']: {s['name']: s['answers'] for s in e['sections']}
            for e in json.load(open('build/%s/exam-keys.json' % a.book))}
    imgs = {(i['exam'], i['item']): i['img']
            for i in json.load(open('build/%s/exam-images.json' % a.book))} \
        if os.path.exists('build/%s/exam-images.json' % a.book) else {}

    units, gaps = [], []
    for ex in exams:
        n = ex['exam']
        k = keys.get(n, {})
        unit = {'id': 'E%d' % n, 'title': 'Mock Exam %d' % n, 'titleAr': 'الامتحان التجريبي %d' % n,
                'exercises': []}
        seen = {}
        for sec in ex['sections']:
            head = sec['heading']
            if not sec['items']:
                if sec['kind'] == 'writing':
                    unit['exercises'].append({
                        'id': 'E%d.W%s' % (n, head.split()[-1]), 'page': sec['page'], 'type': 'open',
                        'title': head[:60], 'titleAr': 'الكتابة', 'shape': 'writing',
                        'prompt': ' '.join(sec['lines'])[:1200]})
                continue
            name = ('Listening 1' if head.startswith('LISTENING 1') else
                    'Listening 2' if head.startswith('LISTENING 2') else
                    'Grammar/Vocab' if head.startswith('GRAMMAR') else
                    'Reading 1' if head.startswith('READING 1') else
                    'Reading 2' if head.startswith('READING 2') else 'Writing')
            seen[name] = seen.get(name, 0) + 1
            if seen[name] > 1:
                continue                       # a continuation of the same section
            ans = k.get(name, {})
            # a marking table can number its answers 1-5 inside a section whose items are
            # numbered 6-10; shift the numbers onto the items rather than lose the key
            if ans and not any(str(it['n']) in ans for it in sec['items']):
                first = sec['items'][0]['n'] if sec['items'] else 1
                if str(1) in ans and first > 1:
                    ans = {str(int(kk) + first - 1): vv for kk, vv in ans.items()}
            exid = 'E%d.%s' % (n, re.sub(r'\W+', '', name))
            row = {'id': exid, 'page': sec['page'], 'title': name,
                   'titleAr': {'Listening 1': 'الاستماع 1', 'Listening 2': 'الاستماع 2',
                               'Grammar/Vocab': 'القواعد والمفردات', 'Reading 1': 'القراءة 1',
                               'Reading 2': 'القراءة 2'}.get(name, name),
                   'shape': re.sub(r'\W+', '-', name.lower()), 'items': []}
            if name.startswith('Listening'):
                num = '1' if name.endswith('1') else '2'
                p = '%s/E%d.Listen%s.mp3' % (a.audio_dir, n, num)
                row['audio'] = True
                row['audioUrl'] = p if os.path.exists(p) else None
            if name == 'Grammar/Vocab':
                row['passage'] = ' '.join(sec['lines'])[:2000]
            for it in sec['items']:
                item = {'n': it['n'], 'stem': norm(it['text'])}
                opts = [o for o in (it.get('options') or [])
                        if not re.fullmatch(r'[a-dA-D][.)(]?', o.strip())]
                if name == 'Listening 1':
                    # 7A prints three pictures (A/B/C); 7B prints three phrases in a row,
                    # which are read as the options in their own right
                    if opts:
                        item['options'] = opts
                    else:
                        item['img'] = imgs.get((n, it['n']))
                        item['options'] = ['A', 'B', 'C']
                elif name == 'Listening 2':
                    item['options'] = ['True', 'False']
                elif name == 'Reading 1':
                    item['options'] = list(LETTERS)
                elif opts:
                    item['options'] = opts
                v = ans.get(str(it['n']))
                if v is not None:
                    if name in ('Listening 1', 'Reading 1'):
                        item['key'] = LETTERS.index(v[0].upper()) if v and v[0].upper() in LETTERS else None
                        item['key_text'] = v
                    elif name == 'Listening 2':
                        item['key'] = 0 if v.strip().lower().startswith('t') else 1
                        item['key_text'] = v
                    elif item.get('options'):
                        try:
                            item['key'] = [o.lower() for o in item['options']].index(v.lower())
                        except ValueError:
                            item['key'] = None
                        item['key_text'] = v
                    else:
                        item['key'] = v
                        item['key_text'] = v
                if item.get('key') is None and not item.get('key_text'):
                    gaps.append((n, name, it['n'], v))
                row['items'].append(item)
            unit['exercises'].append(row)
        units.append(unit)

    book = {'book': 'g07s1', 'units': units}
    json.dump(book, open(a.out, 'w'), ensure_ascii=False, indent=1)
    tot = sum(len(x.get('items', [])) for u in units for x in u['exercises'])
    keyed = sum(1 for u in units for x in u['exercises'] for i in x.get('items', []) if i.get('key') is not None)
    print('%s: %d exams, %d exercises, %d items, %d keyed' % (a.out, len(units),
          sum(len(u['exercises']) for u in units), tot, keyed))
    if gaps:
        print('  %d items without a matched key:' % len(gaps))
        for g in gaps[:10]:
            print('   exam %d %-14s item %-3d printed key %r' % g)

if __name__ == '__main__':
    main()
