"""Pentru obiectele date (sau toate invalidele noi/regresate): ce obiecte MODEL cer ele și lipsesc în CLIENT@test.
Folosește ..\\work\\h24_deps.txt / h24_objects.txt (dicționarul MODEL, luat numai pentru citire).
    python miss_deps.py [NUME...]     ->  rând 1: tabele care lipsesc; rând 2: restul (view-uri, pachete, funcții)"""
import json
import os
import sys
from collections import defaultdict

import hdb

sys.stdout.reconfigure(encoding='utf-8', errors='replace')
WORK = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), 'work')


def read(name):
    with open(os.path.join(WORK, name), encoding='utf-8-sig') as fh:
        return [l.rstrip('\r\n').split('|') for l in fh if '|' in l]


src = defaultdict(set)
for n, t, st in read('h24_objects.txt'):
    src[n].add(t)
deps = defaultdict(set)
for n, t, rn, rt in read('h24_deps.txt'):
    deps[n].add(rn)
c = hdb.dev().cursor()
c.execute("select object_name from user_objects")
have = {r[0] for r in c}
names = [a.upper() for a in sys.argv[1:]]
if not names:
    base = json.load(open(os.path.join(WORK, 'baseline_status.json'), encoding='utf-8'))
    c.execute("select object_type, object_name from user_objects where status = 'INVALID'")
    names = [n for t, n in c if base.get('%s %s' % (t, n)) != 'INVALID']
need, stack = set(), list(names)
seen = set()
while stack:
    n = stack.pop()
    if n in seen:
        continue
    seen.add(n)
    for r in deps.get(n, ()):
        if r not in have and r in src:
            if r not in need:
                print('  %s <- %s %s' % (r, n, sorted(src[r])), file=sys.stderr)
            need.add(r)
            stack.append(r)
print(' '.join(sorted(n for n in need if 'TABLE' in src[n])))
print(' '.join(sorted(n for n in need if 'TABLE' not in src[n])))
