# -*- coding: utf-8 -*-
"""Probă pentru rapoartele aduse din MODEL: fiecare raport (nod 3:0) se deschide cu comanda «report:<secțiune>»
în clientul UNA v6; se notează starea, erorile noi din jurnalul clientului și se face o captură act\\img\\rep_<n>.jpg.
Rezultat: ..\\work\\rep_try.tsv (nr, secțiune, nume, stare, erori).   python rep_try_all.py [nr_de_la]"""
import os
import sys
import time

import doc_try
import drv
import hdb
import una6

sys.stdout.reconfigure(encoding='utf-8', errors='replace')
c = hdb.dev().cursor()
c.execute("""select m.section, m.name0, nvl(m.name1, m.name0) from a$adm m where m.obj_type = 3 and m.obj_subtype = 0
 and m.obj_id in (select dst_id from H24_ADM_MAP) and m.name0 not like '---%'
 and not exists (select 1 from a$adp$v p where p.obj_id = m.obj_id and p.key in ('ACTIVE','VISIBLE') and p.value = 'false')
 start with m.obj_id in (select dst_id from H24_ADM_MAP where is_root = '1') connect by prior m.obj_id = m.parent_id
 order siblings by m.nrord, m.obj_id""")
reps = c.fetchall()
start = int(sys.argv[1]) if len(sys.argv) > 1 else 1
out = os.path.join(una6.ROOT, 'work', 'rep_try.tsv')
for i, (sec, n0, n1) in enumerate(reps, 1):
    if i < start:
        continue
    doc_try.ensure()
    before = len(doc_try.errlog())
    drv.run('closeall', 30, quiet=True)
    ok, log = drv.run('report:' + sec, 60, quiet=True)
    time.sleep(2)
    alive = doc_try.alive()
    st = 'OK' if ok and alive else ('CRASH' if not alive else ('FAIL' if 'DONE FAIL' in log else 'BLOCKED'))
    if alive:
        try:
            drv.snap('rep_%03d' % i, 1, front=False)
        except Exception:  # noqa: BLE001
            pass
    if st == 'BLOCKED':
        drv.ui.key(0x0D)
        drv.ui.key(0x1B)
        time.sleep(1)
        if not drv.run('closeall', 20, quiet=True)[0]:
            una6.stop()
    errs = [l.split('\t')[-1][:300] for l in doc_try.errlog()[before:] if 'ClientArchive' not in l]
    errs += [l[13:200] for l in log.splitlines() if ' ERROR ' in l and 'DBLOG' not in l]
    with open(out, 'a', encoding='utf-8') as fh:
        fh.write('\t'.join([str(i), sec, n1 or n0, st, ' || '.join(errs)]) + '\n')
print('gata', len(reps))
