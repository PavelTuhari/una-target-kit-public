# -*- coding: utf-8 -*-
"""Proba jurnalului «old_OS» în clientul v6 (repornit cu cache nou): jurnalul, apoi pas cu pas spre documentele vechi cu date.

    python af_shots6.py start        # repornire + jurnalul J_OLD_OS + captură (pentru a vedea «Sub SET»)
    python af_shots6.py subset       # «Sub SET» = 1 + 3 (bifează setul 1) și aplică
    python af_shots6.py docs         # Ctrl+End, apoi capturi: ultimul, -1, -3 (fila «Document»)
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
    print('jurnal:', drv.run('jrnl:J_OLD_OS', 180, quiet=True)[0])
    drv.fit()
    time.sleep(4)
    drv.snap('afix_old_start', 0.5, front=False)
elif a == 'subset':
    drv.ui.click(476, 69)
    time.sleep(3)
    drv.ui.click(524, 126)
    time.sleep(0.5)
    drv.ui.click(738, 110)
    time.sleep(6)
    drv.snap('afix_old_start', 0.5, front=False)
elif a == 'docs':
    drv.ui.click(300, 151)
    time.sleep(0.5)
    u.keybd_event(0x11, 0, 0, 0)
    u.keybd_event(0x23, 0, 0, 0)
    u.keybd_event(0x23, 0, 2, 0)
    u.keybd_event(0x11, 0, 2, 0)
    time.sleep(6)
    for name, ups in (('afix_old_last', 0), ('afix_old_6104', 1), ('afix_old_6101', 2)):
        if ups:
            drv.ui.click(300, 191)
            time.sleep(0.3)
            drv.ui.key(0x26, ups)
            time.sleep(7)
        drv.ui.click(42, 654)
        time.sleep(5)
        drv.snap(name, 0.5, front=False)
    e = doc_try.errlog()
    print('erori client (ultimele):', [x[:200] for x in e[-2:]] if e else '-')
