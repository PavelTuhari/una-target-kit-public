"""După impdp: aduce CLIENT@test la starea producției (CLIENT@prod se citește, nu se modifică).

    python post_dev.py triggers   # triggerele care lipsesc (cele pe view-uri nu vin cu EXCLUDE=VIEW) + starea ENABLED/DISABLED
    python post_dev.py grants     # granturile date de CLIENT altora (dacă beneficiarul există pe testdb)
    python post_dev.py compile    # recompilare + lista obiectelor invalide față de producție
    python post_dev.py verify     # comparație număr de obiecte pe tip și stare
"""
import sys

import hdb

sys.stdout.reconfigure(encoding='utf-8', errors='replace')


def triggers(pc, dc):
    pc.execute("select trigger_name, status from user_triggers")
    prod = dict(pc.fetchall())
    dc.execute("select trigger_name, status from user_triggers")
    dev = dict(dc.fetchall())
    miss = sorted(set(prod) - set(dev))
    print('triggers prod=%d dev=%d missing=%d' % (len(prod), len(dev), len(miss)))
    pc.execute("begin dbms_metadata.set_transform_param(dbms_metadata.session_transform,'SQLTERMINATOR',false); end;")
    ok = bad = 0
    for t in miss:
        pc.execute("select dbms_metadata.get_ddl('TRIGGER', :t) from dual", t=t)
        ddl = pc.fetchone()[0].read().replace('\x00', '')
        i = ddl.find('\nALTER TRIGGER')
        body = (ddl[:i] if i > 0 else ddl).strip()
        try:
            dc.execute(body)
            ok += 1
        except Exception as e:  # noqa: BLE001
            bad += 1
            print('  %s: %s' % (t, str(e).splitlines()[0]))
    print('created=%d errors=%d' % (ok, bad))
    dc.execute("select trigger_name, status from user_triggers")
    dev = dict(dc.fetchall())
    n = 0
    for t, st in prod.items():
        if t in dev and dev[t] != st:
            dc.execute('alter trigger "%s" %s' % (t, 'enable' if st == 'ENABLED' else 'disable'))
            n += 1
    print('status aligned=%d' % n)


def grants(pc, dc):
    pc.execute("select grantee, table_name, privilege, grantable from user_tab_privs_made where grantor = user")
    rows = pc.fetchall()
    dc.execute("select username from all_users union select role from session_roles union select 'PUBLIC' from dual")
    known = {r[0] for r in dc}
    dc.execute("select role from dba_roles") if False else None
    ok = skip = bad = 0
    for g, t, p, adm in rows:
        try:
            dc.execute('grant %s on "%s" to "%s"%s' % (p, t, g, ' with grant option' if adm == 'YES' else ''))
            ok += 1
        except Exception as e:  # noqa: BLE001
            if 'ORA-01917' in str(e):          # beneficiarul nu există pe testdb
                skip += 1
            else:
                bad += 1
                print('  %s on %s to %s: %s' % (p, t, g, str(e).splitlines()[0]))
    print('grants prod=%d applied=%d grantee-missing=%d errors=%d' % (len(rows), ok, skip, bad))


def compile_(pc, dc):
    for _ in range(2):
        dc.execute("begin dbms_utility.compile_schema(user, false); end;")
    q = "select object_type||' '||object_name from user_objects where status = 'INVALID'"
    pc.execute(q)
    pi = {r[0] for r in pc}
    dc.execute(q)
    di = {r[0] for r in dc}
    print('invalid prod=%d dev=%d' % (len(pi), len(di)))
    print('invalid only on dev (%d):' % len(di - pi))
    for o in sorted(di - pi):
        dc.execute("select text from user_errors where type||' '||name = :o and rownum = 1", o=o)
        r = dc.fetchone()
        print('  %s: %s' % (o, r[0].strip()[:160] if r else ''))
    print('invalid only on prod (%d): %s' % (len(pi - di), ', '.join(sorted(pi - di))[:600]))


def verify(pc, dc):
    q = "select object_type, count(*) from user_objects group by object_type"
    pc.execute(q)
    a = dict(pc.fetchall())
    dc.execute(q)
    b = dict(dc.fetchall())
    for k in sorted(set(a) | set(b)):
        print('%-20s prod=%-5s dev=%-5s %s' % (k, a.get(k, 0), b.get(k, 0), '' if a.get(k) == b.get(k) else '<<<'))
    q = "select object_type||' '||object_name from user_objects where object_type not in ('LOB','INDEX','TABLE PARTITION','INDEX PARTITION')"
    pc.execute(q)
    pa = {r[0] for r in pc}
    dc.execute(q)
    da = {r[0] for r in dc}
    print('only prod:', sorted(pa - da)[:60])
    print('only dev :', sorted(da - pa)[:60])


if __name__ == '__main__':
    p, d = hdb.prod(), hdb.dev()
    {'triggers': triggers, 'grants': grants, 'compile': compile_, 'verify': verify}[sys.argv[1]](p.cursor(), d.cursor())
