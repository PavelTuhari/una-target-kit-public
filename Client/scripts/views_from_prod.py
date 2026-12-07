"""View-urile care lipsesc în CLIENT@test se creează din textul de producție (CLIENT@prod, numai citire).

De ce: impdp 11.2 se oprește pe view-urile care au caracterul chr(0) în text (ORA-39126 / LPX-00216 în PUT_DDLS).
Aici textul se citește din ALL_VIEWS, chr(0) se scoate, view-ul se creează cu CREATE OR REPLACE FORCE VIEW.

    python views_from_prod.py            # creează ce lipsește
    python views_from_prod.py --dry-run  # doar lista
"""
import sys

import hdb

sys.stdout.reconfigure(encoding='utf-8', errors='replace')
dry = '--dry-run' in sys.argv

p, d = hdb.prod(), hdb.dev()
pc, dc = p.cursor(), d.cursor()
dc.execute("select view_name from user_views")
have = {r[0] for r in dc}
pc.execute("select view_name from user_views order by view_name")
todo = [r[0] for r in pc if r[0] not in have]
print('views prod=%d dev=%d missing=%d' % (len(todo) + len(have), len(have), len(todo)))

ok = warn = 0
for v in todo:
    pc.execute("select text from user_views where view_name = :v", v=v)
    text = pc.fetchone()[0]
    nul = text.count('\x00')
    text = text.replace('\x00', '').rstrip().rstrip(';')
    pc.execute("select column_name from user_tab_columns where table_name = :v order by column_id", v=v)
    cols = ', '.join('"%s"' % r[0] for r in pc)
    ddl = 'CREATE OR REPLACE FORCE VIEW "%s"%s AS\n%s' % (v, (' (%s)' % cols) if cols else '', text)
    if dry:
        print('  %s (%d chars%s)' % (v, len(text), ', chr(0) x%d' % nul if nul else ''))
        continue
    try:
        dc.execute(ddl)
        ok += 1
        if nul:
            print('  %s: chr(0) x%d removed' % (v, nul))
    except Exception as e:  # noqa: BLE001
        warn += 1
        print('  %s: %s' % (v, str(e).splitlines()[0]))
if not dry:
    dc.execute("select count(*) from user_views")
    print('created=%d errors=%d views on dev now=%d' % (ok, warn, dc.fetchone()[0]))
