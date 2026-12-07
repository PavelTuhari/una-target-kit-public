# -*- coding: utf-8 -*-
"""Pune fișierele .md generate de make_policy.py în configurația copiei CLIENT@test, în nodurile la care se referă:
A$LOB, LOB_TYPE = 20 («documentație md», tip nefolosit de client), USER_ID = 0, LOB_NAME = «md:<cale relativă>».
    - nodul COMPANY: afacerea clientului, politica contabilă, analiza rulajelor Dt / Ct;
    - nodurile documentelor «Alte operații» (DB ID 48110, 45733, 481111): colecția alte_operatii/*;
    - nodul fiecărui tip de document (după DB ID): fișa lui documente/doc_<DB ID>_*.md.
Rândul existent se actualizează (nu se șterge nimic); fiecare scriere — în jurnalul H24_SETUP_LOG. Numai pe testdb.

    python cfg_docs.py [--dry]      |  python cfg_docs.py list"""
import glob
import os
import sys

import hdb

sys.stdout.reconfigure(encoding='utf-8', errors='replace')
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
POL = os.path.join(ROOT, 'politica')
LT = 20
DRY = '--dry' in sys.argv
con = hdb.dev()
c = con.cursor()

if sys.argv[1:2] == ['list']:
    c.execute("""select a.obj_id, a.section, a.name0, count(*), round(sum(dbms_lob.getlength(l.lob_value)) / 1024) from a$lob l join a$adm a on a.obj_id = l.obj_id
     where l.lob_type = :t group by a.obj_id, a.section, a.name0 order by 1""", t=LT)
    for r in c:
        print(r)
    sys.exit()


def nodes_dbid(dbid):
    c.execute("select p.obj_id from a$adp$v p join a$adm a on a.obj_id = p.obj_id where p.key = 'DB ID' and p.value = :v and a.obj_type = 1 and a.obj_subtype = 0", v=str(dbid))
    return [r[0] for r in c]


c.execute("select obj_id from a$adm where section = 'COMPANY'")
COMPANY = c.fetchone()[0]
plan = []                                     # (obj_id, cale relativă)
for f in glob.glob(os.path.join(POL, '*.md')):
    plan.append((COMPANY, os.path.relpath(f, POL)))
for dbid in ('48110', '45733', '481111'):
    for o in nodes_dbid(dbid):
        for f in glob.glob(os.path.join(POL, 'alte_operatii', '*.md')):
            plan.append((o, os.path.relpath(f, POL)))
for f in glob.glob(os.path.join(POL, 'documente', 'doc_*_RO.md')):
    dbid = os.path.basename(f).split('_')[1]
    for o in nodes_dbid(dbid):
        for L in ('RO', 'RU', 'EN'):
            plan.append((o, os.path.relpath(f[:-5] + L + '.md', POL)))

n_ins = n_upd = 0
for o, rel in plan:
    name = 'md:' + rel.replace('\\', '/')
    data = open(os.path.join(POL, rel), 'rb').read()
    if DRY:
        continue
    c.execute("select count(*) from a$lob where obj_id = :o and user_id = 0 and lob_type = :t and lob_name = :n", o=o, t=LT, n=name)
    if c.fetchone()[0]:
        c.execute("update a$lob set lob_value = :v, time_stamp = sysdate where obj_id = :o and user_id = 0 and lob_type = :t and lob_name = :n", v=data, o=o, t=LT, n=name)
        n_upd += 1
    else:
        c.execute("insert into a$lob (obj_id, user_id, lob_type, lob_name, lob_value, time_stamp) values (:o, 0, :t, :n, :v, sysdate)", o=o, t=LT, n=name, v=data)
        n_ins += 1
if not DRY:
    c.execute("insert into H24_SETUP_LOG (ts, step, info) values (sysdate, 'cfg_docs', :i)",
              i='A$LOB tip %d: %d noi, %d actualizate, %d noduri' % (LT, n_ins, n_upd, len({p[0] for p in plan})))
    con.commit()
print('plan %d fișiere în %d noduri; noi %d, actualizate %d%s' % (len(plan), len({p[0] for p in plan}), n_ins, n_upd, ' (dry)' if DRY else ''))
