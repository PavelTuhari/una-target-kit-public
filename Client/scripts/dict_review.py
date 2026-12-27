"""Dicționarele TMS_SYSS (TIP, COD) cerute de obiectele de salarii (coloane cu sufix _<TIP>_<COD>, de ex. CODE_R_507):
există în CLIENT@test? câte valori au față de MODEL@prod? Numai citire.
    python dict_review.py           # listă
"""
import re
import sys
from collections import defaultdict

import hdb

sys.stdout.reconfigure(encoding='utf-8', errors='replace')
PAT = re.compile(r'TSLR|VSLR|SALAR|MDB_SAL|MDB_SLR|MS_MUNC|MDB_MUNC|PONTAJ|TABEL|TIPLIPS|STATR|CONCED|RP_REV5')
pc, dc = hdb.prod().cursor(), hdb.dev().cursor()
dc.execute("select table_name, column_name from user_tab_columns")
need = defaultdict(set)
for t, col in dc:
    if PAT.search(t):
        m = re.search(r'_(S|R|AP|M|F|U)_(\d+)$', col)
        if m:
            need[(m.group(1), int(m.group(2)))].add(t)


def syss(cur, owner):
    cur.execute("select tip, cod, count(*), min(denumirea) from %sTMS_SYSS group by tip, cod" % owner)
    return {(t, c): (n, d) for t, c, n, d in cur if c is not None}


a, b = syss(pc, 'MODEL.'), syss(dc, '')
print('%-8s %-7s %-7s %-40s %s' % ('dict', 'client', 'helios', 'exemplu (MODEL)', 'cerut de'))
miss = []
for k in sorted(need):
    na, nb = a.get(k, (0, ''))[0], b.get(k, (0, ''))[0]
    flag = '' if nb else ('LIPSEȘTE' if na else '(nici în MODEL)')
    if not nb and na:
        miss.append(k)
    print('%-8s %-7s %-7s %-40s %s  %s' % ('%s/%d' % k, nb, na, (a.get(k, (0, ''))[1] or '')[:40], ','.join(sorted(need[k]))[:70], flag))
print('MISS ' + ' '.join('%s/%d' % k for k in miss))
