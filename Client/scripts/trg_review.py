"""Triggerele de pe tabelele / view-urile de salarii din CLIENT@test față de MODEL (h24_triggers.txt). Numai citire.
    python trg_review.py            # rezumat + listele: de adus din MODEL / numai în CLIENT / invalide active"""
import os
import re
import sys
from collections import defaultdict

import hdb

sys.stdout.reconfigure(encoding='utf-8', errors='replace')
WORK = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), 'work')
PAT = re.compile(r'^V?TSLR|^VSLR|SALAR|^V?MDB_SAL|^TMDB_SAL|^V?MDB_SLR|^TMDB_SLR|^V?MS_MUNC|^TMS_MUNC|^V?MDB_MUNC|PONTAJ|TABEL|^VMS_TIPLIPS|^TMS_TIPLIPS')
src = defaultdict(dict)
with open(os.path.join(WORK, 'h24_triggers.txt'), encoding='utf-8-sig') as fh:
    for l in fh:
        p = l.rstrip('\r\n').split('|')
        if len(p) == 4 and PAT.search(p[1]):
            src[p[1]][p[0]] = p[3]
c = hdb.dev().cursor()
c.execute("select t.table_name, t.trigger_name, t.status, o.status from user_triggers t join user_objects o "
          "on o.object_name = t.trigger_name and o.object_type = 'TRIGGER' where t.base_object_type in ('TABLE','VIEW')")
dst = defaultdict(dict)
for tab, trg, st, val in c:
    if PAT.search(tab):
        dst[tab][trg] = (st, val)
c.execute("select object_name from user_objects where object_type in ('TABLE','VIEW')")
objs = {r[0] for r in c}
c.execute("select trigger_name from user_triggers")
alltrg = {r[0] for r in c}
bring, only, bad = [], [], []
for tab in sorted(set(src) | set(dst)):
    if tab not in objs:
        continue
    for t, st in sorted(src.get(tab, {}).items()):
        if t not in dst.get(tab, {}) and st == 'ENABLED' and t not in alltrg:
            bring.append((tab, t))
    for t, (st, val) in sorted(dst.get(tab, {}).items()):
        if t not in src.get(tab, {}):
            only.append((tab, t, st, val))
        if st == 'ENABLED' and val == 'INVALID':
            bad.append((tab, t))
print('de adus din MODEL (active acolo, lipsesc aici): %d' % len(bring))
for x in bring:
    print('  %s.%s' % x)
print('numai în CLIENT: %d' % len(only))
for x in only:
    print('  %s.%s %s %s' % x)
print('ACTIVE și INVALIDE (blochează DML): %d' % len(bad))
for x in bad:
    print('  %s.%s' % x)
print('BRING ' + ' '.join(t for _, t in bring))
# toate triggerele active din MODEL de pe obiectele de salarii care există aici (pentru aliniere la aceeași versiune)
print('ALL ' + ' '.join(sorted({t for tab in src if tab in objs for t, st in src[tab].items() if st == 'ENABLED'})))
