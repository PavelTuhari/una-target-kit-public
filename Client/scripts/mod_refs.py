r"""Ce obiecte DB cere modulul de salarii din MODEL (documente: UN4SYS_DATA id=4; rapoarte: subarborii Cadri_reports și
rep_salary din id=1) și care dintre ele lipsesc / diferă în CLIENT@test. Numai citire.

    python mod_refs.py            # rezumat + lista
Rezultat: ..\work\mod_refs.json  (secțiunile de rapoarte alese, obiectele cerute, starea lor)
"""
import json
import os
import re
import sys
from collections import defaultdict

import hdb
import sysdata_ini as S

sys.stdout.reconfigure(encoding='utf-8', errors='replace')
WORK = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), 'work')
SD = os.path.join(WORK, 'sysdata')
REP_ROOTS = ['Cadri_reports', 'rep_salary']


def subtree(secs, roots):
    """Secțiunile din subarbori + secțiunile .MEMO.<secțiune>.<cheie> ale lor."""
    kids = defaultdict(list)
    for n, kv in secs.items():
        kids[S.get(kv, '.Parent').strip()].append(n)
    keep, stack = [], list(roots)
    while stack:
        n = stack.pop()
        if n in keep or n not in secs:
            continue
        keep.append(n)
        stack.extend(kids.get(n, []))
    ks = set(keep)
    memo = [n for n in secs if n.startswith('.MEMO.') and any(n[6:].startswith(k + '.') for k in ks)]
    return keep, memo


def words(secs, names):
    out = defaultdict(int)
    for n in names:
        for _, v in secs[n]:
            for w in re.findall(r'[A-Za-z_][A-Za-z0-9_$#]{2,29}', v):
                out[w.upper()] += 1
    return out


if __name__ == '__main__':
    docs = S.parse(os.path.join(SD, 'prod_MODEL_4_docs.txt'))
    reps = S.parse(os.path.join(SD, 'prod_MODEL_1_reports.txt'))
    keep, memo = subtree(reps, REP_ROOTS)
    print('docs sections=%d; report sections kept=%d (+%d memo) of %d' % (len(docs), len(keep), len(memo), len(reps)))
    w = words(docs, list(docs))
    for k, v in words(reps, keep + memo).items():
        w[k] += v

    p, d = hdb.prod(), hdb.dev()
    pc, dc = p.cursor(), d.cursor()
    pc.execute("select object_name, object_type, status, to_char(last_ddl_time,'YYYY-MM-DD') from all_objects where owner='MODEL' "
               "and object_type in ('TABLE','VIEW','PACKAGE','PROCEDURE','FUNCTION','SEQUENCE','SYNONYM','TYPE','MATERIALIZED VIEW')")
    hel = defaultdict(list)
    for n, t, st, dt in pc:
        hel[n].append((t, st))
    dc.execute("select object_name, object_type, status from user_objects where object_type in "
               "('TABLE','VIEW','PACKAGE','PROCEDURE','FUNCTION','SEQUENCE','SYNONYM','TYPE','MATERIALIZED VIEW')")
    har = defaultdict(list)
    for n, t, st in dc:
        har[n].append((t, st))
    used = sorted(n for n in w if n in hel)
    missing = [n for n in used if n not in har]
    print('objects referenced (exist in MODEL)=%d; missing in CLIENT dev=%d' % (len(used), len(missing)))
    for n in missing:
        print('  MISSING %-32s %s x%d' % (n, hel[n], w[n]))
    inv = [n for n in used if n in har and any(st == 'INVALID' for _, st in har[n])]
    print('referenced and INVALID in CLIENT dev: %s' % inv)
    json.dump({'report_sections': keep, 'report_memo': memo, 'used': used, 'missing': missing, 'invalid': inv},
              open(os.path.join(WORK, 'mod_refs.json'), 'w', encoding='utf-8'), ensure_ascii=False, indent=1)
