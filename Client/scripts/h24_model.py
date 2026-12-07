"""Cum arată datele lanțului de salarii în MODEL@prod (numai citire, fără date personale: doar structuri, numărări,
coduri de calcul și conturi) -> ..\\work\\h24_model.txt"""
import os
import sys

import hdb

sys.stdout.reconfigure(encoding='utf-8', errors='replace')
out = open(os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), 'work', 'h24_model.txt'), 'w', encoding='utf-8')
pc = hdb.prod().cursor()
H = 'MODEL.'


def P(*a):
    print(*a, file=out)


def q(title, sql, n=60, **b):
    P('\n== ' + title)
    try:
        pc.execute(sql, b)
        P(' | '.join(d[0] for d in pc.description))
        for i, r in enumerate(pc):
            if i >= n:
                P('...')
                break
            P(' | '.join('' if v is None else str(v)[:60] for v in r))
    except Exception as e:  # noqa: BLE001
        P('!! ' + str(e).splitlines()[0])


q('LINKM_CONT conturi (UN$CM)', "select l.sc_cr, l.id, l.nrset, c.cont_def.dt dt, c.cont_def.dt1 dt1, c.cont_def.ct ct, c.cont_def.ct1 ct1, "
  "(select denumirea from %sTMS_UNIVERS u where u.cod = l.sc_cr) den, l.cr_type, l.oper_def, l.coef_def from %sTSLRPRM_LINKM l, %sTSLRPRM_LINKM_CONT c "
  "where c.id = l.id order by l.sc_cr" % (H, H, H))
q('atribute UN$CM', "select attr_name, attr_type_name from all_type_attrs where owner = 'MODEL' and type_name = 'UN$CM' order by attr_no")
q('ultimul document de fiecare tip din lanț (2026)', "select sysfid, max(cod) cod, count(*) n, to_char(max(datamanual),'YYYY-MM-DD') d from %sTMDB_DOCS "
  "where sysfid in (10,11,335,312,302,310,307,308,303,354,356,334) and datamanual >= date'2026-01-01' group by sysfid order by 1" % H)
# în ce tabele are rânduri un document de fiecare tip (după coloana NRDOC)
pc.execute("select sysfid, max(cod) from %sTMDB_DOCS where sysfid in (10,11,335,312,307,308,303) and datamanual >= date'2026-01-01' group by sysfid" % H)
docs = pc.fetchall()
pc.execute("select table_name from all_tab_columns where owner = 'MODEL' and column_name = 'NRDOC' and table_name like 'T%' "
           "and table_name not like '%$%' and table_name in (select table_name from all_tables where owner = 'MODEL' and nvl(num_rows,1) > 0)")
tabs = [r[0] for r in pc]
for sysfid, cod in docs:
    P('\n== tabele cu rânduri pentru documentul tip %s (cod %s)' % (sysfid, cod))
    for t in tabs:
        try:
            pc.execute('select count(*) from %s"%s" where nrdoc = :c' % (H, t), c=cod)
            n = pc.fetchone()[0]
            if n:
                P('  %-34s %d' % (t, n))
        except Exception:  # noqa: BLE001
            pass
    q('  înregistrări contabile ale doc %s: conturi și coduri de calcul' % cod,
      "select dt, ct, ctsc, (select denumirea from %sTMS_UNIVERS u where u.cod = c.ctsc) ctsc_den, dtsc, count(*) n, sum(suma) suma "
      "from %sTMDB_CM c where nrdoc = :c group by dt, ct, ctsc, dtsc order by 1, 2, 3" % (H, H), 40, c=cod)
q('coloane TSLRPRM_CALCD folosite (nenule) — un rând recent', "select count(*) n, count(shtat_id) shtat, count(calc_saltar) saltar, count(calc_tarpeora) tarpeora, "
  "count(calc_tip_r_61) tip61, count(regim_r_18) regim, count(dt) dt, count(ct) ct, count(dep_sectia) dep, count(kadr_doljn_r_502) doljn, "
  "count(tip_angaj_r_1101) tipangaj, count(nrdoc_docum) nrdoc_docum, count(datafin) datafin from %sTSLRPRM_CALCD where datastart >= date'2025-01-01'" % H)
q('valori distincte CALCD: tip calcul / regim / dt / ct / tip angajare', "select calc_tip_r_61, regim_r_18, dt, ct, tip_angaj_r_1101, val_nacisl, count(*) n "
  "from %sTSLRPRM_CALCD where datastart >= date'2025-01-01' group by calc_tip_r_61, regim_r_18, dt, ct, tip_angaj_r_1101, val_nacisl order by n desc" % H, 15)
q('TMS_SYSS R/18, R/61, R/1101, R/205 (MODEL)', "select cod, cod1, denumirea, um, number1, number2 from %sTMS_SYSS where tip = 'R' and cod in (18,61,1101,205,19) order by cod, cod1" % H, 120)
q('CALENDDL 2026 (regimuri pe luni)', "select * from %sTSLRPRM_CALENDDL where dd >= date'2026-05-01' order by 1, 2" % H, 60)
q('CALENDDZ 2026-07 (zile)', "select * from %sTSLRPRM_CALENDDZ where rownum <= 12" % H)
q('coloane CALENDDZ / CALENDDL / CALEND_PRAZDN', "select table_name, column_name, data_type from all_tab_columns where owner = 'MODEL' and table_name in "
  "('TSLRPRM_CALENDDZ','TSLRPRM_CALENDDL','TSLRPRM_CALEND_PRAZDN','TSLRPRM_SCUTIRI','TMDB_SALPONTAJM','TMDB_SALPONTAJD2','TMDB_SALPONTAJ') order by 1, column_id", 150)
out.close()
print('scris work\\h24_model.txt')
