# -*- coding: utf-8 -*-
"""Navigare prin ferestrele UNA (numai mouse/tastatură pentru deplasare, fără introducere de date în documente)
și capturi de ecran decupate pe fereastra UNA. Folosește numai ctypes + Pillow.
"""
import ctypes
import ctypes.wintypes as wt
import time

from PIL import ImageGrab

u = ctypes.windll.user32
u.SetProcessDPIAware()


def find_main():
    res = []

    @ctypes.WINFUNCTYPE(wt.BOOL, wt.HWND, wt.LPARAM)
    def cb(h, _):
        if u.IsWindowVisible(h):
            n = u.GetWindowTextLengthW(h)
            b = ctypes.create_unicode_buffer(n + 1)
            u.GetWindowTextW(h, b, n + 1)
            c = ctypes.create_unicode_buffer(128)
            u.GetClassNameW(h, c, 128)
            if c.value == 'TfMainWindow' or ('UNA.md' in b.value and 'build' in b.value):
                res.append(h)
        return True
    u.EnumWindows(cb, 0)
    return res[0] if res else None


def front():
    h = find_main()
    if not h:
        raise SystemExit('fereastra UNA nu a fost găsită')
    u.ShowWindow(h, 9)
    u.SetForegroundWindow(h)
    time.sleep(0.4)
    return h


def rect(h=None):
    h = h or find_main()
    r = wt.RECT()
    u.GetWindowRect(h, ctypes.byref(r))
    return r.left, r.top, r.right, r.bottom


def click(x, y, double=False, right=False):
    u.SetCursorPos(int(x), int(y))
    time.sleep(0.15)
    dn, up = (0x0008, 0x0010) if right else (0x0002, 0x0004)
    for _ in range(2 if double else 1):
        u.mouse_event(dn, 0, 0, 0, 0)
        u.mouse_event(up, 0, 0, 0, 0)
        time.sleep(0.08)
    time.sleep(0.4)


def key(vk, n=1):
    for _ in range(n):
        u.keybd_event(vk, 0, 0, 0)
        u.keybd_event(vk, 0, 2, 0)
        time.sleep(0.05)
    time.sleep(0.3)


def grab(path, crop=True):
    h = front()
    img = ImageGrab.grab()
    if crop:
        l, t, r, b = rect(h)
        img = img.crop((max(l, 0), max(t, 0), min(r, img.width), min(b, img.height)))
    img.convert('RGB').save(path, quality=85)
    return img.size


def fit(w=1366, h=728):
    """Fereastra UNA în mod normal, ocupă tot ecranul fără bara de activități."""
    hh = front()
    u.ShowWindow(hh, 9)
    u.SetWindowPos(hh, 0, 0, 0, w, h, 0x0040)
    time.sleep(1.2)
    return hh


def snap(path, front_=True):
    """Captură reală a ecranului, decupată pe fereastra UNA (cu bara de titlu și versiunea)."""
    hh = front() if front_ else find_main()
    time.sleep(0.5)
    img = ImageGrab.grab()
    l, t, r, b = rect(hh)
    img = img.crop((max(l, 0), max(t, 0), min(r, img.width, 1366), min(b, 728)))
    img.convert('RGB').save(path, quality=85)
    return img.size


def typ(text):
    """Scrie text într-un câmp de parametri (numai filtre de raport, nu date de documente)."""
    for ch in text:
        vk = u.VkKeyScanW(ord(ch)) & 0xFF
        sh = (u.VkKeyScanW(ord(ch)) >> 8) & 1
        if sh:
            u.keybd_event(0x10, 0, 0, 0)
        u.keybd_event(vk, 0, 0, 0)
        u.keybd_event(vk, 0, 2, 0)
        if sh:
            u.keybd_event(0x10, 0, 2, 0)
        time.sleep(0.05)
    time.sleep(0.3)

