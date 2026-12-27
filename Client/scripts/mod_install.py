r"""Modulul de salarii din MODEL@prod -> CLIENT@test (copia de test). Sursele de pe proddb se citesc numai.

Configurația UNA în format nou (XVERS_DBID.NRCURRVERSION = 'un42') stă în A$ADM (arborele de obiecte), A$ADP
(proprietăți, inclusiv SQL-urile) și A$LOB (machete de tipar, design). Se copiază subarborii de mai jos cu OBJ_ID noi.

    python mod_install.py plan      # numai citire: ce s-ar copia, coliziuni, obiecte DB care lipsesc
    python mod_install.py apply     # copiază în CLIENT@test (idempotent: secțiunile existente se sar)
    python mod_install.py undo      # dezactivează ce s-a copiat (DATE_FINAL = ieri), nu șterge nimic

Jurnal: tabela CLIENT.H24_SETUP_LOG (ts, step, info) și manifestul CLIENT.H24_ADM_MAP (src_id, dst_id, section).
"""
import json
import os
import re
import sys
from collections import defaultdict

import hdb

sys.stdout.reconfigure(encoding='utf-8', errors='replace')
WORK = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), 'work')
SRC = 'MODEL'

# Rădăcinile din MODEL (OBJ_ID la 13.11.2026; se verifică după SECTION) -> sub ce nod din CLIENT se pun (SECTION)
ROOTS = [
    # (secțiunea sursă, tip, secțiunea părintelui în CLIENT sau None = rădăcină)
    ('CADRI_DOCS1', 1, None),                 # documente: Cadre
    ('SALARY_DOCS', 1, None),                 # documente: 30.SLR_DOCS (calculul salariului)
    ('REP_SALARZ', 3, None),                  # rapoarte: 02.Rapoarte salariu
    ('CADRI_REPORTS', 3, None),               # rapoarte: 06.Cadre
    ('FIO', 3, None),                         # rapoarte: 17.Rapoarte statistice (Cadre)
    ('RAPORT_EL', 3, None),                   # rapoarte: 11.Raportare electronica (IRV, IAL)
    ('R_SAL_RG13', 3, 'REP_SALARZ'),          # raport: 3. RUn Salariu (din grupul «Raport universal-NOU»)
    ('F_SALARIU', 4, 'FORMS GROUP:5'),        # forme: 02.Salariu (calendar, clasificatoare, parametri)
    ('CADRI_DOCS', 2, '455:0:JOURNALS GROUP'),   # jurnal: 6. Kadri (filtru pe DB ID)
    ('SALARY', 2, '455:0:JOURNALS GROUP'),       # jurnal: 7. Salariu
    ('CADRI_DOCT', 2, '455:0:JOURNALS GROUP'),   # jurnal: 17. Tabel de pontaj
]
SUFFIX = ':H24'      # se adaugă la SECTION când numele există deja în CLIENT la un obiect care nu e al nostru


def load_adm(cur, owner):
    cur.execute('select obj_id, sys_id, obj_type, obj_subtype, link_id, parent_id, template_id, name0, name1, name2, section, '
                'nrord, date_begin, date_final from %s.A$ADM' % owner)
    cols = [d[0] for d in cur.description]
    rows = {r[0]: dict(zip(cols, r)) for r in cur}
    kids = defaultdict(list)
    for i, r in rows.items():
        kids[r['PARENT_ID']].append(i)
    return rows, kids


def subtree(kids, root):
    out, stack = [], [root]
    while stack:
        i = stack.pop()
        out.append(i)
        stack.extend(sorted(kids.get(i, []), reverse=True))
    return out


