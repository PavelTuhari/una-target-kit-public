r"""Documentul 308 «Direcționarea la plată»: «1.Заполнить» + «9.Проводки» (reținerile: impozit pe venit, CNAM).

Acțiunea «1.Заполнить» scoate singură formulele contabile (DeleteALLFCFromCM) și rândurile calculate; detalierea
TMDB_SALAR_SUMAPPLATAD3 se șterge în cascadă prin cheia externă (restabilită în copie cu fk_cmp.py). «9.Проводки» se
pornește o singură dată după «1.Заполнить».

    python plata_run.py <cod document>"""
import sys

import act_run
import hdb

sys.stdout.reconfigure(encoding='utf-8', errors='replace')
doc = int(sys.argv[1])
con = hdb.dev()
act_run.run(con, doc, '1.')
act_run.run(con, doc, '9.')
c = con.cursor()
c.execute("select dtdep, dt, dtsc, ct, ctsc, ctdep, suma from vmdb_cmr where nrdoc = :d order by dtdep, ct", d=doc)
for r in c:
    print('  ', r)
