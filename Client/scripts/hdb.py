"""Conexiuni oracledb (thick, clientul Oracle 26ai local) pentru sarcina Client.

    prod()  — CLIENT@prod, producție: NUMAI SELECT (sesiunea se pune READ ONLY)
    dev()   — CLIENT@test, copia de test (aici se lucrează)
Parola se citește din «client connection.txt» al proprietarului (rândul «client: …») și nu se afișează.
"""
import os as _kos, sys as _ksys  # noqa: E401
_ksys.path.insert(0, _kos.path.dirname(_kos.path.abspath(__file__)))
import kitcfg  # noqa: E402,F401
import os

ROOT = kitcfg.P('project_root')
HOME = kitcfg.P('oracle_home')
TNS = kitcfg.P('tns_admin')
_inited = False


def _pw(user=None):
    user = (user or kitcfg.get('pwkey')).lower()
    with open(kitcfg.get('pwfile'), encoding='utf-8-sig') as fh:
        for line in fh:
            if ':' in line and line.split(':', 1)[0].strip().lower() == user:
                return line.split(':', 1)[1].strip()
    raise SystemExit('pwfile: nu există rândul «%s:»' % user)


def _connect(dsn):
    global _inited
    import oracledb
    if not _inited:
        os.environ['TNS_ADMIN'] = TNS
        os.environ.setdefault('NLS_LANG', 'AMERICAN_AMERICA.AL32UTF8')
        oracledb.init_oracle_client(lib_dir=os.path.join(HOME, 'bin'))
        _inited = True
    return oracledb.connect(user=kitcfg.get('schema'), password=_pw(), dsn=dsn)


def prod():
    con = _connect(kitcfg.get('dsn_source'))
    con.cursor().execute('set transaction read only')
    return con


def dev():
    con = _connect(kitcfg.get('dsn_target'))
    cur = con.cursor()
    cur.execute("select sys_context('userenv','db_name') from dual")
    if cur.fetchone()[0].upper() != kitcfg.get('target_db_name').upper():      # plasă de siguranță: scrierea numai pe testdb
        raise SystemExit('dev(): baza nu este ' + kitcfg.get('target_db_name'))
    return con
