r"""Documentul 307 «Calculul fondului social (angajator)»: antetul (ca la salvarea formei: valuta LEI), calculul și înregistrările.
    python sf_run.py <cod document>"""
import sys

import act_run
import chain
import hdb

sys.stdout.reconfigure(encoding='utf-8', errors='replace')
doc = int(sys.argv[1])
con = hdb.dev()
c = chain.session(con)
c.execute("select count(*) from vmdb_st201m where nrdoc = :d", d=doc)
if c.fetchone()[0] == 0:
    c.execute("insert into vmdb_st201m (nrdoc, valuta, valutadt, valutact) values (:d, 'LEI', 'LEI', 'LEI')", d=doc)
    chain.log(c, 'sf', 'document %s: antet VMDB_ST201M (valuta LEI)' % doc)
    con.commit()
act_run.run(con, doc, 'Расчет отчислений в соцфонд от предприятия')
act_run.run(con, doc, 'GFC')
c = con.cursor()
c.execute("select dt, dtsc, dtdep, ct, ctsc, ctdep, suma, sumagaap from vmdb_cmr where nrdoc = :d order by dtdep, dt", d=doc)
tot = 0
for r in c:
    print('  ', r)
    tot += r[6]
print('total CAS angajator: %.2f' % tot)
