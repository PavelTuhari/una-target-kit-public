# -*- coding: utf-8 -*-
"""Probă de deschidere a unui document NOU de un tip dat în clientul UNA v6 (CLIENT@test), fără salvare:
jurnal -> «Новый» -> SYSFID -> data -> post (se încarcă forma documentului) -> captură -> canceldoc.
Dacă clientul cade sau rămâne într-un dialog, se notează și clientul se repornește.

    python doc_try.py <jurnal> <sysfid> [data dd.mm.yyyy] [--keep]     # --keep: nu anulează documentul
Rezultat: captura act\\img\\try_<sysfid>.jpg, rândurile noi din jurnalul de erori al clientului."""
import os
import subprocess
import sys
import time

import drv
import una6

ERR = os.path.join(una6.ROOT, 'work', 'una6_log')


def alive():
    out = subprocess.run(['tasklist', '/FI', 'IMAGENAME eq UniacCLNT.exe', '/NH'], capture_output=True, text=True).stdout
    return 'UniacCLNT.exe' in out


def ensure():
    if not alive():
        una6.start('1')
        time.sleep(3)
    drv.fit()


def errlog():
    out = []
    if os.path.isdir(ERR):
        for f in os.listdir(ERR):
            if f.endswith('.errors.log'):
                out += open(os.path.join(ERR, f), encoding='utf-8', errors='replace').read().splitlines()
    return out


def try_doc(journal, sysfid, date='01.12.2026', keep=False, shot=None):
    ensure()
    before = len(errlog())
    drv.run('closeall', 30, quiet=True)
    ok, _ = drv.run('jrnl:' + journal, 60, quiet=True)
    drv.fit()
    ins = False
    for _ in range(3):
        drv.ui.click(40, 70)                  # «Новый»
        time.sleep(1.5)
        _, lg = drv.run('dump', 20, quiet=True)
        if 'osmDocs [insert]' in lg:
            ins = True
            break
        drv.run('savedoc', 20, quiet=True)    # un document rămas în editare împiedică inserarea
    if not ins:
        print('NOINSERT sysfid=%s' % sysfid)
        return 'NOINSERT'
    drv.run('set:osmDocs.SYSFID=%s' % sysfid, 30, quiet=True)
    drv.ui.key(0x0D)                          # închide lista derulantă a tipurilor (rândul curent = tipul ales)
    time.sleep(0.8)
    drv.run('set:osmDocs.DATAMANUAL=%s' % date, 30, quiet=True)
    ok, log = drv.run('post:osmDocs', 60, quiet=True)   # antetul se salvează, se încarcă forma documentului
    time.sleep(2)
    state = 'OK' if ok else ('CRASH' if not alive() else 'BLOCKED')
    name = shot or 'try_%s' % sysfid
    if alive():
        try:
            drv.snap(name, 1.5, front=False)
        except Exception as e:  # noqa: BLE001
            print('  (captura: %s)' % e)
    new = errlog()[before:]
    print('%s sysfid=%s jurnal=%s' % (state, sysfid, journal))
    for l in new:
        if 'ClientArchive' not in l:
            print('   ERR ' + l.split('\t')[-1][:600])
    if state == 'OK':
        ok2, log2 = drv.run('dump', 30, quiet=True)
        for l in log2.splitlines():
            if 'dump:' in l and 'osmDocs' not in l:
                print('   ' + l[13:][:300])
        drv.run('savedoc', 30, quiet=True)
    elif state == 'BLOCKED':
        drv.ui.key(0x0D)
        drv.ui.key(0x1B)
        una6.stop()
    return state


if __name__ == '__main__':
    a = [x for x in sys.argv[1:] if not x.startswith('--')]
    try_doc(a[0], a[1], a[2] if len(a) > 2 else '01.12.2026', keep='--keep' in sys.argv)
