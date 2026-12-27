# -*- coding: utf-8 -*-
"""Aduce în CLIENT@test view-uri / tabele care lipsesc, din MODEL@prod (numai citire: ALL_VIEWS, ALL_TAB_COLUMNS),
cu închiderea dependențelor: după creare, obiectele pomenite care încă lipsesc se aduc și ele (până la 4 treceri).
Obiectele existente în CLIENT nu se ating. Fiecare obiect — în jurnalul H24_SETUP_LOG.

    python bring_h24.py NUME [NUME …] [--dry]
Tabelele se creează goale, cu aceleași coloane (fără constrângeri); sunt tabele de lucru / temporare ale rapoartelor."""
import re
import sys

import hdb

sys.stdout.reconfigure(encoding='utf-8', errors='replace')
DRY = '--dry' in sys.argv
names = [n.upper() for n in sys.argv[1:] if not n.startswith('--')]
p, d = hdb.prod().cursor(), hdb.dev()
dc = d.cursor()


def exists(n):
    dc.execute("select count(*) from user_objects where object_name = :n", n=n)
    return dc.fetchone()[0] > 0


def h24(n):
    p.execute("select object_type from all_objects where owner = 'MODEL' and object_name = :n and object_type in ('VIEW','TABLE')", n=n)
    r = p.fetchone()
    return r[0] if r else None


def refs(text):
    words = set(re.findall(r'\b([A-Za-z][A-Za-z0-9_$#]{3,})\b', re.sub(r"'(?:[^']|'')*'", ' ', text)))
    return {w.upper() for w in words}


def table_ddl(n):
    p.execute("""select column_name, data_type, data_length, data_precision, data_scale, char_used from all_tab_columns
                 where owner = 'MODEL' and table_name = :n order by column_id""", n=n)
    cols = []
    for c, t, ln, pr, sc, cu in p:
        if t in ('VARCHAR2', 'NVARCHAR2', 'CHAR', 'RAW'):
            t = '%s(%d%s)' % (t, ln, ' CHAR' if cu == 'C' else '')
        elif t == 'NUMBER' and pr is not None:
            t = 'NUMBER(%d,%d)' % (pr, sc or 0)
        cols.append('"%s" %s' % (c, t))
    p.execute("select temporary, duration from all_tables where owner = 'MODEL' and table_name = :n", n=n)
    tmp, dur = p.fetchone()
    if tmp == 'Y':
        return 'create global temporary table %s (%s) on commit %s rows' % (n, ', '.join(cols), 'preserve' if dur == 'SYS$SESSION' else 'delete')
    return 'create table %s (%s)' % (n, ', '.join(cols))


done, todo = [], list(names)
for _ in range(4):
    nxt = []
    for n in todo:
        if exists(n) or n in done:
            continue
        t = h24(n)
        if not t:
            continue
        if t == 'VIEW':
            p.execute("select text from all_views where owner = 'MODEL' and view_name = :n", n=n)
            text = p.fetchone()[0]
            ddl = 'create or replace force view %s as %s' % (n, text)
            nxt += [w for w in refs(text) if w not in done]
        else:
            ddl = table_ddl(n)
        print(('PLAN ' if DRY else '') + t, n)
        if not DRY:
            dc.execute(ddl)
            dc.execute("insert into H24_SETUP_LOG (ts, step, info) values (sysdate, 'bring_h24', :i)", i='%s %s din MODEL (ALL_VIEWS / ALL_TAB_COLUMNS, numai citire)' % (t, n))
        done.append(n)
    todo = [w for w in nxt if not exists(w)]
    if not todo:
        break
if not DRY:
    d.commit()
    for n in done:
        try:
            dc.execute('alter view %s compile' % n) if h24(n) == 'VIEW' else None
        except Exception:  # noqa: BLE001
            pass
    dc.execute("select object_name, status from user_objects where object_name in (%s)" % ','.join("'%s'" % n for n in done or ['-']))
    print(dc.fetchall())
print('obiecte:', len(done))
