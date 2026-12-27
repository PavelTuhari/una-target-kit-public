"""După undo_gutil: (1) ce obiecte aduse intenționat lipsesc acum; (2) ce obiecte existente diferă de producție fără să fie printre
cele actualizate intenționat (comparație de sursă cu CLIENT@prod). Numai citire."""
import sys
from collections import Counter

import hdb
import undo_gutil as G

sys.stdout.reconfigure(encoding='utf-8', errors='replace')
pc, dc = hdb.prod().cursor(), hdb.dev().cursor()
keep = G.intended()
dc.execute("select object_name from user_objects")
have = {r[0] for r in dc}
miss = sorted(n for n in keep if n not in have)
print('aduse intenționat și lipsă acum: %d %s' % (len(miss), miss[:80]))


def src(cur):
    cur.execute("select name, type, sum(ora_hash(rtrim(replace(replace(text, chr(13)), chr(10))))) h, count(*) n from user_source "
                "where type in ('PACKAGE','PACKAGE BODY','PROCEDURE','FUNCTION','TRIGGER') group by name, type")
    return {(n, t): (h, c) for n, t, h, c in cur}


a, b = src(pc), src(dc)
dc.execute("select name, type from H24_SRC_BAK")
upd = set(dc.fetchall())
diff = sorted(k for k in a if k in b and a[k] != b[k] and k not in upd)
print('diferă de producție fără să fie în lista actualizată: %d %s' % (len(diff), dict(Counter(t for _, t in diff))))
print(diff[:40])
gone = sorted(k for k in a if k not in b)
print('există în producție și lipsesc în copie: %d %s' % (len(gone), gone[:30]))
pc.execute("select view_name from user_views")
pv = {r[0] for r in pc}
dc.execute("select view_name from user_views")
dv = {r[0] for r in dc}
print('view-uri din producție care lipsesc: %s' % sorted(pv - dv))
