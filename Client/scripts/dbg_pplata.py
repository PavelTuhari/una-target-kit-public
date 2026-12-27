"""Depanare: SQL-ul construit de SL_CALC_SUM_PPLATA.INS_MUNC pentru documentul dat (variabila de pachet SQL1 după apel)."""
import sys

import chain
import hdb

sys.stdout.reconfigure(encoding='utf-8', errors='replace')
doc = int(sys.argv[1])
con = hdb.dev()
c = chain.session(con)
c.execute("alter session set nls_date_format = 'DD.MM.YYYY'")
c.execute("begin envun4.envsetvalue('UN$NRDOC', :n); envun4.envsetvalue('UN$SYSFID', '308'); envun4.envsetvalue('UN$DATADOC', '31.12.2026'); end;", n=str(doc))
try:
    c.execute("begin SL_CALC_SUM_PPLATA.DontRecalcImpVenit:=true; SL_CALC_SUM_PPLATA.vAvans_fit_salary:=false; SL_CALC_SUM_PPLATA.INS_MUNC(:n, '31.12.2026'); end;", n=doc)
    print('OK')
    con.commit()
except Exception as e:  # noqa: BLE001
    print('EROARE', str(e).splitlines()[:3])
    v = c.var(str, 32000)
    for name in ('SQL1', 'SQL2', 'vF1'):
        try:
            c.execute("begin :v := substr(SL_CALC_SUM_PPLATA.%s, 1, 32000); end;" % name, v=v)
            print('---', name, '\n', v.getvalue())
        except Exception as e2:  # noqa: BLE001
            print('---', name, str(e2).splitlines()[0])
