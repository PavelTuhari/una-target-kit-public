# -*- coding: utf-8 -*-
"""Raportul universal (nodul 754 «01.Универсальный отчет», 1:0:RG12_UNIV) în clientul UNA v6, cu o schemă salvată:
deschidere → «…» → schema → perioada → «Generare» → capturi (fereastra cu schema aleasă, rezultatul) → .xlsx (+ .pdf dacă se poate).
Numai vizualizare.

    python univ_build.py <schema> <nume> [dd.mm.yyyy început] [dd.mm.yyyy sfârșit] [așteptare]
"""
import os
import sys
import time

import doc_try
import drv
import rep_build
import una6

sys.stdout.reconfigure(encoding='utf-8', errors='replace')
SEC = '1:0:RG12_UNIV'


def set_date(x, d):
    dd, mm, yy = d.split('.')
    drv.ui.click(x, 121)
    time.sleep(0.4)
    drv.ui.key(0x27, 2)
    drv.ui.typ(yy)
    drv.ui.key(0x25)
    drv.ui.typ(mm)
    drv.ui.key(0x25)
    drv.ui.typ(dd)
    time.sleep(0.3)


def run(schema, name, d0='01.10.2026', d1='31.10.2026', wait=40, open_only=False):
    doc_try.ensure()
    try:
        una6.ensure_ro()
    except Exception as e:  # noqa: BLE001
        print('ensure_ro:', e)
    before = len(doc_try.errlog())
    drv.run('closeall', 30, quiet=True)
    ok = drv.run('report:' + SEC, 60, quiet=True)[0]
    drv.fit()
    time.sleep(2)
    if schema:
        rep_build.schema(schema)
    set_date(552, d0)
    set_date(656, d1)
    drv.ui.click(505, 121)
    drv.snap(name + '_s', 0.8, front=False)          # fereastra cu schema aleasă (parametrii)
    if open_only:
        return
    drv.ui.click(1270, 644)
    time.sleep(wait)
    drv.snap(name, 1, front=False)
    res = rep_build.is_result(os.path.join(una6.ROOT, 'act', 'img', name + '.jpg'))
    xl = rep_build.save_xlsx(name) if res else ''
    import dlg
    errs = [l.split('\t')[-1][:300] for l in doc_try.errlog()[before:] if 'ClientArchive' not in l]
    errs += ['DIALOG «%s»: %s' % d for d in dlg.close()]
    print('%s: deschis=%s rezultat=%s xlsx=%s erori=%s' % (schema, ok, res, xl, errs))
    return res, xl


if __name__ == '__main__':
    a = [x for x in sys.argv[1:] if not x.startswith('--')]
    run(a[0], a[1], *(a[2:4] or []), *( [int(a[4])] if len(a) > 4 else []), open_only='--open' in sys.argv)
