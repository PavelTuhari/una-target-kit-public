"""Interogare numai-citire pe producția CLIENT@prod (tranzacție read only).  python pq.py "<select …>" """
import sys

import hdb

sys.stdout.reconfigure(encoding='utf-8', errors='replace')
c = hdb.prod().cursor()
c.execute(sys.argv[1])
for r in c:
    print(' | '.join('' if v is None else str(v) for v in r))
