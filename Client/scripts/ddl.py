"""O instrucțiune DDL / DML în CLIENT@test, cu jurnal în H24_SETUP_LOG:  python ddl.py "<sql>" "<de ce>" """
import sys

import hdb

con = hdb.dev()
c = con.cursor()
c.execute(sys.argv[1])
print('ok, rânduri:', c.rowcount)
c.execute("insert into H24_SETUP_LOG (ts, step, info) values (sysdate, 'ddl', :i)", i=('%s -- %s' % (sys.argv[1], sys.argv[2]))[:3900])
con.commit()
