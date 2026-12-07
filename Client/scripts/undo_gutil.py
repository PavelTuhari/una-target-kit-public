r"""Refacerea copiei CLIENT@test după greșeala din 13.11.2026: «upd_src.py fetch gutil UN$G$UTIL» a exportat TOATĂ schema
MODEL (numele nu exista acolo, deci filtrul INCLUDE a rămas gol), iar «apply gutil» a aplicat toate obiectele.

Pași (producția nu este atinsă; totul numai în copie):
  1) obiectele ÎNLOCUITE la «gutil» se pun înapoi din H24_SRC_BAK (sursa originală CLIENT);
  2) obiectele CREATE din greșeală (nu există în producția CLIENT și nu fac parte din ce s-a adus intenționat) se șterg —
     sunt artefacte ale greșelii, nu date;
  3) recompilare + starea față de producție.
    python undo_gutil.py plan | apply
"""
import glob
import json
import os
import sys

import hdb
import upd_src as U

sys.stdout.reconfigure(encoding='utf-8', errors='replace')
WORK = U.WORK
TYPES = ('PACKAGE', 'PACKAGE BODY', 'PROCEDURE', 'FUNCTION', 'TRIGGER', 'VIEW', 'SEQUENCE', 'TYPE', 'TYPE BODY')


def intended():
    """Numele aduse intenționat înainte de greșeală."""
    names = set()
    for v in json.load(open(os.path.join(WORK, 'db_port_objects.json'), encoding='utf-8')).values():
        names |= set(v)
    for f in glob.glob(os.path.join(WORK, 'h24_src', '*.sql')):
        if os.path.basename(f) == 'gutil.sql':
            continue
        with open(f, encoding='utf-8') as fh:
            names |= {s[1] for s in U.parse(fh.read())}
    return names


def main(apply):
    pc, con = hdb.prod().cursor(), hdb.dev()
    dc = con.cursor()
    pc.execute("select object_type, object_name from user_objects where object_type in %s" % (TYPES,))
    prod = set(pc.fetchall())
    dc.execute("select object_type, object_name from user_objects where object_type in %s" % (TYPES,))
    dev = set(dc.fetchall())
    keep = intended()
    dc.execute("select name, type from H24_SRC_BAK where tag = 'gutil'")
    replaced = dc.fetchall()
    # triggerele tabelelor / view-urilor care nu există în producție (aduse intenționat) rămân
    pc.execute("select object_name from user_objects where object_type in ('TABLE', 'VIEW')")
    ptabs = {r[0] for r in pc}
    dc.execute("select trigger_name, table_name from user_triggers")
    trg_new_base = {t for t, tab in dc if tab not in ptabs and tab in keep | {x for x in keep}}
    dc.execute("select trigger_name from user_triggers where table_name in (select table_name from user_tables) "
               "and table_name not in (%s)" % ','.join("'%s'" % x for x in sorted(ptabs)[:0] or ["'-'"]).replace("''-''", "'-'"))
    dc.execute("select trigger_name, table_name from user_triggers")
    trg_on_newtab = {t for t, tab in dc if tab not in ptabs}
    junk = sorted((t, n) for t, n in dev if (t, n) not in prod and n not in keep and not n.startswith('H24_') and not n.startswith('SYS_')
                  and not (t == 'TRIGGER' and n in trg_on_newtab))
    from collections import Counter
    print('înlocuite la gutil (de restaurat): %d %s' % (len(replaced), dict(Counter(t for _, t in replaced))))
    print('create din greșeală (de șters): %d %s' % (len(junk), dict(Counter(t for t, _ in junk))))
    if not apply:
        print('exemple:', junk[:12])
        return
    # 1) restaurare
    order = {'TYPE': 0, 'PACKAGE': 1, 'VIEW': 2, 'FUNCTION': 3, 'PROCEDURE': 4, 'TYPE BODY': 5, 'PACKAGE BODY': 6, 'TRIGGER': 7}
    dc.execute("select name, type, text from H24_SRC_BAK where tag = 'gutil'")
    rows = sorted(((n, t, x.read()) for n, t, x in dc.fetchall()), key=lambda r: order.get(r[1], 9))
    ok = bad = 0
    c2 = con.cursor()
    for n, t, text in rows:
        try:
            c2.execute(text)
            ok += 1
        except Exception as e:  # noqa: BLE001
            bad += 1
            print('  !! restore %s %s: %s' % (t, n, str(e).splitlines()[0][:150]))
    print('restaurate: %d, erori: %d' % (ok, bad))
    # 2) ștergerea artefactelor (triggerele întâi, pachetele la urmă)
    dorder = {'TRIGGER': 0, 'VIEW': 1, 'PROCEDURE': 2, 'FUNCTION': 3, 'PACKAGE BODY': 4, 'PACKAGE': 5, 'TYPE BODY': 6, 'TYPE': 7, 'SEQUENCE': 8}
    d = e = 0
    for t, n in sorted(junk, key=lambda x: dorder.get(x[0], 9)):
        if t == 'PACKAGE BODY' and ('PACKAGE', n) in junk:
            continue                                   # pleacă odată cu pachetul
        try:
            c2.execute('drop %s "%s"%s' % (t, n, ' force' if t == 'TYPE' else ''))
            d += 1
        except Exception as ex:  # noqa: BLE001
            if 'ORA-04043' not in str(ex) and 'ORA-04080' not in str(ex):
                e += 1
                print('  !! drop %s %s: %s' % (t, n, str(ex).splitlines()[0][:150]))
    print('șterse: %d, erori: %d' % (d, e))
    c2.execute("delete from H24_SRC_BAK where tag = 'gutil'")
    c2.execute("insert into H24_SETUP_LOG (ts, step, info) values (sysdate, 'undo_gutil', :i)",
               i='greșeală: export fără filtru al întregii scheme MODEL aplicat pe copie; refăcut: %d obiecte restaurate din H24_SRC_BAK, '
                 '%d obiecte create din greșeală șterse' % (ok, d))
    con.commit()
    for _ in range(3):
        c2.execute("begin dbms_utility.compile_schema(user, false); end;")
    U.status()


if __name__ == '__main__':
    main(len(sys.argv) > 1 and sys.argv[1] == 'apply')
