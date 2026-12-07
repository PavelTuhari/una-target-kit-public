"""Al treilea document de vânzare de test (48309, fără număr) pentru proba acțiunii «Numar din diapazon» din client; arată starea lui.

    python frs_sale3.py            # creează dacă lipsește și arată
"""
import os as _kos, sys as _ksys  # noqa: E401
_ksys.path.insert(0, _kos.path.dirname(_kos.path.abspath(__file__)))
import kitcfg  # noqa: E402,F401
import datetime
import sys

sys.path.insert(0, kitcfg.P('project_root', r'Client\scripts'))
import chain  # noqa: E402
import hdb  # noqa: E402

sys.stdout.reconfigure(encoding='utf-8', errors='replace')
con = hdb.dev()
c = chain.session(con)
T = 'TEST-FRS vanzare 3'
c.execute("select d.cod from tmdb_docs d join tmdb_docs_add a on a.cod = d.cod where d.sysfid = 48309 and a.txtcomment = :t", t=T)
r = c.fetchone()
if r:
    doc = r[0]
else:
    v = c.var(int)
    c.execute("insert into vmdb_docs (cod, tip, sysfid, datamanual, valuta, isgfc, nrset, codf) values (ID_TMDB_DOCS.nextval, 'F', 48309, :d, 'LEI', 1, 3, 0) returning cod into :c",
              d=datetime.datetime(2026, 12, 2), c=v)
    doc = v.getvalue()[0]
    c.execute("update tmdb_docs_add set txtcomment = :t where cod = :c", t=T, c=doc)
    if c.rowcount == 0:
        c.execute("insert into tmdb_docs_add (cod, txtcomment) values (:c, :t)", t=T, c=doc)
    chain.log(c, 'frs_sale3', 'document de vânzare de test %s (48309) fără număr, pentru proba din client' % doc)
    con.commit()
c.execute("select d.cod, d.nrmanual, to_char(d.datamanual, 'DD.MM.YYYY'), d.nrset, d.userid, (select max(z.prtva.seria || ' ' || z.prtva.nr) from tmdb01m_vinz z where z.cod = d.cod) "
          "from tmdb_docs d where d.cod = :c", c=doc)
print('document (cod, nr., data, set, utilizator, factura fiscală):', c.fetchone())
c.execute("select a.obj_id, a.section, a.name0 from a$adm a where a.obj_type = 2 and a.date_final is null and exists (select 1 from a$adp p where p.obj_id = a.obj_id "
          "and p.name in ('SQLFilter', 'DocTypesFilter') and (p.svalue like '%48309%' or p.svalue like '%483%'))")
print('jurnale cu 48309:', c.fetchall()[:8])
