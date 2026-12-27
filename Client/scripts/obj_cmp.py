"""Numărul de obiecte pe tipuri: producție vs copie, și numele care există în producție, dar lipsesc în copie (numai citire).
    python obj_cmp.py"""
import sys
from collections import Counter

import hdb

sys.stdout.reconfigure(encoding='utf-8', errors='replace')
pc, dc = hdb.prod().cursor(), hdb.dev().cursor()
q = "select object_type, object_name from user_objects where object_name not like 'BIN$%' and object_name not like 'SYS_%' and object_type not like '%PARTITION'"
pc.execute(q)
a = set(pc.fetchall())
dc.execute(q)
b = set(dc.fetchall())
miss = sorted(a - b)
ca, cb, cm = Counter(t for t, _ in a), Counter(t for t, _ in b), Counter(t for t, _ in miss)
for t in sorted(ca):
    print('%-20s prod %6d  copie %6d  lipsesc %d' % (t, ca[t], cb[t], cm[t]))
for t, n in miss:
    if t != 'LOB':
        print('   lipsește', t, n)
pc.execute("select count(*) from user_constraints where constraint_type = 'C' and generated = 'USER NAME'")
dc.execute("select count(*) from user_constraints where constraint_type = 'C' and generated = 'USER NAME'")
print('constrângeri CHECK cu nume: prod %s, copie %s' % (pc.fetchone()[0], dc.fetchone()[0]))
