"""Verificare strictă după refacere: sursa PL/SQL (fără primul rând, unde diferă doar spațiile / numele schemei) și textul
view-urilor din copie față de producție, pentru obiectele care NU sunt în lista celor actualizate intenționat. Numai citire."""
import re
import sys
from collections import Counter

import hdb
import undo_gutil as G

sys.stdout.reconfigure(encoding='utf-8', errors='replace')
pc, dc = hdb.prod().cursor(), hdb.dev().cursor()


def src(cur):
    cur.execute("select name, type, sum(ora_hash(rtrim(replace(replace(text, chr(13)), chr(10))))) h, count(*) n from user_source "
                "where type in ('PACKAGE','PACKAGE BODY','PROCEDURE','FUNCTION','TRIGGER','TYPE BODY') and line > 1 group by name, type")
    return {(n, t): (h, c) for n, t, h, c in cur}


a, b = src(pc), src(dc)
keep = G.intended()
dc.execute("select name, type from H24_SRC_BAK")
upd = set(dc.fetchall())
diff = sorted(k for k in a if k in b and a[k] != b[k] and k not in upd)
print('PL/SQL diferit de producție (în afara celor actualizate intenționat): %d %s' % (len(diff), dict(Counter(t for _, t in diff))))
print(diff[:60])
gone = sorted(k for k in a if k not in b)
print('PL/SQL din producție care lipsește: %d %s' % (len(gone), dict(Counter(t for _, t in gone))))
print(gone[:20])
pc.execute("select trigger_name, status from user_triggers")
pt = dict(pc.fetchall())
dc.execute("select trigger_name, status from user_triggers")
dt = dict(dc.fetchall())
mt = sorted(set(pt) - set(dt))
print('triggere din producție care lipsesc: %d %s' % (len(mt), mt[:15]))


def views(cur):
    cur.execute("select view_name, text from user_views")
    return {n: re.sub(r'\s+', ' ', (t or '').replace('\x00', '')).strip() for n, t in cur}


va, vb = views(pc), views(dc)
vd = sorted(n for n in va if n in vb and va[n] != vb[n] and (n, 'VIEW') not in upd)
print('view-uri diferite de producție (în afara celor actualizate intenționat): %d %s' % (len(vd), vd[:40]))
open(r'..\work\undo_diff.txt', 'w', encoding='utf-8').write('\n'.join(['%s %s' % k for k in diff] + ['MISSING %s %s' % k for k in gone]
                                                                           + ['TRG ' + x for x in mt] + ['VIEW ' + x for x in vd]))
