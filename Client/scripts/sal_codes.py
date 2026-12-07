"""Codurile tipurilor de calcul T/SAL din MODEL față de codurile ocupate în CLIENT@test (numai citire)."""
import collections
import sys

import hdb

sys.stdout.reconfigure(encoding='utf-8', errors='replace')
pc, dc = hdb.prod().cursor(), hdb.dev().cursor()
pc.execute("select cod, denumirea, isarhiv from MODEL.TMS_UNIVERS where tip='T' and gr1='SAL'")
src = {r[0]: r for r in pc}
dc.execute('select cod, tip, gr1, denumirea from TMS_UNIVERS where cod in (%s)' % ','.join(str(c) for c in src))
col = dc.fetchall()
print('MODEL T/SAL', len(src), 'active', sum(1 for r in src.values() if r[2] is None), '| coduri ocupate în CLIENT', len(col))
print(collections.Counter((r[1], r[2]) for r in col))
for r in col[:12]:
    print(' ', r, '<->', src[r[0]][1])
dc.execute("select cod, denumirea, namerus, codvechi, isarhiv from TMS_UNIVERS where tip='T' and gr1='SAL' order by cod")
print('--- CLIENT T/SAL')
for r in dc:
    print(' ', r)
