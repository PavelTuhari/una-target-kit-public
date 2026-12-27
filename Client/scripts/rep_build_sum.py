"""Rezumatul construirii rapoartelor (..\\work\\rep_build.tsv): stări și, pentru erori, prima linie ORA + locul din pachet.
    python rep_build_sum.py"""
import os
import re
import sys
from collections import Counter

sys.stdout.reconfigure(encoding='utf-8', errors='replace')
last = {}
for l in open(os.path.join('..', 'work', 'rep_build.tsv'), encoding='utf-8'):
    r = l.rstrip('\n').split('\t')
    if len(r) >= 3:
        last[int(r[0])] = r + [''] * (4 - len(r))
print(len(last), dict(Counter(r[2] for r in last.values())))
for n in sorted(last):
    r = last[n]
    if r[2] == 'OK':
        continue
    e = r[3]
    ora = re.findall(r'ORA-\d+: [^|]{0,90}', e)
    at = re.findall(r'"CLIENT\.([A-Z0-9_$]+)", line (\d+)', e)
    tail = e[-110:].replace('\n', ' ') if 'SQL text' in e else ''
    print('%3d | %-44s | %s | %s | %s | %s' % (n, r[1][:44], r[2], (ora[0] if ora else e[:90]).strip(), ', '.join('%s:%s' % a for a in at[:3]), tail))
