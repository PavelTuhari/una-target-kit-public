"""Tipurile de documente ale modulului adus din MODEL: DB ID, denumirile din configurație, numărul de acțiuni și de forme de tipar.
    python doc_names.py  ->  ..\\work\\doc_names.tsv"""
import sys

import hdb

sys.stdout.reconfigure(encoding='utf-8', errors='replace')
c = hdb.dev().cursor()
c.execute("""select (select value from a$adp$v p where p.obj_id = m.obj_id and p.key = 'DB ID') dbid, m.name0, m.name1, m.name2,
 (select count(*) from a$adm a where a.parent_id = m.obj_id and a.obj_subtype = 2 and a.name0 not like '--%') acts,
 (select count(*) from a$adm a where a.parent_id = m.obj_id and a.obj_subtype = 3) prints,
 (select count(*) from tmdb_docs d where d.sysfid = to_number((select value from a$adp$v p where p.obj_id = m.obj_id and p.key = 'DB ID'))) docs
 from a$adm m where m.obj_type = 1 and m.obj_subtype = 0 and m.obj_id in (select dst_id from H24_ADM_MAP) order by 1""")
rows = c.fetchall()
with open(r'..\work\doc_names.tsv', 'w', encoding='utf-8') as fh:
    for r in rows:
        fh.write('\t'.join('' if v is None else str(v) for v in r) + '\n')
        print(' | '.join('' if v is None else str(v) for v in r))
