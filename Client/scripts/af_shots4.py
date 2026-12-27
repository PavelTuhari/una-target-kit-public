# -*- coding: utf-8 -*-
"""Capturile AFIX în clientul v6 deja deschis pe jurnalul «01. Active fixe»: «Sub SET» = 1 + 3 (dialogul este deschis), apoi
documentul de probă afx01 (ultimul) și documentul de sold afx00 (penultimul), filele «Document» și «Inregistrari contabile»."""
import sys
import time

import doc_try
import drv

sys.stdout.reconfigure(encoding='utf-8', errors='replace')
drv.ui.click(524, 126)                     # bifa setului 1
time.sleep(0.5)
drv.snap('afix_subset13', 0.3, front=False)
drv.ui.click(738, 110)                     # «Aplicare filtru»
time.sleep(6)
drv.ui.click(45, 191)
time.sleep(0.4)
drv.ui.click(197, 69)                      # ▶| ultimul document
time.sleep(6)
drv.snap('afix_jurnal', 0.5, front=False)
for name in ('afix_afx01', 'afix_afx00'):
    drv.ui.click(42, 654)                  # fila «Document»
    time.sleep(5)
    drv.snap(name, 0.5, front=False)
    drv.ui.click(127, 654)                 # fila «Inregistrari contabile»
    time.sleep(3)
    drv.snap(name + '_cm', 0.5, front=False)
    drv.ui.click(157, 69)                  # ◀ documentul precedent
    time.sleep(6)
e = doc_try.errlog()
print('erori client (ultimele):', e[-2:] if e else '-')
