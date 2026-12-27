# -*- coding: utf-8 -*-
"""Captură a întregului ecran (fără decupare) + lista ferestrelor vizibile de sus — pentru diagnostic.
    python scr.py nume"""
import ctypes
import ctypes.wintypes as wt
import os
import sys

from PIL import ImageGrab

import drv

u = ctypes.windll.user32
sys.stdout.reconfigure(encoding='utf-8', errors='replace')


@ctypes.WINFUNCTYPE(wt.BOOL, wt.HWND, wt.LPARAM)
def cb(h, _):
    if u.IsWindowVisible(h):
        n = u.GetWindowTextLengthW(h)
        b = ctypes.create_unicode_buffer(n + 1)
        u.GetWindowTextW(h, b, n + 1)
        c = ctypes.create_unicode_buffer(128)
        u.GetClassNameW(h, c, 128)
        r = wt.RECT()
        u.GetWindowRect(h, ctypes.byref(r))
        if c.value.startswith('T') or 'UNA' in b.value or c.value == '#32770':
            print(h, c.value, repr(b.value[:80]), (r.left, r.top, r.right, r.bottom))
    return True


u.EnumWindows(cb, 0)
p = os.path.join(drv.IMG, sys.argv[1] + '.jpg')
ImageGrab.grab().convert('RGB').save(p, quality=80)
print(p)
