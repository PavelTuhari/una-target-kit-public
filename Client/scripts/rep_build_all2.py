# -*- coding: utf-8 -*-
"""Proba completă a rapoartelor modulului (regulile AGENTS.md §6): interfața în română, luna de probă decembrie 2026,
rapoartele cu scheme salvate (A$LOB, LOB_TYPE 5) — pe cel puțin 5 scheme (toate dacă sunt mai puține), celelalte — o dată;
rezultatul se salvează în .xlsx (work\\rep_xls) pentru cartea Excel, captura în act\\img\\rs_<nr>[_<k>].jpg.
Rapoartele dezactivate în arbore (Active = 0, de ex. raportul universal vechi) se sar.

    python rep_build_all2.py [nr_de_la] [nr_până_la]   ->  ..\\work\\rep_export.tsv (adaugă)"""
import os
import sys
import time

import doc_try
import drv
import hdb
import rep_build
import una6

sys.stdout.reconfigure(encoding='utf-8', errors='replace')
ROOT = una6.ROOT
OUT = os.path.join(ROOT, 'work', 'rep_export.tsv')
SKIP = {7}                                      # «07 Calcularile pe centru de cost» — raport universal vechi, dezactivat (decizia proprietarului)
PREF = {'01R_SLR_RG13': ['Evidenta manuala', 'Salariu Achitat /Luna/Functie', 'Свод начислений и удержаний с остатками',
                         'Сводный листок по начислениям', 'Анализ 531 по аналитикам']}

rows = {}
for l in open(os.path.join(ROOT, 'work', 'rep_try.tsv'), encoding='utf-8'):
    r = l.rstrip('\n').split('\t')
    if len(r) >= 4:
        rows[int(r[0])] = r
c = hdb.dev().cursor()
c.execute("""select a.section, l.lob_name from a$lob l join a$adm a on a.obj_id = l.obj_id where l.lob_type = 5 order by a.section, l.time_stamp desc""")
SCH = {}
for sec, nm in c:
    SCH.setdefault(sec, []).append(nm)
a, b = (int(sys.argv[1]) if len(sys.argv) > 1 else 1), (int(sys.argv[2]) if len(sys.argv) > 2 else 10 ** 6)
una6.ensure_ro()


def one(n, r, sch, k):
    name = 'rs_%03d' % n + ('_%d' % k if sch else '')
    try:
        ok, errs = rep_build.build(n, name, wait=15, sch=sch)
        last = getattr(rep_build.build, 'last', {})
        st = 'ERR' if errs else ('OK' if last.get('result') else 'FARA_REZULTAT')
        xl = last.get('xlsx', '')
    except Exception as e:  # noqa: BLE001
        st, errs, xl = 'EXC', [str(e)[:300]], ''
    if not doc_try.alive():
        st = 'CRASH'
        una6.start()
    elif not drv.run('closeall', 15, quiet=True)[0]:
        drv.ui.key(0x0D)
        drv.ui.key(0x1B)
        time.sleep(1)
        if not drv.run('closeall', 15, quiet=True)[0]:
            st += '+BLOCK'
            una6.stop()
            time.sleep(2)
            una6.start()
    with open(OUT, 'a', encoding='utf-8') as fh:
        fh.write('\t'.join([str(n), r[2], sch or '', '01.12.2026–31.12.2026', st + (': ' + ' || '.join(errs)[:400] if errs else ''), xl, name]) + '\n')
    print(n, k, st, xl, flush=True)


for n in sorted(rows):
    r = rows[n]
    if r[3] != 'OK' or n in SKIP or not a <= n <= b:
        continue
    lst = SCH.get(r[1], [])
    if lst:
        pref = [s for s in PREF.get(r[1], []) if s in lst]
        pick = (pref + [s for s in lst if s not in pref])[:5]
        for k, s in enumerate(pick, 1):
            one(n, r, s, k)
    else:
        one(n, r, None, 0)
print('gata')
