#!/usr/bin/env python3
"""Stage 7 for Grade 7A: turn the keyed items into the app's book data.

    python3 tools/build_book_g7a.py --book g07s1c --out build/g07s1c/book.json

One exercise per printed exercise, in book order, each carrying the page it is printed on
(the page chip depends on it), its items, their options and the printed key. Choice items
keep the key as an option index; typed items keep the word. Nothing is added that the book
does not print: a section with no items (a vocabulary table, a grammar box, a speaking or
writing task) is emitted as a study or open screen with its printed text, and a listening
exercise is marked as needing its recording.
"""
import argparse, json, os, re

UNIT_NAME = {'Welcome': 'الوحدة التمهيدية', 'Unit 1': 'الوحدة 1', 'Unit 2': 'الوحدة 2', 'Unit 3': 'الوحدة 3',
             'Unit 4': 'الوحدة 4', 'Unit 5': 'الوحدة 5', 'Unit 6': 'الوحدة 6'}
SECTION_AR = {'Vocabulary': 'المفردات', 'Vocabulary Exercises': 'تمارين المفردات', 'Listening': 'الاستماع',
              'Reading': 'القراءة', 'Grammar': 'القواعد', 'Speaking': 'المحادثة', 'Writing': 'الكتابة',
              'Unit Quiz': 'اختبار الوحدة', 'Exam': 'امتحان الوحدة', 'Challenge': 'تحدٍّ', 'Extra': 'تدريب إضافي'}

def unit_code(u):
    if u == 'Welcome':
        return 'W'
    return u.split()[-1]

def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--book', required=True)
    ap.add_argument('--out', required=True)
    ap.add_argument('--boxes', help='build/<book>/boxes.json: the printed study boxes')
    ap.add_argument('--exams', help='build/<book>/exams.json: the mock exam units')
    ap.add_argument('--tables', help='build/<book>/tables.json: exercises whose questions are a printed table')
    a = ap.parse_args()
    items = json.load(open('build/%s/items.keyed.json' % a.book))
    boxes = json.load(open(a.boxes)) if a.boxes else []

    units, order = {}, []
    counters = {}
    for e in items:
        if not e['items']:
            continue
        page = e['page']
        if e.get('unit'):
            unit = 'Unit %d' % e['unit']
        else:
            unit = 'Welcome' if page < 18 else ('Unit 1' if page < 34 else ('Unit 2' if page < 49 else 'Unit 3'))
        if e.get('name') == 'Exam' or e['kind'].startswith('quiz'):
            unit = unit
        sec = (e.get('name') or 'Section').strip()
        letter = e.get('letter')
        k = (unit, sec)
        counters[k] = counters.get(k, 0) + 1
        idx = counters[k]
        ex_id = '%s.%s%d' % (unit_code(unit), re.sub(r'\W+', '', sec)[:6], idx)
        has_choice = any(it.get('options') for it in e['items'])
        ex = {
            'id': ex_id,
            'page': page,
            'title': '%s%s' % (sec, (' ' + letter) if letter else ''),
            'titleAr': SECTION_AR.get(sec, sec),
            'marks': len(e['items']) if e.get('keyed') else None,
            'type': 'choice' if has_choice else 'typed',
            'shape': re.sub(r'\W+', '-', sec.lower()),
            'items': [],
        }
        if e.get('wordbox'):
            ex['wordbox'] = e['wordbox']
        if e.get('passage'):
            ex['passage'] = e['passage']
        if sec == 'Listening':
            ex['audio'] = True
            path = 'audio/%s/%s.mp3' % (a.book.replace('c', ''), ex_id)
            ex['audioUrl'] = path if os.path.exists(path) else None
        for it in e['items']:
            row = {'n': it['n'], 'stem': it['stem']}
            if it.get('options'):
                row['options'] = it['options']
            if it.get('key') is not None:
                row['key'] = it['key']
            if it.get('key_text'):
                row['key_text'] = it['key_text']
            ex['items'].append(row)
        if not any('key' in r for r in ex['items']):
            ex['noKey'] = True
        if e.get('noKeyBook'):
            ex['noKeyBook'] = True
        if unit not in units:
            units[unit] = {'id': unit_code(unit), 'title': unit, 'titleAr': UNIT_NAME[unit], 'exercises': []}
            order.append(unit)
        ex['_y'] = min((it.get('y', 0) for it in e['items']), default=0)
        units[unit]['exercises'].append(ex)

    # the printed study boxes join their unit in page order, so a vocabulary table sits
    # where the book prints it, before the exercises that practise it
    boxn = 0
    for b in boxes:
        page = b['page']
        if (b['heading'] or '').strip().lower().startswith('unit '):
            continue                     # a unit header is not a study box
        unit = ('Unit %d' % b['unit']) if b.get('unit') else ('Welcome' if page < 18 else ('Unit 1' if page < 34 else ('Unit 2' if page < 49 else 'Unit 3')))
        if unit not in units:
            continue
        sec = b.get('section') or ''
        title = b['heading']
        boxn += 1
        ex = {'id': '%s.box%d_%d' % (unit_code(unit), page, boxn), 'page': page, 'title': title[:80],
              'titleAr': SECTION_AR.get(sec, title[:40]), 'type': 'study',
              'blocks': [{'k': 'note', 't': [title]}], 'img': b['img'], '_y': b['y0']}
        units[unit]['exercises'].append(ex)
    for u in units.values():
        u['exercises'].sort(key=lambda e: (e['page'], e.get('_y', 0)))
        for e in u['exercises']:
            e.pop('_y', None)

    book = {'book': a.book, 'units': [units[u] for u in order]}
    if a.tables:
        tbl = {t['exercise']: t for t in json.load(open(a.tables))}
        for u in book['units']:
            for e in u['exercises']:
                t = tbl.get(e['id'])
                if not t:
                    continue
                e['img'] = t['img']
                # the numbered gaps live in the table, so the answer boxes carry the number
                for it in e.get('items', []):
                    it['stem'] = ''
    if a.exams:
        for u in json.load(open(a.exams))['units']:
            book['units'].append(u)
    json.dump(book, open(a.out, 'w'), ensure_ascii=False, indent=1)
    tot = sum(len(x['exercises']) for x in book['units'])
    keys = sum(1 for u in book['units'] for x in u['exercises'] for r in x.get('items', []) if 'key' in r)
    allit = sum(len(x.get('items', [])) for u in book['units'] for x in u['exercises'])
    print('%s: %d units, %d exercises, %d items, %d with a printed key' % (a.out, len(book['units']), tot, allit, keys))
    for u in book['units']:
        print('  %-8s %d exercises' % (u['title'], len(u['exercises'])))

if __name__ == '__main__':
    main()
