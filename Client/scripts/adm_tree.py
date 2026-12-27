r"""Arborele configuratorului UNA (A$ADM) — numai citire.

    python adm_tree.py prod MODEL 1 2          # tip obiect 1 (documente), adâncime 2
    python adm_tree.py dev CLIENT 3 3 [radacina]   # rapoarte; opțional numai subarborele OBJ_ID dat
Tipuri: 1 documente, 2 jurnale, 3 rapoarte, 4 forme, 5 univers, 6 setări, 7 utilizatori.
"""
import sys
from collections import defaultdict

import hdb

sys.stdout.reconfigure(encoding='utf-8', errors='replace')


def load(cur, owner, typ=None):
    cur.execute('select obj_id, obj_type, obj_subtype, parent_id, link_id, template_id, name0, name1, section, nrord, '
                "to_char(modified,'YYYY-MM-DD') from %s.A$ADM %s order by parent_id, nrord, obj_id"
                % (owner, 'where obj_type = %d' % typ if typ else ''))
    rows = {}
    kids = defaultdict(list)
    for r in cur:
        rows[r[0]] = r
        kids[r[3]].append(r[0])
    return rows, kids


if __name__ == '__main__':
    where, owner, typ, depth = sys.argv[1], sys.argv[2].upper(), int(sys.argv[3]), int(sys.argv[4])
    root = int(sys.argv[5]) if len(sys.argv) > 5 else None
    con = hdb.prod() if where == 'prod' else hdb.dev()
    rows, kids = load(con.cursor(), owner, typ)

    def walk(i, lvl):
        r = rows[i]
        if lvl <= depth:
            print('%s%d [%d:%d] %s | %s | sec=%s link=%s tpl=%s mod=%s kids=%d' % (
                '  ' * lvl, r[0], r[1], r[2], r[6], r[7] if r[7] != r[6] else '', r[8], r[4], r[5], r[10], len(kids.get(i, []))))
        for c in kids.get(i, []):
            walk(c, lvl + 1)
    roots = [root] if root else [i for i, r in rows.items() if r[3] not in rows]
    for i in roots:
        walk(i, 0)
    print('objects=%d roots=%d' % (len(rows), len(roots)))
