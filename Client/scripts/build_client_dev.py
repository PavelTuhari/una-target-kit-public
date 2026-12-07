r"""CLIENT@test = copie de test a schemei de producție CLIENT@prod, din arhiva de noapte (Data Pump, 7z).

Sarcina proprietarului (13.11.2026): copie pe testdb pentru testarea modulului de salarii.
Sursa CLIENT@prod NU se modifică: se citește numai arhiva /mnt/md4/backups/proddb_schemas/CLIENT_<data>.7z.
Pe testdb se creează numai schema CLIENT (impdp ca SYSDBA; tabela master a jobului este în SYS).
Nu se copiază: db link-ul CLIENT_FRONT.WORLD (frontul de producție al restaurantului), joburile, statisticile.

    python build_client_dev.py extract            # scoate dump-ul din 7z în DATA_PUMP_DIR al testdb
    python build_client_dev.py import             # pornește impdp detașat (refuză dacă CLIENT există pe testdb)
    python build_client_dev.py status             # sfârșitul jurnalului impdp
    python build_client_dev.py post               # granturi ca în producție, compilare, statistici
    python build_client_dev.py verify             # comparație obiecte / rânduri cu producția (numai citire)
"""
import os as _kos, sys as _ksys  # noqa: E401
_ksys.path.insert(0, _kos.path.dirname(_kos.path.abspath(__file__)))
import kitcfg  # noqa: E402,F401
import os
import sys

sys.path.insert(0, kitcfg.P('project_root'))
sys.stdout.reconfigure(encoding='utf-8', errors='replace')
from una_archive import config as C, remote as R  # noqa: E402

SCHEMA = 'CLIENT'
ARCH_DIR = '/mnt/md4/backups/proddb_schemas'
DP_DIR = '/opt/db/oracle/admin/testdb/dpdump'
LANG = os.environ.get('UNA_LANG', 'ro')[:2].lower()
MSG = {
    'exists': {'ro': 'Schema %s există deja pe testdb — importul nu se pornește.',
               'ru': 'Схема %s уже есть на testdb — импорт не запускается.',
               'en': 'Schema %s already exists on testdb — import not started.'},
    'started': {'ro': 'impdp pornit detașat; jurnal: %s', 'ru': 'impdp запущен отдельно; журнал: %s',
                'en': 'impdp started detached; log: %s'},
    'noarch': {'ro': 'Nu există arhivă CLIENT_*.7z', 'ru': 'Нет архива CLIENT_*.7z', 'en': 'No CLIENT_*.7z archive'},
}


def t(key, *a):
    m = MSG[key].get(LANG, MSG[key]['ro'])
    return m % a if a else m


def sh(cfg, script, name, timeout=3600):
    """Script bash sub oracle, trimis prin stdin (fără limite de linie de comandă)."""
    u = cfg['oracle_os_user']
    return R.run(cfg, 'umask 022; cat > /tmp/%s && chown %s /tmp/%s && su - %s -c "bash /tmp/%s"; rc=$?; rm -f /tmp/%s; '
                 'exit $rc' % (name, u, name, u, name, name), timeout=timeout,
                 stdin=script.replace('\r\n', '\n').encode('utf-8'))


def sqldev(cfg, body, name='client_dev_sql.sh', timeout=3600):
    """SQL*Plus ca SYSDBA pe testdb."""
    return sh(cfg, "export ORACLE_SID=testdb NLS_LANG=AMERICAN_AMERICA.AL32UTF8\nsqlplus -s / as sysdba <<'SQL'\n"
              "set pagesize 0 linesize 4000 feedback off heading off trimspool on serveroutput on size unlimited\n"
              + body + "\nexit\nSQL\n", name, timeout)


def latest(cfg):
    out = sh(cfg, "ls -1 %s/%s_20*.7z 2>/dev/null | sort | tail -1\n" % (ARCH_DIR, SCHEMA), 'client_ls.sh', 120).strip()
    if not out:
        sys.exit(t('noarch'))
    return out, os.path.basename(out)[:-3]          # cale, «CLIENT_2026-11-12_20-29»


def extract(cfg):
    arch, base = latest(cfg)
    print(sh(cfg, "cd %s && 7za e -y %s '%s_01.dmp' | tail -4 && ls -la --time-style=long-iso %s_01.dmp\n"
             % (DP_DIR, arch, base, base), 'client_x.sh', 3600))


def start_import(cfg):
    n = sqldev(cfg, "select 'N='||count(*) from dba_users where username='%s';" % SCHEMA)
    if 'N=0' not in n:
        sys.exit(t('exists', SCHEMA))
    _, base = latest(cfg)
    log = base + '_imp_dev.log'
    par = '\n'.join(['DIRECTORY=DATA_PUMP_DIR', 'DUMPFILE=%s_01.dmp' % base, 'LOGFILE=%s' % log,
                     'SCHEMAS=%s' % SCHEMA, 'JOB_NAME=CLIENT_IMP_DEV', 'METRICS=YES',
                     # EXCLUDE=JOB nu se pune: în dump nu sunt joburi și impdp se oprește cu ORA-39168
                     'EXCLUDE=DB_LINK', 'EXCLUDE=STATISTICS', ''])
    sh(cfg, "export ORACLE_SID=testdb NLS_LANG=AMERICAN_AMERICA.CL8MSWIN1251\ncat > %(d)s/client_imp_dev.par <<'PAR'\n%(p)sPAR\n"
       "cd %(d)s && nohup impdp \\\"/ as sysdba\\\" parfile=%(d)s/client_imp_dev.par > %(d)s/client_imp_dev.out 2>&1 < /dev/null &\n"
       "sleep 5; echo started\n" % {'d': DP_DIR, 'p': par}, 'client_imp.sh', 300)
    print(t('started', DP_DIR + '/' + log))


