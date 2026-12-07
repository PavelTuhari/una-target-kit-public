"""Interogare rapidă: python q.py prod|dev "select ..." [max_randuri]  (prod — numai citire; CLOB-urile se scurtează)."""
import sys

import hdb

sys.stdout.reconfigure(encoding='utf-8', errors='replace')
con = hdb.prod() if sys.argv[1] == 'prod' else hdb.dev()
sql = sys.argv[2]
if sys.argv[1] == 'prod' and not sql.lstrip().lower().startswith(('select', 'with')):
    raise SystemExit('prod: numai SELECT')
cur = con.cursor()
cur.execute(sql)
n = int(sys.argv[3]) if len(sys.argv) > 3 else 200
w = int(sys.argv[4]) if len(sys.argv) > 4 else 300
for i, r in enumerate(cur):
    if i >= n:
        print('...')
        break
    print('|'.join('' if v is None else (v.read() if hasattr(v, 'read') else str(v))[:w].replace('\n', '\\n').replace('\r', '') for v in r))
