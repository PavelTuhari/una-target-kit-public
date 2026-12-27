r"""Scoate sursa unui obiect PL/SQL într-un fișier: python get_src.py prod|dev OWNER NAME "PACKAGE BODY" -> ..\work\src\<where>_<owner>_<name>_<tip>.sql"""
import os
import sys

import hdb

where, owner, name, typ = sys.argv[1], sys.argv[2].upper(), sys.argv[3], sys.argv[4].upper()
out = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), 'work', 'src')
os.makedirs(out, exist_ok=True)
con = hdb.prod() if where == 'prod' else hdb.dev()
cur = con.cursor()
cur.execute("select text from all_source where owner = :o and name = :n and type = :t order by line", o=owner, n=name, t=typ)
src = ''.join(r[0] for r in cur)
fn = os.path.join(out, '%s_%s_%s_%s.sql' % (where, owner, name.replace('$', 'S'), typ.replace(' ', '_')))
with open(fn, 'w', encoding='utf-8', newline='\n') as fh:
    fh.write(src)
print(fn, len(src), 'chars', src.count('\n'), 'lines')
