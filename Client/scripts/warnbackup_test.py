# -*- coding: utf-8 -*-
r"""Proba pachetelor F66 / CLIENT2 F06: clientul UNA v6 porneste pe testdb si se listeaza toate ferestrele vizibile ale procesului
(avertizarea arhivei «RISC MARE…» nu trebuie sa apara); la sfarsit o captura, clientul se inchide.

    python warnbackup_test.py CLIENT | CLIENT2
"""
import ctypes
import os
import sys
import time
from ctypes import wintypes as wt

os.environ['UNA6_SCHEMA'] = sys.argv[1]
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
sys.stdout.reconfigure(encoding='utf-8', errors='replace')
import una6  # noqa: E402
import drv  # noqa: E402

u = ctypes.windll.user32


def text(h):
    b = ctypes.create_unicode_buffer(600)
    u.SendMessageTimeoutW(h, 0x000D, 600, b, 2, 500, None)
    return b.value


def ferestre(pid):
    res = []

    @ctypes.WINFUNCTYPE(wt.BOOL, wt.HWND, wt.LPARAM)
    def cb(h, _):
        p = wt.DWORD()
        u.GetWindowThreadProcessId(h, ctypes.byref(p))
        if p.value == pid and u.IsWindowVisible(h):
            c = ctypes.create_unicode_buffer(128)
            u.GetClassNameW(h, c, 128)
            copii = []

            @ctypes.WINFUNCTYPE(wt.BOOL, wt.HWND, wt.LPARAM)
            def cc(k, _):
                t = text(k)
                if any(x in t.lower() for x in ('arhiv', 'risc mare', 'архив')):
                    copii.append(t[:150])
                return True
            u.EnumChildWindows(h, cc, 0)
            res.append((c.value, text(h)[:110], copii))
        return True
    u.EnumWindows(cb, 0)
    return res


try:
    ok = una6.start('1', 240)
    time.sleep(6)
    print([x[2] for x in una6.windows()])
    w = una6.windows() if sys.argv[1] == 'CLIENT' else [x for x in una6.windows() if una6.mine(x[2])]
    pid = w[0][1] if w else None
    for x in (ferestre(pid) if pid else []):
        print('  ', x)
    from PIL import ImageGrab
    ImageGrab.grab().convert('RGB').save(os.path.join(drv.IMG, 'f66_%s.jpg' % sys.argv[1].lower()), quality=85)
    print('REZULTAT', sys.argv[1], 'gata' if ok else 'NU E GATA', os.path.join(drv.IMG, 'f66_%s.jpg' % sys.argv[1].lower()))
finally:
    una6.stop()
    una6._ini(False, '1', default=True)
