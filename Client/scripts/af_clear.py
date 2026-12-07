"""Scoate rezultatul unui calcul de probă al uzurii (documentul de test creat de agent pe copia CLIENT@test): rândurile
documentului din TMDB_5100AFX și formulele lui contabile, ca la «Stergere FC» + recalculare. Antetul documentului rămâne.
Numai pentru documentele create de agent (jurnalul H24_SETUP_LOG, pasul chain.af_uzura).

    python af_clear.py <cod document>
"""
import sys

import chain
import hdb

doc = int(sys.argv[1])
con = hdb.dev()
c = chain.session(con)
c.execute("select count(*) from h24_setup_log where step = 'chain.af_uzura' and info like 'document nou ' || :d || ' %'", d=str(doc))
if c.fetchone()[0] == 0:
    raise SystemExit('documentul %d nu a fost creat de agent' % doc)
c.execute("delete from vmdb_cmi where nrdoc = :d", d=doc)
n1 = c.rowcount
c.execute("delete from tmdb_5100afx where docid = :d", d=doc)
n2 = c.rowcount
chain.log(c, 'af_clear', 'document de test %d: scoase %d formule contabile și %d rânduri TMDB_5100AFX (calcul de probă greșit)' % (doc, n1, n2))
con.commit()
print('document %d: formule %d, rânduri 5100AFX %d' % (doc, n1, n2))
