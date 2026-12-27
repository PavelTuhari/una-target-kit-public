-- Cum se tine azi evidenta salariilor in CLIENT (copie = productie la 12.11.2026): rulaje pe conturile 531x/533x/5347 — numai citire, SYSDBA
set pagesize 0 heading off linesize 400
select 'ACC|'||to_char(d.datamanual,'YYYY')||'|dt='||c.dt||'|ct='||c.ct||'|n='||count(*)||'|suma='||round(sum(c.suma))
from client.tmdb_cm c join client.tmdb_docs d on d.cod = c.nrdoc
where d.datamanual >= date'2025-01-01' and (c.ct in (5311,5312,5313,5331,5332,5333,5347) or c.dt in (5311,5312,5313,5331,5332,5333,5347)) and c.ct is not null
group by to_char(d.datamanual,'YYYY'), c.dt, c.ct order by 1;
select 'DOCT|'||d.sysfid||'|'||nvl((select max(m.name0) from client.a$adm m, client.a$adp p where p.obj_id=m.obj_id and p.key='DB ID' and p.ivalue=d.sysfid and m.obj_id not in (select dst_id from client.h24_adm_map)),'?')
  ||'|n='||count(distinct d.cod)||'|'||to_char(min(d.datamanual),'YYYY-MM')||'..'||to_char(max(d.datamanual),'YYYY-MM')
from client.tmdb_cm c join client.tmdb_docs d on d.cod = c.nrdoc
where d.datamanual >= date'2025-01-01' and c.ct = 5311 group by d.sysfid order by 1;
select 'SAL26|'||to_char(d.datamanual,'YYYY-MM')||'|ct5311='||round(sum(case when c.ct=5311 then c.suma end))||'|pers='||count(distinct case when c.ct=5311 then c.ctdep end)
  ||'|coduri='||count(distinct case when c.ct=5311 then c.ctsc end)
from client.tmdb_cm c join client.tmdb_docs d on d.cod = c.nrdoc
where d.datamanual >= date'2026-01-01' and c.ct = 5311 group by to_char(d.datamanual,'YYYY-MM') order by 1;
select 'COD26|'||c.ctsc||'|'||(select denumirea from client.tms_univers u where u.cod=c.ctsc)||'|n='||count(*)||'|suma='||round(sum(c.suma))
from client.tmdb_cm c join client.tmdb_docs d on d.cod = c.nrdoc
where d.datamanual >= date'2026-01-01' and c.ct = 5311 group by c.ctsc order by sum(c.suma) desc;
select 'DT26|dt='||c.dt||'|'||(select max(denumirea) from client.tms_pdc p where p.cont=c.dt and p.cont1=0)||'|suma='||round(sum(c.suma))
from client.tmdb_cm c join client.tmdb_docs d on d.cod = c.nrdoc
where d.datamanual >= date'2026-01-01' and c.ct = 5311 group by c.dt order by sum(c.suma) desc;
select 'RET26|ct='||c.ct||'|'||(select max(denumirea) from client.tms_pdc p where p.cont=c.ct and p.cont1=0)||'|sc='||c.ctsc||'|'||(select denumirea from client.tms_univers u where u.cod=c.ctsc)||'|suma='||round(sum(c.suma))
from client.tmdb_cm c join client.tmdb_docs d on d.cod = c.nrdoc
where d.datamanual >= date'2026-01-01' and c.dt in (5311,5313) and c.ct is not null group by c.ct, c.ctsc order by sum(c.suma) desc;
select 'MUNC|angajati cu data angajarii='||count(dataangintr)||'|eliberati='||count(dataelibintr)||'|cu IDNP='||count(kadr_fisc_cod)||'|max ang='||to_char(max(dataangintr),'YYYY-MM-DD') from client.tms_munc;
select 'ABS|'||to_char(max(d.datamanual),'YYYY-MM')||'|sysfid='||d.sysfid||'|n='||count(*) from client.tmdb_salar_absd1 a join client.tmdb_docs d on d.cod=a.nrdoc group by d.sysfid;
