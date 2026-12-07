r"""Obiectele DB ale modulului de salarii: MODEL@prod (numai citire) -> CLIENT@test.

Semințe: obiectele pomenite în configurația copiată care lipsesc în CLIENT (..\work\mod_plan.json, cheia «missing»)
+ tabelele de salarii care există numai în MODEL. Se adaugă închiderea dependențelor și triggerele obiectelor noi —
numai obiecte care LIPSESC în CLIENT; obiectele existente nu se ating aici.
Dicționarul MODEL (dependențe, triggere, obiecte) se ia ca SYSDBA prin SSH în ..\work\h24_*.txt (hq.py), pentru că
CLIENT nu vede DBA_* pe proddb.

    python db_port.py plan       # închiderea dependențelor, pe tipuri (numai citire)
    python db_port.py export     # expdp CONTENT=METADATA_ONLY pe proddb (ca SYSDBA; tabela master în SYS) + copie în dpdump testdb
    python db_port.py import     # impdp pe testdb cu REMAP_SCHEMA=MODEL:CLIENT (ce există se sare)
    python db_port.py columns    # coloanele care lipsesc în tabelele comune de salarii (ALTER TABLE ADD)
    python db_port.py compile    # recompilare și lista invalidelor dintre obiectele aduse
Manifest: ..\work\db_port_objects.json; jurnal: CLIENT.H24_SETUP_LOG.
"""
import os as _kos, sys as _ksys  # noqa: E401
_ksys.path.insert(0, _kos.path.dirname(_kos.path.abspath(__file__)))
import kitcfg  # noqa: E402,F401
import json
import os
import re
import sys
from collections import defaultdict

sys.path.insert(0, kitcfg.P('project_root'))
import hdb  # noqa: E402
from una_archive import config as C, remote as R  # noqa: E402

sys.stdout.reconfigure(encoding='utf-8', errors='replace')
WORK = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), 'work')
SRC, DST = 'MODEL', 'CLIENT'
SAL_TAB = re.compile(r'^TSLR|SALAR|^TMS_MUNC|^TMDB_PONTAJ')
# tabele comune la care se adaugă coloanele noi (salarii, pontaj, constante, control acces)
COL_TAB = re.compile(r'^TSLR|SALAR|^TMDB_SAL|^TMDB_SLR|^TMS_MUNC|^TMDB_PONTAJ|^UN9ACONTR|^TMS_CONST$|^UN9PRODTREE22D_OPER$')
SKIP_TAB = re.compile(r'(_OLD|_BACKUP|BU)$|^TABELA')        # copii de lucru ale clientului Model — nu se aduc
DUMP = 'h24_salary_meta.dmp'
BD_DIR, DEV_DIR = '/opt/db/oracle/admin/proddb/dpdump', '/opt/db/oracle/admin/testdb/dpdump'


def read(name):
    with open(os.path.join(WORK, name), encoding='utf-8-sig') as fh:
        return [l.rstrip('\r\n').split('|') for l in fh if '|' in l]


def closure(dc):
    plan = json.load(open(os.path.join(WORK, 'mod_plan.json'), encoding='utf-8'))
    src = defaultdict(dict)
    for n, t, st in read('h24_objects.txt'):
        src[n][t] = st
    dc.execute("select object_name, object_type from user_objects")
    dst = defaultdict(set)
    for n, t in dc:
        dst[n].add(t)
    deps = defaultdict(set)
    for n, t, rn, rt in read('h24_deps.txt'):
        deps[n].add(rn)
    trg_of = defaultdict(list)
    for t, tab, bt, st in read('h24_triggers.txt'):
        trg_of[tab].append(t)
    seeds = set(plan['missing']) | {n for n, ts in src.items() if 'TABLE' in ts and SAL_TAB.search(n) and n not in dst
                                    and not SKIP_TAB.search(n)}
    need, stack, why = set(), list(seeds), {}
    while stack:
        n = stack.pop()
        if n in need or n in dst or n not in src:
            continue
        need.add(n)
        nxt = set(deps.get(n, ()))
        for t in trg_of.get(n, ()):            # triggerele obiectului nou și ce cer ele
            nxt.add(t)
        for r in nxt:
            if r not in need and r not in dst and r in src:
                why.setdefault(r, n)
                stack.append(r)
    return src, dst, need, why, seeds