def import_rest(cfg):
    """A doua trecere: impdp s-a oprit la view-ul VXLOCKCONTS_USR1 (ORA-39126 în PUT_DDLS, jobul nu se poate relua).
    Se reia tot importul: ce există se sare (TABLE_EXISTS_ACTION=SKIP, ORA-31684), view-ul cu probleme se exclude
    și se creează separat din DDL-ul de producție (pasul post)."""
    # View-urile nu se mai iau din dump (mai multe cad cu LPX-00216): le creează views_from_prod.py ÎNAINTE de acest pas,
    # ca triggerele INSTEAD OF să aibă pe ce se crea.
    _, base = latest(cfg)
    par = '\n'.join(['DIRECTORY=DATA_PUMP_DIR', 'DUMPFILE=%s_01.dmp' % base, 'LOGFILE=%s_imp_dev2.log' % base,
                     'SCHEMAS=%s' % SCHEMA, 'JOB_NAME=CLIENT_IMP_DEV3', 'METRICS=YES', 'TABLE_EXISTS_ACTION=SKIP',
                     'EXCLUDE=DB_LINK', 'EXCLUDE=STATISTICS', 'EXCLUDE=VIEW', ''])
    print(sh(cfg, "export ORACLE_SID=testdb NLS_LANG=AMERICAN_AMERICA.CL8MSWIN1251\ncat > %(d)s/client_imp_dev2.par <<'PAR'\n%(p)sPAR\n"
             "cd %(d)s && impdp \\\"/ as sysdba\\\" parfile=%(d)s/client_imp_dev2.par > %(d)s/client_imp_dev2.out 2>&1 < /dev/null\n"
             "iconv -f cp1251 -t utf-8 %(d)s/%(b)s_imp_dev2.log | grep -E 'Обрабатывается|Завершено|ORA-|Задание' "
             "| grep -v -E 'ORA-39082|ORA-31684|ORA-39111|ORA-39151' | tail -60\n"
             % {'d': DP_DIR, 'p': par, 'b': base}, 'client_imp2.sh', 7200))


def sysgrants(cfg):
    """Drepturile pe obiecte SYS pe care CLIENT le are în producție (lista citită din proddb, 13.11.2026).
    Directorul CLIENT_XML (schimb de fișiere al producției) NU se creează pe testdb. UTL_HTTP se dă numai ca
    pachetele să compileze: CLIENT nu este în ACL-urile de rețea ale testdb, deci apelurile externe nu pleacă."""
    objs = [('EXECUTE', 'DBMS_RLS'), ('EXECUTE', 'DBMS_ALERT'), ('EXECUTE', 'DBMS_PIPE'), ('EXECUTE', 'DBMS_LOCK'),
            ('EXECUTE', 'UTL_HTTP'), ('SELECT', 'DBA_POLICIES'), ('SELECT', 'DBA_OBJECTS'), ('SELECT', 'V_$OPEN_CURSOR'),
            ('SELECT', 'V_$SQLTEXT_WITH_NEWLINES'), ('SELECT', 'V_$STATNAME'), ('SELECT', 'V_$SESSTAT'),
            ('SELECT', 'V_$LOCK'), ('SELECT', 'V_$TRANSACTION'), ('SELECT', 'V_$SESSION')]
    body = '\n'.join('grant %s on SYS."%s" to %s;' % (p, o, SCHEMA) for p, o in objs)
    body += ("\nselect 'GRANTS|'||count(*) from dba_tab_privs where grantee='%s';"
             "\nselect 'ACL|'||count(*) from dba_network_acl_privileges where principal='%s';" % (SCHEMA, SCHEMA))
    print(sqldev(cfg, body))


def status(cfg):
    _, base = latest(cfg)
    print(sh(cfg, "f=%s/%s_imp_dev.log; ls -la --time-style=long-iso $f; grep -c 'ORA-' $f; "
             "iconv -f cp1251 -t utf-8 $f | tail -%s; pgrep -fl 'impdp' | sed 's/ .*//' | head -3\n"
             % (DP_DIR, base, sys.argv[2] if len(sys.argv) > 2 else '12'), 'client_st.sh', 300))


if __name__ == '__main__':
    cfg = C.load()
    step = sys.argv[1] if len(sys.argv) > 1 else ''
    if step == 'extract':
        extract(cfg)
    elif step == 'import':
        start_import(cfg)
    elif step == 'import2':
        import_rest(cfg)
    elif step == 'sysgrants':
        sysgrants(cfg)
    elif step == 'status':
        status(cfg)
    else:
        sys.exit(__doc__)
