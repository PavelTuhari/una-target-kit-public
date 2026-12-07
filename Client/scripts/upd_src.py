r"""Actualizarea codului existent din CLIENT@test la versiunea MODEL@prod (pachete, funcții, proceduri, view-uri).

MODEL se citește numai (expdp CONTENT=METADATA_ONLY ca SYSDBA, tabela master în SYS); pe testdb impdp SQLFILE
produce scriptul DDL cu REMAP_SCHEMA=MODEL:CLIENT, care se execută aici ca CLIENT cu CREATE OR REPLACE.
Sursa veche se păstrează: tabela CLIENT.H24_SRC_BAK (tag, name, type, line, text) + fișiere în ..\work\src_bak\<tag>\.

    python upd_src.py baseline                 # starea obiectelor înainte de actualizări -> ..\work\baseline_status.json
    python upd_src.py fetch <tag> NUME...      # scoate DDL-ul obiectelor din MODEL -> ..\work\h24_src\<tag>.sql
    python upd_src.py apply <tag> [--only-existing | --only-new]
    python upd_src.py status                   # ce era valid la baseline și acum nu mai e (regresii) + rezumat
    python upd_src.py restore <tag>            # pune înapoi sursa veche a obiectelor înlocuite la <tag>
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
BD_DIR, DEV_DIR = '/opt/db/oracle/admin/proddb/dpdump', '/opt/db/oracle/admin/testdb/dpdump'
PLSQL = ('PACKAGE', 'PACKAGE BODY', 'PROCEDURE', 'FUNCTION', 'TRIGGER', 'TYPE', 'TYPE BODY')


def sh(cfg, script, name, timeout=3600):
    u = cfg['oracle_os_user']
    return R.run(cfg, 'umask 022; cat > /tmp/%s && chown %s /tmp/%s && su - %s -c "bash /tmp/%s"; rc=$?; rm -f /tmp/%s; '
                 'exit $rc' % (name, u, name, u, name, name), timeout=timeout,
                 stdin=script.replace('\r\n', '\n').encode('utf-8'))


def src_types():
    out = defaultdict(set)
    with open(os.path.join(WORK, 'h24_objects.txt'), encoding='utf-8-sig') as fh:
        for l in fh:
            p = l.rstrip('\r\n').split('|')
            if len(p) == 3:
                out[p[0]].add(p[1])
    return out


def fetch(tag, names):
    if not re.match(r'^[a-z0-9_]+$', tag):
        raise SystemExit('tag: numai litere mici, cifre, _')
    st = src_types()
    by = defaultdict(list)
    for n in names:
        for t in st.get(n, ()):
            if t in ('PACKAGE', 'PROCEDURE', 'FUNCTION', 'VIEW', 'TYPE', 'SEQUENCE', 'TRIGGER'):
                by[t].append(n)
        if n not in st:
            print('  (nu există în %s: %s)' % (SRC, n))
    if not by:
        # fără filtru INCLUDE expdp ar scoate TOATĂ schema, iar «apply» ar înlocui tot codul copiei (greșeala din 13.11.2026)
        raise SystemExit('niciun obiect de adus: numele nu există în %s — nu se exportă nimic' % SRC)
    lines = ['DIRECTORY=DATA_PUMP_DIR', 'DUMPFILE=h24_%s.dmp' % tag, 'LOGFILE=h24_%s_exp.log' % tag, 'SCHEMAS=%s' % SRC,
             'CONTENT=METADATA_ONLY', 'JOB_NAME=H24_%s_E' % tag.upper()[:20], 'REUSE_DUMPFILES=YES']
    for t, v in by.items():
        lines.append('INCLUDE=%s:"IN (%s)"' % (t, ', '.join("'%s'" % n for n in v)))
    imp = '\n'.join(['DIRECTORY=DATA_PUMP_DIR', 'DUMPFILE=h24_%s.dmp' % tag, 'LOGFILE=h24_%s_sqlfile.log' % tag,
                     'SQLFILE=h24_%s.sql' % tag, 'REMAP_SCHEMA=%s:%s' % (SRC, DST), 'JOB_NAME=H24_%s_S' % tag.upper()[:20], ''])
    cfg = C.load()
    out = sh(cfg, "export NLS_LANG=AMERICAN_AMERICA.CL8MSWIN1251\ncat > /tmp/h24_e.par <<'PAR'\n%s\nPAR\n"
             "expdp \\\"/ as sysdba\\\" parfile=/tmp/h24_e.par > /tmp/h24_e.out 2>&1\n"
             "iconv -f cp1251 -t utf-8 %s/h24_%s_exp.log | grep -E 'ORA-|Задание' | tail -5 >&2\n"
             "cp -f %s/h24_%s.dmp %s/ && export ORACLE_SID=testdb\ncat > /tmp/h24_s.par <<'PAR'\n%sPAR\n"
             "rm -f %s/h24_%s.sql; impdp \\\"/ as sysdba\\\" parfile=/tmp/h24_s.par > /tmp/h24_s.out 2>&1\n"
             "rm -f /tmp/h24_e.par /tmp/h24_s.par; iconv -f cp1251 -t utf-8 %s/h24_%s.sql\n"
             % ('\n'.join(lines), BD_DIR, tag, BD_DIR, tag, DEV_DIR, imp, DEV_DIR, tag, DEV_DIR, tag), 'h24_fetch.sh', 3600)
    os.makedirs(os.path.join(WORK, 'h24_src'), exist_ok=True)
    fn = os.path.join(WORK, 'h24_src', tag + '.sql')
    with open(fn, 'w', encoding='utf-8', newline='\n') as fh:
        fh.write(out)
    st = parse(out)
    print('%s: %d caractere, %d instrucțiuni: %s' % (fn, len(out), len(st), dict((k, sum(1 for s in st if s[0] == k)) for k in {s[0] for s in st})))


def sqlfile(dump, tag):
    """Scriptul DDL (SQLFILE) al unui dump deja aflat în dpdump-ul testdb -> ..\\work\\h24_src\\<tag>.sql"""
    imp = '\n'.join(['DIRECTORY=DATA_PUMP_DIR', 'DUMPFILE=%s' % dump, 'LOGFILE=h24_%s_sqlfile.log' % tag, 'SQLFILE=h24_%s.sql' % tag,
                     'REMAP_SCHEMA=%s:%s' % (SRC, DST), 'JOB_NAME=H24_%s_S' % tag.upper()[:20], ''])
    out = sh(C.load(), "export ORACLE_SID=testdb NLS_LANG=AMERICAN_AMERICA.CL8MSWIN1251\ncat > /tmp/h24_s.par <<'PAR'\n%sPAR\n"
             "rm -f %s/h24_%s.sql; impdp \\\"/ as sysdba\\\" parfile=/tmp/h24_s.par > /tmp/h24_s.out 2>&1\n"
             "rm -f /tmp/h24_s.par; iconv -f cp1251 -t utf-8 %s/h24_%s.sql\n" % (imp, DEV_DIR, tag, DEV_DIR, tag), 'h24_sqlf.sh', 3600)
    os.makedirs(os.path.join(WORK, 'h24_src'), exist_ok=True)
    with open(os.path.join(WORK, 'h24_src', tag + '.sql'), 'w', encoding='utf-8', newline='\n') as fh:
        fh.write(out)
    print('%s.sql: %d caractere, %d instrucțiuni' % (tag, len(out), len(parse(out))))


def newtables(tag, names):
    """Tabele care lipsesc în CLIENT: structură fără date, cu indexuri / constrângeri / triggere (impdp direct)."""
    exp = '\n'.join(['DIRECTORY=DATA_PUMP_DIR', 'DUMPFILE=h24_%s.dmp' % tag, 'LOGFILE=h24_%s_exp.log' % tag, 'SCHEMAS=%s' % SRC,
                     'CONTENT=METADATA_ONLY', 'JOB_NAME=H24_%s_E' % tag.upper()[:20], 'REUSE_DUMPFILES=YES',
                     'INCLUDE=TABLE:"IN (%s)"' % ', '.join("'%s'" % n for n in names)])
    imp = '\n'.join(['DIRECTORY=DATA_PUMP_DIR', 'DUMPFILE=h24_%s.dmp' % tag, 'LOGFILE=h24_%s_imp.log' % tag,
                     'REMAP_SCHEMA=%s:%s' % (SRC, DST), 'JOB_NAME=H24_%s_I' % tag.upper()[:20], 'TABLE_EXISTS_ACTION=SKIP',
                     'EXCLUDE=STATISTICS', ''])
    cfg = C.load()
    print(sh(cfg, "export NLS_LANG=AMERICAN_AMERICA.CL8MSWIN1251\ncat > /tmp/h24_e.par <<'PAR'\n%s\nPAR\n"
             "expdp \\\"/ as sysdba\\\" parfile=/tmp/h24_e.par > /tmp/h24_e.out 2>&1\n"
             "cp -f %s/h24_%s.dmp %s/ && export ORACLE_SID=testdb\ncat > /tmp/h24_s.par <<'PAR'\n%sPAR\n"
             "impdp \\\"/ as sysdba\\\" parfile=/tmp/h24_s.par > /tmp/h24_s.out 2>&1\n"
             "rm -f /tmp/h24_e.par /tmp/h24_s.par; iconv -f cp1251 -t utf-8 %s/h24_%s_imp.log | grep -E 'ORA-|Задание' | grep -v ORA-39082 | tail -12\n"
             % (exp, BD_DIR, tag, DEV_DIR, imp, DEV_DIR, tag), 'h24_tab.sh', 3600))
    con = hdb.dev()
    con.cursor().execute("insert into H24_SETUP_LOG (ts, step, info) values (sysdate, 'upd_src.newtables', :i)",
                         i=('%s: %s' % (tag, ', '.join(names)))[:3900])
    con.commit()


HEAD = re.compile(r'^\s*CREATE\s+(?:OR\s+REPLACE\s+)?(?:(?:NO\s+)?FORCE\s+)?(?:EDITIONABLE\s+)?'
                  r'(PACKAGE\s+BODY|PACKAGE|PROCEDURE|FUNCTION|TRIGGER|TYPE\s+BODY|TYPE|VIEW|SEQUENCE)\s+(?:"?%s"?\s*\.\s*)?"?([A-Za-z0-9_$#]+)"?' % DST,
                  re.I)        # PL/SQL vine fără schemă (după «-- CONNECT CLIENT»), view-urile cu "CLIENT"."NUME"


def parse(text):
    """-> listă (tip, nume, ddl) din scriptul SQLFILE al impdp."""
    out = []
    text = text.replace('\r\n', '\n')
    # blocurile PL/SQL se termină cu «/» singur pe rând; view-urile / secvențele — cu «;» la sfârșit de rând
    chunks = re.split(r'\n/\s*\n', text + '\n')
    for ch in chunks:
        lines = [l for l in ch.split('\n')]
        # sare peste comentariile «-- ...» și ALTER ... COMPILE de la început
        i = 0
        while i < len(lines) and not re.match(r'^\s*CREATE\s', lines[i], re.I):
            i += 1
        while i < len(lines):
            body = '\n'.join(lines[i:])
            m = HEAD.match(body)
            if not m:
                break
            typ = re.sub(r'\s+', ' ', m.group(1).upper())
            if typ in ('VIEW', 'SEQUENCE'):
                # instrucțiune SQL simplă: până la primul rând care se termină cu «;»
                j = i
                while j < len(lines) and not lines[j].rstrip().endswith(';'):
                    j += 1
                stmt = '\n'.join(lines[i:j + 1]).rstrip().rstrip(';')
                out.append((typ, m.group(2).upper(), stmt))
                i = j + 1
                while i < len(lines) and not re.match(r'^\s*CREATE\s', lines[i], re.I):
                    i += 1
            else:
                out.append((typ, m.group(2).upper(), body.rstrip()))
                break
    return out


def replaceable(typ, ddl):
    if typ == 'SEQUENCE':
        return ddl
    return re.sub(r'^\s*CREATE\s+(OR\s+REPLACE\s+)?', 'CREATE OR REPLACE ', ddl, count=1, flags=re.I)


def ensure(dc):
    dc.execute("select count(*) from user_tables where table_name = 'H24_SRC_BAK'")
    if dc.fetchone()[0] == 0:
        dc.execute("create table H24_SRC_BAK (tag varchar2(30), name varchar2(30), type varchar2(20), line number, text clob, "
                   "ts date default sysdate)")


def backup(dc, tag, typ, name):
    """Sursa actuală -> H24_SRC_BAK + fișier. Returnează True dacă obiectul exista."""
    if typ == 'VIEW':
        dc.execute("select text from user_views where view_name = :n", n=name)
        r = dc.fetchone()
        if not r:
            return False
        dc.execute("select column_name from user_tab_columns where table_name = :n order by column_id", n=name)
        cols = ', '.join('"%s"' % c[0] for c in dc)
        src = 'CREATE OR REPLACE FORCE VIEW "%s" (%s) AS\n%s' % (name, cols, r[0].replace('\x00', ''))
    elif typ == 'SEQUENCE':
        dc.execute("select count(*) from user_sequences where sequence_name = :n", n=name)
        return dc.fetchone()[0] > 0
    else:
        dc.execute("select text from user_source where name = :n and type = :t order by line", n=name, t=typ)
        rows = [r[0] or '' for r in dc]
        if not rows:
            return False
        src = 'CREATE OR REPLACE ' + ''.join(rows)
    dc.execute("select count(*) from H24_SRC_BAK where name = :n and type = :t", n=name, t=typ)
    if dc.fetchone()[0] == 0:                  # se păstrează numai prima (originală) versiune
        dc.setinputsizes(x=hdb_clob())
        dc.execute("insert into H24_SRC_BAK (tag, name, type, line, text) values (:g, :n, :t, 1, :x)", g=tag, n=name, t=typ, x=src)
        d = os.path.join(WORK, 'src_bak', tag)
        os.makedirs(d, exist_ok=True)
        with open(os.path.join(d, '%s.%s.sql' % (name.replace('$', 'S_'), typ.replace(' ', '_'))), 'w', encoding='utf-8', newline='\n') as fh:
            fh.write(src)
    return True


def hdb_clob():
    import oracledb
    return oracledb.DB_TYPE_CLOB


def apply(tag, mode):
    con = hdb.dev()
    dc = con.cursor()
    ensure(dc)
    with open(os.path.join(WORK, 'h24_src', tag + '.sql'), encoding='utf-8') as fh:
        st = parse(fh.read())
    if mode == '--missing-triggers':
        # numai triggerele care lipsesc (impdp nu le recreează pe view-urile existente), cu starea din MODEL
        dc.execute("select trigger_name from user_triggers")
        have = {r[0] for r in dc}
        stt = {}
        with open(os.path.join(WORK, 'h24_triggers.txt'), encoding='utf-8-sig') as fh:
            for l in fh:
                p = l.rstrip('\r\n').split('|')
                if len(p) == 4:
                    stt[p[0]] = p[3]
        n = 0
        for typ, name, ddl in st:
            if typ != 'TRIGGER' or name in have:
                continue
            ddl = re.sub(r'"?\b%s\b"?\s*\.' % SRC, '"%s".' % DST, replaceable(typ, ddl).replace('\x00', ''), flags=re.I)
            try:
                dc.execute(ddl)
                if stt.get(name) == 'DISABLED':
                    dc.execute('alter trigger "%s" disable' % name)
                n += 1
            except Exception as e:  # noqa: BLE001
                print('  !! TRIGGER %s: %s' % (name, str(e).splitlines()[0][:160]))
        dc.execute("insert into H24_SETUP_LOG (ts, step, info) values (sysdate, 'upd_src.apply', :i)", i='%s: triggere lipsă recreate: %d' % (tag, n))
        con.commit()
        print('triggere recreate: %d' % n)
        dc.execute("begin dbms_utility.compile_schema(user, false); end;")
        status()
        return
    if len(st) > 400:
        raise SystemExit('%d instrucțiuni în «%s» — prea multe pentru o actualizare țintită; nu se aplică' % (len(st), tag))
    # ATENȚIE: CREATE OR REPLACE VIEW șterge triggerele INSTEAD OF ale view-ului; de aceea triggerele unui view înlocuit se
    # salvează ÎNAINTE (mai jos) și se recreează din același fișier (exportul unui view conține și triggerele lui).
    views = [s[1] for s in st if s[0] == 'VIEW']
    if views:
        dc.execute("select trigger_name from user_triggers where table_name in (%s)" % ','.join("'%s'" % v for v in views))
        for (tn,) in dc.fetchall():
            backup(dc, tag, 'TRIGGER', tn)
    order = {'SEQUENCE': 0, 'TYPE': 1, 'PACKAGE': 2, 'VIEW': 3, 'FUNCTION': 4, 'PROCEDURE': 5, 'TYPE BODY': 6, 'PACKAGE BODY': 7, 'TRIGGER': 8}
    st.sort(key=lambda s: order.get(s[0], 9))
    done = defaultdict(int)
    for typ, name, ddl in st:
        existed = backup(dc, tag, typ, name)
        if (mode == '--only-existing' and not existed) or (mode == '--only-new' and existed) or (typ == 'SEQUENCE' and existed):
            continue
        ddl = replaceable(typ, ddl).replace('\x00', '')
        if re.search(r'\b%s\b' % SRC, ddl, re.I):
            ddl = re.sub(r'"?\b%s\b"?\s*\.' % SRC, '"%s".' % DST, ddl, flags=re.I)
        try:
            dc.execute(ddl)
            done[typ + (' (nou)' if not existed else '')] += 1
        except Exception as e:  # noqa: BLE001
            print('  !! %s %s: %s' % (typ, name, str(e).splitlines()[0]))
    dc.execute("insert into H24_SETUP_LOG (ts, step, info) values (sysdate, 'upd_src.apply', :i)",
               i=('%s: %s; obiecte: %s' % (tag, dict(done), ', '.join(sorted({s[1] for s in st}))))[:3900])
    con.commit()
    print('aplicat %s: %s' % (tag, dict(done)))
    for _ in range(2):
        dc.execute("begin dbms_utility.compile_schema(user, false); end;")
    status()


def trgalign(names):
    """După înlocuirea unui view / tabel cu versiunea MODEL: triggerele vechi din CLIENT de pe același obiect, care în
    MODEL nu există pe el, se DEZACTIVEAZĂ (nu se șterg) — altfel ar lucra două rânduri de triggere INSTEAD OF."""
    src = defaultdict(set)
    with open(os.path.join(WORK, 'h24_triggers.txt'), encoding='utf-8-sig') as fh:
        for l in fh:
            p = l.rstrip('\r\n').split('|')
            if len(p) == 4:
                src[p[1]].add(p[0])
    con = hdb.dev()
    dc = con.cursor()
    for n in names:
        dc.execute("select trigger_name, status from user_triggers where table_name = :n", n=n)
        for t, st in dc.fetchall():
            if t not in src.get(n, ()) and st == 'ENABLED':
                dc.execute('alter trigger "%s" disable' % t)
                dc.execute("insert into H24_SETUP_LOG (ts, step, info) values (sysdate, 'upd_src.trgalign', :i)",
                           i='trigger vechi dezactivat: %s pe %s (nu există în %s)' % (t, n, SRC))
                print('  dezactivat: %s pe %s' % (t, n))
    con.commit()


def patch(name, typ, pattern, repl):
    """Adaptare locală a unei surse deja aduse (regex, fără deosebire de majuscule). Se scrie în jurnal ce s-a schimbat."""
    con = hdb.dev()
    dc = con.cursor()
    dc.execute("select text from user_source where name = :n and type = :t order by line", n=name, t=typ)
    src = ''.join(r[0] or '' for r in dc)
    new, k = re.subn(pattern, repl, src, flags=re.I)
    if not k:
        print('nimic de schimbat')
        return
    dc.execute('CREATE OR REPLACE ' + new)
    dc.execute("insert into H24_SETUP_LOG (ts, step, info) values (sysdate, 'upd_src.patch', :i)",
               i='%s %s: /%s/ -> %s (%d locuri)' % (typ, name, pattern, repl, k))
    con.commit()
    print('%s %s: %d locuri' % (typ, name, k))
    dc.execute("begin dbms_utility.compile_schema(user, false); end;")
    status()


def copyrows(table):
    """Rândurile unui dicționar mic din MODEL într-un tabel GOL din CLIENT@test (aceleași coloane)."""
    pc, con = hdb.prod().cursor(), hdb.dev()
    dc = con.cursor()
    dc.execute('select count(*) from "%s"' % table)
    if dc.fetchone()[0]:
        print('%s nu este gol — nu se copiază' % table)
        return
    dc.execute("select column_name from user_tab_columns where table_name = :t order by column_id", t=table)
    cols = [r[0] for r in dc]
    pc.execute('select %s from %s."%s"' % (', '.join('"%s"' % c for c in cols), SRC, table))
    rows = [list(r) for r in pc]
    dc.execute("begin dbms_application_info.set_module('H24_SALARY', 'SYS_IMPORT_DICT'); end;")
    dc.executemany('insert into "%s" (%s) values (%s)' % (table, ', '.join('"%s"' % c for c in cols),
                                                         ', '.join(':%d' % (i + 1) for i in range(len(cols)))), rows)
    dc.execute("insert into H24_SETUP_LOG (ts, step, info) values (sysdate, 'upd_src.copyrows', :i)", i='%s: %d rânduri' % (table, len(rows)))
    con.commit()
    print('%s: +%d rânduri' % (table, len(rows)))


def baseline():
    """Baseline = starea din producție (copia era identică la creare): obiectele valide acolo trebuie să rămână valide."""
    pc = hdb.prod().cursor()
    pc.execute("select object_type, object_name, status from user_objects where object_type in "
               "('PACKAGE','PACKAGE BODY','PROCEDURE','FUNCTION','TRIGGER','TYPE','TYPE BODY','VIEW')")
    base = {'%s %s' % (t, n): s for t, n, s in pc}
    json.dump(base, open(os.path.join(WORK, 'baseline_status.json'), 'w', encoding='utf-8'), indent=0)
    print('baseline: %d obiecte, %d invalide' % (len(base), sum(1 for s in base.values() if s == 'INVALID')))


def status(verbose=True):
    base = json.load(open(os.path.join(WORK, 'baseline_status.json'), encoding='utf-8'))
    dc = hdb.dev().cursor()
    dc.execute("select object_type, object_name, status from user_objects where object_type in "
               "('PACKAGE','PACKAGE BODY','PROCEDURE','FUNCTION','TRIGGER','TYPE','TYPE BODY','VIEW')")
    now = {'%s %s' % (t, n): s for t, n, s in dc}
    reg = sorted(k for k, s in now.items() if s == 'INVALID' and base.get(k) == 'VALID')
    fixed = sorted(k for k, s in now.items() if s == 'VALID' and base.get(k) == 'INVALID')
    newbad = sorted(k for k, s in now.items() if s == 'INVALID' and k not in base)
    print('acum: %d obiecte, %d invalide | regresii (valide în producție, invalide acum): %d | reparate: %d | noi invalide: %d'
          % (len(now), sum(1 for s in now.values() if s == 'INVALID'), len(reg), len(fixed), len(newbad)))
    if verbose:
        for k in reg:
            t, n = k.rsplit(' ', 1)
            dc.execute("select line, text from user_errors where name = :n and type = :t and attribute = 'ERROR' and rownum = 1", n=n, t=t)
            r = dc.fetchone()
            print('  REGRESIE %-45s %s' % (k, ('%s: %s' % (r[0], r[1].strip()[:150])) if r else ''))
    return reg, newbad


def restore(tag):
    con = hdb.dev()
    dc = con.cursor()
    dc.execute("select name, type, text from H24_SRC_BAK where tag = :g order by decode(type,'PACKAGE',1,'VIEW',2,'PACKAGE BODY',4,3)", g=tag)
    n = 0
    for name, typ, text in dc.fetchall():
        try:
            con.cursor().execute(text.read())
            n += 1
        except Exception as e:  # noqa: BLE001
            print('  !! %s %s: %s' % (typ, name, str(e).splitlines()[0]))
    dc.execute("insert into H24_SETUP_LOG (ts, step, info) values (sysdate, 'upd_src.restore', :i)", i='%s: %d obiecte' % (tag, n))
    con.commit()
    print('restaurate: %d' % n)
    for _ in range(2):
        dc.execute("begin dbms_utility.compile_schema(user, false); end;")
    status()


if __name__ == '__main__':
    a = sys.argv[1:]
    if not a:
        sys.exit(__doc__)
    if a[0] == 'baseline':
        baseline()
    elif a[0] == 'fetch':
        fetch(a[1], [x.upper() for x in a[2:]])
    elif a[0] == 'sqlfile':
        sqlfile(a[1], a[2])
    elif a[0] == 'patch':
        patch(a[1].upper(), a[2].upper(), a[3], a[4])
    elif a[0] == 'copyrows':
        copyrows(a[1].upper())
    elif a[0] == 'trgalign':
        trgalign([x.upper() for x in a[1:]])
    elif a[0] == 'newtables':
        newtables(a[1], [x.upper() for x in a[2:]])
    elif a[0] == 'apply':
        apply(a[1], a[2] if len(a) > 2 else '')
    elif a[0] == 'status':
        status()
    elif a[0] == 'restore':
        restore(a[1])
    else:
        sys.exit(__doc__)