def pick(pc):
    """-> (rows sursă, lista ordonată de OBJ_ID de copiat (părinții înaintea copiilor), {root_id: secțiunea părintelui țintă})"""
    rows, kids = load_adm(pc, SRC)
    by_sec = {r['SECTION']: i for i, r in rows.items()}
    order, target = [], {}
    for sec, typ, parent in ROOTS:
        i = by_sec.get(sec)
        if i is None or rows[i]['OBJ_TYPE'] != typ:
            raise SystemExit('rădăcina %s (tip %d) nu există în %s' % (sec, typ, SRC))
        target[i] = parent
        for j in subtree(kids, i):
            if j not in order:
                order.append(j)
    return rows, order, target


def journals(pc, sysfids):
    """Jurnalele MODEL al căror SQLFILTER pomenește vreun DB ID copiat (pentru raport; nu se copiază automat)."""
    pc.execute("select m.obj_id, m.section, m.name0, dbms_lob.substr(p.lvalue, 2000, 1), p.svalue from %s.A$ADM m, %s.A$ADP p "
               "where m.obj_type = 2 and p.obj_id = m.obj_id and p.key = 'SQLFILTER'" % (SRC, SRC))
    out = []
    for i, sec, name, lv, sv in pc:
        txt = (lv or sv or '')
        nums = set(int(x) for x in re.findall(r'\d+', txt))
        if nums & sysfids:
            out.append((i, sec, name, txt[:200]))
    return out


