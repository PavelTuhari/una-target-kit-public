# -*- coding: utf-8 -*-
"""Capturile modulului AFIX în clientul UNA v6 (interfața română): jurnalul «01. Active fixe», documentul de sold afx00 și
documentul de probă afx01. Numai vizualizare. Înainte de pornire memoria cache de pornire a clientului se redenumește (configurație nouă).

    python af_shots.py
"""
import glob
import os
import re
import sys
import time

import doc_try
import drv
import una6

sys.stdout.reconfigure(encoding='utf-8', errors='replace')


def fresh_cache():
    base = os.path.join(os.environ['LOCALAPPDATA'], 'UNIA', 'cache')
    for p in glob.glob(os.path.join(base, 'testdb_client_u*')):
        if '.old' in p:
            continue
        try:
            os.rename(p, p + '.old%d' % int(time.time()))
            print('cache redenumit:', os.path.basename(p))
        except OSError as e:
            print('cache:', e)


if __name__ == '__main__':
    if doc_try.alive():
        una6.stop()
        time.sleep(5)
    fresh_cache()
    doc_try.ensure()
    una6.ensure_ro()
    drv.run('closeall', 30, quiet=True)
    ok, log = drv.run('trees', 60, quiet=True)[:2]
    af = [l for l in log.splitlines() if re.search(r'J_AF|AFIX_DOC5100|AFIX_DOC5101\b', l)]
    print('noduri AFIX văzute de client:', len(af))
    for l in af[:6]:
        print('   ', l[:160])
    ok = drv.run('jrnl:J_AF', 180, quiet=True)[0]
    drv.fit()
    time.sleep(4)
    print('jurnalul J_AF deschis:', ok)
    drv.snap('afix_jurnal', 0.5, front=False)
    drv.ui.click(45, 191)
    time.sleep(0.4)
    drv.ui.click(197, 69)                      # ▶| ultimul document
    time.sleep(5)
    drv.snap('afix_ultimul_doc', 0.5, front=False)
    log = drv.run('dump', 30, quiet=True)[1]
    print('tipuri vizibile:', sorted(set(t.strip() for t in re.findall(r'vrtTIPDOC=([^\r\n|]+)', log)))[:12])
    print('erori client:', doc_try.errlog()[-600:] if doc_try.errlog() else '-')
