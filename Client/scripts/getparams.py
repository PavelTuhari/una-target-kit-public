"""Arborele pe care îl primește clientul UNA (a$util.get_params) pentru un utilizator, scris în ..\\work\\params_<KIND>.txt
    python getparams.py SETUPS|DOCS|REPORTS|RIGHTS [login]"""
import os
import sys

import hdb

kind = sys.argv[1].upper()
login = sys.argv[2] if len(sys.argv) > 2 else 'Automat'
con = hdb.dev()
c = con.cursor()
c.execute("select u.obj_id, (select value from a$adp$v where obj_id = u.obj_id and key = 'ID') from a$adm u where u.obj_type = 7 "
          "and u.obj_subtype = 0 and exists (select 1 from a$adp p where p.obj_id = u.obj_id and p.key = 'USERNAME' and upper(p.svalue) = upper(:l))", l=login)
oid, uid = c.fetchone()
c.execute("begin envun4.envsetvalue('param_userid', :u); envun4.envsetvalue('param_username', :l); envun4.envsetvalue('A$UTIL.USER.OBJ_ID', :o); end;",
          u=str(uid), l=login, o=str(oid))
c.execute("select a$util.get_params(:k) from dual", k=kind)
txt = c.fetchone()[0].read()
fn = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), 'work', 'params_%s.txt' % kind)
open(fn, 'w', encoding='utf-8', newline='').write(txt)
print(fn, len(txt))
