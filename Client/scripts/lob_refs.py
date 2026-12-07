"""Obiectele DB pomenite în machetele / design-urile aduse (A$LOB ale obiectelor din H24_ADM_MAP) și în TOATE proprietățile
lor (A$ADP), care există în MODEL dar lipsesc sau sunt invalide în CLIENT@test. Numai citire.
Rând final: «TABLES ...» și «OTHERS ...» pentru upd_src.py newtables / fetch."""
import os
import re
import sys
from collections import defaultdict

import hdb

sys.stdout.reconfigure(encoding='utf-8', errors='replace')
WORK = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), 'work')
src = defaultdict(set)
for l in open(os.path.join(WORK, 'h24_objects.txt'), encoding='utf-8-sig'):
    p = l.rstrip('\r\n').split('|')
    if len(p) == 3 and p[1] in ('TABLE', 'VIEW', 'PACKAGE', 'PROCEDURE', 'FUNCTION', 'SEQUENCE'):
        src[p[0]].add(p[1])
c = hdb.dev().cursor()
c.execute("select object_name, status from user_objects where object_type in ('TABLE','VIEW','PACKAGE','PACKAGE BODY','PROCEDURE','FUNCTION','SEQUENCE','SYNONYM')")
have = defaultdict(set)
for n, s in c:
    have[n].add(s)
words = defaultdict(set)
tok = re.compile(rb'[A-Za-z_][A-Za-z0-9_$#]{3,29}')
c.execute("select l.obj_id, l.lob_type, l.lob_name, l.lob_value from a$lob l where l.obj_id in (select dst_id from H24_ADM_MAP)")
n = 0
for oid, lt, ln, lv in c:
    if lv is None:
        continue
    b = lv.read()
    n += 1
    for w in set(tok.findall(b)):
        u = w.decode('ascii').upper()
        if u in src:
            words[u].add('lob %s/%s/%s' % (oid, lt, (ln or '')[:30]))
    try:                                    # design-urile pot fi și UTF-16
        t = b.decode('utf-16le', 'ignore')
        for w in set(re.findall(r'[A-Za-z_][A-Za-z0-9_$#]{3,29}', t)):
            u = w.upper()
            if u in src:
                words[u].add('lob16 %s/%s' % (oid, lt))
    except Exception:  # noqa: BLE001
        pass
c.execute("select p.obj_id, p.key, p.svalue, p.lvalue, p.value0, p.value1, p.value2 from a$adp p where p.obj_id in (select dst_id from H24_ADM_MAP)")
for oid, key, sv, lv, v0, v1, v2 in c:
    txt = ' '.join(x for x in (sv, lv.read() if lv is not None else None, v0, v1, v2) if x)
    for w in set(re.findall(r'[A-Za-z_][A-Za-z0-9_$#]{3,29}', txt)):
        u = w.upper()
        if u in src:
            words[u].add('adp %s/%s' % (oid, key))
miss = sorted(u for u in words if u not in have)
inv = sorted(u for u in words if u in have and 'INVALID' in have[u])
print('LOB-uri citite: %d; obiecte pomenite: %d; lipsesc: %d; invalide: %d' % (n, len(words), len(miss), len(inv)))
for u in miss:
    print('  LIPSEȘTE %-32s %s  <- %s' % (u, sorted(src[u]), '; '.join(sorted(words[u])[:3])))
for u in inv:
    print('  INVALID  %-32s <- %s' % (u, '; '.join(sorted(words[u])[:3])))
print('TABLES ' + ' '.join(u for u in miss if 'TABLE' in src[u]))
print('OTHERS ' + ' '.join(u for u in miss if 'TABLE' not in src[u]))
