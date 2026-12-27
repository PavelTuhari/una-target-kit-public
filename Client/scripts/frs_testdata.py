"""Date de test pentru modulul «Formulare cu regim special» pe CLIENT@test, pe drumul documentului: un document «(36) Miscarea
Formularelor cu regim special» (eliberarea a două diapazoane — factură fiscală și aviz — unui salariat de test), apoi procedura
acțiunii lui «FC» care creează diapazoanele (ymdel_ba_docs.createBlankDiapazon). Înregistrările contabile ale acțiunii (conturile
extrabilanțiere 9511 / 9512) nu se generează. Probele controalelor: diapazon suprapus, număr în afara diapazonului. Fără dubluri.

    python frs_testdata.py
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
c.execute("alter session set nls_date_format = 'DD.MM.YYYY'")
NRMAN, D = 'TEST-FRS-01', datetime.datetime(2026, 12, 1)
c.execute("select cod from tms_univers where tip = 'O' and gr1 = 'R' and codvechi like 'T90%' order by cod")
sc = c.fetchone()[0]
c.execute("select cod from tmdb_docs where sysfid = 36 and nrmanual = :n", n=NRMAN)
r = c.fetchone()
if r:
    doc = r[0]
    print('documentul există:', doc)
else:
    v = c.var(int)
    c.execute("insert into vmdb_docs (cod, tip, sysfid, datamanual, nrmanual, valuta, isgfc, nrset, codf) values (ID_TMDB_DOCS.nextval, 'F', 36, :d, :n, 'LEI', 1, 1, 0) "
              "returning cod into :c", d=D, n=NRMAN, c=v)
    doc = v.getvalue()[0]
    c.execute("begin envun4.envsetvalue('UN$NRDOC', :n); envun4.envsetvalue('UN$SYSFID', '36'); envun4.envsetvalue('UN$DATADOC', '01.12.2026 00:00:00'); "
              "envun4.envsetvalue('UN$DOCNRSET', '1'); end;", n=str(doc))
    # antetul: tipul operației 1 (prima eliberare), expeditor și destinatar — salariatul de test, secția 1
    c.execute("insert into vmdb_st201m (nrdoc, dtnrdoc, ctdep, dtdep, dtsc1) values (:n, 1, :s, :s, 1)", n=doc, s=sc)
    for tip, ser, a, b in ((1, 'TST', 1000001, 1000050), (2, 'TSA', 2000001, 2000030)):
        c.execute("insert into vmdb_st201d (nrdoc, ct, ctnrdoc, ctstrsc, dtcant1, ctcant1, cant) values (:n, 9511, :t, :s, :a, :b, :q)",
                  n=doc, t=tip, s=ser, a=a, b=b, q=b - a + 1)
    chain.log(c, 'frs_testdata', 'document de test %s tip 36 (%s): eliberarea diapazoanelor TST 1000001-1000050 și TSA 2000001-2000030 salariatului %s' % (doc, NRMAN, sc))
    con.commit()
    print('document nou:', doc)
c.execute("select count(*) from tf_strictpapers where nrdoc = :n", n=doc)
if not c.fetchone()[0]:
    c.execute("begin envun4.envsetvalue('UN$NRDOC', :n); envun4.envsetvalue('UN$SYSFID', '36'); envun4.envsetvalue('UN$DATADOC', '01.12.2026 00:00:00'); end;", n=str(doc))
    try:
        c.execute("begin ymdel_ba_docs.createBlankDiapazon(:n); end;", n=doc)
        chain.log(c, 'frs_testdata', 'documentul %s: diapazoanele create (ymdel_ba_docs.createBlankDiapazon)' % doc)
        con.commit()
    except Exception as e:  # noqa: BLE001
        con.rollback()
        print('createBlankDiapazon: EROARE', ' | '.join(str(e).splitlines()[:4])[:500])
c.execute("select id, paper_tip, nr_seria, nr_min, nr_max, sc_munc, dep, to_char(datastart,'DD.MM.YYYY'), (select count(*) from tf_strictpapers_d d where d.id_d1 = p.id) "
          "from tf_strictpapers p where nrdoc = :n order by id", n=doc)
rng = c.fetchall()
print('diapazoane:', rng)
if rng:
    for lab, sql, kw in (
            ('diapazon suprapus (trebuie refuzat)',
             "insert into vtf_strictpapers (id, nrdoc, userid, paper_tip, nr_seria, nr_min, nr_max, sc_munc, datastart) values (ID_PAPER.nextval, :n, 33, 1, 'TST', 1000040, 1000060, :m, :d)",
             dict(n=doc, m=sc, d=D)),
            ('număr în afara diapazonului (trebuie refuzat)',
             "insert into tf_strictpapers_d (id_d1, nr_fact, data, tip) values (:i, 1000099, :d, 1)", dict(i=rng[0][0], d=D))):
        try:
            c.execute(sql, **kw)
            print(lab, '-> ACCEPTAT')
        except Exception as e:  # noqa: BLE001
            print(lab, '->', str(e).splitlines()[0][:160])
        con.rollback()
    if not rng[0][8]:
        for k in (1, 2, 3):
            c.execute("insert into tf_strictpapers_d (id_d1, nr_fact, data, tip, nrdoc) values (:i, :f, :d, 1, :n)", i=rng[0][0], f=1000000 + k, d=D, n=doc)
        chain.log(c, 'frs_testdata', 'numere folosite de test: TST 1000001-1000003')
        con.commit()
        print('numere folosite de test: 3')
