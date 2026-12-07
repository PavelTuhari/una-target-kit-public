"""Obiectele invalide din CLIENT@test care NU erau invalide în producție (regresii + obiecte noi), cu prima eroare și rândul sursă."""
import json
import os
import sys

import hdb

sys.stdout.reconfigure(encoding='utf-8', errors='replace')
WORK = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), 'work')
base = json.load(open(os.path.join(WORK, 'baseline_status.json'), encoding='utf-8'))
c = hdb.dev().cursor()
c.execute("select object_type, object_name from user_objects where status = 'INVALID' order by 1, 2")
for t, n in c.fetchall():
    k = '%s %s' % (t, n)
    if base.get(k) == 'INVALID':
        continue
    c.execute("select e.line, e.text, (select s.text from user_source s where s.name = e.name and s.type = e.type and s.line = e.line) "
              "from user_errors e where e.name = :n and e.type = :t and e.attribute = 'ERROR' and e.text not like '%ignored%' "
              "and rownum <= 2 order by e.sequence", n=n, t=t)
    errs = c.fetchall()
    tag = 'REGR' if k in base else 'NOU '
    print('%s %-13s %-32s' % (tag, t, n))
    for line, msg, src in errs:
        print('       %s: %s  <<  %s' % (line, msg.strip().splitlines()[0][:120], (src or '').strip()[:110]))
