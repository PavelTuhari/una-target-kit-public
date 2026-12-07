r"""Compară sursa PL/SQL: MODEL@prod (numai citire) cu CLIENT@test, pentru numele date sau pentru un filtru LIKE.

    python src_diff.py SL_INI SL_UTIL ABM_UTIL          # nume exacte
    python src_diff.py --like "SL\_%" --like "UN$S%"    # după LIKE (escape \)
Arată pe tip: linii în fiecare parte, identic / diferit, data ultimei modificări în MODEL.
"""
import sys

import hdb

sys.stdout.reconfigure(encoding='utf-8', errors='replace')


def norm(lines):
    return [l.rstrip() for l in ''.join(lines).replace('\r', '').split('\n') if l.strip()]


def sources(cur, owner, names=None, likes=None, view='all_source'):
    cond = []
    binds = {'o': owner}
    if names:
        cond.append('name in (%s)' % ', '.join("'%s'" % n for n in names))
    for i, l in enumerate(likes or []):
        cond.append("name like :l%d escape '\\'" % i)
        binds['l%d' % i] = l
    cur.execute("select name, type, text from %s where owner = :o and (%s) and type in ('PACKAGE','PACKAGE BODY','PROCEDURE','FUNCTION',"
                "'TRIGGER','TYPE','TYPE BODY') order by name, type, line" % (view, ' or '.join(cond)), binds)
    out = {}
    for n, t, x in cur:
        out.setdefault((n, t), []).append(x or '')
    return out


if __name__ == '__main__':
    args = sys.argv[1:]
    likes = [args[i + 1] for i, a in enumerate(args) if a == '--like']
    names = [a.upper() for i, a in enumerate(args) if a != '--like' and (i == 0 or args[i - 1] != '--like')]
    a = sources(hdb.prod().cursor(), 'MODEL', names, likes)
    b = sources(hdb.dev().cursor(), 'CLIENT', names, likes)
    for k in sorted(set(a) | set(b)):
        la, lb = norm(a.get(k, [])), norm(b.get(k, []))
        st = 'numai MODEL' if k not in b else 'numai CLIENT' if k not in a else 'IDENTIC' if la == lb else 'DIFERIT'
        print('%-28s %-13s helios=%-6d client=%-6d %s' % (k[0], k[1], len(la), len(lb), st))
