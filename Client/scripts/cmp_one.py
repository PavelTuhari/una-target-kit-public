"""Compară în Python sursa obiectelor PL/SQL (producție CLIENT@prod vs copie), normalizând spațiile de la capăt de rând.
    python cmp_one.py            # toate obiectele care nu sunt în H24_SRC_BAK; arată numai diferențele reale"""
import sys
from collections import Counter, defaultdict

import hdb

sys.stdout.reconfigure(encoding='utf-8', errors='replace')


def load(cur):
    cur.execute("select name, type, line, text from user_source where type in ('PACKAGE','PACKAGE BODY','PROCEDURE','FUNCTION','TYPE BODY') "
                "order by name, type, line")
    d = defaultdict(list)
    for n, t, l, x in cur:
        d[(n, t)].append(x or '')
    return {k: [l.rstrip() for l in ''.join(v).replace('\r', '').split('\n')] for k, v in d.items()}


def norm(lines):
    lines = [l for l in lines]
    while lines and not lines[-1].strip():
        lines.pop()
    return [' '.join(lines[0].split())] + lines[1:] if lines else []


a, b = load(hdb.prod().cursor()), load(hdb.dev().cursor())
c = hdb.dev().cursor()
c.execute("select name, type from H24_SRC_BAK")
upd = set(c.fetchall())
real = []
for k in sorted(a):
    if k in upd:
        continue
    if k not in b:
        real.append((k, 'LIPSEȘTE'))
    elif norm(a[k]) != norm(b[k]):
        na, nb = norm(a[k]), norm(b[k])
        i = next((i for i in range(min(len(na), len(nb))) if na[i] != nb[i]), min(len(na), len(nb)))
        real.append((k, 'rând %d: %r | %r' % (i + 1, na[i][:60] if i < len(na) else '', nb[i][:60] if i < len(nb) else '')))
print('comparate: %d; diferențe reale: %d %s' % (len([k for k in a if k not in upd]), len(real), dict(Counter(k[1] for k, _ in real))))
for k, w in real[:25]:
    print('  %s %s: %s' % (k[1], k[0], w))