def plan(pc, dc):
    rows, order, target = pick(pc)
    ids = set(order)
    cnt = defaultdict(int)
    for i in order:
        cnt[(rows[i]['OBJ_TYPE'], rows[i]['OBJ_SUBTYPE'])] += 1
    print('obiecte de copiat: %d' % len(order))
    for k in sorted(cnt):
        print('  tip %s:%s  %d' % (k[0], k[1], cnt[k]))
    ext = [(i, rows[i]['TEMPLATE_ID'], rows[i]['LINK_ID']) for i in order
           if (rows[i]['TEMPLATE_ID'] and rows[i]['TEMPLATE_ID'] not in ids) or (rows[i]['LINK_ID'] and rows[i]['LINK_ID'] not in ids)]
    print('TEMPLATE_ID / LINK_ID în afara setului: %d %s' % (len(ext), ext[:10]))

    drows, _ = load_adm(dc, 'CLIENT')
    dsec = {r['SECTION']: i for i, r in drows.items()}
    coll = [(rows[i]['SECTION'], i, dsec[rows[i]['SECTION']]) for i in order if rows[i]['SECTION'] in dsec]
    print('coliziuni de SECTION cu CLIENT: %d' % len(coll))
    for c in coll[:40]:
        d = drows[c[2]]
        print('  %s  src=%d [%s:%s] %s | dst=%d [%s:%s] %s' % (c[0], c[1], rows[c[1]]['OBJ_TYPE'], rows[c[1]]['OBJ_SUBTYPE'],
                                                              rows[c[1]]['NAME0'], c[2], d['OBJ_TYPE'], d['OBJ_SUBTYPE'], d['NAME0']))
    for sec, typ, parent in ROOTS:
        if parent and parent not in dsec and parent not in {rows[i]['SECTION'] for i in order}:
            print('!! părintele țintă %s nu există în CLIENT' % parent)

    # DB ID (= TMDB_DOCS.SYSFID) ale documentelor copiate față de cele din CLIENT
    pc.execute("select obj_id, ivalue, svalue from %s.A$ADP where key = 'DB ID'" % SRC)
    sdb = {}
    for i, iv, sv in pc:
        if i in ids:
            v = iv if iv is not None else (int(sv) if sv and sv.strip().lstrip('-').isdigit() else None)
            if v is not None:
                sdb[i] = int(v)
    dc.execute("select p.obj_id, p.ivalue, p.svalue, m.section, m.name0 from A$ADP p, A$ADM m where p.key = 'DB ID' and m.obj_id = p.obj_id")
    ddb = defaultdict(list)
    for i, iv, sv, sec, name in dc:
        v = iv if iv is not None else (int(sv) if sv and sv.strip().lstrip('-').isdigit() else None)
        if v is not None:
            ddb[int(v)].append((i, sec, name))
    sysfids = set(sdb.values())
    print('DB ID în setul copiat: %d valori distincte (%s..%s)' % (len(sysfids), min(sysfids), max(sysfids)))
    for i, v in sorted(sdb.items(), key=lambda x: x[1]):
        if v in ddb:
            print('  !! DB ID %d: src %s «%s»  <-> CLIENT %s' % (v, rows[i]['SECTION'], rows[i]['NAME0'], ddb[v]))
    dc.execute("select sysfid, count(*) from TMDB_DOCS group by sysfid")
    used = dict(dc.fetchall())
    hit = {v: used[v] for v in sysfids if v in used}
    print('documente existente în CLIENT.TMDB_DOCS cu aceste SYSFID: %s' % hit)

    print('jurnale MODEL care includ aceste DB ID:')
    for j in journals(pc, sysfids):
        print('  %s' % (j,))

    # A$ADP / A$LOB
    pc.execute("select obj_id, count(*) from %s.A$ADP group by obj_id" % SRC)
    nprop = sum(n for i, n in pc if i in ids)
    pc.execute("select obj_id, user_id, lob_type, count(*), sum(dbms_lob.getlength(lob_value)) from %s.A$LOB group by obj_id, user_id, lob_type" % SRC)
    lob = defaultdict(lambda: [0, 0])
    for i, u, t, n, sz in pc:
        if i in ids:
            k = ('user0' if u == 0 else 'alți utilizatori', t)
            lob[k][0] += n
            lob[k][1] += sz or 0
    print('A$ADP de copiat: %d rânduri' % nprop)
    for k in sorted(lob):
        print('A$LOB %s tip %s: %d rânduri, %.1f MB' % (k[0], k[1], lob[k][0], lob[k][1] / 1048576))

    # obiecte DB pomenite în proprietăți
    words = defaultdict(int)
    pc.execute("select obj_id, svalue, lvalue from %s.A$ADP where svalue is not null or lvalue is not null" % SRC)
    for i, sv, lv in pc:
        if i not in ids:
            continue
        txt = (sv or '') + ' ' + (lv.read() if lv is not None else '')
        for w in set(re.findall(r'[A-Za-z_][A-Za-z0-9_$#]{2,29}', txt)):
            words[w.upper()] += 1
    types = "('TABLE','VIEW','PACKAGE','PROCEDURE','FUNCTION','SEQUENCE','SYNONYM','TYPE','MATERIALIZED VIEW')"
    pc.execute("select object_name, object_type, status from all_objects where owner = '%s' and object_type in %s" % (SRC, types))
    hel = defaultdict(list)
    for n, t, st in pc:
        hel[n].append('%s %s' % (t, st))
    dc.execute("select object_name, object_type, status from user_objects where object_type in %s" % types)
    har = defaultdict(list)
    for n, t, st in dc:
        har[n].append('%s %s' % (t, st))
    used = sorted(n for n in words if n in hel)
    missing = [n for n in used if n not in har]
    invalid = [n for n in used if n in har and any('INVALID' in s for s in har[n])]
    print('obiecte DB pomenite (există în %s): %d; lipsesc în CLIENT: %d; invalide în CLIENT: %d' % (SRC, len(used), len(missing), len(invalid)))
    for n in missing:
        print('  LIPSEȘTE %-32s %s x%d' % (n, hel[n], words[n]))
    for n in invalid:
        print('  INVALID  %-32s %s' % (n, har[n]))
    json.dump({'ids': order, 'sysfids': sorted(sysfids), 'used': used, 'missing': missing, 'invalid': invalid,
               'collisions': coll}, open(os.path.join(WORK, 'mod_plan.json'), 'w', encoding='utf-8'), ensure_ascii=False, indent=1)


def log(dc, step, info):
    dc.execute("insert into H24_SETUP_LOG (ts, step, info) values (sysdate, :s, :i)", s=step, i=info[:3900])


