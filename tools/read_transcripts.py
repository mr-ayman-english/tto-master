#!/usr/bin/env python3
"""Stage 5c for Grade 7A: the printed listening scripts, in order, per unit.

    python3 tools/read_transcripts.py --book g07s1c

The book prints every recording's script in the back matter ("Listening transcript —
Listening 1 — an interview with a stunt performer (new recording)"). The recording the app
plays must say what the book prints, so the script is read from there rather than written.
Writes build/<book>/transcripts.json.
"""
import argparse, json, re

HEAD = re.compile(r'^Listening transcript\s*[—:-]\s*Listening\s+(\d)\s*[—:-]\s*(.+?)\s*(?:\(new recording\))?$')
UNIT = re.compile(r'^Unit\s+(\d+)\s*[—:-]\s*(.+?)\s*:\s*Answer Models')
WELCOME = re.compile(r'^Welcome\s*[—:]\s*The WOW! Team.*Answer Models')
STOP = re.compile(r'^(Listening transcript|Model writing|Examiner notes|MOCK EXAM|Unit \d+\s*[—:-])', re.I)

def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--book', required=True)
    ap.add_argument('--from', dest='lo', type=int, default=123)
    ap.add_argument('--to', dest='hi', type=int, default=141)
    a = ap.parse_args()

    pages = json.load(open('build/%s/lines.json' % a.book))
    unit, out, cur = 'Welcome', [], None
    for p in pages:
        if p['n'] < a.lo or p['n'] > a.hi:
            continue
        for ln in [l for l in p['lines'] if l['y'] < 660]:
            t = ln['text'].strip()
            m = UNIT.match(t)
            if m:
                unit, cur = 'Unit %s' % m.group(1), None
                continue
            if WELCOME.match(t):
                unit, cur = 'Welcome', None
                continue
            m = HEAD.match(t)
            if m:
                cur = {'unit': unit, 'n': int(m.group(1)), 'title': m.group(2).strip(),
                       'page': p['n'], 'lines': []}
                out.append(cur)
                continue
            if STOP.match(t):
                cur = None
                continue
            if cur is not None:
                cur['lines'].append(t)
    for c in out:
        c['text'] = ' '.join(c.pop('lines')).strip()
    out = [c for c in out if c['text']]
    json.dump(out, open('build/%s/transcripts.json' % a.book, 'w'), ensure_ascii=False, indent=1)
    print('%s: %d listening scripts' % (a.book, len(out)))
    for c in out:
        print('  %-7s L%d  %-42s %d words' % (c['unit'], c['n'], c['title'][:42], len(c['text'].split())))

if __name__ == '__main__':
    main()
