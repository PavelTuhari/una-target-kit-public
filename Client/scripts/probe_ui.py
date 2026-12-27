# -*- coding: utf-8 -*-
"""Probă: deschide o listă de comenzi în clientul UNA v6 și face câte o captură după fiecare.
    python probe_ui.py nume1="cmd1;cmd2" nume2="cmd" ...      (comenzile unui pas se despart cu ;)
Scrie jurnalul fiecărui pas în ..\\work\\probe\\<nume>.log și captura în ..\\act\\img\\<nume>.jpg"""
import os
import sys

import drv

LOGS = os.path.join(drv.una6.ROOT, 'work', 'probe')
os.makedirs(LOGS, exist_ok=True)
for arg in sys.argv[1:]:
    name, cmds = arg.split('=', 1)
    logs = []
    for c in cmds.split(';'):
        ok, log = drv.run(c.strip(), 120)
        logs.append('### %s -> %s\n%s' % (c, 'OK' if ok else 'FAIL', log))
    open(os.path.join(LOGS, name + '.log'), 'w', encoding='utf-8').write('\n'.join(logs))
    drv.snap(name, 2)
