"""Calea în arborele A$ADM (până la rădăcină) și proprietățile de vizibilitate / acces pentru rapoartele din rep_try.tsv
care nu s-au deschis; pentru comparație — și pentru câteva deschise.   python rep_paths.py"""
import os
import sys

import hdb

sys.stdout.reconfigure(encoding='utf-8', errors='replace')
c = hdb.dev().cursor()
rows = [l.rstrip('\n').split('\t') for l in open(os.path.join('..', 'work', 'rep_try.tsv'), encoding='utf-8') if l.strip()]
seen = {}
for r in rows:
    seen[r[1]] = r
for sec, r in list(seen.items()):
    c.execute("select obj_id, obj_type, obj_subtype from a$adm where section = :s", s=sec)
    ids = c.fetchall()
    for oid, ot, st in ids:
        c.execute("select level, obj_id, obj_type, obj_subtype, substr(name0, 1, 40), (select listagg(key || '=' || nvl(svalue, to_char(ivalue)), '; ') within group (order by key) "
                  "from a$adp p where p.obj_id = m.obj_id and (upper(key) like '%VISIB%' or upper(key) like '%ACTIV%' or upper(key) like '%LAC%' or upper(key) like '%ACCES%' "
                  "or upper(key) like '%RIGHT%' or upper(key) like '%ROLE%' or upper(key) like '%USER%')) from a$adm m start with obj_id = :o connect by obj_id = prior parent_id", o=oid)
        path = c.fetchall()
        print('%s %s  [%s]' % (r[3], r[2][:45], ' > '.join('%s:%s.%s %s%s' % (p[1], p[2], p[3], p[4], (' {' + p[5] + '}') if p[5] else '') for p in reversed(path))))
