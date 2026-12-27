"""Șirurile lizibile din machetele (A$LOB) ale unui nod de configurare: python lob_dump.py <SECTION> [filtru_nume_lob]  (numai citire)"""
import re
import sys

import hdb

sys.stdout.reconfigure(encoding='utf-8', errors='replace')
c = hdb.dev().cursor()
c.execute("select l.lob_type, l.lob_name, l.lob_value from a$lob l join a$adm m on m.obj_id = l.obj_id where m.section = :s and l.user_id = 0 "
          "order by l.lob_type, l.lob_name", s=sys.argv[1].upper())
flt = sys.argv[2] if len(sys.argv) > 2 else ''
for lt, ln, lv in c:
    if flt and flt not in (ln or ''):
        continue
    b = lv.read()
    try:
        t = b.decode('cp1251')
    except Exception:  # noqa: BLE001
        t = b.decode('cp1251', 'replace')
    s = [x for x in re.findall(r'[\x20-\x7eЀ-ӿ]{4,}', t)]
    print('=== type %s %s (%d bytes)' % (lt, ln, len(b)))
    print(' | '.join(s)[:int(sys.argv[3]) if len(sys.argv) > 3 else 3000])
