"""Din erorile de compilare (CLIENT@test): ce pachete / coloane existente sunt prea vechi pentru obiectele aduse.
Grupează «PLS-00302 componenta X» după pachetul din linia sursă și «ORA-00904 coloana» după obiect. Numai citire."""
import re
import sys
from collections import defaultdict

import hdb

sys.stdout.reconfigure(encoding='utf-8', errors='replace')
c = hdb.dev().cursor()
c.execute("select e.name, e.type, e.line, e.position, e.text, s.text from user_errors e left join user_source s "
          "on s.name = e.name and s.type = e.type and s.line = e.line where e.attribute = 'ERROR' order by e.name, e.type, e.sequence")
pk = defaultdict(set)
other = defaultdict(set)
for name, typ, line, pos, msg, src in c:
    msg = msg.strip().splitlines()[0]
    m = re.search(r"PLS-00302: \S+ '([^']+)'", msg)
    if m and src:
        comp = m.group(1)
        mm = re.search(r'([A-Za-z0-9_$#]+)\s*\.\s*%s\b' % re.escape(comp), src, re.I)
        pk[(mm.group(1).upper() if mm else '?') + '.' + comp].add(name)
    elif 'PLS-00306' in msg and src:
        mm = re.search(r"'([^']+)'", msg)
        comp = mm.group(1) if mm else '?'
        m2 = re.search(r'([A-Za-z0-9_$#]+)\s*\.\s*%s\b' % re.escape(comp), src, re.I)
        pk[(m2.group(1).upper() if m2 else '?') + '.' + comp + ' (args)'].add(name)
    elif 'ORA-00904' in msg or 'ORA-00942' in msg or 'PLS-00201' in msg:
        other[msg[:110]].add('%s' % name)
print('== componente de pachet care lipsesc (pachet.componentă -> cine o cere)')
for k in sorted(pk, key=lambda x: -len(pk[x])):
    print('  %-45s %d: %s' % (k, len(pk[k]), ', '.join(sorted(pk[k]))[:160]))
print('== coloane / obiecte care lipsesc')
for k in sorted(other, key=lambda x: -len(other[x])):
    print('  %-110s %s' % (k, ', '.join(sorted(other[k]))[:120]))
