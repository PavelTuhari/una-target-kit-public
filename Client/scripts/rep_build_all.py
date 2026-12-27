# -*- coding: utf-8 -*-
"""Construiește pe decembrie 2026 toate rapoartele care se deschid (rep_try.tsv, stare OK): perioada → «Построить» → captură
act\\img\\rb_<nr>.jpg; erorile noi din jurnalul clientului -> ..\\work\\rep_build.tsv (nr, nume, stare, erori).

    python rep_build_all.py [nr_de_la] [nr_până_la]"""
import os
import sys
import time

import doc_try
import drv
import rep_build
import una6

sys.stdout.reconfigure(encoding='utf-8', errors='replace')
rows = {}
for l in open(os.path.join(una6.ROOT, 'work', 'rep_try.tsv'), encoding='utf-8'):
    r = l.rstrip('\n').split('\t')
    if len(r) >= 4:
        rows[int(r[0])] = r
a, b = (int(sys.argv[1]) if len(sys.argv) > 1 else 1), (int(sys.argv[2]) if len(sys.argv) > 2 else 10 ** 6)
out = os.path.join(una6.ROOT, 'work', 'rep_build.tsv')
for n in sorted(rows):
    r = rows[n]
    if r[3] != 'OK' or not a <= n <= b:
        continue
    try:
        ok, errs = rep_build.build(n, 'rb_%03d' % n, wait=12)
        st = 'ERR' if errs else ('OK' if ok else 'NOOPEN')
    except Exception as e:  # noqa: BLE001
        st, errs = 'EXC', [str(e)[:300]]
    if not doc_try.alive():
        st = 'CRASH'
    else:
        # un dialog rămas deschis blochează comenzile: Enter / Esc, apoi closeall; dacă tot nu merge — repornire
        if not drv.run('closeall', 15, quiet=True)[0]:
            drv.ui.key(0x0D)
            drv.ui.key(0x1B)
            time.sleep(1)
            if not drv.run('closeall', 15, quiet=True)[0]:
                st += '+BLOCK'
                una6.stop()
                time.sleep(2)
    with open(out, 'a', encoding='utf-8') as fh:
        fh.write('\t'.join([str(n), r[2], st, ' || '.join(errs)]) + '\n')
    print(n, st, flush=True)
print('gata')
