# -*- coding: utf-8 -*-
"""Pachetele formelor TVA aduse din MODEL trecute pe codurile CLIENT (continuarea lui tva_adapt.py, decizia proprietarului 13.11.2026):

    YXML_BA_REPORTS   cont TVA 5344 -> 5342; soldul TVA «5344,2290» -> «5342,2253» (2253 = TVA de recuperat în CLIENT)
    YPK_RP_TVA        achizițiile cu sume negative excluse: sysfid (1209,1400) -> (481155)

Sursa veche se salvează în H24_SRC_BAK (tag «tva_adapt»), schimbarea — în H24_SETUP_LOG. Numai pe testdb.
    python tva_adapt_pkg.py plan | apply"""
import re
import sys

import hdb

sys.stdout.reconfigure(encoding='utf-8', errors='replace')
RULES = {
    'YXML_BA_REPORTS': [(r"'5344,2290'", "'5342,2253'"), (r'\b5344\b', '5342')],
    'YPK_RP_TVA': [(r'p\.sysfid in \(1209,1400\)', 'p.sysfid in (481155)')],
}


def main(apply):
    con = hdb.dev()
    c = con.cursor()
    for name, rules in RULES.items():
        c.execute("select line, text from user_source where name = :n and type = 'PACKAGE BODY' order by line", n=name)
        lines = c.fetchall()
        new, total = [], 0
        for ln, t in lines:
            code, cmt = (t.split('--', 1) + [None])[:2] if '--' in t else (t, None)
            for pat, rep in rules:
                code, n = re.subn(pat, rep, code, flags=re.I)
                total += n
            new.append(code + ('--' + cmt if cmt is not None else ''))
        print('%s: %d înlocuiri' % (name, total))
        if apply and total:
            c.execute("delete from h24_src_bak where tag = 'tva_adapt' and name = :n", n=name)
            c.executemany("insert into h24_src_bak (tag, name, type, line, text, ts) values ('tva_adapt', :1, 'PACKAGE BODY', :2, :3, sysdate)",
                          [(name, ln, t) for ln, t in lines])
            c.execute('create or replace ' + ''.join(new))
            c.execute("insert into H24_SETUP_LOG (ts, step, info) values (sysdate, 'tva_adapt', :i)",
                      i='%s: %d înlocuiri coduri MODEL -> CLIENT (%s); sursa veche în H24_SRC_BAK tag tva_adapt' % (name, total, '; '.join(r for _, r in rules)))
    if apply:
        con.commit()
        c.execute("select object_name, object_type, status from user_objects where object_name in ('YXML_BA_REPORTS', 'YPK_RP_TVA')")
        print(c.fetchall())
        c.execute("select name, line, text from user_errors where name in ('YXML_BA_REPORTS', 'YPK_RP_TVA') and rownum < 6")
        print(c.fetchall())


if __name__ == '__main__':
    main(sys.argv[1:2] == ['apply'])