def ensure_log(dc):
    for name, ddl in (
        ('H24_SETUP_LOG', 'create table H24_SETUP_LOG (ts date, step varchar2(60), info varchar2(4000))'),
        ('H24_ADM_MAP', 'create table H24_ADM_MAP (src_id number primary key, dst_id number not null, section varchar2(100), '
                        'src_section varchar2(100), is_root char(1), ts date default sysdate)'),
    ):
        dc.execute("select count(*) from user_tables where table_name = :n", n=name)
        if dc.fetchone()[0] == 0:
            dc.execute(ddl)


def apply(p, d):
    import oracledb
    pc, dc = p.cursor(), d.cursor()
    ensure_log(dc)
    rows, order, target = pick(pc)
    dc.execute("select src_id, dst_id from H24_ADM_MAP")
    amap = dict(dc.fetchall())
    dc.execute("select section, obj_id from A$ADM")
    dsec = dict(dc.fetchall())
    try:                                   # fără jurnalul A$ACT pe fiecare proprietate (ca la a$util.import)
        dc.execute("begin envun4.envsetvalue('a$util','import'); end;")
    except Exception as e:  # noqa: BLE001
        print('envun4.envsetvalue: %s' % str(e).splitlines()[0])

    todo = [i for i in order if i not in amap]
    print('de copiat: %d obiecte (deja copiate: %d)' % (len(todo), len(order) - len(todo)))
    renamed = []
    for i in todo:
        r = rows[i]
        sec = r['SECTION']
        if sec in dsec:
            sec = (sec + SUFFIX)[:100]
            renamed.append((r['SECTION'], sec))
        if i in target:
            par = dsec.get(target[i]) if target[i] else None
            if target[i] and par is None:
                raise SystemExit('părintele țintă %s nu există' % target[i])
        else:
            par = amap[r['PARENT_ID']]
        new_id = dc.var(int)
        dc.execute("insert into A$ADM (obj_id, sys_id, obj_type, obj_subtype, link_id, parent_id, template_id, name0, name1, name2, "
                   "section, nrord, date_begin, date_final) values (a$adm$sq.nextval, :sys, :t, :st, :lnk, :par, :tpl, :n0, :n1, :n2, "
                   ":sec, :ord, :db, :df) returning obj_id into :nid",
                   sys=r['SYS_ID'], t=r['OBJ_TYPE'], st=r['OBJ_SUBTYPE'], lnk=amap.get(r['LINK_ID']), par=par,
                   tpl=amap.get(r['TEMPLATE_ID']), n0=r['NAME0'], n1=r['NAME1'], n2=r['NAME2'], sec=sec, ord=r['NRORD'],
                   db=r['DATE_BEGIN'], df=r['DATE_FINAL'], nid=new_id)
        nid = new_id.getvalue()[0]
        amap[i] = nid
        dsec[sec] = nid
        dc.execute("insert into H24_ADM_MAP (src_id, dst_id, section, src_section, is_root) values (:s, :d, :sec, :ss, :r)",
                   s=i, d=nid, sec=sec, ss=r['SECTION'], r='1' if i in target else '0')
    d.commit()
    print('A$ADM: +%d; redenumite (coliziune): %s' % (len(todo), renamed))

    # proprietăți
    new = set(todo)
    pc.execute("select obj_id, name, hint, gr, vtype, value0, value1, value2, svalue, ivalue, bvalue, dvalue, lvalue, attr, fvalue "
               "from %s.A$ADP" % SRC)
    ins = ("insert into A$ADP (obj_id, name, hint, gr, vtype, value0, value1, value2, svalue, ivalue, bvalue, dvalue, lvalue, attr, fvalue) "
           "values (:1, :2, :3, :4, :5, :6, :7, :8, :9, :10, :11, :12, :13, :14, :15)")
    dc.setinputsizes(None, None, None, None, None, None, None, None, None, None, None, None, oracledb.DB_TYPE_CLOB, None,
                     oracledb.DB_TYPE_BLOB)
    n = 0
    batch = []
    for row in pc:
        if row[0] not in new:
            continue
        row = list(row)
        row[0] = amap[row[0]]
        row[12] = row[12].read() if row[12] is not None else None
        row[14] = row[14].read() if row[14] is not None else None
        batch.append(row)
        if len(batch) >= 200:
            dc.executemany(ins, batch)
            n += len(batch)
            batch = []
    if batch:
        dc.executemany(ins, batch)
        n += len(batch)
    d.commit()
    print('A$ADP: +%d' % n)

    # machete / design comune (USER_ID = 0); setările personale ale utilizatorilor MODEL nu se copiază
    pc.execute("select obj_id, lob_type, lob_name, lob_value, time_stamp from %s.A$LOB where user_id = 0" % SRC)
    dc.setinputsizes(None, None, None, oracledb.DB_TYPE_BLOB, None)
    m = 0
    for oid, lt, ln, lv, ts in pc:
        if oid not in new:
            continue
        dc.execute("insert into A$LOB (obj_id, user_id, lob_type, lob_name, lob_value, time_stamp) values (:1, 0, :2, :3, :4, :5)",
                   [amap[oid], lt, ln, lv.read() if lv is not None else None, ts])
        m += 1
    d.commit()
    print('A$LOB: +%d' % m)

    # dicționarul de proprietăți pe tip (A$ADS) și listele de valori (A$ADV): numai ce lipsește
    pc.execute("select obj_type, obj_subtype, name, gr, vtype from %s.A$ADS" % SRC)
    src_ads = pc.fetchall()
    dc.execute("select obj_type, obj_subtype, key from A$ADS")
    have = set(dc.fetchall())
    a = 0
    for t, st, name, gr, vt in src_ads:
        if (t, st, (name or '').upper()) not in have:
            try:
                dc.execute("insert into A$ADS (obj_type, obj_subtype, name, gr, vtype) values (:1, :2, :3, :4, :5)", [t, st, name, gr, vt])
                a += 1
            except Exception:  # noqa: BLE001
                pass
    pc.execute("select obj_type, obj_subtype, key, value, text0, text1, text2 from %s.A$ADV" % SRC)
    src_adv = pc.fetchall()
    dc.execute("select obj_type, obj_subtype, key, value from A$ADV")
    havev = set(dc.fetchall())
    v = 0
    for r in src_adv:
        if tuple(r[:4]) not in havev:
            dc.execute("insert into A$ADV (obj_type, obj_subtype, key, value, text0, text1, text2) values (:1, :2, :3, :4, :5, :6, :7)", list(r))
            v += 1
    log(dc, 'mod_install.apply', 'A$ADM +%d, A$ADP +%d, A$LOB +%d, A$ADS +%d, A$ADV +%d; redenumite: %s'
        % (len(todo), n, m, a, v, renamed))
    d.commit()
    try:
        dc.execute("begin envun4.envsetvalue('a$util', null); end;")
    except Exception:  # noqa: BLE001
        pass
    print('A$ADS: +%d, A$ADV: +%d' % (a, v))


def undo(d):
    dc = d.cursor()
    dc.execute("update A$ADM set date_final = trunc(sysdate) - 1 where obj_id in (select dst_id from H24_ADM_MAP where is_root = '1')")
    n = dc.rowcount
    log(dc, 'mod_install.undo', 'rădăcini dezactivate (DATE_FINAL = ieri): %d' % n)
    d.commit()
    print('dezactivate: %d rădăcini' % n)


if __name__ == '__main__':
    step = sys.argv[1] if len(sys.argv) > 1 else ''
    p, d = hdb.prod(), hdb.dev()
    if step == 'plan':
        plan(p.cursor(), d.cursor())
    elif step == 'apply':
        apply(p, d)
    elif step == 'undo':
        undo(d)
    else:
        sys.exit(__doc__)
