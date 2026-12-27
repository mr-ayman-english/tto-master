#!/usr/bin/env python3
"""Stage 1: dump every page of the print book as laid-out text.

    python3 tools/extract_text.py --book g07s2 --pdf "/path/to/Grade 7B Mastery with Mr. Ayman.pdf"

Writes build/<book>/pages.json: [{"n": 1, "text": "..."}], one entry per printed page.
The text keeps the printed layout, so columns and picture captions stay where the book put them.
"""
import argparse, json, os, subprocess, sys

def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--book', required=True)
    ap.add_argument('--pdf', required=True)
    a = ap.parse_args()

    if not os.path.exists(a.pdf):
        sys.exit('no such pdf: ' + a.pdf)
    out_dir = os.path.join('build', a.book)
    os.makedirs(out_dir, exist_ok=True)

    # pdftotext separates pages with a form feed, so the split is exact.
    raw = subprocess.run(['pdftotext', '-layout', a.pdf, '-'],
                         check=True, capture_output=True, text=True).stdout
    pages = raw.split('\f')
    if pages and pages[-1].strip() == '':
        pages.pop()

    data = [{'n': i + 1, 'text': t} for i, t in enumerate(pages)]
    path = os.path.join(out_dir, 'pages.json')
    with open(path, 'w') as f:
        json.dump(data, f, ensure_ascii=False, indent=1)
    empty = [p['n'] for p in data if len(p['text'].strip()) < 40]
    print('%s: %d pages -> %s' % (a.book, len(data), path))
    print('pages with almost no text (pictures or full-page art): %s' % (empty or 'none'))

if __name__ == '__main__':
    main()
