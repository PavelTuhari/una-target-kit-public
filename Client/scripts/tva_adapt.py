# -*- coding: utf-8 -*-
"""Formele TVA aduse din MODEL («11.Raportare electronica» → R_TVA / R_TVC) trecute pe codurile CLIENT (decizia proprietarului,
13.11.2026). View-urile MODEL `YVMDB_TVAREG_PURCHASES2`, `YVMDB_TVAREG_VINZ3`, `YTVAREG_NONLIVR_TIP1` au conturile și tipurile
de documente ale MODEL; aici se înlocuiesc cu cele ale CLIENT, după datele CLIENT (înregistrările cu 5342 pe tipuri de documente):

    cont TVA                      5344                    -> 5342 (subconturi pe cote: 5, 8, 20, 91, 92, 93)
    returnări la furnizori        1206, 1208, 12201       -> 48319 «ВОЗВРАТ ТОВАРОВ ОТ ПОСТАВЩИКОВ МОЛДОВЫ»
    achiziții (excluse din livr.) 1400                    -> 481155 «02-Приобретение от фирм РМ (R) УНИВЕРСАЛ»
    livrări: conturi excluse      Dt 5342, 2252           -> Dt 5342, 2252, 2253, 2261 (TVA de recuperat / din avansuri — corecții, nu livrări)
    facturi fără livrare (tip 1)  42005, 42077            -> 483130 «Внутреннее перемещение товаров м/у складами»

Textele originale (MODEL) rămân în ..\\work\\tva_views\\*.sql; fiecare view schimbat — în H24_SETUP_LOG. Numai pe testdb.
    python tva_adapt.py plan | apply"""
import os
import re
import sys

import hdb

sys.stdout.reconfigure(encoding='utf-8', errors='replace')
SRC = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), 'work', 'tva_views')
RULES = {
    'YVMDB_TVAREG_PURCHASES2': [
        (r'\bcont\s*=\s*5344\b', 'cont = 5342'),
        (r'a\.dt IN \(5344\)', 'a.dt IN (5342)'),
        (r'a\.ct\s*=\s*5344', 'a.ct = 5342'),
        (r's\.sysfid IN \(1206, 1208, 12201\)', 's.sysfid IN (48319)'),
    ],
    'YVMDB_TVAREG_VINZ3': [
        (r'\bcont\s*=\s*5344\b', 'cont = 5342'),
        (r'a\.ct\s*=\s*5344', 'a.ct = 5342'),
        (r'a\.dt NOT IN \(5342, 2252\)', 'a.dt NOT IN (5342, 2252, 2253, 2261)'),
        (r'd\.sysfid NOT IN \(1400\)', 'd.sysfid NOT IN (481155)'),
    ],
    'YTVAREG_NONLIVR_TIP1': [
        (r'sysfid in \(42005,42077\)', 'sysfid in (483130)'),
    ],
}


def main(apply):
    con = hdb.dev()
    c = con.cursor()
    for v, rules in RULES.items():
        text = open(os.path.join(SRC, v + '.sql'), encoding='utf-8').read()      # textul MODEL, păstrat neschimbat
        new = text
        for pat, rep in rules:
            new, n = re.subn(pat, rep, new, flags=re.I)
            print('%-26s %-45s %d' % (v, pat[:45], n))
            if n == 0:
                raise SystemExit('regula nu s-a aplicat — oprire')
        left = sorted(set(re.findall(r'\b(5344|1206|1208|12201|1400|42005|42077)\b', re.sub(r'--[^\n]*|/\*.*?\*/', ' ', new, flags=re.S))))
        print('   coduri MODEL rămase în text (în afara comentariilor):', left or 'niciunul')
        if apply:
            c.execute('create or replace force view %s as %s' % (v, new))
            c.execute("insert into H24_SETUP_LOG (ts, step, info) values (sysdate, 'tva_adapt', :i)",
                      i='%s: coduri MODEL -> CLIENT (%s); originalul în work\\tva_views\\%s.sql' % (v, '; '.join(r for _, r in rules), v))
    if apply:
        con.commit()
        c.execute("select object_name, status from user_objects where object_name in ('%s')" % "','".join(RULES))
        print(c.fetchall())


if __name__ == '__main__':
    main(sys.argv[1:2] == ['apply'])
