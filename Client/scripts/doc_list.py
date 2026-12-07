"""Documentele / rapoartele / formele aduse din MODEL, cum stau în CLIENT@test: nume (ru|ro), SECTION, DB ID, DocName,
DLL ID, Active / Visible. Numai citire.   python doc_list.py [tip 1|3|4]"""
import sys

import hdb

sys.stdout.reconfigure(encoding='utf-8', errors='replace')
typ = int(sys.argv[1]) if len(sys.argv) > 1 else 1
c = hdb.dev().cursor()
c.execute("""
select level lv, m.obj_id, m.obj_subtype, m.name0, m.name1, m.section,
       (select value from a$adp$v where obj_id = m.obj_id and key = 'DB ID') dbid,
       (select value from a$adp$v where obj_id = m.obj_id and key = 'DOCNAME') docname,
       (select value from a$adp$v where obj_id = m.obj_id and key = 'DLL ID') dll,
       (select value from a$adp$v where obj_id = m.obj_id and key = 'ACTIVE') act,
       (select value from a$adp$v where obj_id = m.obj_id and key = 'VISIBLE') vis,
       (select value from a$adp$v where obj_id = m.obj_id and key = 'DLL FORMNAME') form
from a$adm m
where m.obj_type = :t and m.obj_subtype in (-1, 0)
start with m.obj_id in (select dst_id from H24_ADM_MAP where is_root = '1') and m.obj_type = :t
connect by prior m.obj_id = m.parent_id and m.obj_subtype in (-1, 0)
order siblings by m.nrord, m.obj_id""", t=typ)
for lv, oid, st, n0, n1, sec, dbid, doc, dll, act, vis, form in c:
    print('%s%s | %s | sec=%s db=%s doc=%s dll=%s form=%s act=%s vis=%s' % ('  ' * (lv - 1), n0, n1 or '', sec, dbid, doc, dll, form, act, vis))
