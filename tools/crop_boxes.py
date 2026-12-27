#!/usr/bin/env python3
"""Stage 4b for Grade 7A: cut the book's own boxes out of the printed page as images.

    python3 tools/crop_boxes.py --book g07s1c --pdf "/path/book.pdf" [--dpi 200]

A vocabulary table prints English beside Arabic, and a grammar box prints rules with
examples; pulling that through text extraction turns Arabic into visual-order glyphs and
loses the box's shape. The honest copy of the book's own box is the box itself, so each
section that has no questions (vocabulary table, grammar explanation, speaking panel,
writing task) is cropped from its page between its heading and the next heading.

Writes workbook/img/<book>/<slug>.png and build/<book>/boxes.json.
"""
import argparse, json, os, re, subprocess

PAGE_W, PAGE_H = 498.9, 708.66
FOOTER = 660.0
LEFT, RIGHT = 22.0, 478.0

def slug(s):
    s = re.sub(r'[^A-Za-z0-9]+', '_', s).strip('_').lower()
    return s[:48]

def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--book', required=True)
    ap.add_argument('--pdf', required=True)
    ap.add_argument('--dpi', type=int, default=200)
    ap.add_argument('--maxwidth', type=int, default=900)
    a = ap.parse_args()

    pages = json.load(open('build/%s/lines.json' % a.book))
    raw = json.load(open('build/%s/items.raw.json' % a.book))
    bypage = {p['n']: p['lines'] for p in pages}
    outdir = 'workbook/img/%s' % a.book
    os.makedirs(outdir, exist_ok=True)

    # every heading on a page, so a box can stop where the next one starts
    heads = {}
    for e in raw:
        heads.setdefault(e['page'], []).append((e['y'] if 'y' in e else None, e['heading']))
    boxes = []
    for e in raw:
        if e['items']:
            continue                      # a section with questions is not a study box
        page = e['page']
        lines = bypage.get(page, [])
        y0 = None
        for ln in lines:
            if ln['text'].strip().startswith(e['heading'][:24]):
                y0 = ln['y']
                break
        if y0 is None:
            continue
        below = [ln['y'] for ln in lines if ln['y'] > y0 + 2 and ln['y'] < FOOTER
                 and (ln['text'].strip().startswith(('Exercise ', 'Extra ', '★', 'Listening ',
                      'Unit ', 'MOCK')) or re.match(r'^\d{1,2}\s+[A-Z][a-z]+', ln['text'].strip()))]
        y1 = min(below) - 4 if below else FOOTER
        if y1 - y0 < 40:
            continue
        name = '%s_p%d_%s.png' % (a.book, page, slug(e['heading']))
        path = os.path.join(outdir, name)
        sx = a.dpi / 72.0
        cmd = ['pdftoppm', '-f', str(page), '-l', str(page), '-r', str(a.dpi), '-png', '-singlefile',
               '-x', str(int(LEFT * sx)), '-y', str(int(y0 * sx)),
               '-W', str(int((RIGHT - LEFT) * sx)), '-H', str(int((y1 - y0) * sx)),
               a.pdf, path[:-4]]
        subprocess.run(cmd, check=True)
        subprocess.run(['magick', path, '-resize', '%dx>' % a.maxwidth, '-strip',
                        '-quality', '88', path], check=True)
        boxes.append({'page': page, 'heading': e['heading'], 'img': path,
                      'section': e.get('name'), 'unit': e.get('unit'), 'y0': y0, 'y1': y1})
        print('  p%-3d %-46s -> %s' % (page, e['heading'][:46], path))

    json.dump(boxes, open('build/%s/boxes.json' % a.book, 'w'), ensure_ascii=False, indent=1)
    print('%s: %d boxes' % (a.book, len(boxes)))

if __name__ == '__main__':
    main()
