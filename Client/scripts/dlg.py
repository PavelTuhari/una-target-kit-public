# -*- coding: utf-8 -*-
"""Ferestrele de dialog ale clientului UNA v6 (mesaje ORACLE, erori): găsește, citește textul și le închide.

    python dlg.py            # arată și închide dialogurile deschise
close() întoarce lista [(titlu, text)] a dialogurilor închise."""
import ctypes
import ctypes.wintypes as w
import sys
import time

u = ctypes.windll.user32
ENUM = ctypes.WINFUNCTYPE(ctypes.c_bool, w.HWND, w.LPARAM)
MARK = ('ORACLE User Message', 'Ошибка', 'Eroare', 'Error', 'Внимание', 'Atenție', 'Information', 'Информация', 'Confirm', 'Подтверждение', 'Warning',
        'Selectarea cimpurilor', 'Выбор полей', 'Select fields',
        'Менеджер отчетов', 'Managerul rapoartelor', 'Report manager',
        'Параметры запроса', 'Parametrii interogării', 'Query parameters')     # «No fields selected!» (titlul fără «UNA.md»)


def _text(h):
    n = u.GetWindowTextLengthW(h)
    b = ctypes.create_unicode_buffer(n + 1)
    u.GetWindowTextW(h, b, n + 1)
    return b.value


def _pid(h):
    p = w.DWORD()
    u.GetWindowThreadProcessId(h, ctypes.byref(p))
    return p.value


def find():
    import subprocess
    out = subprocess.run(['tasklist', '/FI', 'IMAGENAME eq UniacCLNT.exe', '/NH', '/FO', 'CSV'], capture_output=True, text=True).stdout
    pids = {int(l.split('","')[1]) for l in out.splitlines() if 'UniacCLNT' in l}
    res = []

    def cb(h, _):
        if u.IsWindowVisible(h) and _pid(h) in pids:
            t = _text(h)
            b = ctypes.create_unicode_buffer(128)
            u.GetClassNameW(h, b, 128)
            # TMessageForm = mesajele Delphi (ShowMessage), au același titlu ca fereastra principală («… UNA.md …»)
            if b.value == 'TMessageForm' or (any(t.startswith(m) or m in t[:40] for m in MARK) and 'UNA.md' not in t):
                res.append(h)
        return True
    u.EnumWindows(ENUM(cb), 0)
    return res


def close():
    done = []
    for _ in range(4):
        hs = find()
        if not hs:
            break
        for h in hs:
            parts = []

            def cc(c, _):
                t = _text(c)
                if t and len(t) > 2:
                    parts.append(t)
                return True
            u.EnumChildWindows(h, ENUM(cc), 0)
            done.append((_text(h), ' | '.join(parts)[:400]))
            u.PostMessageW(h, 0x0010, 0, 0)          # WM_CLOSE
        time.sleep(0.8)
    return done


if __name__ == '__main__':
    sys.stdout.reconfigure(encoding='utf-8', errors='replace')
    print(close())
