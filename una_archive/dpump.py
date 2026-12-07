"""Задания архивации: выгрузка Data Pump на сервере (фоном), статус, лог, сжатие, остановка своих заданий."""
import base64
import datetime
import re

from . import config as C
from . import remote as R


def make_tag(cfg, profile, part):
    # имя задания Data Pump на 11g — не длиннее 30 символов: префикс_профиль_часть_ММДДЧЧММ
    stamp = datetime.datetime.now().strftime('%m%d%H%M')
    head = ('%s_%s_%s' % (cfg['job_prefix'], profile, part)).upper()[:30 - len(stamp) - 1]
    return '%s_%s' % (head.rstrip('_'), stamp)


EXPORT_SH = r'''#!/bin/bash
# una_archive: выгрузка Data Pump (один согласованный SCN), затем 7z. Запуск — фоном (nohup).
TAG=%(tag)s
D=%(remote_dir)s
export NLS_LANG=AMERICAN_AMERICA.AL32UTF8   # лог на английском и в UTF-8 (у oracle на сервере русский)
SCN=$(sqlplus -s / as sysdba <<'SQL' | grep -Eo '[0-9]{6,}' | tail -1
set heading off feedback off pagesize 0
select to_char(current_scn) from v$database;
exit
SQL
)
cat > /tmp/$TAG.par <<'EOF'
%(parfile)s
EOF
sed -i "s/__SCN__/$SCN/" /tmp/$TAG.par
echo "STATE=EXPORTING SCN=$SCN START=$(date '+%%F %%T')" > $D/${TAG}.state
expdp parfile=/tmp/$TAG.par > /dev/null 2>&1
RC=$?
echo "STATE=COMPRESSING SCN=$SCN EXPDP_RC=$RC" > $D/${TAG}.state
cd $D && %(remote_7z)s a -mx=5 -mmt=on ${TAG}.7z ${TAG}_*.dmp ${TAG}_exp.log > ${TAG}_7z.log 2>&1
echo "STATE=DONE SCN=$SCN EXPDP_RC=$RC 7Z_RC=$? END=$(date '+%%F %%T')" > $D/${TAG}.state
'''


NAME_RE = re.compile(r'^[A-Z][A-Z0-9_$#]*\.[A-Z][A-Z0-9_$#]*(\.[A-Z][A-Z0-9_$#]*)?$')


def sanitize_lines(prof, schemas):
    """Строки parfile для очистки: QUERY (без строк / фильтр) и REMAP_DATA (колонка -> '*')."""
    s = prof.get('sanitize') or {}
    out, notes = [], []
    own = lambda name: name.split('.')[0] in schemas
    for t in s.get('no_rows', []):
        if NAME_RE.match(t) and own(t):
            out.append('query=%s:"WHERE 1=0"' % t)
            notes.append('без строк: %s' % t)
    for t, where in s.get('where', {}).items():
        if NAME_RE.match(t) and own(t) and '"' not in where:
            out.append('query=%s:"%s"' % (t, where))
            notes.append('фильтр строк: %s %s' % (t, where))
    for c in s.get('blank_columns', []):
        if NAME_RE.match(c) and own(c) and c.count('.') == 2:
            out.append('remap_data=%s:%s.STAR' % (c, s['mask_package']))
            notes.append('колонка заменена на "*": %s' % c)
    return out, notes


def ensure_mask_package(cfg, prof):
    """Пакет-функция для REMAP_DATA в учебной схеме (DDL только в схеме профиля, не в источнике)."""
    pkg = (prof.get('sanitize') or {}).get('mask_package')
    if not pkg:
        return
    owner = pkg.split('.')[0]
    C.check_schemas(cfg, [owner])
    if owner not in prof['schemas']:
        raise ValueError('пакет маскировки должен лежать в схеме профиля: %s' % pkg)
    sql = ("create or replace package %s as\n  function star(p varchar2) return varchar2;\nend;\n/\n"
           "create or replace package body %s as\n  function star(p varchar2) return varchar2 is\n"
           "  begin\n    return case when p is null then null else '*' end;\n  end;\nend;\n/\n"
           "select status from dba_objects where owner='%s' and object_name='%s' and object_type='PACKAGE BODY';\nexit\n"
           % (pkg, pkg, owner, pkg.split('.')[1]))
    out = R.run_script_as_oracle(cfg, "sqlplus -s / as sysdba <<'SQL'\n" + sql + "SQL\n", 'una_archive_mask.sh')
    if 'VALID' not in out:
        raise R.RemoteError('пакет маскировки не создан: ' + out[-300:])


