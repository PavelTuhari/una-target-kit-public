# -*- coding: utf-8 -*-
"""Capturile modulului «Formulare cu regim special» în clientul UNA v6 (interfața română), după repornire cu cache nou.

    python frs_shots.py start      # repornire, forma «Учет бланков строгой отчетности» + captură
    python frs_shots.py journal    # jurnalul J_FRT, «Sub SET» = 1 + 3, ultimul document (fila «Document») + captură
    python frs_shots.py report     # raportul STRICT_PAPP (fereastra de parametri) + captură
"""
import ctypes
import sys
import time

import af_shots
import doc_try
import drv
import una6

sys.stdout.reconfigure(encoding='utf-8', errors='replace')
u = ctypes.windll.user32
a = sys.argv[1]
if a == 'start':
    if doc_try.alive():
        una6.stop()
        time.sleep(5)
    af_shots.fresh_cache()
    doc_try.ensure()
    una6.ensure_ro()
    drv.run('closeall', 30, quiet=True)
    ok, log = drv.run('trees', 60, quiet=True)[:2]
    for l in log.splitlines():
        if any(k in l for k in ('FS_DEC', 'J_FRT', 'FSAL1P10', 'STRICT_PAPP', '15549')):
            print('   ', l[13:150])
    print('forma:', drv.run('form:0:0:FSAL1P10', 120, quiet=True)[0])
    drv.fit()
    time.sleep(5)
    drv.snap('frs_forma', 0.5, front=False)
elif a == 'journal':
    drv.run('closeall', 30, quiet=True)
    print('jurnal:', drv.run('jrnl:J_FRT', 180, quiet=True)[0])
    drv.fit()
    time.sleep(4)
    drv.snap('frs_jurnal0', 0.5, front=False)
elif a == 'subset':
    drv.ui.click(476, 69)
    time.sleep(3)
    drv.ui.click(524, 126)
    time.sleep(0.5)
    drv.ui.click(738, 110)
    time.sleep(6)
    drv.ui.click(300, 111)
    time.sleep(0.5)
    u.keybd_event(0x11, 0, 0, 0)
    u.keybd_event(0x23, 0, 0, 0)
    u.keybd_event(0x23, 0, 2, 0)
    u.keybd_event(0x11, 0, 2, 0)
    time.sleep(6)
    drv.ui.click(42, 654)
    time.sleep(4)
    drv.snap('frs_jurnal', 0.5, front=False)
elif a == 'report':
    drv.run('closeall', 30, quiet=True)
    print('raport:', drv.run('report:STRICT_PAPP', 120, quiet=True)[0])
    drv.fit()
    time.sleep(5)
    drv.snap('frs_raport', 0.5, front=False)
e = doc_try.errlog()
print('erori client (ultima):', [x[:260] for x in e[-1:]] if e else '-')
