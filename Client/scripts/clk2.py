"""Clicuri / taste în fereastra UNA v6 și captură.  python clk2.py <nume captură> [x,y | k:<vk hex> | w:<secunde> | d:x,y] …
    d:x,y = dublu clic"""
import sys
import time

import drv

args = sys.argv[2:]
for a in args:
    if a.startswith('k:'):
        drv.ui.key(int(a[2:], 16))
    elif a.startswith('c:'):                   # Ctrl + tastă (cod hex)
        import ctypes
        u = ctypes.windll.user32
        vk = int(a[2:], 16)
        u.keybd_event(0x11, 0, 0, 0)
        u.keybd_event(vk, 0, 0, 0)
        u.keybd_event(vk, 0, 2, 0)
        u.keybd_event(0x11, 0, 2, 0)
    elif a.startswith('w:'):
        time.sleep(float(a[2:]))
    elif a.startswith('d:'):
        x, y = (int(v) for v in a[2:].split(','))
        drv.ui.click(x, y, double=True)
    else:
        x, y = (int(v) for v in a.split(','))
        drv.ui.click(x, y)
    time.sleep(0.8)
drv.snap(sys.argv[1], 1, front=False)
