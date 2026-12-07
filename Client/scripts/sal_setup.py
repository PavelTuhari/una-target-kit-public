r"""Configurarea de test a salariilor în copia CLIENT@test (producția nu se atinge), pe codurile proprii ale CLIENT.
Fiecare pas este idempotent și scrie în CLIENT.H24_SETUP_LOG. Nimic nu se șterge: se adaugă versiuni noi cu dată.

    python sal_setup.py tarif       # parametrii anuali ai impozitului pe venit 2020–2026 (TSLRPRM_TARIF_AN) — valorile din MODEL
    python sal_setup.py calendar    # calendarul 2026: TSLRPRM_CALENDM + TSLRPRM_CALENDDL pentru regimurile 5*8, 5*4, 5*7
    python sal_setup.py linkm       # versiuni 01.01.2026 ale reținerilor / contribuțiilor: CAS angajator 24%, CNAM 9% din salariat
    python sal_setup.py employees   # 5 salariați de test (O/R, «TEST Angajat N»)
    python sal_setup.py show        # starea
"""
import datetime as dt
import sys

import hdb

sys.stdout.reconfigure(encoding='utf-8', errors='replace')
D = dt.datetime

# 2026, Republica Moldova: zile lucrătoare / ore pe lună la regimul 5*8 (zile nelucrătoare: 1, 7–8 ian., 8 mar., Paște 12–13 apr.,
# Paștele Blajinilor 20 apr., 1 și 9 mai, 1 iun., 27 și 31 aug., 25 dec.; ajunul sărbătorii — cu o oră mai puțin).
# Ian.–iul. — ca în calendarul MODEL; aug.–dec. — calculate aici (de verificat de contabil).
CAL = {1: (18, 13, 144), 2: (20, 8, 160), 3: (22, 9, 176), 4: (20, 10, 160), 5: (20, 11, 159), 6: (21, 9, 168), 7: (23, 8, 184),
       8: (19, 12, 150), 9: (22, 8, 176), 10: (22, 9, 176), 11: (21, 9, 168), 12: (22, 9, 174)}
REG = {1: 8, 2: 4, 3: 7}            # TMS_SYSS R/18 în CLIENT: 1 = 5*8, 2 = 5*4, 3 = 5*7
EMP = [  # (nume RO, nume RU, nr. tabel, salariu, funcție R/502, secție)
    ('TEST Angajat Unu Ion', 'ТЕСТ Сотрудник Первый Ион', 'T9001', 12000, 22, 1),
    ('TEST Angajat Doi Maria', 'ТЕСТ Сотрудник Второй Мария', 'T9002', 18500, 24, 1),
    ('TEST Angajat Trei Vasile', 'ТЕСТ Сотрудник Третий Василе', 'T9003', 9500, 29, 2),
    ('TEST Angajat Patru Elena', 'ТЕСТ Сотрудник Четвёртый Елена', 'T9004', 25000, 15, 3),
    ('TEST Angajat Cinci Andrei', 'ТЕСТ Сотрудник Пятый Андрей', 'T9005', 7000, 19, 2),
]


def log(c, step, info):
    c.execute("insert into H24_SETUP_LOG (ts, step, info) values (sysdate, :s, :i)", s='sal_setup.' + step, i=info[:3900])


def tarif(pc, c):
    pc.execute("select an, suma_p, suma_s, suma_m, suma_h, suma_1, at1, at2, at3, ap1, ap2, ap3, limit_baza_socfond, suma_sm "
               "from MODEL.TSLRPRM_TARIF_AN where an >= date'2020-01-01' order by an")
    n = 0
    for r in pc.fetchall():
        c.execute("select count(*) from TSLRPRM_TARIF_AN where an = :a", a=r[0])
        if c.fetchone()[0] == 0:
            c.execute("insert into TSLRPRM_TARIF_AN (an, suma_p, suma_s, suma_m, suma_h, suma_1, at1, at2, at3, ap1, ap2, ap3, "
                      "limit_baza_socfond, suma_sm) values (:1,:2,:3,:4,:5,:6,:7,:8,:9,:10,:11,:12,:13,:14)", list(r))
            n += 1
    log(c, 'tarif', 'TSLRPRM_TARIF_AN: +%d ani (2020–2026, valorile din MODEL)' % n)
    print('TARIF_AN +%d' % n)


def calendar(pc, c):
    n = m = 0
    for mon, (zl, zo, ore) in CAL.items():
        dd = D(2026, mon, 1)
        c.execute("select count(*) from TSLRPRM_CALENDM where dd = :d", d=dd)
        if c.fetchone()[0] == 0:
            c.execute("insert into TSLRPRM_CALENDM (dd, zile_l, zile_o, ore_l) values (:d, :a, :b, :o)", d=dd, a=zl, b=zo, o=ore)
            n += 1
        for reg, h in REG.items():
            c.execute("select count(*) from TSLRPRM_CALENDDL where dd = :d and tip_r_18 = :r", d=dd, r=reg)
            if c.fetchone()[0] == 0:
                c.execute("insert into TSLRPRM_CALENDDL (tip_r_18, dd, zile, ore) values (:r, :d, :z, :o)",
                          r=reg, d=dd, z=zl, o=ore if h == 8 else zl * h)
                m += 1
    log(c, 'calendar', 'calendar 2026: TSLRPRM_CALENDM +%d luni, TSLRPRM_CALENDDL +%d (regimuri 1,2,3)' % (n, m))
    print('CALENDM +%d, CALENDDL +%d' % (n, m))


