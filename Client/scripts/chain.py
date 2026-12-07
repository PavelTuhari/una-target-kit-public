r"""Lanțul de salarii pentru decembrie 2026 pe salariații de test, în copia CLIENT@test.

Datele se încarcă prin baza de date (regula proiectului: în UNA numai vizualizare și capturi), dar exact pe drumul
documentelor: aceleași view-uri cu triggere INSTEAD OF și aceleași proceduri pe care le cheamă acțiunile documentelor,
într-o sesiune inițializată ca a clientului (param_userid, Sl_Ini.LoadParameters, UN$NRDOC / UN$SYSFID / UN$DATADOC).

    python chain.py settings     # parametrii secțiunii SLR ceruți de documente (tipurile de documente)
    python chain.py hire         # documentul 640490 «02-Ordin de angajare»: 5 salariați de test
    python chain.py show         # starea datelor de test
"""
import datetime as dt
import sys

import hdb
import sal_setup

sys.stdout.reconfigure(encoding='utf-8', errors='replace')
D = dt.datetime
DOC = {'hire': 640490, 'tabel': 640491, 'calc': 640501, 'ret': 640507, 'sf': 640509, 'plata': 640510, 'lista': 640511}
SYSFID = {'hire': 11, 'tabel': 10, 'calc': 335, 'ret': 306, 'sf': 307, 'plata': 308, 'lista': 303}
# cont de cheltuieli după secție (ca în înregistrările de azi ale CLIENT: 7139 administrație, 7128 comerț)
DT_ACC = {1: 7139, 2: 7128, 3: 7128}
SCUT = {'T9001': 'P', 'T9002': 'P', 'T9003': 'P', 'T9004': None, 'T9005': 'P'}     # scutirea personală; T9004 — fără cerere


def session(con, key=None):
    """Sesiune ca a clientului UNA; key — documentul curent."""
    c = con.cursor()
    c.execute("select u.obj_id, (select value from a$adp$v where obj_id = u.obj_id and key = 'ID') from a$adm u where u.obj_type = 7 and u.obj_subtype = 0 "
              "and exists (select 1 from a$adp p where p.obj_id = u.obj_id and p.key = 'USERNAME' and upper(p.svalue) = 'AUTOMAT')")
    oid, uid = c.fetchone()
    c.execute("begin envun4.envsetvalue('param_userid', :u); envun4.envsetvalue('param_username', 'Automat'); "
              "envun4.envsetvalue('A$UTIL.USER.OBJ_ID', :o); end;", u=str(uid), o=str(oid))
    for p in ('Pk_Utils.LoadParameters', 'Un$xparamsintrepr.LoadParameters', 'Sl_Ini.LoadParameters'):
        try:
            c.execute('begin %s; end;' % p)
        except Exception as e:  # noqa: BLE001
            print('  (%s: %s)' % (p, str(e).splitlines()[0][:120]))
    c.execute("begin dbms_application_info.set_module('H24_SALARY', 'SYS_IMPORT_TESTDATA'); end;")
    if key:
        c.execute("select to_char(datamanual, 'DD.MM.YYYY'), nvl(nrset, 0) from tmdb_docs where cod = :c", c=DOC[key])
        d, ns = c.fetchone()
        c.execute("begin envun4.envsetvalue('UN$NRDOC', :n); envun4.envsetvalue('UN$SYSFID', :s); envun4.envsetvalue('UN$DATADOC', :d); "
                  "envun4.envsetvalue('UN$DOCNRSET', :r); end;", n=str(DOC[key]), s=str(SYSFID[key]), d=d, r=str(ns))
    return c


def log(c, step, info):
    c.execute("insert into H24_SETUP_LOG (ts, step, info) values (sysdate, :s, :i)", s='chain.' + step, i=info[:3900])


def settings(con):
    import subprocess
    for k, v in (('SYSFID_UVOLEN', '17'), ('SYSFID_ANGAJAT', '11'), ('SYSFID_START_CONTRACT', '11'), ('SYSFID_CONCEDIU', '310'),
                 ('SYSFID_BULETIN', '399,309'), ('SYSFID_REV', '344'), ('TP_USED', '1')):
        subprocess.run([sys.executable, 'setprop.py', 'SLR', k, v])


def emps(c):
    c.execute("select codvechi, cod from TMS_UNIVERS where tip = 'O' and gr1 = 'R' and codvechi like 'T90%' order by 1")
    return dict(c.fetchall())


def hire(con):
    c = session(con, 'hire')
    cod = emps(c)
    n = 0
    for ro, ru, tab, sal, func, sec in sal_setup.EMP:
        c.execute("select count(*) from tslrprm_calcd where sc_munc = :s", s=cod[tab])
        if c.fetchone()[0]:
            print('  %s este deja angajat' % tab)
            continue
        zaiav = D(2026, 11, 2) if SCUT[tab] else None
        c.execute("""
insert into VSLRPRM_DOCS (sc_munc, shtat_id, datastart, dataend, data_spec, val_nacisl, calc_saltar, calc_tip_r_61, regim_r_18, condalim_r_19,
   kadr_ketegor_r_501, kadr_doljn_r_502, dt, dep_sectia, tip_angaj_r_1101, nrdoc_docum, baza_angaj, nrmanual_in, datamanual_in, nrset,
   data_zaiav, tip_scutiri)
values (:sc, 0, :ds, date'3000-12-31', :ds, 'LEI', :sal, 1, 1, 2, :cat, :fn,
   un$cm(null, :acc, 0, null, null, null, null, null, null, null, un$suma(null, null, null, null)), :sec, 1, :doc, :ba, :nm, :ds, 3, :dz, :ts)""",
                  sc=cod[tab], ds=D(2026, 11, 2), sal=sal, cat=1 if func in (15, 22, 24) else 2, fn=func, acc=DT_ACC[sec], sec=sec,
                  doc=DOC['hire'], ba='CIM-%s' % tab, nm='A-%s' % tab[1:], dz=zaiav, ts=SCUT[tab])
        log(c, 'hire', 'angajat %s (cod %s): salariu %s, secția %s, funcția R/502=%s, scutire %s' % (tab, cod[tab], sal, sec, func, SCUT[tab]))
        n += 1
    con.commit()
    print('angajați: +%d' % n)


