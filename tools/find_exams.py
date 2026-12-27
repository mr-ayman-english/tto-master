#!/usr/bin/env python3
"""Stage 2b: where the mock-exam papers are printed.

    python3 tools/find_exams.py --book g07s2c [--stop-page 124]

Each paper starts on a page headed "ENGLISH LANGUAGE TEST" and runs until the next paper
starts (or the answer models begin). Writes build/<book>/exam-map.json with each paper's page
range and the section headings inside it.
"""
import argparse, json, re

SEC = re.compile(r'^(LISTENING\s+\d|GRAMMAR\s*/\s*VOCABULARY|READING\s+\d|WRITING\s+\d)\b')

def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--book', required=True)
    ap.add_argument('--stop-page', type=int, default=0)
    a = ap.parse_args()
    pages = json.load(open('build/%s/lines.json' % a.book))
    starts = [p['n'] for p in pages if any('ENGLISH LANGUAGE TEST' in l['text'] for l in p['lines'])]
    stop = a.stop_page or (starts[-1] + 30 if starts else 10 ** 6)
    heads = {}
    for p in pages:
        for l in p['lines']:
            t = l['text'].strip()
            if SEC.match(t) and p['n'] >= (starts[0] if starts else 0):
                heads.setdefault(p['n'], []).append(t[:60])
    out = []
    for i, s in enumerate(starts, 1):
        end = starts[i] - 1 if i < len(starts) else min(stop, s + 30)
        secs = [(pg, h) for pg in range(s, end + 1) for h in heads.get(pg, [])]
        out.append({'exam': i, 'from': s, 'to': end, 'sections': secs})
    json.dump(out, open('build/%s/exam-map.json' % a.book, 'w'), ensure_ascii=False, indent=1)
    for e in out:
        print('exam %d pages %d-%d, %d section headings' % (e['exam'], e['from'], e['to'], len(e['sections'])))

if __name__ == '__main__':
    main()
