"""Scoate CLOB-urile UN4SYS_DATA (arborii de documente / rapoarte / setări ai modulelor UNA) în fișiere — numai citire.

    python dump_sysdata.py prod CLIENT      -> ..\work\sysdata\prod_CLIENT_<id>_<col>.txt
    python dump_sysdata.py prod MODEL
    python dump_sysdata.py dev CLIENT
"""
import os
import sys

import hdb

where, owner = sys.argv[1], sys.argv[2].upper()
out = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), 'work', 'sysdata')
os.makedirs(out, exist_ok=True)
con = hdb.prod() if where == 'prod' else hdb.dev()
cur = con.cursor()
cur.execute('select id, textlevel, docs, reports, rights, iniobjects, setups from %s.UN4SYS_DATA order by id' % owner)
for rid, name, *lobs in cur:
    for col, lob in zip(('docs', 'reports', 'rights', 'iniobjects', 'setups'), lobs):
        text = lob.read() if lob is not None else ''
        if not text:
            continue
        fn = os.path.join(out, '%s_%s_%s_%s.txt' % (where, owner, rid, col))
        with open(fn, 'w', encoding='utf-8', newline='') as fh:
            fh.write(text)
        print('%s id=%s %s %s: %d chars' % (owner, rid, name, col, len(text)))
