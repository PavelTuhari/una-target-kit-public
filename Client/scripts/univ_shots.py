# -*- coding: utf-8 -*-
"""Capturile «schema aleasă» ale raportului universal în clientul UNA v6: pentru fiecare exemplu (aceeași numerotare ca
univ_examples.py) se deschide raportul, se alege schema salvată și se fac capturile ferestrei cu parametrii schemei
(act\\img\\uns_<nr>_s.jpg). Numai vizualizare.

    python univ_shots.py [nr ...]
"""
import sys

import hdb
import univ_build
import univ_examples as E

sys.stdout.reconfigure(encoding='utf-8', errors='replace')


def order():
    import datetime as dt
    import json
    import os
    fn = os.path.join(E.WORK, 'examples.json')
    if os.path.exists(fn):                       # perioadele alese de univ_examples.py (cu trecerea la septembrie / 2025)
        p = lambda s: tuple(dt.datetime.strptime(x, '%d.%m.%Y') for x in s.split('–'))
        return [(e['name'], p(e['per'])) for e in json.load(open(fn, encoding='utf-8'))]
    c = hdb.dev().cursor()
    c.execute("select lob_name from a$lob where obj_id = 754 and lob_type = 5 order by time_stamp desc")
    user = [r[0] for r in c if not r[0].startswith('GHID ')]
    return [(x[0], x[6]) for x in E.NEW] + [(n, E.OCT) for n in user]


if __name__ == '__main__':
    want = {int(x) for x in sys.argv[1:]}
    for n, (name, per) in enumerate(order(), 1):
        if want and n not in want:
            continue
        univ_build.run(name, 'uns_%02d' % n, per[0].strftime('%d.%m.%Y'), per[1].strftime('%d.%m.%Y'), open_only=True)
        print('%02d %s' % (n, name), flush=True)
