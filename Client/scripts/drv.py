# -*- coding: utf-8 -*-
"""Ajutoare pentru capturile din UNA v6 pe CLIENT@test: comenzi prin canalul clientului + navigare cu mouse-ul
(numai deplasare / vizualizare) + captură. Modulul ui.py este cel din manual_una\\tools."""
import os as _kos, sys as _ksys  # noqa: E401
_ksys.path.insert(0, _kos.path.dirname(_kos.path.abspath(__file__)))
import kitcfg  # noqa: E402,F401
import os
import sys
import time

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(1, kitcfg.P('project_root', r'manual_una\tools'))
import ui  # noqa: E402
import una6  # noqa: E402  (cel din acest folder — primul în sys.path)
from PIL import Image  # noqa: E402

if una6.SCHEMA != 'CLIENT':
    # UNA6_SCHEMA (de ex. CLIENT2): fereastra clientului acestei scheme, nu prima fereastră UNA (clientul CLIENT poate fi deschis)
    def _find_main_schema():
        w = [x for x in una6.windows() if una6.mine(x[2])]
        return w[0][0] if w else None
    ui.find_main = _find_main_schema

sys.stdout.reconfigure(encoding='utf-8', errors='replace')
IMG = os.path.join(una6.ROOT, 'act', 'img')
os.makedirs(IMG, exist_ok=True)


def fit():
    """Fereastra UNA la 1366x728 din colțul (0,0); repetă până când dreptunghiul este cel cerut (după pornire
    clientul se maximizează singur încă o dată)."""
    for _ in range(8):
        h = ui.find_main()
        if not h:
            time.sleep(1)
            continue
        if ui.u.IsZoomed(h) or ui.u.IsIconic(h):
            ui.u.ShowWindow(h, 1)
            time.sleep(0.6)
        ui.u.SetWindowPos(h, 0, 0, 0, 1366, 728, 0x0040)
        ui.u.SetForegroundWindow(h)
        time.sleep(0.8)
        if ui.rect(h) == (0, 0, 1366, 728):
            return h
    return ui.find_main()


def run(c, wait=60, quiet=False):
    """Trimite o comandă clientului; întoarce (ok, jurnal)."""
    n = una6.cmd(c, wait=wait)
    d = os.path.join(una6.CMD, 'out', n)
    t0 = time.time()
    while not os.path.exists(os.path.join(d, 'result.txt')) and time.time() - t0 < wait:
        time.sleep(0.4)
    log = ''
    try:
        log = open(os.path.join(d, 'log.txt'), encoding='utf-8-sig', errors='replace').read()
    except OSError:
        pass
    ok = 'DONE OK' in log
    if not quiet:
        print(('OK   ' if ok else 'FAIL ') + c + ('' if ok else '  -> ' + ' | '.join(l for l in log.splitlines() if 'ERROR' in l)[:300]))
    time.sleep(1.0)
    return ok, log


def snap(name, delay=1.0, front=True):
    time.sleep(delay)
    if front:
        fit()
    p = os.path.join(IMG, name + '.jpg')
    ui.snap(p, front)
    print('shot', name, Image.open(p).size)
    return p


if __name__ == '__main__':
    # python drv.py "cmd1" "cmd2" ... [--shot nume]
    args = sys.argv[1:]
    shot = None
    if '--shot' in args:
        i = args.index('--shot')
        shot = args[i + 1]
        args = args[:i] + args[i + 2:]
    showlog = '--log' in args
    args = [a for a in args if a != '--log']
    for a in args:
        ok, log = run(a, 120)
        if showlog or not ok:
            print(log[-1500:])
    if shot:
        snap(shot, 2)
