"""O instrucțiune SQL în CLIENT@test într-o sesiune inițializată ca a clientului UNA (chain.session), cu jurnal.
    python sx.py "<sql>" "<de ce>" [cod document curent]"""
import sys

import chain
import hdb

sys.stdout.reconfigure(encoding='utf-8', errors='replace')
con = hdb.dev()
c = chain.session(con)
if len(sys.argv) > 3:
    c.execute("select sysfid, to_char(datamanual, 'DD.MM.YYYY') from tmdb_docs where cod = :d", d=int(sys.argv[3]))
    s, d = c.fetchone()
    c.execute("begin envun4.envsetvalue('UN$NRDOC', :n); envun4.envsetvalue('UN$SYSFID', :s); envun4.envsetvalue('UN$DATADOC', :d); end;",
              n=sys.argv[3], s=str(s), d=d)
c.execute("alter session set nls_date_format = 'DD.MM.YYYY'")
c.execute(sys.argv[1])
if c.description:
    for r in c:
        print(' | '.join('' if v is None else str(v) for v in r))
else:
    print('ok, rânduri:', c.rowcount)
    chain.log(c, 'sx', '%s -- %s' % (sys.argv[1], sys.argv[2]))
    con.commit()
