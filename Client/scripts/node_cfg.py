"""Configurația unui nod A$ADM oarecare (cu copiii lui) după OBJ_ID -> ..\\work\\cfg\\n<obj_id>.txt   python node_cfg.py <obj_id> …   (numai citire)"""
import os
import sys

import hdb

sys.stdout.reconfigure(encoding='utf-8', errors='replace')
out = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), 'work', 'cfg')
c = hdb.dev().cursor()
for o in sys.argv[1:]:
    c.execute("select level, obj_id, obj_type, obj_subtype, name0, name1, section from a$adm start with obj_id = :o connect by prior obj_id = parent_id "
              "order siblings by nrord, obj_id", o=int(o))
    nodes = c.fetchall()
    with open(os.path.join(out, 'n%s.txt' % o), 'w', encoding='utf-8') as fh:
        for lv, oid, ot, st, n0, n1, sec in nodes:
            fh.write('\n%s### [%s] type=%s.%s %s | %s (obj %d)\n' % ('  ' * (lv - 1), sec, ot, st, n0, n1 or '', oid))
            c2 = c.connection.cursor()
            c2.execute("select name, nvl(svalue, nvl(to_char(ivalue), bvalue)), lvalue from a$adp where obj_id = :o order by name", o=oid)
            for name, v, lv2 in c2:
                txt = lv2.read() if lv2 is not None else v
                if txt is None or txt == '':
                    continue
                if '\n' in str(txt) or len(str(txt)) > 120:
                    fh.write('%s%s:\n%s\n' % ('  ' * lv, name, '\n'.join('  ' * lv + '    | ' + x for x in str(txt).splitlines())))
                else:
                    fh.write('%s%s = %s\n' % ('  ' * lv, name, txt))
    print(o, len(nodes), 'noduri')
