r"""Documentul 303 «Lista de plată»: antetul (banca plătitoare), secțiile, salariații cu suma direcționată la plată, înregistrările.
Salariații de test nu au conturi de card (VMS_ORG_ACCOUNTS), de aceea lista se completează cu acțiunea «3 … (касса)» —
«fără cont de card», iar plata se înregistrează din contul bancar, ca în evidența de azi a CLIENT (acțiunea «9 Проводки банк»).

    python lista_run.py <cod document>"""
import sys

import act_run
import chain
import hdb

sys.stdout.reconfigure(encoding='utf-8', errors='replace')
BANK = 25466          # Cont/d in EXIMBANK / MDL (T/…): contul din care CLIENT plătește salariile
doc = int(sys.argv[1])
con = hdb.dev()
c = chain.session(con)
c.execute("select count(*) from vmdb_st201m where nrdoc = :d", d=doc)
if c.fetchone()[0] == 0:
    c.execute("insert into vmdb_st201m (nrdoc, valuta, valutadt, valutact, dtdep) values (:d, 'LEI', 'LEI', 'LEI', :b)", d=doc, b=BANK)
    chain.log(c, 'lista', 'document %s: antet VMDB_ST201M (banca %s)' % (doc, BANK))
    con.commit()
for a in sys.argv[2:] or ['1Заполнение', '3 Заполнение', '6 Убрать', '7 Напрвленное', '9 Проводки банк']:
    if not act_run.run(con, doc, a):
        break
c = con.cursor()
c.execute("select ctnrdoc, dtdep, sumagaap, suma, sumavaldt from vmdb_st201d where nrdoc = :d order by 1, 2", d=doc)
print('rânduri:')
for r in c:
    print('  ', r)
c.execute("select dt, dtsc, dtdep, ct, ctsc, ctdep, suma from vmdb_cmr where nrdoc = :d order by dtdep", d=doc)
print('înregistrări:')
for r in c:
    print('  ', r)
