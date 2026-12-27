"""Cum sunt făcute tabelele configuratorului în CLIENT@test: view-uri, triggere, indexuri, secvențe — numai citire."""
import sys

import hdb

sys.stdout.reconfigure(encoding='utf-8', errors='replace')
c = hdb.dev().cursor()
for v in ('A$ADM$V', 'A$ADP$V', 'A$REPS$V', 'A$FORMS$V', 'A$JOURNALS$V'):
    c.execute("select text from user_views where view_name = :v", v=v)
    r = c.fetchone()
    print('=== VIEW', v, '\n', r[0] if r else None)
c.execute("select trigger_name, table_name, trigger_type, triggering_event, status from user_triggers "
          "where table_name like 'A$%' order by table_name, trigger_name")
for r in c.fetchall():
    print('TRG', r)
c.execute("select index_name, table_name, uniqueness from user_indexes where table_name in ('A$ADM','A$ADP','A$LOB','A$ADS','A$ABC','A$ACT')")
for r in c.fetchall():
    c2 = c.connection.cursor()
    c2.execute("select column_name from user_ind_columns where index_name = :i order by column_position", i=r[0])
    print('IDX', r, [x[0] for x in c2])
c.execute("select constraint_name, table_name, constraint_type, r_constraint_name, delete_rule from user_constraints "
          "where table_name in ('A$ADM','A$ADP','A$LOB','A$ADS') and constraint_type in ('P','U','R')")
for r in c.fetchall():
    print('CON', r)
c.execute("select sequence_name, last_number from user_sequences where sequence_name like 'A$%' or sequence_name like '%ADM%'")
print('SEQ', c.fetchall())
c.execute("select max(obj_id), count(*) from a$adm")
print('ADM max/count', c.fetchall())
c.execute("select column_name, data_type from user_tab_columns where table_name = 'A$ACT' order by column_id")
print('A$ACT', c.fetchall())
c.execute("select column_name, data_type, data_length from user_tab_columns where table_name = 'XGRIDPROP' order by column_id")
print('XGRIDPROP', c.fetchall())
