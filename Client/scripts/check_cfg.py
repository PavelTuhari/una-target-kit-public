"""Verificare după instalare (CLIENT@test, numai citire + apelul a$util.get_params, ca la intrarea clientului UNA):
1) arborele pe care îl primește clientul (DOCS / REPORTS / SETUPS) se construiește și conține secțiunile aduse;
2) obiectele DB pomenite în proprietățile obiectelor aduse există și sunt valide;
3) SQL-urile din proprietăți (chei SQL*) care sunt SELECT simple se pot parsa (dbms_sql.parse, fără execuție)."""
import re
import sys
from collections import defaultdict

import hdb

sys.stdout.reconfigure(encoding='utf-8', errors='replace')
con = hdb.dev()
c = con.cursor()

# 1) ca utilizator administrator al UNA (primul utilizator activ cu Admin=1)
c.execute("select u.obj_id, (select value from a$adp$v where obj_id = u.obj_id and key = 'ID'), "
          "(select value from a$adp$v where obj_id = u.obj_id and key = 'USERNAME') from a$adm u where u.obj_type = 7 and u.obj_subtype = 0 "
          "and exists (select 1 from a$adp$v p where p.obj_id in (u.obj_id, u.parent_id) and p.key = 'ADMIN' and p.value = '1') "
          "and not exists (select 1 from a$adp$v p where p.obj_id = u.obj_id and p.key = 'ENABLED' and p.value = 'false') order by 1")
adm = c.fetchall()
print('utilizatori administratori activi: %d' % len(adm))
if adm:
    uid = adm[0][1]
    c.execute("begin envun4.envsetvalue('param_userid', :u); envun4.envsetvalue('A$UTIL.USER.OBJ_ID', :o); end;", u=str(uid), o=str(adm[0][0]))
    c.execute("select section from H24_ADM_MAP where is_root = '1'")
    roots = [r[0] for r in c]
    for kind in ('DOCS', 'REPORTS', 'SETUPS'):
        try:
            c.execute("select a$util.get_params(:k) from dual", k=kind)
            txt = c.fetchone()[0]
            txt = txt.read() if txt is not None else ''
            secs = set(re.findall(r'^\[([^\]]+)\]', txt, re.M))
            print('get_params(%s): %d caractere, %d secțiuni; rădăcini aduse prezente: %s'
                  % (kind, len(txt), len(secs), [r for r in roots if r in secs or r.upper() in {s.upper() for s in secs}]))
        except Exception as e:  # noqa: BLE001
            print('get_params(%s): EROARE %s' % (kind, str(e).splitlines()[0]))

# 2) obiecte pomenite
c.execute("select object_name, object_type, status from user_objects where object_type in "
          "('TABLE','VIEW','PACKAGE','PACKAGE BODY','PROCEDURE','FUNCTION','SEQUENCE')")
objs = defaultdict(list)
for n, t, s in c:
    objs[n].append((t, s))
c.execute("select m.section, m.name0, p.key, p.svalue, p.lvalue from a$adp p join a$adm m on m.obj_id = p.obj_id "
          "where p.obj_id in (select dst_id from H24_ADM_MAP) and (p.svalue is not null or p.lvalue is not null)")
bad = defaultdict(set)
sqls = []
for sec, name, key, sv, lv in c:
    txt = (sv or '') + ' ' + (lv.read() if lv is not None else '')
    for w in set(re.findall(r'[A-Za-z_][A-Za-z0-9_$#]{2,29}', txt)):
        u = w.upper()
        if u in objs and any(s == 'INVALID' for _, s in objs[u]):
            bad[u].add('%s «%s»' % (sec, name))
    if key.startswith('SQL') and re.match(r'^\s*select\b', txt, re.I):
        sqls.append((sec, name, key, txt.strip()))
print('obiecte INVALIDE pomenite în configurația adusă: %d' % len(bad))
for n in sorted(bad):
    print('  %-30s %s  <- %s' % (n, objs[n], '; '.join(sorted(bad[n]))[:200]))

# 3) parsare SELECT-uri fără parametri de substituție ai clientului
ok = err = skip = 0
errs = defaultdict(list)
for sec, name, key, txt in sqls:
    if re.search(r'[&%]\w+%?|:\w+|\{|\[', txt):       # macrouri / binduri ale clientului — nu se pot verifica aici
        skip += 1
        continue
    cur = con.cursor()
    try:
        cur.parse(txt.rstrip(';'))
        ok += 1
    except Exception as e:  # noqa: BLE001
        err += 1
        errs[str(e).splitlines()[0][:90]].append('%s «%s» %s' % (sec, name, key))
print('SELECT-uri din proprietăți: %d parsate OK, %d cu eroare, %d sărite (macrouri ale clientului)' % (ok, err, skip))
for k in sorted(errs, key=lambda x: -len(errs[x])):
    print('  %s  x%d: %s' % (k, len(errs[k]), '; '.join(errs[k][:3])[:220]))