def groups(src, need):
    by = defaultdict(list)
    for n in sorted(need):
        for t in src[n]:
            by[t].append(n)
    return by


def plan(dc):
    src, dst, need, why, seeds = closure(dc)
    by = groups(src, need)
    print('semințe=%d, cu dependențe=%d obiecte (nume)' % (len(seeds), len(need)))
    for t in sorted(by):
        print('%-18s %d: %s' % (t, len(by[t]), ', '.join(by[t])[:1800]))
    extra = sorted(n for n in need if n not in seeds)
    print('aduse numai ca dependențe (%d): %s' % (len(extra), ', '.join('%s<-%s' % (n, why.get(n)) for n in extra)[:4000]))
    json.dump({t: v for t, v in by.items()}, open(os.path.join(WORK, 'db_port_objects.json'), 'w', encoding='utf-8'), indent=1)
    return by


def sh(cfg, script, name, timeout=3600):
    u = cfg['oracle_os_user']
    return R.run(cfg, 'umask 022; cat > /tmp/%s && chown %s /tmp/%s && su - %s -c "bash /tmp/%s"; rc=$?; rm -f /tmp/%s; '
                 'exit $rc' % (name, u, name, u, name, name), timeout=timeout,
                 stdin=script.replace('\r\n', '\n').encode('utf-8'))


def inlist(names):
    return ', '.join("'%s'" % n for n in names)


def export(dc):
    by = plan(dc)
    path = {'TABLE': 'TABLE', 'VIEW': 'VIEW', 'PACKAGE': 'PACKAGE', 'PROCEDURE': 'PROCEDURE', 'FUNCTION': 'FUNCTION',
            'SEQUENCE': 'SEQUENCE', 'TYPE': 'TYPE', 'SYNONYM': 'SYNONYM'}
    lines = ['DIRECTORY=DATA_PUMP_DIR', 'DUMPFILE=%s' % DUMP, 'LOGFILE=h24_salary_meta_exp.log', 'SCHEMAS=%s' % SRC,
             'CONTENT=METADATA_ONLY', 'JOB_NAME=H24_SAL_META_EXP', 'REUSE_DUMPFILES=YES']
    for t, p in path.items():
        if by.get(t):
            lines.append('INCLUDE=%s:"IN (%s)"' % (p, inlist(by[t])))
    par = '\n'.join(lines) + '\n'
    cfg = C.load()
    print(sh(cfg, "export NLS_LANG=AMERICAN_AMERICA.CL8MSWIN1251\ncat > /tmp/h24_exp.par <<'PAR'\n%sPAR\n"
             "expdp \\\"/ as sysdba\\\" parfile=/tmp/h24_exp.par > /tmp/h24_exp.out 2>&1; rm -f /tmp/h24_exp.par\n"
             "iconv -f cp1251 -t utf-8 %s/h24_salary_meta_exp.log | grep -E 'Обрабатывается|ORA-|Задание|Processing|Job' | tail -40\n"
             "cp -f %s/%s %s/%s && ls -la %s/%s\n" % (par, BD_DIR, BD_DIR, DUMP, DEV_DIR, DUMP, DEV_DIR, DUMP),
             'h24_exp.sh', 3600))


def import_(dc):
    par = '\n'.join(['DIRECTORY=DATA_PUMP_DIR', 'DUMPFILE=%s' % DUMP, 'LOGFILE=h24_salary_meta_imp.log',
                     'REMAP_SCHEMA=%s:%s' % (SRC, DST), 'JOB_NAME=H24_SAL_META_IMP', 'TABLE_EXISTS_ACTION=SKIP',
                     # sinonimele private (UN$SLDX, UN$URX) nu se aduc: ar acoperi obiectele UN4PUBLIC pentru tot codul CLIENT
                     # EXCLUDE=GRANT nu se pune: în dump nu sunt granturi și impdp se oprește cu ORA-39168
                     'EXCLUDE=STATISTICS', 'EXCLUDE=SYNONYM', 'TRANSFORM=OID:N', ''])
    cfg = C.load()
    print(sh(cfg, "export ORACLE_SID=testdb NLS_LANG=AMERICAN_AMERICA.CL8MSWIN1251\ncat > /tmp/h24_imp.par <<'PAR'\n%sPAR\n"
             "impdp \\\"/ as sysdba\\\" parfile=/tmp/h24_imp.par > /tmp/h24_imp.out 2>&1; rm -f /tmp/h24_imp.par\n"
             "iconv -f cp1251 -t utf-8 %s/h24_salary_meta_imp.log | grep -v -E 'ORA-39082' | tail -90\n" % (par, DEV_DIR),
             'h24_imp.sh', 3600))
    dc.execute("insert into H24_SETUP_LOG (ts, step, info) values (sysdate, 'db_port.import', "
               "'impdp metadata MODEL->CLIENT: h24_salary_meta.dmp (obiectele din work\\db_port_objects.json)')")
    dc.connection.commit()


