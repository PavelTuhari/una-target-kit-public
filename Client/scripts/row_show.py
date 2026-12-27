"""Arată un rând pe verticală (numai coloanele nenule).  python row_show.py "<select …>" """
import sys

import chain
import hdb

sys.stdout.reconfigure(encoding='utf-8', errors='replace')
c = chain.session(hdb.dev())
c.execute(sys.argv[1])
cols = [d[0] for d in c.description]
for r in c:
    print('---')
    for k, v in zip(cols, r):
        if v is not None:
            print('  %-24s %s' % (k, v))
