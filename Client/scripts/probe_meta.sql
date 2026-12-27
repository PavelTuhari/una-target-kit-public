-- Structura metadatelor UNA (configurator) in MODEL si CLIENT pe proddb — numai citire
set pagesize 0 heading off
select 'COL|'||table_name||'|'||column_id||'|'||column_name||'|'||data_type||'('||data_length||')' from dba_tab_columns
 where owner='MODEL' and table_name in ('A$ADP','A$ADM','A$ADS','A$ABC','A$LOB','A$ENV','UN4SYS_DATA','XVERSIONS','XSCHEMASTATE','TMS_SYSF','TMS_SYS1')
 order by table_name, column_id;
select 'ROWS|'||owner||'|'||table_name||'|'||num_rows from dba_tables where owner in ('CLIENT','MODEL')
 and table_name in ('A$ADP','A$ADM','A$ADS','A$ABC','A$LOB','A$ENV','UN4SYS_DATA','XVERSIONS','XSCHEMASTATE','TMS_SYSF','TMS_SYS1','XLOG_PRINT') order by 3,2;
select 'XV|MODEL|'||x.* from (select * from MODEL.XVERSIONS order by 1 desc) x where rownum<=0;
