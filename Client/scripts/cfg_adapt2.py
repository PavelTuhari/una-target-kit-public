r"""Adaptarea la conturile de azi ale CLIENT a contribuțiilor (numai în copia CLIENT@test), cu jurnal. Idempotent.

În înregistrările manuale ale CLIENT din 2026 (document «01-Alte operații»):
    CAS angajator 24 %:  Dt 7139 / 26781, Dt 7128 / 24113, Dt 8131 / 27379  —  Ct 5331 / 26774, furnizor 1242
    CNAM 9 % din salariu:                                                    —  Ct 5333 / 26750, furnizor 1242
Aici: versiunile LINKM din 01.01.2026 (5115 SF, 5111 MED13) primesc aceste analitice, iar acțiunea documentului 307
«Calculul contribuțiilor de asigurări sociale» — articolele de cheltuieli CLIENT în locul codului 121 din MODEL.

    python cfg_adapt2.py
"""
import sys

import hdb

sys.stdout.reconfigure(encoding='utf-8', errors='replace')
con = hdb.dev()
c = con.cursor()


def log(info):
    c.execute("insert into H24_SETUP_LOG (ts, step, info) values (sysdate, 'cfg_adapt2', :i)", i=info[:3900])
    print('  ' + info)


for lid, sc, dep in ((511501012026, 26774, 1242), (511101012026, 26750, 1242)):
    for tab in ('TSLRPRM_LINKM', 'TSLRPRM_LINKM_CONT'):
        c.execute("update %s t set t.cont_def.sc = :s, t.cont_def.dep = :d where id = :i and t.cont_def is not null and (nvl(t.cont_def.sc, 0) <> :s or nvl(t.cont_def.dep, 0) <> :d)" % tab,
                  s=sc, d=dep, i=lid)
        if c.rowcount:
            log('%s id %s: analitica creditului -> %s, furnizor %s' % (tab, lid, sc, dep))

c.execute("select obj_id from a$adm where parent_id = (select m.obj_id from a$adm m where m.obj_type = 1 and m.obj_subtype = 0 "
          "and m.obj_id in (select dst_id from H24_ADM_MAP) and exists (select 1 from a$adp$v p where p.obj_id = m.obj_id and p.key = 'DB ID' and p.value = '307')) "
          "and obj_subtype = 2 and name0 like 'Расчет отчислений в соцфонд%'")
aid = c.fetchone()[0]
c.execute("select svalue, ivalue from a$adp where obj_id = :o and key = 'DTSC'", o=aid)
sv, iv = c.fetchone()
if str(iv if iv is not None else sv) != '26781':
    c.execute("update a$adp set %s = 26781 where obj_id = :o and key = 'DTSC'" % ('ivalue' if iv is not None else 'svalue'), o=aid)
    log('307 acțiunea %s: dtsc %s -> 26781 (Fondul Social prime 24%%)' % (aid, iv if iv is not None else sv))
c.execute("select svalue, lvalue from a$adp where obj_id = :o and key = 'SQL1'", o=aid)
sv, lv = c.fetchone()
txt = (lv.read() if lv is not None else sv)
old = "||' when r.dt between 7000 and 8999 then '||:ini_dtsc"
new = "||' when r.dt = 7128 then 24113 when r.dt = 8131 then 27379 when r.dt between 7000 and 8999 then '||:ini_dtsc"
out = txt
if new not in out:
    out = out.replace(old, new, 1)
out = out.replace("||' when r.dt is null then 121'", "||' when r.dt is null then '||:ini_dtsc")
if out != txt:
    c.execute("update a$adp set %s = :v where obj_id = :o and key = 'SQL1'" % ('lvalue' if lv is not None else 'svalue'), v=out, o=aid)
    log('307 acțiunea %s SQL1: articole de cheltuieli CLIENT (7128 -> 24113, 8131 -> 27379, restul 7xxx/8xxx -> dtsc)' % aid)
# 303 «Lista de plată», acțiunea «9 Проводки банк»: CLIENT plătește salariul din contul bancar — Ct 2421 / 5133 (OP, alte plăți),
# banca din antetul documentului; în MODEL era Ct 2443 / 28
c.execute("select a.obj_id from a$adm a where a.obj_subtype = 2 and a.name0 like '9 Проводки банк%' and a.parent_id in (select dst_id from H24_ADM_MAP)")
aid = c.fetchone()[0]
c.execute("select svalue, lvalue from a$adp where obj_id = :o and key = 'SQL1'", o=aid)
sv, lv = c.fetchone()
txt = (lv.read() if lv is not None else sv)
out = txt.replace(',vCt=>2443', ',vCt=>2421').replace(',vCtSc=>28', ',vCtSc=>5133')
if out != txt:
    c.execute("update a$adp set %s = :v where obj_id = :o and key = 'SQL1'" % ('lvalue' if lv is not None else 'svalue'), v=out, o=aid)
    log('303 acțiunea %s SQL1: Ct 2443 / 28 -> Ct 2421 / 5133 (contul bancar CLIENT)' % aid)
con.commit()
print('gata')
