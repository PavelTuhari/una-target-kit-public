"""Constrângerile (P, U, R, C fără NOT NULL generate) din producția CLIENT@prod care lipsesc în copie; cu «apply» — le creează
din DBMS_METADATA al producției (producția se citește numai), cu jurnal.   python fk_cmp.py [apply]"""
import re
import sys
from collections import Counter

import hdb

sys.stdout.reconfigure(encoding='utf-8', errors='replace')
p, d = hdb.prod(), hdb.dev()
pc, dc = p.cursor(), d.cursor()
q = ("select table_name, constraint_name, constraint_type, status from user_constraints where constraint_type in ('P','U','R') "
     "and table_name not like 'BIN$%'")
pc.execute(q)
pr = {(t, n): (ty, st) for t, n, ty, st in pc}
dc.execute(q)
dv = {(t, n) for t, n, ty, st in dc}
dc.execute("select table_name from user_tables")
tabs = {r[0] for r in dc}
miss = sorted(k for k in pr if k not in dv and k[0] in tabs)
print('lipsesc în copie: %d %s' % (len(miss), dict(Counter(pr[k][0] for k in miss))))
for k in miss[:40]:
    print('  ', k, pr[k])
if len(sys.argv) > 1 and sys.argv[1] == 'apply':
    pc.execute("begin dbms_metadata.set_transform_param(dbms_metadata.session_transform,'SQLTERMINATOR',false); "
               "dbms_metadata.set_transform_param(dbms_metadata.session_transform,'SEGMENT_ATTRIBUTES',false); end;")
    ok = bad = 0
    for t, n in sorted(miss, key=lambda k: {'P': 0, 'U': 1, 'R': 2}[pr[k][0]]):
        ty, st = pr[(t, n)]
        try:
            pc.execute("select dbms_metadata.get_ddl(:k, :n) from dual", k='REF_CONSTRAINT' if ty == 'R' else 'CONSTRAINT', n=n)
            ddl = pc.fetchone()[0].read().strip()
            ddl = re.sub(r'"CLIENT"\.', '', ddl)
            if st == 'DISABLED' and 'DISABLE' not in ddl.upper():
                ddl += ' DISABLE'
            dc.execute(ddl)
            ok += 1
        except Exception as e:  # noqa: BLE001
            bad += 1
            print('  !! %s.%s: %s' % (t, n, str(e).splitlines()[0][:160]))
    dc.execute("insert into H24_SETUP_LOG (ts, step, info) values (sysdate, 'fk_cmp', :i)",
               i='constrangeri din productie care lipseau in copie: create %d, erori %d' % (ok, bad))
    d.commit()
    print('create: %d, erori: %d' % (ok, bad))