def newdoc(con, sysfid, date='31.12.2026', tip=None):
    """Antet de document nou, cu aceeași instrucțiune ca a clientului (INSERT INTO vmdb_docs …). Întoarce codul."""
    c = session(con)
    cod = c.var(int)
    c.execute("insert into vmdb_docs (cod, tip, sysfid, datamanual, valuta, isgfc, nrset, codf) values (ID_TMDB_DOCS.nextval, :t, :s, "
              "to_date(:d, 'DD.MM.YYYY'), 'LEI', 1, 3, 0) returning cod into :c", t=tip, s=sysfid, d=date, c=cod)
    n = cod.getvalue()[0]
    log(c, 'newdoc', 'document nou %s tip %s din %s' % (n, sysfid, date))
    con.commit()
    print('document %s tip %s' % (n, sysfid))
    return n


def tabel(con, docs):
    """Tabelul de pontaj pe secții: docs = [(cod document, secție), …]. Antetul (secția, perioada) ca în formă, apoi acțiunea
    «Completarea automata a angajatilor» = Un$salp.TabelFill. Pentru T9005 — 2 zile de concediu din cont propriu (14–15.12)."""
    for doc, sec in docs:
        DOC['tabel'] = doc
        c = session(con, 'tabel')
        c.execute("select count(*) from VMDB_SALPONTAJ where nrdoc = :d", d=doc)
        if c.fetchone()[0] == 0:
            c.execute("insert into VMDB_SALPONTAJ (nrdoc, datastart, dataend) values (:d, date'2026-12-01', date'2026-12-31')", d=doc)
        c.execute("update VMDB_SALPONTAJ set sectia = :s, datastart = date'2026-12-01', dataend = date'2026-12-31' where nrdoc = :d", s=sec, d=doc)
        c.execute("begin Un$salp.TabelFill(:d); end;", d=doc)
        c.execute("select count(*) from TMDB_SALPONTAJM where nrdoc = :d", d=doc)
        n = c.fetchone()[0]
        c.execute("update TMDB_SALPONTAJD2 d set tipcant_um_r_205 = 'CD', cant = null where nrdoc = :d and data in (date'2026-12-14', date'2026-12-15') "
                  "and nrdoc1 in (select nrdoc1 from TMDB_SALPONTAJM m where m.nrdoc = d.nrdoc and m.sc_salar = "
                  "(select cod from TMS_UNIVERS where codvechi = 'T9005' and tip = 'O' and gr1 = 'R'))", d=doc)
        log(c, 'tabel', 'tabel %s, secția %s: %d salariați; T9005: %d zile CD' % (doc, sec, n, c.rowcount))
        con.commit()
        print('tabel %s secția %s: %d salariați' % (doc, sec, n))


def show(con):
    c = session(con)
    for t, sql in (
        ('CALCD', "select sc_munc, to_char(datastart,'DD.MM.YYYY'), calc_saltar, calc_tip_r_61, regim_r_18, dep_sectia, kadr_doljn_r_502, c.dt.cont, nrdoc_docum "
                  "from tslrprm_calcd c where sc_munc between 29063 and 29067 order by 1, datastart"),
        ('SCUTIRI', "select sc_munc, to_char(datastart,'DD.MM.YYYY HH24'), to_char(dataend,'DD.MM.YYYY'), tip_scutiri, lunsuma_total, nrdoc from tslrprm_scutiri "
                    "where sc_munc between 29063 and 29067 order by 1, 2"),
        ('SL params', "select sys_context('envun4','SL_SYSFID_UVOLEN')||' cont5311='||sys_context('envun4','SL_CONT5311')||' cont5313='||sys_context('envun4','SL_CONT5313')"
                      "||' scSF29='||sys_context('envun4','SL_SCSF29')||' tp_used='||sys_context('envun4','SL_TP_USED') from dual"),
    ):
        print('== ' + t)
        try:
            c.execute(sql)
            for r in c:
                print('  ', r)
        except Exception as e:  # noqa: BLE001
            print('   !!', str(e).splitlines()[0])


if __name__ == '__main__':
    step = sys.argv[1] if len(sys.argv) > 1 else ''
    con = hdb.dev()
    if step == 'newdoc':       # python chain.py newdoc 10 [M]
        newdoc(con, int(sys.argv[2]), tip=sys.argv[3] if len(sys.argv) > 3 else None)
        sys.exit(0)
    if step == 'tabel':        # python chain.py tabel 640491:1 640520:2 640521:3
        tabel(con, [tuple(int(x) for x in a.split(':')) for a in sys.argv[2:]])
        sys.exit(0)
    f = {'settings': settings, 'hire': hire, 'show': show}.get(step)
    if not f:
        sys.exit(__doc__)
    f(con)
