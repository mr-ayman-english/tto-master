#!/usr/bin/env python3
"""Stage 1b: every word with its box, rebuilt into lines.

    python3 tools/extract_boxes.py --book g07s2 --pdf "/path/to/book.pdf"

Writes build/<book>/lines.json: per page, a list of lines
    {"y": 132.4, "x0": 60.1, "x1": 300.2, "text": "1. We _______ a treasure hunt ..."}
sorted top to bottom, then left to right. The flat -layout text loses column structure (a two
column a) b) c) d) list comes out interleaved); the boxes keep it, which is what the readers need.
"""
import argparse, json, os, subprocess
import xml.etree.ElementTree as ET

def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--book', required=True)
    ap.add_argument('--pdf', required=True)
    ap.add_argument('--tolerance', type=float, default=3.0, help='same-line y tolerance in points')
    ap.add_argument('--gap', type=float, default=14.0, help='x gap in points that starts a new column')
    a = ap.parse_args()

    xml = subprocess.run(['pdftotext', '-bbox', a.pdf, '-'],
                         check=True, capture_output=True, text=True).stdout
    root = ET.fromstring(xml)
    ns = {'x': 'http://www.w3.org/1999/xhtml'}
    pages = []
    for i, page in enumerate(root.findall('.//x:page', ns), start=1):
        words = []
        for w in page.findall('.//x:word', ns):
            t = (w.text or '').strip()
            if not t:
                continue
            words.append({'x0': float(w.get('xMin')), 'x1': float(w.get('xMax')),
                          'y': float(w.get('yMin')), 'text': t})
        words.sort(key=lambda w: (round(w['y'], 1), w['x0']))
        lines = []
        for w in words:
            if lines and abs(w['y'] - lines[-1]['_y']) <= a.tolerance:
                ln = lines[-1]
                ln['words'].append(w)
                ln['_y'] = (ln['_y'] + w['y']) / 2
            else:
                lines.append({'_y': w['y'], 'words': [w]})
        out = []
        for ln in lines:
            ws = sorted(ln['words'], key=lambda w: w['x0'])
            # a wide gap on the same baseline is a different column (a sidebar, a two-column
            # option list), not more of the same sentence: split it into its own line
            seg = [ws[0]]
            for w in ws[1:]:
                if w['x0'] - seg[-1]['x1'] > a.gap:
                    out.append({'y': round(ln['_y'], 1), 'x0': round(seg[0]['x0'], 1),
                                'x1': round(seg[-1]['x1'], 1),
                                'text': ' '.join(x['text'] for x in seg)})
                    seg = [w]
                else:
                    seg.append(w)
            out.append({'y': round(ln['_y'], 1), 'x0': round(seg[0]['x0'], 1),
                        'x1': round(seg[-1]['x1'], 1),
                        'text': ' '.join(x['text'] for x in seg)})
        pages.append({'n': i, 'lines': out})

    path = os.path.join('build', a.book, 'lines.json')
    os.makedirs(os.path.dirname(path), exist_ok=True)
    with open(path, 'w') as f:
        json.dump(pages, f, ensure_ascii=False, indent=1)
    print('%s: %d pages -> %s' % (a.book, len(pages), path))

if __name__ == '__main__':
    main()
