# -*- coding: utf-8 -*-
"""Rapoartele noi din actualizarea L09 (situații financiare SNC) în clientul UNA v6, interfața română:
data raportului 31.12.2025 (anul încheiat) → «Построить» → captură → salvare .xlsx. Numai vizualizare.

    python upd_client2.py <secțiune> <nume> [dd.mm.yyyy] [așteptare]
"""
import sys
import time

import doc_try
import drv
import rep_build
import una6

sys.stdout.reconfigure(encoding='utf-8', errors='replace')


def run(sec, name, date='31.12.2025', wait=40):
    doc_try.ensure()
    try:
        una6.ensure_ro()
    except Exception as e:  # noqa: BLE001
        print('ensure_ro: %s' % e)
    before = len(doc_try.errlog())
    drv.run('closeall', 30, quiet=True)
    ok = drv.run('report:' + sec, 60, quiet=True)[0]
    drv.fit()
    time.sleep(1.5)
    dd, mm, yy = date.split('.')
    drv.ui.click(560, 121)                    # câmpul «La data» (segmente zi / lună / an)
    time.sleep(0.4)
    drv.ui.key(0x27, 2)
    drv.ui.typ(yy)
    drv.ui.key(0x25)
    drv.ui.typ(mm)
    drv.ui.key(0x25)
    drv.ui.typ(dd)
    time.sleep(0.4)
    drv.ui.click(505, 121)
    drv.snap(name + '_p', 0.5, front=False)
    drv.ui.click(1270, 644)
    time.sleep(wait)
    drv.snap(name, 1, front=False)
    import dlg
    from PIL import Image  # noqa: F401
    import os
    res = rep_build.is_result(os.path.join(una6.ROOT, 'act', 'img', name + '.jpg'))
    xl = rep_build.save_xlsx(name) if res else ''
    errs = [l.split('\t')[-1][:400] for l in doc_try.errlog()[before:] if 'ClientArchive' not in l]
    errs += ['DIALOG «%s»: %s' % d for d in dlg.close()]
    print('%s: deschis=%s rezultat=%s xlsx=%s erori=%s' % (sec, ok, res, xl, errs))


if __name__ == '__main__':
    a = sys.argv[1:]
    run(a[0], a[1], a[2] if len(a) > 2 else '31.12.2025', int(a[3]) if len(a) > 3 else 40)