def columns(pc, dc):
    q = ("select table_name, column_name, data_type, data_length, data_precision, data_scale, char_length, char_used "
         "from all_tab_columns where owner = :o order by table_name, column_id")
    pc.execute(q, o=SRC)
    src = defaultdict(list)
    for r in pc:
        if COL_TAB.search(r[0]):
            src[r[0]].append(r)
    dc.execute("select table_name, column_name from user_tab_columns")
    have = defaultdict(set)
    for t, c in dc:
        have[t].add(c)
    dc.execute("select table_name from user_tables")
    tabs = {r[0] for r in dc}
    n = 0
    for t, cols in sorted(src.items()):
        if t not in tabs:
            continue
        for _, c, dt, dl, dp, ds, cl, cu in cols:
            if c in have[t]:
                continue
            if dt == 'NUMBER':
                typ = 'NUMBER' + ('(%d,%d)' % (dp, ds) if dp is not None else '')
            elif dt in ('VARCHAR2', 'CHAR'):
                typ = '%s(%d%s)' % (dt, cl or dl, ' CHAR' if cu == 'C' else '')
            else:
                typ = dt
            ddl = 'alter table "%s" add ("%s" %s)' % (t, c, typ)
            try:
                dc.execute(ddl)
                dc.execute("insert into H24_SETUP_LOG (ts, step, info) values (sysdate, 'db_port.columns', :i)", i=ddl)
                n += 1
                print('  ' + ddl)
            except Exception as e:  # noqa: BLE001
                print('  !! %s: %s' % (ddl, str(e).splitlines()[0]))
    dc.connection.commit()
    print('coloane adăugate: %d' % n)


def compile_(dc):
    by = json.load(open(os.path.join(WORK, 'db_port_objects.json'), encoding='utf-8'))
    names = {n for v in by.values() for n in v}
    for _ in range(2):
        dc.execute("begin dbms_utility.compile_schema(user, false); end;")
    dc.execute("select object_type, object_name, status from user_objects where object_type not in ('INDEX','LOB')")
    got = defaultdict(dict)
    for t, n, st in dc:
        got[n][t] = st
    miss = sorted(n for n in names if n not in got)
    print('obiecte cerute=%d; lipsesc după import=%d %s' % (len(names), len(miss), miss))
    bad = sorted((n, t) for n in names if n in got for t, st in got[n].items() if st == 'INVALID')
    print('invalide dintre cele aduse: %d' % len(bad))
    for n, t in bad:
        dc.execute("select line, text from user_errors where name = :n and type = :t and rownum <= 2 order by sequence", n=n, t=t)
        print('  %-14s %-32s %s' % (t, n, ' || '.join('%s: %s' % (l, x.strip()[:140]) for l, x in dc.fetchall())))
    dc.execute("select count(*) from user_objects where status = 'INVALID'")
    print('invalide în toată schema: %d' % dc.fetchone()[0])


if __name__ == '__main__':
    step = sys.argv[1] if len(sys.argv) > 1 else ''
    d = hdb.dev()
    if step == 'plan':
        plan(d.cursor())
    elif step == 'export':
        export(d.cursor())
    elif step == 'import':
        import_(d.cursor())
    elif step == 'columns':
        columns(hdb.prod().cursor(), d.cursor())
    elif step == 'compile':
        compile_(d.cursor())
    else:
        sys.exit(__doc__)
