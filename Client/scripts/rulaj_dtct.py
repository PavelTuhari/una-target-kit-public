# -*- coding: utf-8 -*-
"""Analiza rulajelor pe corespondențe Dt / Ct (registrul soldurilor și rulajelor «universal» aplicat pe datele reale):
pentru fiecare pereche de conturi din TMDB_CM (rândul principal, SPTYPE = 0) — numărul de înregistrări, suma, tipurile de
documente care o formează, în contextul planului de conturi TMS_PDC (denumire, tip A / P / AP, cont de bilanț / extrabilanț).
Numai citire, pe copia CLIENT@test (datele copiei = producția din arhivă).

    python rulaj_dtct.py [an_de_la] [an_până_la]      # implicit 2024 2026
Scrie ..\\work\\rulaj\\dtct.tsv, conturi.tsv, docs_dtct.tsv (folosite de make_policy.py)."""
import os
import sys

import hdb

sys.stdout.reconfigure(encoding='utf-8', errors='replace')
y0, y1 = (int(sys.argv[1]) if len(sys.argv) > 1 else 2024), (int(sys.argv[2]) if len(sys.argv) > 2 else 2026)
OUT = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), 'work', 'rulaj')
os.makedirs(OUT, exist_ok=True)
c = hdb.dev().cursor()
d0, d1 = '%d-01-01' % y0, '%d-01-01' % (y1 + 1)

# tipurile de documente: DB ID (SYSFID) -> denumirea din configurație (A$ADM, nod de document)
c.execute("""select to_number(p.value), min(m.name0), min(m.name1) from a$adm m join a$adp$v p on p.obj_id = m.obj_id and p.key = 'DB ID'
 where m.obj_type = 1 and m.obj_subtype = 0 and regexp_like(p.value, '^[0-9]+$') group by to_number(p.value)""")
DOCN = {r[0]: (r[1], r[2]) for r in c}


def w(name, rows):
    with open(os.path.join(OUT, name), 'w', encoding='utf-8') as fh:
        for r in rows:
            fh.write('\t'.join('' if v is None else str(v) for v in r) + '\n')
    print(name, len(rows))


# 1. corespondențele Dt / Ct
c.execute("""select m.dt, m.ct, count(*), round(sum(m.suma), 2), count(distinct m.nrdoc), min(m.data), max(m.data)
 from tmdb_cm m where m.sptype = 0 and m.data >= to_date(:a,'YYYY-MM-DD') and m.data < to_date(:b,'YYYY-MM-DD')
 group by m.dt, m.ct order by 3 desc""", a=d0, b=d1)
w('dtct.tsv', c.fetchall())

# 2. conturile folosite, cu planul de conturi
c.execute("""select p.cont, p.denumirea, p.tip, p.ap, p.bil, p.val,
 (select count(*) from tmdb_cm m where m.sptype = 0 and m.dt = p.cont and m.data >= to_date(:a,'YYYY-MM-DD') and m.data < to_date(:b,'YYYY-MM-DD')) n_dt,
 (select count(*) from tmdb_cm m where m.sptype = 0 and m.ct = p.cont and m.data >= to_date(:a,'YYYY-MM-DD') and m.data < to_date(:b,'YYYY-MM-DD')) n_ct,
 p.sc0tip, p.sc1tip, p.sc2tip
 from tms_pdc p where p.cont > 0 and nvl(p.cont1, 0) = 0 order by p.cont""", a=d0, b=d1)
w('conturi.tsv', c.fetchall())
# subconturile (CONT1 > 0: case, puncte de vânzare, cote TVA …) cu rulajele lor
c.execute("""select p.cont, p.cont1, p.denumirea,
 (select count(*) from tmdb_cm m where m.sptype = 0 and m.dt = p.cont and m.dt1 = p.cont1 and m.data >= to_date(:a,'YYYY-MM-DD') and m.data < to_date(:b,'YYYY-MM-DD')),
 (select count(*) from tmdb_cm m where m.sptype = 0 and m.ct = p.cont and m.ct1 = p.cont1 and m.data >= to_date(:a,'YYYY-MM-DD') and m.data < to_date(:b,'YYYY-MM-DD'))
 from tms_pdc p where p.cont1 > 0 order by p.cont, p.cont1""", a=d0, b=d1)
w('subconturi.tsv', c.fetchall())
# corespondențele pe ani (pentru dinamică)
c.execute("""select to_char(m.data, 'YYYY'), m.dt, m.ct, count(*), round(sum(m.suma), 2)
 from tmdb_cm m where m.sptype = 0 and m.data >= to_date(:a,'YYYY-MM-DD') and m.data < to_date(:b,'YYYY-MM-DD')
 group by to_char(m.data, 'YYYY'), m.dt, m.ct order by 1, 4 desc""", a=d0, b=d1)
w('dtct_an.tsv', c.fetchall())

# 3. tipurile de documente pe corespondențe
c.execute("""select d.sysfid, m.dt, m.ct, count(*), round(sum(m.suma), 2), count(distinct m.nrdoc)
 from tmdb_cm m join tmdb_docs d on d.cod = m.nrdoc
 where m.sptype = 0 and m.data >= to_date(:a,'YYYY-MM-DD') and m.data < to_date(:b,'YYYY-MM-DD')
 group by d.sysfid, m.dt, m.ct order by 1, 4 desc""", a=d0, b=d1)
rows = c.fetchall()
w('docs_dtct.tsv', [(r[0], (DOCN.get(r[0]) or ('', ''))[0], (DOCN.get(r[0]) or ('', ''))[1]) + tuple(r[1:]) for r in rows])

# 4. documentele pe tip (câte, câți autori, perioada)
c.execute("""select d.sysfid, count(*), count(distinct d.userid), min(d.datamanual), max(d.datamanual)
 from tmdb_docs d where d.datamanual >= to_date(:a,'YYYY-MM-DD') and d.datamanual < to_date(:b,'YYYY-MM-DD') group by d.sysfid order by 2 desc""", a=d0, b=d1)
w('docs.tsv', [(r[0], (DOCN.get(r[0]) or ('', ''))[0], (DOCN.get(r[0]) or ('', ''))[1]) + tuple(r[1:]) for r in c.fetchall()])
