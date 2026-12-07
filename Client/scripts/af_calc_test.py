"""Proba calculului uzurii în modulul AFIX pe fișele convertite: document de probă «afx01» (tip 5101) pentru luna dată, numai calculul
în registrul A (fără înregistrări contabile), comparat pe obiecte cu documentul modulului vechi din aceeași lună.

    python af_calc_test.py 31.01.2026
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
ds = sys.argv[1]
d = datetime.datetime.strptime(ds, '%d.%m.%Y')
nrman = 'TEST-AFIX ' + ds[3:]
con = hdb.dev()
c = chain.session(con)
c.execute("alter session set nls_date_format = 'DD.MM.YYYY'")
c.execute("select cod from tmdb_docs where sysfid = 5101 and nrmanual = :n", n=nrman)
r = c.fetchone()
if r:
    doc = r[0]
    c.execute("update vmdb_docs set datamanual = :d where cod = :c and trunc(datamanual) <> :d", d=d, c=doc)   # afx01 se datează cu prima zi a lunii
    con.commit()
else:
    v = c.var(int)
    c.execute("insert into vmdb_docs (cod, tip, sysfid, datamanual, nrmanual, valuta, isgfc, nrset, codf) values (ID_TMDB_DOCS.nextval, 'F', 5101, :d, :n, 'LEI', 1, 1, 0) "
              "returning cod into :c", d=d, n=nrman, c=v)
    doc = v.getvalue()[0]
    chain.log(c, 'af_calc_test', 'document de probă %s tip 5101 (afx01) din %s, %s' % (doc, ds, nrman))
    con.commit()
print('document de probă:', doc)
c.execute("begin envun4.envsetvalue('UN$NRDOC', :n); envun4.envsetvalue('UN$SYSFID', '5101'); envun4.envsetvalue('UN$DATADOC', :d); "
          "envun4.envsetvalue('UN$DOCNRSET', '1'); afix_ini.load; end;", n=str(doc), d=ds + ' 00:00:00')
c.execute('delete from xnrset')
c.execute('insert into xnrset (id) select 1 from dual union all select 3 from dual')
try:
    c.execute("begin afix_docs.iznos_base(afixi.action.ra1); end;")
    chain.log(c, 'af_calc_test', 'documentul %s: calculul uzurii AFIX (iznos_base, toate)' % doc)
    con.commit()
except Exception as e:  # noqa: BLE001
    print('EROARE:', ' | '.join(str(e).splitlines()[:8])[:1200])
    try:                                           # soldurile pregătite de modul (XSLD): obiectele cu mai multe rânduri pe același identificator
        c.execute("select * from xsld where rownum <= 1")
        print('XSLD:', [x[0] for x in c.description])
        c.execute("select id, count(*), count(distinct sc), round(sum(suma), 2) from xsld group by id")
        print(c.fetchall())
        c.execute("select id, sc, count(*) from xsld group by id, sc having count(*) > 1")
        dup = c.fetchall()
        print('dubluri:', len(dup), dup[:8])
        for i, sc, _ in dup[:3]:
            c.execute("select * from xsld where id = :i and sc = :s", i=i, s=sc)
            for r in c:
                print('   ', r)
    except Exception as e2:  # noqa: BLE001
        print('xsld:', str(e2)[:200])
    con.rollback()
    try:
        c.execute("select * from (select * from afix_err_log order by 1 desc) where rownum <= 3")
        print(c.fetchall())
    except Exception:  # noqa: BLE001
        pass
    sys.exit(1)
c.execute("select nrdoc1, round(suma0, 2), round(suma1, 2), dt, ct, dtcant1 from tmdb_reg_a where nrdoc = :n", n=doc)
new = {r[0]: r for r in c}
import calendar  # noqa: E402
dl = d.replace(day=calendar.monthrange(d.year, d.month)[1])          # documentul modulului vechi poartă ultima zi a lunii
c.execute("select cod from tmdb_docs where sysfid = 5101 and trunc(datamanual) = :d and nvl(nrmanual, '-') not like 'TEST-AFIX%' order by cod", d=dl)
old_docs = [r[0] for r in c]
old = {}
for od in old_docs:
    c.execute("select dtsc, round(sum(suma), 2) from tmdb_5100afx where docid = :n group by dtsc", n=od)
    for sc, s in c:
        old[sc] = old.get(sc, 0) + s
print('modul nou: %d obiecte, %.2f lei; modul vechi (doc %s): %d obiecte, %.2f lei' % (len(new), sum(r[1] for r in new.values()), old_docs, len(old), sum(old.values())))
k = dl.day / 365 * 12
both = [(sc, new[sc][1], old[sc]) for sc in new if sc in old]
dif = [(sc, n, o, round(n * k - o, 2)) for sc, n, o in both if abs(n * k - o) > max(0.02, 0.002 * o)]
print('în ambele: %d; diferă după aducerea la zile (×%.4f): %d' % (len(both), k, len(dif)))
for x in sorted(dif, key=lambda x: -abs(x[3]))[:12]:
    print('    cod %s nou %.2f vechi %.2f diferență %.2f' % x)
only_new = [sc for sc in new if sc not in old]
only_old = [sc for sc in old if sc not in new]
c.execute("select cod, src from (select cod, 0 src from tms_afx) where cod in (%s)" % (','.join(str(int(x)) for x in only_new) or '0'))
carded = {r[0] for r in c}
print('numai în modulul nou: %d (%.2f lei), din care fără fișă veche: %d (%.2f lei)' % (
    len(only_new), sum(new[x][1] for x in only_new), sum(1 for x in only_new if x not in carded), sum(new[x][1] for x in only_new if x not in carded)))
print('numai în modulul vechi: %d (%.2f lei): %s' % (len(only_old), sum(old[x] for x in only_old), only_old[:15]))
c.execute("select dt, ct, count(*), round(sum(suma0), 2) from tmdb_reg_a where nrdoc = :n group by dt, ct order by 4 desc", n=doc)
print('Dt / Ct în registrul nou:', c.fetchall())
c.execute("select count(*) from tmdb_cm where nrdoc = :n", n=doc)
print('înregistrări contabile ale documentului de probă (trebuie 0):', c.fetchone()[0])
