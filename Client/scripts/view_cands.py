"""View-urile comune (MODEL@prod — CLIENT@test) de salarii / pontaj la care lista de coloane diferă. Numai citire.
Scrie numele pe un rând (pentru upd_src.py fetch) și arată coloanele care lipsesc."""
import re
import sys
from collections import defaultdict

import hdb

sys.stdout.reconfigure(encoding='utf-8', errors='replace')
PAT = re.compile(sys.argv[1] if len(sys.argv) > 1 else
                 r'^VSLR|^VMDB_SAL|^VMDB_SLR|^VMS_MUNC|^VMDB_CST3|^VUN9ACONTR|^VMDB_MUNC|^VMS_TABEL|^YVMDB_SAL|^VM1_SALAR')
pc, dc = hdb.prod().cursor(), hdb.dev().cursor()
pc.execute("select table_name, column_name from all_tab_columns where owner = 'MODEL' and table_name in "
           "(select view_name from all_views where owner = 'MODEL')")
a = defaultdict(set)
for t, c in pc:
    if PAT.search(t):
        a[t].add(c)
dc.execute("select table_name, column_name from user_tab_columns where table_name in (select view_name from user_views)")
b = defaultdict(set)
for t, c in dc:
    if PAT.search(t):
        b[t].add(c)
names = []
for v in sorted(set(a) & set(b)):
    add, lost = sorted(a[v] - b[v]), sorted(b[v] - a[v])
    if add or lost:
        names.append(v)
        print('%-32s +%s  -%s' % (v, ','.join(add)[:120], ','.join(lost)[:80]), file=sys.stderr)
print(' '.join(names))
