# -*- coding: utf-8 -*-
"""Probă pentru toate tipurile de documente din lanțul de salarii: se deschide câte un document nou (vezi doc_try.py).
Rezultatul se scrie în ..\\work\\doc_try.tsv (sysfid, jurnal, stare, erori)."""
import os
import sys

import doc_try
import una6

sys.stdout.reconfigure(encoding='utf-8', errors='replace')
CADRE = [12, 15, 16, 13, 17, 14, 19, 18, 30]          # 10 și 11 sunt deja deschise (640490, 640491)
SAL = [335, 312, 302, 310, 399, 305, 306, 311, 307, 308, 303, 314, 315, 304, 345, 354, 356, 334, 344]
only = [int(x) for x in sys.argv[1:]]
res = []
for jr, ids in (('CADRI_DOCS', CADRE), ('SALARY', SAL)):
    for s in ids:
        if only and s not in only:
            continue
        before = len(doc_try.errlog())
        try:
            st = doc_try.try_doc(jr, s)
        except Exception as e:  # noqa: BLE001
            st = 'EXC %s' % e
        errs = [l.split('\t')[-1][:500] for l in doc_try.errlog()[before:] if 'ClientArchive' not in l]
        res.append((s, jr, st, ' || '.join(errs)))
with open(os.path.join(una6.ROOT, 'work', 'doc_try.tsv'), 'a', encoding='utf-8') as fh:
    for r in res:
        fh.write('\t'.join(str(x) for x in r) + '\n')
print('---')
for r in res:
    print(r[0], r[2], r[3][:300])
