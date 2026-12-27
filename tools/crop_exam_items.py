#!/usr/bin/env python3
"""Stage 4c for Grade 7A: cut a listening item's three pictures out of the exam page.

    python3 tools/crop_exam_items.py --book g07s1c --pdf "/path/book.pdf"

Listening 1 in each paper prints a question and three pictures labelled A, B and C. The
pictures are the options, so the app shows them and offers A/B/C underneath, exactly as the
paper asks. Writes workbook/img/<book>/exam<e>_i<n>.png and build/<book>/exam-images.json.
"""
import argparse, json, os, subprocess

LEFT, RIGHT = 30.0, 470.0

def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--book', required=True)
    ap.add_argument('--pdf', required=True)
    ap.add_argument('--dpi', type=int, default=200)
    ap.add_argument('--maxwidth', type=int, default=1100)
    a = ap.parse_args()
    pages = {p['n']: p['lines'] for p in json.load(open('build/%s/lines.json' % a.book))}
    exams = json.load(open('build/%s/exams.raw.json' % a.book))
    outdir = 'workbook/img/%s' % a.book
    os.makedirs(outdir, exist_ok=True)
    made = []
    for ex in exams:
        for sec in ex['sections']:
            if sec['kind'] != 'listening' or 'listening 1' not in sec['heading'].lower():
                continue
            items = sec['items']
            for i, it in enumerate(items):
                y0 = it['y'] + 12
                nxt = items[i + 1]['y'] - 6 if i + 1 < len(items) and items[i + 1]['page'] == it['page'] else it['y'] + 170
                if nxt - y0 < 40:
                    continue
                name = 'exam%d_i%d.png' % (ex['exam'], it['n'])
                path = os.path.join(outdir, name)
                sx = a.dpi / 72.0
                subprocess.run(['pdftoppm', '-f', str(it['page']), '-l', str(it['page']), '-r', str(a.dpi),
                                '-png', '-singlefile', '-x', str(int(LEFT * sx)), '-y', str(int(y0 * sx)),
                                '-W', str(int((RIGHT - LEFT) * sx)), '-H', str(int((nxt - y0) * sx)),
                                a.pdf, path[:-4]], check=True)
                subprocess.run(['magick', path, '-resize', '%dx>' % a.maxwidth, '-strip',
                                '-quality', '88', path], check=True)
                made.append({'exam': ex['exam'], 'item': it['n'], 'page': it['page'], 'img': path})
    json.dump(made, open('build/%s/exam-images.json' % a.book, 'w'), ensure_ascii=False, indent=1)
    print('%s: %d listening item pictures' % (a.book, len(made)))

if __name__ == '__main__':
    main()