def linkm(pc, c):
    """Versiuni noi (DATASTART 01.01.2026) pe codurile CLIENT: 5115 CAS angajator 24 %, 5111 CNAM 9 % reținut din salariat,
    5112 contribuția individuală de asigurări sociale 0 % (anulată din 2021). Conturile și bazele (LINKD) — ca la versiunea precedentă."""
    new = D(2026, 1, 1)
    plan = [(5115, 'S', 0.24, 'SF'), (5111, 'R', 0.09, 'MED13'), (5112, 'R', 0, 'SF11')]
    n = 0
    for sc, typ, coef, oper in plan:
        nid = int('%d01012026' % sc)
        c.execute("select count(*) from TSLRPRM_LINKM where id = :i", i=nid)
        if c.fetchone()[0]:
            continue
        c.execute("select max(id) keep (dense_rank last order by datastart) from TSLRPRM_LINKM where sc_cr = :s", s=sc)
        old = c.fetchone()[0]
        c.execute("insert into TSLRPRM_LINKM (sc_cr, cr_type, coef_def, oper_def, cont_def, contsource, ishmt, prioritet, rev5_codchelt, id, datastart, suma_def) "
                  "select sc_cr, :t, :k, :o, cont_def, contsource, ishmt, prioritet, rev5_codchelt, :n, :d, suma_def from TSLRPRM_LINKM where id = :old",
                  t=typ, k=coef, o=oper, n=nid, d=new, old=old)
        c.execute("insert into TSLRPRM_LINKM_CONT (sc_cr, nrset, cont_def, id) select sc_cr, nrset, cont_def, :n from TSLRPRM_LINKM_CONT where id = :old", n=nid, old=old)
        c.execute("insert into TSLRPRM_LINKD (id, sc_cr, sc_d_cr, coef) select :n, sc_cr, sc_d_cr, coef from TSLRPRM_LINKD where id = :old", n=nid, old=old)
        log(c, 'linkm', 'TSLRPRM_LINKM %d: versiune 01.01.2026 tip %s coef %s oper %s (din id %s)' % (sc, typ, coef, oper, old))
        n += 1
    print('LINKM versiuni noi: %d' % n)


def employees(pc, c):
    c.execute("begin dbms_application_info.set_module('H24_SALARY', 'SYS_IMPORT_TESTDATA'); end;")
    n = 0
    for ro, ru, tab, sal, func, sec in EMP:
        c.execute("select cod from TMS_UNIVERS where tip = 'O' and gr1 = 'R' and codvechi = :t", t=tab)
        r = c.fetchone()
        if r:
            print('  există %s cod %s' % (tab, r[0]))
            continue
        cod = c.var(int)
        c.execute("insert into TMS_UNIVERS (cod, tip, gr1, denumirea, namerus, codvechi, codtva, nrset) "
                  "values (ID_TMS_UNIVERS.nextval, 'O', 'R', :d, :r, :t, 'A', 0) returning cod into :c", d=ro, r=ru, t=tab, c=cod)
        log(c, 'employees', 'salariat de test %s «%s» cod %s' % (tab, ro, cod.getvalue()[0]))
        print('  + %s cod %s' % (tab, cod.getvalue()[0]))
        n += 1
    # cartela personală (TMS_MUNC): în CLIENT nu există triggerul care o creează singur din TMS_UNIVERS
    for ro, ru, tab, sal, func, sec in EMP:
        c.execute("select cod from TMS_UNIVERS where tip = 'O' and gr1 = 'R' and codvechi = :t", t=tab)
        cod = c.fetchone()[0]
        c.execute("select count(*) from TMS_MUNC where cod = :c", c=cod)
        if c.fetchone()[0] == 0:
            p = ro.split()
            c.execute("insert into TMS_MUNC (cod, familia, numele, prenumele, anul_nasterii, kadr_fisc_cod, kadr_pol_r_504) "
                      "values (:c, :f, :n, null, date'1990-01-01', :idnp, 1)", c=cod, f=' '.join(p[:3]), n=p[3] if len(p) > 3 else None,
                      idnp='29990000%05d' % int(tab[1:]))
            log(c, 'employees', 'TMS_MUNC pentru %s (cod %s)' % (tab, cod))
    print('salariați de test: +%d' % n)


def show(pc, c):
    for t, sql in (('TARIF_AN', "select to_char(an,'YYYY'), suma_p, at1, ap1 from TSLRPRM_TARIF_AN order by 1"),
                   ('CALENDM 2026', "select to_char(dd,'MM'), zile_l, ore_l from TSLRPRM_CALENDM where dd >= date'2026-01-01' order by 1"),
                   ('LINKM', "select sc_cr, cr_type, coef_def, oper_def, to_char(datastart,'YYYY-MM-DD') from TSLRPRM_LINKM order by 1, datastart"),
                   ('TEST', "select u.cod, u.denumirea, u.codvechi, (select count(*) from TMS_MUNC m where m.cod = u.cod) munc from TMS_UNIVERS u "
                            "where tip = 'O' and gr1 = 'R' and codvechi like 'T90%' order by 1")):
        c.execute(sql)
        print('== ' + t)
        for r in c:
            print('  ', r)


if __name__ == '__main__':
    step = sys.argv[1] if len(sys.argv) > 1 else ''
    p, d = hdb.prod(), hdb.dev()
    f = {'tarif': tarif, 'calendar': calendar, 'linkm': linkm, 'employees': employees, 'show': show}.get(step)
    if not f:
        sys.exit(__doc__)
    f(p.cursor(), d.cursor())
    d.commit()
