"""Tabela de lucru REPORT_S4 a raportului «14. Borderou…» (pachetul YGHM_REPS_SL scrie în ea, dar tabela nu există nici în
MODEL): se creează în copie după lista de coloane din pachet, ca tabelă temporară pe sesiune. Idempotent, cu jurnal.
    python fix_report_s4.py"""
import sys

import hdb

sys.stdout.reconfigure(encoding='utf-8', errors='replace')
con = hdb.dev()
c = con.cursor()
c.execute("select count(*) from user_tables where table_name = 'REPORT_S4'")
if c.fetchone()[0]:
    print('există deja')
else:
    num = ('ct_5311 dt_5313 si_5311 tot_ct_5311 tot_ct_5313 tot_dt_5313 tot_ct_241 tot_ct_245 tot_ct_5312 sf_5311 zile ore ore_supp ore_prf '
           'ct_5331 ct_5351').split()
    c.execute("create global temporary table REPORT_S4 (tip number, dep number, sc number, fio varchar2(400), sc_denum varchar2(400), funct varchar2(400), "
              "dis varchar2(400), dvz varchar2(400), %s) on commit preserve rows" % ', '.join(n + ' number' for n in num))
    c.execute("insert into H24_SETUP_LOG (ts, step, info) values (sysdate, 'fix_report_s4', 'creata tabela temporara REPORT_S4 (dupa lista de coloane din YGHM_REPS_SL)')")
    con.commit()
    print('creată')
