# -*- coding: utf-8 -*-
"""Capturile modulului AFIX în clientul UNA v6 deja pornit: jurnalul «01. Active fixe», ultimul document (fila «Document» și
fila «Inregistrari contabile»). Numai vizualizare."""
import re
import sys
import time

import doc_try
import drv
import una6

sys.stdout.reconfigure(encoding='utf-8', errors='replace')
doc_try.ensure()
una6.ensure_ro()
drv.run('closeall', 30, quiet=True)
print('jurnal:', drv.run('jrnl:J_AF', 180, quiet=True)[0])
drv.fit()
time.sleep(4)
drv.snap('afix_jurnal', 0.5, front=False)
drv.ui.click(45, 191)
time.sleep(0.4)
drv.ui.click(197, 69)                      # ▶| ultimul document
time.sleep(6)
drv.ui.click(42, 654)                      # fila «Document»
time.sleep(3)
drv.snap('afix_doc_ultim', 0.5, front=False)
log = drv.run('dump', 30, quiet=True)[1]
print('tipuri vizibile:', sorted(set(t.strip() for t in re.findall(r'vrtTIPDOC=([^\r\n|]+)', log)))[:14])
print('ultimele rânduri dump:', log[-700:].replace('\r', ''))
e = doc_try.errlog()
print('erori client:', e[-500:] if e else '-')
