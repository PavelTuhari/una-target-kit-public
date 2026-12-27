-- Cat de departe e CLIENT de MODEL (proddb, numai citire): surse PL/SQL comune, coloane, obiecte
set pagesize 0 heading off linesize 300
with s as (select owner, name, type, count(*) n, sum(ora_hash(rtrim(replace(replace(text,chr(13)),chr(10))))) h
           from dba_source where owner in ('CLIENT','MODEL') and type in ('PACKAGE','PACKAGE BODY','PROCEDURE','FUNCTION','TRIGGER','TYPE','TYPE BODY')
           group by owner, name, type),
     j as (select a.type, a.name, a.n na, b.n nb, case when a.h = b.h and a.n = b.n then 1 else 0 end same
           from s a join s b on a.name = b.name and a.type = b.type where a.owner = 'CLIENT' and b.owner = 'MODEL')
select 'SRC|'||type||'|common='||count(*)||'|identical='||sum(same)||'|different='||sum(1-same) from j group by type order by 1;
select 'ONLY|'||o||'|'||type||'|'||count(*) from (
  select 'CLIENT' o, type, name from dba_source where owner='CLIENT' and line=1 and (name,type) not in (select name,type from dba_source where owner='MODEL' and line=1)
  union all
  select 'MODEL', type, name from dba_source where owner='MODEL' and line=1 and (name,type) not in (select name,type from dba_source where owner='CLIENT' and line=1))
group by o, type order by 1;
select 'COLS|common tables='||count(distinct a.table_name) from dba_tables a join dba_tables b on b.table_name=a.table_name where a.owner='CLIENT' and b.owner='MODEL';
select 'COLS|missing in CLIENT='||count(*)||'|tables='||count(distinct c.table_name) from dba_tab_columns c
 where c.owner='MODEL' and exists (select 1 from dba_tables t where t.owner='CLIENT' and t.table_name=c.table_name)
   and exists (select 1 from dba_tables t where t.owner='MODEL' and t.table_name=c.table_name)
   and not exists (select 1 from dba_tab_columns h where h.owner='CLIENT' and h.table_name=c.table_name and h.column_name=c.column_name);
select 'COLS|missing in MODEL='||count(*)||'|tables='||count(distinct c.table_name) from dba_tab_columns c
 where c.owner='CLIENT' and exists (select 1 from dba_tables t where t.owner='MODEL' and t.table_name=c.table_name)
   and exists (select 1 from dba_tables t where t.owner='CLIENT' and t.table_name=c.table_name)
   and not exists (select 1 from dba_tab_columns h where h.owner='MODEL' and h.table_name=c.table_name and h.column_name=c.column_name);
select 'VIEWS|common='||count(*) from dba_views a join dba_views b on b.view_name=a.view_name where a.owner='CLIENT' and b.owner='MODEL';
select 'VIEWS|common, different column list='||count(*) from (
 select a.view_name from dba_views a join dba_views b on b.view_name=a.view_name where a.owner='CLIENT' and b.owner='MODEL'
 and (select count(*) from dba_tab_columns where owner='CLIENT' and table_name=a.view_name) <> (select count(*) from dba_tab_columns where owner='MODEL' and table_name=a.view_name));
select 'UN4PUBLIC|'||object_type||'|'||count(*)||'|'||to_char(max(last_ddl_time),'YYYY-MM-DD') from dba_objects where owner='UN4PUBLIC' group by object_type order by 1;
