# -*- coding: utf-8 -*-
"""Proba actualizărilor din registru în clientul UNA v6 (CLIENT@test): se deschid nodurile noi și se fac capturi.
Numai vizualizare.

    python upd_client.py open <secțiune> <nume captură> [report|form]   # deschide raportul / forma, captură
    python upd_client.py build <nume captură> [așteptare]               # «Построить» pe raportul deschis, captură
"""
import sys
import time

import doc_try
import drv

sys.stdout.reconfigure(encoding='utf-8', errors='replace')


def open_node(sec, name, kind='report'):
    doc_try.ensure()
    before = len(doc_try.errlog())
    drv.run('closeall', 30, quiet=True)
    ok = drv.run('%s:%s' % (kind, sec), 60, quiet=True)
    drv.fit()
    time.sleep(2)
    drv.snap(name, 1, front=False)
    errs = [l.split('\t')[-1][:400] for l in doc_try.errlog()[before:]]
    print('open %s: %s; erori: %s' % (sec, ok[0], errs))


def build(name, wait=30):
    before = len(doc_try.errlog())
    drv.ui.click(1270, 644)
    time.sleep(wait)
    drv.snap(name, 1, front=False)
    import dlg
    errs = [l.split('\t')[-1][:400] for l in doc_try.errlog()[before:]] + ['DIALOG %s' % (d,) for d in dlg.close()]
    print('build %s; erori: %s' % (name, errs))


if __name__ == '__main__':
    a = sys.argv[1:]
    if a[0] == 'open':
        open_node(a[1], a[2], a[3] if len(a) > 3 else 'report')
    elif a[0] == 'build':
        build(a[1], int(a[2]) if len(a) > 2 else 30)
