"""Rezumatul probei de rapoarte (..\\work\\rep_try.tsv): numărul pe stări și rândurile care nu sunt «OK fără mesaje» și nici «LAC».
    python rep_sum.py"""
import os
import sys
from collections import Counter

sys.stdout.reconfigure(encoding='utf-8', errors='replace')
rows = [l.rstrip('\n').split('\t') for l in open(os.path.join('..', 'work', 'rep_try.tsv'), encoding='utf-8') if l.strip()]
last = {}
for r in rows:
    last[r[0]] = r + [''] * (5 - len(r))
rows = [last[k] for k in sorted(last, key=int)]


def kind(r):
    if r[3] == 'OK':
        return 'OK' if not r[4].strip() else 'OK+mesaj'
    return 'LAC' if '(LAC)' in r[4] else r[3]


print(len(rows), dict(Counter(kind(r) for r in rows)))
for r in rows:
    if kind(r) not in ('OK', 'LAC'):
        print('%s | %s | %s | %s' % (r[0], r[2][:50], r[3], r[4][:330]))
