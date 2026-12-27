# -*- coding: utf-8 -*-
"""Navigare cu mouse-ul în clientul UNA v6 (numai meniuri / file / butoane de vizualizare) + captură.
    python clk.py nume x,y [x,y ...] [--dbl] [--wait s] [--esc]
Coordonatele sunt în fereastra UNA adusă la 1366x728 (ca în capturi)."""
import sys
import time

import drv
from drv import ui

args = sys.argv[1:]
name = args[0]
dbl = '--dbl' in args
esc = '--esc' in args
wait = 1.5
if '--wait' in args:
    wait = float(args[args.index('--wait') + 1])
pts = [a for a in args[1:] if ',' in a]
drv.fit()
for i, p in enumerate(pts):
    x, y = (int(v) for v in p.split(','))
    ui.click(x, y, double=dbl and i == len(pts) - 1)
    time.sleep(0.8)
drv.snap(name, wait, front=False)
if esc:
    ui.key(0x1B, 3)
