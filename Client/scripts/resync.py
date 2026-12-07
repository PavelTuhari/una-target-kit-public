r"""Resincronizarea codului copiei CLIENT@test cu producția CLIENT@prod (producția se citește numai), pentru tot ce NU
este în lista obiectelor actualizate intenționat (H24_SRC_BAK) și nu este obiect nou adus din MODEL.

PL/SQL (specificații, corpuri, funcții, proceduri, corpuri de tip): se recreează din USER_SOURCE al producției dacă lipsește
sau diferă. Triggere: din DBMS_METADATA al producției + aceeași stare ENABLED / DISABLED. View-uri: din textul producției.

    python resync.py plan | apply
"""
import re
import sys
from collections import Counter

import hdb

sys.stdout.reconfigure(encoding='utf-8', errors='replace')
PLS = ('PACKAGE', 'PACKAGE BODY', 'PROCEDURE', 'FUNCTION', 'TYPE BODY')


def hashes(cur, types):
    cur.execute("select name, type, sum(ora_hash(rtrim(replace(replace(text, chr(13)), chr(10))))) h, count(*) n from user_source "
                "where type in %s and line > 1 group by name, type" % (types,))
    return {(n, t): (h, c) for n, t, h, c in cur}


def main(apply):
    p, d = hdb.prod(), hdb.dev()
    pc, dc = p.cursor(), d.cursor()
    dc.execute("select name, type from H24_SRC_BAK")
    upd = set(dc.fetchall())
    a, b = hashes(pc, PLS + ('TRIGGER',)), hashes(dc, PLS + ('TRIGGER',))
    todo = sorted(k for k in a if k not in upd and a[k] != b.get(k))
    pc.execute("select trigger_name, status from user_triggers")
    pt = dict(pc.fetchall())
    dc.execute("select trigger_name, status from user_triggers")
    dt = dict(dc.fetchall())
    trg = sorted(t for t in pt if (t, 'TRIGGER') not in upd and (t not in dt or a.get((t, 'TRIGGER')) != b.get((t, 'TRIGGER'))))

    def views(cur):
        cur.execute("select view_name, text from user_views")
        return {n: (t or '').replace('\x00', '') for n, t in cur}
    va, vb = views(pc), views(dc)
    nv = lambda s: re.sub(r'\s+', ' ', s).strip()
    vd = sorted(n for n in va if (n, 'VIEW') not in upd and nv(va[n]) != nv(vb.get(n, '')))
    pls = [k for k in todo if k[1] != 'TRIGGER']
    print('PL/SQL de refăcut: %d %s; triggere: %d; view-uri: %d' % (len(pls), dict(Counter(t for _, t in pls)), len(trg), len(vd)))
    if not apply:
        return
    order = {'PACKAGE': 1, 'FUNCTION': 3, 'PROCEDURE': 4, 'TYPE BODY': 5, 'PACKAGE BODY': 6}
    ok = bad = 0
    for n in vd:
        pc.execute("select column_name from user_tab_columns where table_name = :v order by column_id", v=n)
        cols = ', '.join('"%s"' % r[0] for r in pc)
        try:
            dc.execute('CREATE OR REPLACE FORCE VIEW "%s"%s AS\n%s' % (n, (' (%s)' % cols) if cols else '', va[n].rstrip().rstrip(';')))
            ok += 1
        except Exception as e:  # noqa: BLE001
            bad += 1
            print('  !! view %s: %s' % (n, str(e).splitlines()[0][:150]))
    for n, t in sorted(pls, key=lambda k: order.get(k[1], 9)):
        pc.execute("select text from user_source where name = :n and type = :t order by line", n=n, t=t)
        src = ''.join(r[0] or '' for r in pc)
        try:
            dc.execute('CREATE OR REPLACE ' + src)
            ok += 1
        except Exception as e:  # noqa: BLE001
            bad += 1
            print('  !! %s %s: %s' % (t, n, str(e).splitlines()[0][:150]))
    pc.execute("begin dbms_metadata.set_transform_param(dbms_metadata.session_transform,'SQLTERMINATOR',false); end;")
    for t in trg:
        try:
            pc.execute("select dbms_metadata.get_ddl('TRIGGER', :t) from dual", t=t)
            ddl = pc.fetchone()[0].read().replace('\x00', '')
            i = ddl.find('\nALTER TRIGGER')
            body = re.sub(r'^\s*CREATE\s+(OR\s+REPLACE\s+)?', 'CREATE OR REPLACE ', (ddl[:i] if i > 0 else ddl).strip(), count=1, flags=re.I)
            dc.execute(body)
            ok += 1
        except Exception as e:  # noqa: BLE001
            bad += 1
            print('  !! trigger %s: %s' % (t, str(e).splitlines()[0][:150]))
    dc.execute("select trigger_name, status from user_triggers")
    dt = dict(dc.fetchall())
    dc.execute("select info from H24_SETUP_LOG where step = 'upd_src.trgalign'")
    mine = {m.group(1) for (i,) in dc.fetchall() for m in [re.search(r'dezactivat: (\S+)', i or '')] if m}
    al = 0
    for t, st in pt.items():
        if t in dt and dt[t] != st and t not in mine and (t, 'TRIGGER') not in upd:
            dc.execute('alter trigger "%s" %s' % (t, 'enable' if st == 'ENABLED' else 'disable'))
            al += 1
    dc.execute("insert into H24_SETUP_LOG (ts, step, info) values (sysdate, 'resync', :i)",
               i='resincronizare cu producția: %d obiecte refăcute (%d erori), %d stări de trigger aliniate' % (ok, bad, al))
    d.commit()
    print('refăcute: %d, erori: %d, stări aliniate: %d' % (ok, bad, al))
    for _ in range(3):
        dc.execute("begin dbms_utility.compile_schema(user, false); end;")
    import upd_src
    upd_src.status()


if __name__ == '__main__':
    main(len(sys.argv) > 1 and sys.argv[1] == 'apply')
