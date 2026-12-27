#!/usr/bin/env python3
"""Stage 3b: the QR codes the printed page carries, and the Drive file each one points at.

    python3 tools/read_qr.py --book g07s1c --pdf "/path/book.pdf"

The book puts a QR beside every recording. Decoding it is the only honest way to know which
file belongs to which exercise: the code on the page is the file. Writes
build/<book>/qr.json: [{"page": 6, "url": "...", "file_id": "..."}]

Needs zxing-cpp and Pillow (pip install zxing-cpp).
"""
import argparse, io, json, re

import fitz
from PIL import Image
import zxingcpp

DRIVE = re.compile(r'drive\.google\.com/file/d/([A-Za-z0-9_-]{10,})')

def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--book', required=True)
    ap.add_argument('--pdf', required=True)
    ap.add_argument('--dpi', type=int, default=200)
    a = ap.parse_args()
    doc = fitz.open(a.pdf)
    out = []
    for i in range(doc.page_count):
        pix = doc[i].get_pixmap(dpi=a.dpi)
        img = Image.open(io.BytesIO(pix.tobytes('png')))
        for r in zxingcpp.read_barcodes(img):
            m = DRIVE.search(r.text or '')
            # position on the page, so a code can be matched to the exercise printed beside it
            pos = r.position
            out.append({'page': i + 1, 'url': r.text, 'file_id': m.group(1) if m else None,
                        'kind': r.format.name,
                        'x': round(min(p.x for p in (pos.top_left, pos.bottom_left)) * 72.0 / a.dpi, 1),
                        'y': round(min(p.y for p in (pos.top_left, pos.top_right)) * 72.0 / a.dpi, 1)})
    json.dump(out, open('build/%s/qr.json' % a.book, 'w'), ensure_ascii=False, indent=1)
    withid = [o for o in out if o['file_id']]
    print('%s: %d codes on %d pages, %d point at a Drive file'
          % (a.book, len(out), len({o['page'] for o in out}), len(withid)))

if __name__ == '__main__':
    main()
