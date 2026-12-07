"""Proba de la un capăt la altul a modulului «Formulare cu regim special» pe CLIENT@test (date de test, fără dubluri):

  1. pachetele de formulare (analitica T / 951) și prețul în documentul de eliberare TEST-FRS-01; diapazoanele refăcute cu pachet;
  2. înregistrările contabile ale documentului de eliberare (acțiunea «FC», textul din configurație);
  3. două documente de vânzare de test (tip 48309) — numărul din diapazon prin frs_num.assign (factură fiscală și aviz), refuzul la a doua cerere;
  4. documentul de casare (37): «Fill_tip_blanka», «Fill_from_vinz» (papers.cassation), «FC» — numerele folosite trec în evidență;
  5. raportul «Отчет по бланкам строгой отчетности» (textul din configurație) — rândurile lui.

    python frs_test.py [pas ...]        # fără argumente — toți pașii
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
c.execute('delete from xnrset')
c.execute('insert into xnrset (id) select 1 from dual union all select 3 from dual')
STEPS = sys.argv[1:] or ['1', '2', '3', '4', '5']
D1, D2, D3 = datetime.datetime(2026, 12, 1), datetime.datetime(2026, 12, 2), datetime.datetime(2026, 12, 3)


def one(sql, **kw):
    c.execute(sql, **kw)
    r = c.fetchone()
    return r[0] if r else None


def act_sql(section_like, action, prop):
    """Textul unei proprietăți SQL a acțiunii din configurație (nodul-copil al documentului)."""
    c.execute("select p.svalue, p.lvalue from a$adp p join a$adm k on k.obj_id = p.obj_id join a$adm d on d.obj_id = k.parent_id "
              "where d.name0 like :s and d.date_final is null and k.name0 = :a and upper(p.name) = upper(:p)", s=section_like, a=action, p=prop)
    sv, lv = c.fetchone()
    return ((sv or '') + (lv.read() if lv is not None else '')).replace('\r', '').strip()


def ctx(doc, sysfid, d):
    c.execute("begin envun4.envsetvalue('UN$NRDOC', :n); envun4.envsetvalue('UN$SYSFID', :s); envun4.envsetvalue('UN$DATADOC', :d); "
              "envun4.envsetvalue('UN$DOCNRSET', '1'); end;", n=str(doc), s=str(sysfid), d=d.strftime('%d.%m.%Y') + ' 00:00:00')


def run(lab, sql, **kw):
    try:
        c.execute(sql, **kw)
        con.commit()
        print('   ', lab, '-> executat')
        return True
    except Exception as e:  # noqa: BLE001
        con.rollback()
        print('   ', lab, '-> EROARE:', ' | '.join(str(e).splitlines()[:4])[:420])
        return False


def new_doc(sysfid, d, nrman, nrset=1):
    doc = one("select cod from tmdb_docs where sysfid = :s and nrmanual = :n", s=sysfid, n=nrman) if nrman else None
    if doc:
        return doc, False
    v = c.var(int)
    c.execute("insert into vmdb_docs (cod, tip, sysfid, datamanual, nrmanual, valuta, isgfc, nrset, codf) values (ID_TMDB_DOCS.nextval, 'F', :s, :d, :n, 'LEI', 1, :r, 0) "
              "returning cod into :c", s=sysfid, d=d, n=nrman, r=nrset, c=v)
    doc = v.getvalue()[0]
    chain.log(c, 'frs_test', 'document de test %s tip %s (%s) din %s' % (doc, sysfid, nrman, d.date()))
    con.commit()
    return doc, True


def entries(doc):
    c.execute("select dt, ct, round(sum(suma), 2), sum(cant), count(*) from tmdb_cm where nrdoc = :n and nvl(dtnrcm, ctnrcm) = 1 and sptype = 0 group by dt, ct order by 1, 2", n=doc)
    return c.fetchall()


mol = one("select min(cod) from tms_univers where tip = 'O' and gr1 = 'R' and codvechi like 'T90%'")
issue = one("select cod from tmdb_docs where sysfid = 36 and nrmanual = 'TEST-FRS-01'")
print('salariat de test:', mol, '| document de eliberare:', issue)

if '1' in STEPS:
    print('== 1. pachete, preț, diapazoane cu pachet')
    pk = {}
    for ser, ro, ru in (('TST', 'TEST Pachet facturi fiscale TST 1000001-1000050', 'TEST Пачка налоговых накладных TST 1000001-1000050'),
                        ('TSA', 'TEST Pachet avize TSA 2000001-2000030', 'TEST Пачка avize TSA 2000001-2000030')):
        cod = one("select cod from tms_univers where tip = 'T' and gr1 = '951' and denumirea = :d", d=ro)
        if not cod:
            v = c.var(int)
            c.execute("insert into tms_univers (cod, tip, gr1, denumirea, namerus, um) values (id_tms_univers.nextval, 'T', '951', :d, :r, 'buc') returning cod into :c", d=ro, r=ru, c=v)
            cod = v.getvalue()[0]
            chain.log(c, 'frs_test', 'pachet de test %s (T / 951): %s' % (cod, ro))
            con.commit()
        pk[ser] = cod
    print('    pachete:', pk)
    ctx(issue, 36, D1)
    for ser, cod in pk.items():
        c.execute("update vmdb_st201d set ctsc = :p, pret = 1, suma = cant where nrdoc = :n and ctstrsc = :s and (ctsc is null or nvl(suma, 0) = 0)", p=cod, n=issue, s=ser)
    con.commit()
    old = dict((r[1], r[0]) for r in c.execute("select id, upper(trim(nr_seria)) from tf_strictpapers where nrdoc = :n", n=issue).fetchall())
    if one("select count(*) from tf_strictpapers where nrdoc = :n and nr_packet is null", n=issue):
        if run('createBlankDiapazon (refacere cu pachet)', "begin ymdel_ba_docs.createBlankDiapazon(:n); end;", n=issue):
            new = dict((r[1], r[0]) for r in c.execute("select id, upper(trim(nr_seria)) from tf_strictpapers where nrdoc = :n", n=issue).fetchall())
            for ser, oid in old.items():      # numerele de test trecute anterior rămân legate de diapazonul refăcut
                if ser in new and new[ser] != oid:
                    c.execute("update tf_strictpapers_d set id_d1 = :a where id_d1 = :b", a=new[ser], b=oid)
            con.commit()
    c.execute("select id, paper_tip, nr_seria, nr_min, nr_max, sc_munc, dep, nr_packet, (select count(*) from tf_strictpapers_d d where d.id_d1 = p.id) from tf_strictpapers p where nrdoc = :n order by id", n=issue)
    print('    diapazoane (id, tip, serie, de la, până la, salariat, secție, pachet, numere în evidență):', c.fetchall())

if '2' in STEPS:
    print('== 2. înregistrările documentului de eliberare (acțiunea FC, SQL1)')
    if entries(issue):
        print('    există deja:', entries(issue))
    else:
        ctx(issue, 36, D1)
        sql = act_sql('(36)%', 'FC', 'SQL1').replace(':Nrdoc', ':nrdoc')
        run('FC SQL1', sql, nrdoc=issue, ini_idb=1)
        print('    înregistrări (Dt, Ct, suma, cantitate, rânduri):', entries(issue))
    c.execute("select dt, dtsc, dtdep, dtsc1, ct, ctsc, ctdep, ctsc1, cant, suma from tmdb_cm where nrdoc = :n and dtnrcm = 1 and sptype = 0 and rownum <= 6", n=issue)
    for r in c.fetchall():
        print('      ', r)

sale = []
if '3' in STEPS or '4' in STEPS:
    for i in (1, 2):
        doc = one("select d.cod from tmdb_docs d join tmdb_docs_add a on a.cod = d.cod where d.sysfid = 48309 and a.txtcomment = :t", t='TEST-FRS vanzare %d' % i)
        if not doc:
            doc, _ = new_doc(48309, D2, None, nrset=3)
            try:
                c.execute("update tmdb_docs_add set txtcomment = :t where cod = :c", t='TEST-FRS vanzare %d' % i, c=doc)
                if c.rowcount == 0:
                    c.execute("insert into tmdb_docs_add (cod, txtcomment) values (:c, :t)", t='TEST-FRS vanzare %d' % i, c=doc)
                con.commit()
            except Exception as e:  # noqa: BLE001
                con.rollback()
                print('    marcaj document:', str(e).splitlines()[0][:150])
        sale.append(doc)
    print('documente de vânzare de test (48309):', sale)

if '3' in STEPS:
    print('== 3. numărul din diapazon în documentul de vânzare (frs_num.assign)')
    for doc, tip, lab in ((sale[0], 1, 'vânzarea 1, factură fiscală'), (sale[0], 1, 'vânzarea 1, a doua cerere (trebuie refuzată)'),
                          (sale[1], 1, 'vânzarea 2, factură fiscală'), (sale[0], 2, 'vânzarea 1, aviz')):
        ctx(doc, 48309, D2)
        run(lab, "begin frs_num.assign(:n, :t); end;", n=doc, t=tip)
    c.execute("select d.cod, d.nrmanual, v.prtva_seria, v.prtva_nr, to_char(v.prtva_data, 'DD.MM.YYYY'), v.prfact_seria, v.prfact_nr from tmdb_docs d join vmdb01m_vinz v on v.cod = d.cod "
              "where d.cod in (:a, :b) order by d.cod", a=sale[0], b=sale[1])
    for r in c.fetchall():
        print('    document, nr., seria FF, nr. FF, data FF, seria aviz, nr. aviz:', r)

if '4' in STEPS:
    print('== 4. casarea (37): numerele folosite la vânzări trec în evidență')
    for doc in sale:                              # casarea ia numai documentele care au înregistrări contabile: o înregistrare de test de 1 leu
        if not entries(doc):
            ctx(doc, 48309, D2)
            run('înregistrare de test 1 leu pe vânzarea %s' % doc, "insert into vmdb_cmi (nrdoc, dt, ct, suma) values (:n, 2211, 6111, 1)", n=doc)
    # diapazoanele create fără setul implicit al utilizatorului (sesiunea de probă) primesc setul 3, ca la utilizatorul Automat
    c.execute("update tf_strictpapers set nrset = 3 where nrdoc = :n and nvl(nrset, 0) = 0", n=issue)
    con.commit()
    cas, fresh = new_doc(37, D3, 'TEST-FRS-CAS-01')
    ctx(cas, 37, D3)
    if fresh:
        run('antetul casării', "insert into vmdb_st201m (nrdoc, ctdep, ctsc1, ctnrdoc, dt) values (:n, :m, 1, 1, 7131)", n=cas, m=mol)
    print('    document de casare:', cas)
    if not one("select count(*) from tf_strictpapers_d where nrdoc = :n", n=cas):
        run('Fill_tip_blanka', act_sql('(37)%', 'Fill_tip_blanka', 'SQL1'), nrdoc=cas, datadoc=D3)
        c.execute("select ct, ctsc, ctdep, ctsc1, cant, i_pretv from vmdb_st201d where nrdoc = :n", n=cas)
        print('    rânduri după Fill_tip_blanka (cont, pachet, secție, salariat, cant, preț):', c.fetchall())
        run('Fill_from_vinz (papers.cassation)', act_sql('(37)%', 'Fill_from_vinz', 'SQL1'), nrdoc=cas)
        c.execute("select ctsc, ctstrsc, ctcant, dtnrdoc, to_char(dtdata, 'DD.MM.YYYY') from vmdb_st201de where nrdoc = :n order by ctcant", n=cas)
        print('    formulare folosite găsite (pachet, serie, număr, document, data):', c.fetchall())
        c.execute("select ct, ctsc, cant, pret, suma from vmdb_st201d where nrdoc = :n", n=cas)
        print('    rânduri după Fill_from_vinz (cont, pachet, cant, preț, suma):', c.fetchall())
        c.execute("update vmdb_st201d set suma = nvl(cant, 0) * nvl(pret, 0) where nrdoc = :n and nvl(suma, 0) = 0", n=cas)
        con.commit()
        # în GROUP BY textul are :nrdoc; clientul pune valoarea în text, de aceea aici se înlocuiește la fel
        run('FC SQL1 (înregistrări)', act_sql('(37)%', 'FC', 'SQL1').replace(':nrdoc', str(cas)))
        run('FC SQL2 (evidența numerelor)', act_sql('(37)%', 'FC', 'SQL2'), nrdoc=cas, datadoc=D3)
    if not entries(cas):
        ctx(cas, 37, D3)
        run('FC SQL1 (înregistrări, după corecția C41)', act_sql('(37)%', 'FC', 'SQL1').replace(':nrdoc', str(cas)))
    print('    înregistrările casării:', entries(cas))
    c.execute("select dt, dtsc, dtdep, dtsc1, ct, ctsc, ctdep, ctsc1, cant, suma from tmdb_cm where nrdoc = :n and sptype = 0 and (dt is not null or ct is not null) and rownum <= 6", n=cas)
    for r in c.fetchall():
        print('      ', r)
    c.execute("begin un$sld.make(pdata => :d, sTableName => 'frs9512', pFilt => 'ACDE1', pcont => '9512'); end;", d=D3)
    c.execute("select sc, dep, sc1, suma, cant from xsld where id = 'frs9512'")
    print('    soldul contului 9512 la 03.12.2026 (pachet, secție, salariat, suma, cantitate):', c.fetchall())
    c.execute("select d.nr_fact, d.tip, d.nrdoc, d.nrdoc_used, to_char(d.data, 'DD.MM.YYYY') from tf_strictpapers_d d join tf_strictpapers p on p.id = d.id_d1 "
              "where p.nrdoc = :n order by d.nr_fact", n=issue)
    print('    evidența numerelor (număr, tip 1 = anulat / 2 = casat, document, document de vânzare, data):', c.fetchall())

if '5' in STEPS:
    print('== 5. raportul pe formulare (textul din configurație)')
    c.execute("select p.svalue, p.lvalue from a$adp p join a$adm a on a.obj_id = p.obj_id where a.section = 'STRICT_PAPP' and a.date_final is null and p.name = 'SQLAllinOne'")
    sv, lv = c.fetchone()
    sql = ((sv or '') + (lv.read() if lv is not None else '')).replace('\r', '')
    h, m, d = c.var(str, 32000), c.var(str, 32000), c.var(str, 32000)
    for rg in (1, 2):
        try:
            c.execute(sql, filt2=1, datastart=datetime.datetime(2026, 12, 1), dataend=datetime.datetime(2026, 12, 31), mfilt1=None, parameter1=None, rg=rg, cb1=0,
                      SQLHeader=h, SQLMaster=m, SQLDetail=d)
            q = m.getvalue()
            c.execute(q)
            cols = [x[0] for x in c.description]
            rows = c.fetchall()
            print('    tip raport %s: %d rânduri; coloane: %s' % (rg, len(rows), cols[:14]))
            for r in rows[:8]:
                print('      ', tuple(str(x)[:26] for x in r[:12]))
        except Exception as e:  # noqa: BLE001
            con.rollback()
            print('    tip raport %s: EROARE' % rg, ' | '.join(str(e).splitlines()[:3])[:400])
