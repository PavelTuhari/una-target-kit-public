-- Examinarea salariilor in CLIENT@test (copie = productie la 12.11.2026) — numai citire, ca SYSDBA (fara filtrul VPD)
set pagesize 0 heading off linesize 400
select 'CNT|TMS_MUNC|'||count(*) from client.tms_munc;
select 'CNT|UNIVERS O/R activi|'||count(*) from client.tms_univers where tip='O' and gr1='R' and isarhiv is null;
select 'CNT|UNIVERS O/R arhiva|'||count(*) from client.tms_univers where tip='O' and gr1='R' and isarhiv is not null;
select 'CNT|TSLRPRM_CALCD|'||count(*)||'|'||to_char(min(datastart),'YYYY-MM')||'..'||to_char(max(datastart),'YYYY-MM')||'|pers='||count(distinct sc_munc) from client.tslrprm_calcd;
select 'CNT|TSLRPRM_CALCM|'||count(*) from client.tslrprm_calcm;
select 'CNT|TSLRPRM_SCUTIRI|'||count(*) from client.tslrprm_scutiri;
select 'CNT|TSLRPRM_LINKM|'||count(*) from client.tslrprm_linkm;
select 'CNT|TSLRPRM_LINKD|'||count(*) from client.tslrprm_linkd;
select 'CNT|TSLRPRM_CALENDM|'||count(*) from client.tslrprm_calendm;
select 'CNT|TSLRPRM_CALENDDL|'||count(*)||'|'||to_char(min(data),'YYYY-MM')||'..'||to_char(max(data),'YYYY-MM') from client.tslrprm_calenddl;
select 'CNT|T/SAL|'||count(*) from client.tms_univers where tip='T' and gr1='SAL';
select 'DOC|'||d.sysfid||'|'||count(*)||'|'||to_char(min(d.datamanual),'YYYY-MM')||'..'||to_char(max(d.datamanual),'YYYY-MM')||'|'||
  (select max(m.name0) from client.a$adm m, client.a$adp p where p.obj_id=m.obj_id and p.key='DB ID' and nvl(p.ivalue, case when regexp_like(p.svalue,'^-?\d+$') then to_number(p.svalue) end)=d.sysfid)
from client.tmdb_docs d
where d.sysfid in (select nvl(p.ivalue, case when regexp_like(p.svalue,'^-?\d+$') then to_number(p.svalue) end) from client.a$adm m, client.a$adp p
                   where p.obj_id=m.obj_id and p.key='DB ID' and m.parent_id in (select obj_id from client.a$adm where section in ('455:0:CADRE_DOCS','455:0:SLR_DOCS','CADRI_DOCS1','SALARY_DOCS')))
group by d.sysfid order by 1;
select 'TAB|'||table_name||'|'||num_rows from dba_tables where owner='CLIENT' and num_rows>0 and (table_name like 'TMDB_SAL%' or table_name like 'TMDB_SLR%' or table_name like 'TSLR%' or table_name like 'TMS_MUNC%' or table_name like 'TMDB_CST%' or table_name like 'UN9ACONTR%' or table_name like 'TMDB_MUNC%') order by 1;
select 'COLS|TSLRPRM_CALCD|'||listagg(column_name,',') within group (order by column_id) from dba_tab_columns where owner='CLIENT' and table_name='TSLRPRM_CALCD';
select 'COLS|TMS_MUNC|'||listagg(column_name,',') within group (order by column_id) from dba_tab_columns where owner='CLIENT' and table_name='TMS_MUNC';
