-- Versiunile UNA (XVERSIONS) in CLIENT si MODEL pe proddb, depozitul UN4$REPOZITAR — numai citire
set pagesize 0 heading off linesize 400
select 'XV|CLIENT|n='||count(*)||'|min='||min(id)||'|max='||max(id)||'|'||to_char(min(data),'YYYY-MM-DD')||'..'||to_char(max(data),'YYYY-MM-DD') from CLIENT.XVERSIONS;
select 'XV|MODEL|n='||count(*)||'|min='||min(id)||'|max='||max(id)||'|'||to_char(min(data),'YYYY-MM-DD')||'..'||to_char(max(data),'YYYY-MM-DD') from MODEL.XVERSIONS;
select 'XVY|'||o||'|'||y||'|'||n from (select 'CLIENT' o, to_char(data,'YYYY') y, count(*) n from CLIENT.XVERSIONS group by to_char(data,'YYYY')
 union all select 'MODEL', to_char(data,'YYYY'), count(*) from MODEL.XVERSIONS group by to_char(data,'YYYY')) order by 1;
select 'MISS|in MODEL not in CLIENT='||count(*)||'|sal='||sum(case when upper(dbms_lob.substr(slistobj_plsql,2000,1)) like '%SLR%' or upper(dbms_lob.substr(slistobj_plsql,2000,1)) like '%SAL%' then 1 else 0 end)
 from MODEL.XVERSIONS h where not exists (select 1 from CLIENT.XVERSIONS z where z.id=h.id);
select 'MISS2|in CLIENT not in MODEL='||count(*) from CLIENT.XVERSIONS h where not exists (select 1 from MODEL.XVERSIONS z where z.id=h.id);
select 'SCH|'||o||'|'||nvl(schema,'-')||'|'||n from (select 'CLIENT' o, schema, count(*) n from CLIENT.XVERSIONS group by schema union all select 'MODEL', schema, count(*) from MODEL.XVERSIONS group by schema) order by 1;
select 'LAST|CLIENT|'||id||'|'||to_char(data,'YYYY-MM-DD')||'|'||idprogrammer||'|'||dbms_lob.getlength(stext_script)||'|'||dbms_lob.getlength(stext_plsql)||'|'||replace(dbms_lob.substr(slistobj_plsql,150,1),chr(10),' ')
 from (select * from CLIENT.XVERSIONS order by id desc) where rownum<=6;
select 'LAST|MODEL|'||id||'|'||to_char(data,'YYYY-MM-DD')||'|'||idprogrammer||'|'||dbms_lob.getlength(stext_script)||'|'||dbms_lob.getlength(stext_plsql)||'|'||replace(dbms_lob.substr(slistobj_plsql,150,1),chr(10),' ')
 from (select * from MODEL.XVERSIONS order by id desc) where rownum<=6;
select 'REPO|'||object_type||'|'||count(*) from dba_objects where owner='UN4$REPOZITAR' group by object_type;
select 'REPOT|'||table_name||'|'||num_rows from dba_tables where owner='UN4$REPOZITAR' order by num_rows desc nulls last;
select 'DBID|'||owner||'|'||table_name||'|'||num_rows from dba_tables where table_name in ('XVERS_DBID','XVERSIONS_LOG','XVERSIONS') and owner in ('CLIENT','MODEL','UN4PUBLIC','UN4$REPOZITAR');
select 'ENV|CLIENT|'||name||'='||substr(value,1,120) from CLIENT.A$ENV where rownum<=40;