def start_export(cfg, profile, part='main'):
    """part = 'main' (схемы профиля) или 'aux' (вспомогательные схемы окружения). Возвращает тег задания."""
    prof = cfg['profiles'][profile]
    schemas = C.check_schemas(cfg, prof['schemas'] if part == 'main' else prof['aux'])
    tag = make_tag(cfg, profile, part)
    san, _notes = sanitize_lines(prof, schemas)
    if any(l.startswith('remap_data') for l in san):
        ensure_mask_package(cfg, prof)
    parfile = '\n'.join(["userid='/ as sysdba'", 'schemas=' + ','.join(schemas),
                         'directory=' + cfg['ora_directory'], 'dumpfile=%s_%%U.dmp' % tag,
                         'logfile=%s_exp.log' % tag, 'filesize=4G', 'job_name=' + tag,
                         'exclude=statistics', 'flashback_scn=__SCN__'] + san)
    sh = EXPORT_SH % {'tag': tag, 'remote_dir': cfg['remote_dir'], 'parfile': parfile,
                      'ora_directory': cfg['ora_directory'], 'remote_7z': cfg['remote_7z']}
    name = tag.lower() + '.sh'
    # кладём скрипт и запускаем фоном: nohup под oracle
    b64 = base64.b64encode(sh.encode('utf-8')).decode()
    u = cfg['oracle_os_user']
    R.run(cfg, 'echo %s | base64 -d > /tmp/%s && chown %s /tmp/%s && '
               'su - %s -c "nohup bash /tmp/%s > /tmp/%s.out 2>&1 &"' % (b64, name, u, name, u, name, name),
          timeout=60)
    return tag


def jobs(cfg, only_ours=False):
    """Задания Data Pump на сервере: [{owner, job, operation, mode, state, workers}]."""
    rows = R.query(cfg, "select owner_name||'|'||job_name||'|'||operation||'|'||job_mode||'|'||state||'|'||"
                        "degree from dba_datapump_jobs order by state, owner_name, job_name")
    out = []
    for r in rows:
        p = r.split('|')
        if len(p) < 6:
            continue
        j = dict(zip(('owner', 'job', 'operation', 'mode', 'state', 'degree'), p))
        if only_ours and not is_ours(cfg, j['job']):
            continue
        out.append(j)
    return out


def is_ours(cfg, job):
    return job.upper().startswith((cfg['job_prefix'].upper() + '_', 'TC01_'))


def progress(cfg, tag):
    """Ход задания: состояние из .state, долгие операции сессии, размер файлов."""
    if not re.match(r'^[A-Z0-9_]+$', tag):
        raise ValueError('bad tag')
    d = cfg['remote_dir']
    state = R.run(cfg, 'cat %s/%s.state 2>/dev/null; ls -l --time-style=+%%F_%%T %s/%s* 2>/dev/null'
                  % (d, tag, d, tag)).strip()
    lo = R.query(cfg, "select opname||'|'||sofar||'|'||totalwork||'|'||units||'|'||time_remaining "
                      "from v$session_longops where opname = '%s' and sofar < totalwork" % tag)
    return {'state': state, 'longops': lo}


def fetch_log(cfg, tag, lines=None):
    if not re.match(r'^[A-Z0-9_]+$', tag):
        raise ValueError('bad tag')
    path = '%s/%s_exp.log' % (cfg['remote_dir'], tag)
    cmd = ('tail -n %d %s' % (int(lines), path)) if lines else ('cat %s' % path)
    return R.run(cfg, cmd + ' 2>/dev/null || echo "(лог ещё не создан)"')


def list_remote(cfg):
    d = cfg['remote_dir']
    out = R.run(cfg, 'ls -l --time-style=+%%F_%%T %s 2>/dev/null | grep -E "(%s|TC01_ARCH)_"' % (d, cfg['job_prefix']))
    return [l for l in out.splitlines() if l.strip()]


def stop(cfg, tag):
    """Остановить СВОЁ задание (DBMS_DATAPUMP.STOP_JOB). Чужие задания не трогаем."""
    if not is_ours(cfg, tag) or not re.match(r'^[A-Z0-9_]+$', tag):
        raise ValueError('остановка разрешена только для своих заданий (%s_*, TC01_*)' % cfg['job_prefix'])
    sql = ("declare h number; begin h := dbms_datapump.attach('%s', 'SYS'); "
           "dbms_datapump.stop_job(h, 1, 0); end;\n/\nexit\n" % tag)
    script = "sqlplus -s / as sysdba <<'SQL'\n" + sql + "SQL\n"
    return R.run_script_as_oracle(cfg, script, 'una_archive_stop.sh', timeout=120)
