"""Setează o proprietate a unui nod de configurare în CLIENT@test (A$ADP), cu jurnal în H24_SETUP_LOG.
    python setprop.py <SECTION> <Nume> <valoare> [tip S|I|B]      (nodul se caută după SECTION)"""
import sys

import hdb

sec, name, val = sys.argv[1], sys.argv[2], sys.argv[3]
vt = sys.argv[4] if len(sys.argv) > 4 else 'S'
con = hdb.dev()
c = con.cursor()
c.execute("select obj_id from a$adm where section = :s", s=sec.upper())
oid = c.fetchone()[0]
c.execute("select nvl(svalue, to_char(ivalue)) from a$adp where obj_id = :o and key = :k", o=oid, k=name.upper())
old = c.fetchone()
col = {'S': 'svalue', 'I': 'ivalue', 'B': 'bvalue'}[vt]
if old is None:
    c.execute("insert into a$adp (obj_id, name, vtype, %s) values (:o, :n, :t, :v)" % col, o=oid, n=name, t=vt, v=val)
else:
    c.execute("update a$adp set %s = :v where obj_id = :o and key = :k" % col, v=val, o=oid, k=name.upper())
c.execute("insert into H24_SETUP_LOG (ts, step, info) values (sysdate, 'setprop', :i)",
          i='[%s] %s: %s -> %s' % (sec, name, old[0] if old else '(nou)', val))
con.commit()
print('[%s] %s: %s -> %s' % (sec, name, old[0] if old else '(nou)', val))
