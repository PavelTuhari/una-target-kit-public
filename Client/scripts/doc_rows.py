"""Numără rândurile unui document în toate tabelele copiei care au coloana NRDOC (sau NRDOC_ID).  python doc_rows.py <cod>"""
import sys

import hdb

sys.stdout.reconfigure(encoding='utf-8', errors='replace')
doc = int(sys.argv[1])
c = hdb.dev().cursor()
c.execute("select c.table_name, c.column_name from user_tab_columns c join user_tables t on t.table_name = c.table_name "
          "where c.column_name in ('NRDOC', 'NRDOC_ID') and c.data_type = 'NUMBER' and t.temporary = 'N' order by 1")
for t, col in c.fetchall():
    try:
        c.execute('select count(*) from "%s" where "%s" = :d' % (t, col), d=doc)
        n = c.fetchone()[0]
        if n:
            print('%-34s %-9s %d' % (t, col, n))
    except Exception as e:  # noqa: BLE001
        print('%-34s !! %s' % (t, str(e).splitlines()[0][:80]))
