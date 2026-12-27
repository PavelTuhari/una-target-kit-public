"""Date pentru pregătirea setărilor de salarii pe copie (numai citire): codurile speciale din MODEL, conturile, UN$CM."""
import sys

import hdb

sys.stdout.reconfigure(encoding='utf-8', errors='replace')
pc, dc = hdb.prod().cursor(), hdb.dev().cursor()


def show(cur, title, sql, n=80):
    print('== ' + title)
    try:
        cur.execute(sql)
        print(' | '.join(d[0] for d in cur.description))
        for i, r in enumerate(cur):
            if i >= n:
                break
            print(' | '.join('' if v is None else str(v)[:70] for v in r))
    except Exception as e:  # noqa: BLE001
        print('!! ' + str(e).splitlines()[0])


codes = '6,10,89,120,121,122,128,201,202,203,7138,7139,5693,5694'
show(pc, 'MODEL coduri speciale', "select cod, tip, gr1, gr2, denumirea, codvechi, nrset, isarhiv from MODEL.TMS_UNIVERS where cod in (%s) order by cod" % codes)
show(dc, 'CLIENT aceleași coduri (ocupate?)', "select cod, tip, gr1, denumirea from TMS_UNIVERS where cod in (%s,55,56,57,58,59,60,61,62,90,91,92,93,95,97,98,102,103,104,105,107,109,110,116,118,126,129) order by cod" % codes)
show(pc, 'MODEL LINKM_CONT', "select l.sc_cr, l.cr_type, l.oper_def, l.coef_def, c.nrset, c.cont_def.ctype ctype, c.cont_def.cont cont, c.cont_def.cont1 cont1, "
     "c.cont_def.sc sc, c.cont_def.dep dep, c.cont_def.sc1 sc1, c.cont_def.strsc strsc from MODEL.TSLRPRM_LINKM l, MODEL.TSLRPRM_LINKM_CONT c where c.id = l.id order by 1")
show(dc, 'CLIENT LINKM_CONT', "select l.sc_cr, l.cr_type, l.oper_def, l.coef_def, c.nrset, c.cont_def.ctype ctype, c.cont_def.cont cont, c.cont_def.cont1 cont1, "
     "c.cont_def.sc sc, c.cont_def.dep dep, c.cont_def.sc1 sc1 from TSLRPRM_LINKM l, TSLRPRM_LINKM_CONT c where c.id = l.id order by 1")
show(dc, 'CLIENT conturi', "select cont, cont1, denumirea from TMS_PDC where cont in (5311,5312,5313,5331,5332,5333,5342,5347,7131,7132,7133,7138,7139,2443,2421,2411,5322,2265,2271) order by 1, 2", 60)
show(dc, 'CLIENT coloane TMS_PDC', "select column_name from user_tab_columns where table_name = 'TMS_PDC' order by column_id")
show(dc, 'CLIENT R/18, R/61, R/205, R/1101', "select cod, cod1, denumirea, um, number1, number2 from TMS_SYSS where tip = 'R' and cod in (18,61,205,1101,19,501,502,503) order by cod, cod1", 90)
show(dc, 'CLIENT rând T/SAL model', "select cod, tip, gr1, gr2, codtva, nrset, caccess, um, codi, isarhiv from TMS_UNIVERS where cod in (5106, 5110)")
show(dc, 'CLIENT sectii (O/I) folosite ca DEP', "select cod, gr1, gr2, denumirea from TMS_UNIVERS where tip = 'O' and gr1 = 'I' and isarhiv is null and rownum <= 15")
show(dc, 'CLIENT NRSET', "select * from TMS_NRSET")
show(pc, 'MODEL CALCD un model (fără persoană)', "select shtat_id, calc_tip_r_61, regim_r_18, condalim_r_19, c.dt.cont dt_cont, c.dt.sc dt_sc, tip_angaj_r_1101, val_nacisl, "
     "kadr_ketegor_r_501, kadr_doljn_r_502, nrset, isbuget, iswork from (select * from MODEL.TSLRPRM_CALCD c where datastart >= date'2025-06-01' and rownum <= 3) c")
show(pc, 'MODEL coloane VSLRPRM_CALCD tip obiect', "select column_name, data_type from all_tab_columns where owner = 'MODEL' and table_name = 'TSLRPRM_CALCD' and data_type not in ('NUMBER','VARCHAR2','DATE')")
