# -*- coding: utf-8 -*-
"""Capturile AFIX în clientul v6 deschis pe jurnalul «01. Active fixe» cu «Sub SET» = 1 + 3: clic în lista documentelor, Ctrl+End
(ultimul — afx01 de probă), apoi săgeata sus (afx00). Filele «Document» și «Inregistrari contabile». Numai vizualizare."""
import sys
import time

import drv

sys.stdout.reconfigure(encoding='utf-8', errors='replace')
VK_CTRL, VK_END, VK_UP = 0x11, 0x23, 0x26
import ctypes  # noqa: E402
u = ctypes.windll.user32


def ctrl_end():
    u.keybd_event(VK_CTRL, 0, 0, 0)
    u.keybd_event(VK_END, 0, 0, 0)
    u.keybd_event(VK_END, 0, 2, 0)
    u.keybd_event(VK_CTRL, 0, 2, 0)


drv.ui.click(300, 151)                     # un rând din lista documentelor
time.sleep(0.5)
ctrl_end()
time.sleep(6)
drv.snap('afix_jurnal', 0.5, front=False)
for i, name in enumerate(('afix_afx01', 'afix_afx00')):
    if i:
        drv.ui.click(300, 191)
        time.sleep(0.3)
        drv.ui.key(VK_UP)
        time.sleep(6)
    drv.ui.click(42, 654)                  # fila «Document»
    time.sleep(5)
    drv.snap(name, 0.5, front=False)
    drv.ui.click(127, 654)                 # fila «Inregistrari contabile»
    time.sleep(3)
    drv.snap(name + '_cm', 0.5, front=False)
