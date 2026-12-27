# -*- coding: utf-8 -*-
"""Capturile modulului AFIX în clientul UNA v6 (interfața română), după repornire cu memoria cache nouă: jurnalul «01. Active fixe»,
documentul de probă afx01 (ultimul) și documentul de sold afx00 (penultimul). Numai vizualizare."""
import sys
import time

import af_shots
import doc_try
import drv
import una6

sys.stdout.reconfigure(encoding='utf-8', errors='replace')
if doc_try.alive():
    una6.stop()
    time.sleep(5)
af_shots.fresh_cache()
doc_try.ensure()
una6.ensure_ro()
drv.run('closeall', 30, quiet=True)
print('jurnal:', drv.run('jrnl:J_AF', 180, quiet=True)[0])
drv.fit()
time.sleep(4)
drv.ui.click(45, 191)
time.sleep(0.4)
drv.ui.click(197, 69)                      # ▶| ultimul document (afx01 de probă)
time.sleep(6)
drv.ui.click(42, 654)                      # fila «Document»
time.sleep(3)
drv.snap('afix_afx01', 0.5, front=False)
drv.ui.click(127, 654)                     # fila «Inregistrari contabile»
time.sleep(3)
drv.snap('afix_afx01_cm', 0.5, front=False)
drv.ui.click(157, 69)                      # ◀ documentul precedent (afx00)
time.sleep(6)
drv.ui.click(42, 654)
time.sleep(4)
drv.snap('afix_afx00', 0.5, front=False)
drv.ui.click(127, 654)
time.sleep(3)
drv.snap('afix_afx00_cm', 0.5, front=False)
e = doc_try.errlog()
print('erori client (ultimele):', e[-3:] if e else '-')
