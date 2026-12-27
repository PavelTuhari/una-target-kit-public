"""Configurația completă a unui document (nodul + acțiuni + forme de tipar + totaluri) din CLIENT@test -> ..\\work\\cfg\\<db id>.txt
    python doc_cfg.py <DB ID> [<DB ID> ...]      (numai citire)"""
import os
import sys

import hdb

sys.stdout.reconfigure(encoding='utf-8', errors='replace')
out = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), 'work', 'cfg')
os.makedirs(out, exist_ok=True)
c = hdb.dev().cursor()
for dbid in sys.argv[1:]:
    c.execute("select m.obj_id from a$adm m where m.obj_type = 1 and m.obj_subtype = 0 and m.obj_id in (select dst_id from H24_ADM_MAP) "
              "and exists (select 1 from a$adp$v p where p.obj_id = m.obj_id and p.key = 'DB ID' and p.value = :d)", d=dbid)
    r = c.fetchone()
    if not r:
        print('nu există', dbid)
        continue
    c.execute("select level, obj_id, obj_subtype, name0, name1, section from a$adm start with obj_id = :o connect by prior obj_id = parent_id "
              "order siblings by nrord, obj_id", o=r[0])
    nodes = c.fetchall()
    with open(os.path.join(out, dbid + '.txt'), 'w', encoding='utf-8') as fh:
        for lv, oid, st, n0, n1, sec in nodes:
            fh.write('\n%s### [%s] subtype=%s %s | %s (obj %d)\n' % ('  ' * (lv - 1), sec, st, n0, n1 or '', oid))
            c2 = c.connection.cursor()
            c2.execute("select name, vtype, nvl(svalue, nvl(to_char(ivalue), bvalue)), lvalue from a$adp where obj_id = :o order by name", o=oid)
            for name, vt, v, lv2 in c2:
                txt = lv2.read() if lv2 is not None else v
                if txt is None or txt == '':
                    continue
                if '\n' in str(txt) or len(str(txt)) > 120:
                    fh.write('%s%s (%s):\n%s\n' % ('  ' * lv, name, vt, '\n'.join('  ' * lv + '    | ' + x for x in str(txt).splitlines())))
                else:
                    fh.write('%s%s = %s\n' % ('  ' * lv, name, txt))
    print(dbid, len(nodes), 'noduri')
