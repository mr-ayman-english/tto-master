#!/usr/bin/env python3
"""A matching task: the printed endings become the options, and the printed pair is the key.

    python3 tools/apply_matching.py --book g07s2c

A "matching halves" exercise prints eight beginnings in one column and eight endings a-h in
the other. Read line by line, each beginning was given whichever ending sat nearest it, so the
exercise could not be answered. The endings are one printed list that every beginning is
matched against, and the book prints the pairs in its answer models; both are transcribed in
build/<book>/matching.json with the page they were read from, the way a hand-checked key is.
"""
import argparse, json, os, sys

LETTERS = 'abcdefgh'

def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--book', required=True)
    a = ap.parse_args()
    path = 'build/%s/matching.json' % a.book
    if not os.path.exists(path):
        print('%s: no matching task' % a.book)
        return
    tasks = json.load(open(path))
    items = json.load(open('build/%s/items.keyed.json' % a.book))
    n = 0
    for t in tasks:
        for e in items:
            if e.get('page') != t['page'] or (e.get('name') or '').strip() != t['exercise']:
                continue
            endings = t['endings']
            for it in e['items']:
                it['options'] = list(endings)
                it['matching'] = True
                st = (t.get('stems') or {}).get(str(it['n']))
                if st:
                    it['stem'] = st
                ltr = (t.get('pairs') or {}).get(str(it['n']))
                if ltr in LETTERS:
                    it['key'] = LETTERS.index(ltr)
                    it['key_text'] = endings[it['key']]
                    n += 1
            e['keyed'] = len(e['items'])
            e['total'] = len(e['items'])
    json.dump(items, open('build/%s/items.keyed.json' % a.book, 'w'), ensure_ascii=False, indent=1)
    print('%s: %d matching items given the printed endings and pairs' % (a.book, n))

if __name__ == '__main__':
    main()
