"""Nume de tabele / view-uri pomenite în SQL dinamic (după from / into / update / join) în corpurile de pachete, proceduri,
funcții și în textele SQL ale configurației (A$ADP) aduse din MODEL, care nu există ca obiect în copie. Numai citire.

    python dyn_refs.py PACHET [PACHET …]      # pachetele date
    python dyn_refs.py all                    # tot codul din copie + configurația modulului"""
import re
import sys
from collections import defaultdict

import hdb

sys.stdout.reconfigure(encoding='utf-8', errors='replace')
c = hdb.dev().cursor()
c.execute("select object_name from user_objects union select synonym_name from user_synonyms union select synonym_name from all_synonyms where owner = 'PUBLIC' "
          "union select object_name from all_objects where owner = 'UN4PUBLIC'")
have = {r[0] for r in c}
PAT = re.compile(r"(?:from|into|update|join)\s+((?:VMDB|VMS|VSLR|TMDB|TMS|TSLR|VUN|TUN|YHEL|YGHM|REPORT|VSL|TSL|V0|VCN|TCN)[A-Z0-9_$#]{2,28})\b", re.I)


def scan(src):
    src = re.sub(r'--[^\n]*', ' ', src)
    return {m.upper() for m in PAT.findall(src)} - have


miss = defaultdict(set)
if sys.argv[1:] == ['all']:
    c.execute("select name, type, text from user_source where type in ('PACKAGE BODY', 'PROCEDURE', 'FUNCTION', 'TRIGGER') order by name, type, line")
    cur, buf = None, []
    for n, t, x in c:
        if (n, t) != cur:
            if cur:
                for m in scan(''.join(buf)):
                    miss[m].add(cur[0])
            cur, buf = (n, t), []
        buf.append(x or '')
    for m in scan(''.join(buf)):
        miss[m].add(cur[0])
    c.execute("select p.obj_id, p.key, p.svalue, p.lvalue from a$adp p where p.obj_id in (select dst_id from H24_ADM_MAP) and (upper(p.key) like '%SQL%')")
    for oid, k, sv, lv in c:
        for m in scan((lv.read() if lv is not None else sv) or ''):
            miss[m].add('cfg:%s' % oid)
else:
    for pkg in sys.argv[1:]:
        c.execute("select text from user_source where name = :p and type = 'PACKAGE BODY' order by line", p=pkg.upper())
        for m in scan(''.join(r[0] or '' for r in c)):
            miss[m].add(pkg.upper())
for m in sorted(miss):
    print('%-32s %d: %s' % (m, len(miss[m]), ', '.join(sorted(miss[m])[:6])))
print('lipsesc: %d' % len(miss))
open(r'..\work\dyn_missing.txt', 'w', encoding='utf-8').write('\n'.join(sorted(miss)))
