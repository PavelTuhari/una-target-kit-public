# -*- coding: utf-8 -*-
"""Pornește clientul UNA v6 (portabil, de pe <UNA_V6_DIST>, copiat pe <UNA_V6_ROOT>) pe copia CLIENT@test și oferă canalul de
comenzi al clientului (startup.ini: CmdEnabled / CmdDir, fișiere in\\*.cmd). Metoda din manual_una\\tools\\una6.py.

Parolele se citesc la pornire (client connection.txt, client_dev.psw) și stau în startup.ini numai secundele de
conectare; când clientul e gata (ready.txt), fișierul se rescrie FĂRĂ parole. Nu se afișează.

    python una6.py start [limba 0|1|2]      # 1 = română (implicit)
    python una6.py cmd "closeall"
    python una6.py stop
    python una6.py restore                  # startup.ini implicit (CLIENT), fără parole

Schema (07.12.2026): implicit CLIENT — nimic nu se schimbă pentru scripturile existente. Cu variabila de mediu
UNA6_SCHEMA=CLIENT2 clientul intră în copia CLIENT2@testdb prin proxy Oracle «CLIENT[CLIENT2]» (parola
CLIENT din «client connection.txt»; connect through acordat numai pe testdb), utilizatorul UNA Automat al copiei (parola
din client_dev.psw, cheia APP_CLIENT2_AUTOMAT), canalul de comenzi separat cmd_client2, iar «stop» oprește
numai clientul acelei scheme (după titlul ferestrei), nu și clientul CLIENT deschis în paralel.
"""
import os as _kos, sys as _ksys  # noqa: E401
_ksys.path.insert(0, _kos.path.dirname(_kos.path.abspath(__file__)))
import kitcfg  # noqa: E402,F401
import os
import subprocess
import sys
import time

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import app_user  # noqa: E402
import hdb  # noqa: E402

V6 = kitcfg.P('una_v6_dir')      # 6.80.1.128 (13.11.2026): corectată forma «Salariați» (\SLR\FormMuncViewCALCD)
APP = os.path.join(V6, 'app')
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
INI = os.path.join(APP, 'startup.ini')
LOGIN = 'Automat'
SCHEMA = (os.environ.get('UNA6_SCHEMA') or 'CLIENT').strip().upper()
if SCHEMA == 'CLIENT':
    CMD = os.path.join(ROOT, 'cmd')
    ORA_USER = 'CLIENT'
    PW_KEY = 'APP_' + LOGIN
else:
    CMD = os.path.join(ROOT, 'cmd_' + SCHEMA.lower())
    ORA_USER = 'CLIENT[%s]' % SCHEMA          # proxy: parola CLIENT, sesiunea în schema copiei
    PW_KEY = 'APP_%s_%s' % (SCHEMA, LOGIN.upper())


def _ini(with_pw, lang, default=False):
    """startup.ini; default=True — cel implicit (CLIENT, cmd), fără parole, ca să nu se schimbe setările clientului CLIENT."""
    ora, cmd_dir = ('CLIENT', os.path.join(ROOT, 'cmd')) if default else (ORA_USER, CMD)
    lines = ['[General]', 'Server=testdb', 'Login=' + LOGIN, 'OraUserName=' + ora,
             'ShowLogin=%d' % (0 if with_pw else 1), 'Language=%s' % lang, 'InitLog=true',
             'CmdEnabled=1', 'CmdDir=' + cmd_dir, 'CmdPoll=300', 'ErrorLogDir=' + os.path.join(ROOT, 'work', 'una6_log')]
    if with_pw:
        lines += ['Password=' + app_user.read(PW_KEY), 'OraPassword=' + hdb._pw()]
    open(INI, 'w', encoding='cp1251').write('\n'.join(lines) + '\n')


def start(lang='1', wait=240):
    for d in ('in', 'out', 'done'):
        os.makedirs(os.path.join(CMD, d), exist_ok=True)
    os.makedirs(os.path.join(ROOT, 'work', 'una6_log'), exist_ok=True)
    ready = os.path.join(CMD, 'ready.txt')
    if os.path.exists(ready):
        os.replace(ready, ready + '.old')
    env = dict(os.environ)
    env['PATH'] = APP + ';' + os.path.join(V6, 'oracle', 'instantclient_x64_23_26') + ';' + env['PATH']
    env['TNS_ADMIN'] = hdb.TNS
    env['NLS_LANG'] = 'AMERICAN_AMERICA.CL8MSWIN1251'
    env.pop('ORACLE_HOME', None)
    env.pop('OCIDLL', None)
    _ini(True, lang)
    p = subprocess.Popen([os.path.join(APP, 'UniacCLNT.exe')], cwd=APP, env=env)
    t0 = time.time()
    ok = False
    while time.time() - t0 < wait:
        if os.path.exists(ready):
            ok = True
            break
        if p.poll() is not None:
            break
        time.sleep(1)
    _ini(False, lang, default=(SCHEMA != 'CLIENT'))      # fără parole; altă schemă -> startup.ini implicit CLIENT
    if ok:
        ensure_ro()
    print('ready' if ok else 'NOT ready', 'pid', p.pid, 'exit', p.poll())
    return ok


def main_title():
    import ctypes
    u = ctypes.windll.user32
    if SCHEMA != 'CLIENT':                          # alt client (CLIENT) poate fi deschis în paralel
        w = [x for x in windows() if mine(x[2])]
        return w[0][2] if w else ''
    h = u.FindWindowW('TfMainWindow', None)
    n = u.GetWindowTextLengthW(h)
    b = ctypes.create_unicode_buffer(n + 1)
    u.GetWindowTextW(h, b, n + 1)
    return b.value


def ensure_ro():
    """Interfața în română (regula AGENTS.md §1 / §6). Limba din startup.ini nu schimbă meniurile clientului v6;
    limba se comută cu butonul-steag din bara de instrumente (RU ↔ RO). Dacă titlul are chirilice — un clic pe steag."""
    import drv
    time.sleep(3)
    if SCHEMA != 'CLIENT':
        drv.fit()                                  # fereastra acestei scheme în față, la (0,0), înainte de clic
    for _ in range(2):
        t = main_title().split(' - ')[0]
        if not any('Ѐ' <= ch <= 'ӿ' for ch in t):
            return True
        drv.ui.click(450, 69)
        time.sleep(2)
    return False


def cmd(text, name=None, wait=60):
    name = name or 'c%d' % int(time.time() * 1000)
    f = os.path.join(CMD, 'in', name + '.cmd')
    open(f + '.tmp', 'w', encoding='utf-8').write(text + '\n')      # clientul v6 citește comenzile ca UTF-8
    os.replace(f + '.tmp', f)
    done = os.path.join(CMD, 'done', name + '.cmd')
    t0 = time.time()
    while time.time() - t0 < wait:
        if os.path.exists(done) or not os.path.exists(f):
            break
        time.sleep(0.5)
    return name


def windows():
    """[(hwnd, pid, titlu)] ale ferestrelor principale UNA vizibile."""
    import ctypes
    from ctypes import wintypes as wt
    u = ctypes.windll.user32
    res = []

    @ctypes.WINFUNCTYPE(wt.BOOL, wt.HWND, wt.LPARAM)
    def cb(h, _):
        if u.IsWindowVisible(h):
            c = ctypes.create_unicode_buffer(128)
            u.GetClassNameW(h, c, 128)
            if c.value == 'TfMainWindow':
                n = u.GetWindowTextLengthW(h)
                b = ctypes.create_unicode_buffer(n + 1)
                u.GetWindowTextW(h, b, n + 1)
                pid = wt.DWORD()
                u.GetWindowThreadProcessId(h, ctypes.byref(pid))
                res.append((h, pid.value, b.value))
        return True
    u.EnumWindows(cb, 0)
    return res


def mine(title):
    """Fereastra aparține schemei curente? (titlul: «… Automat@<SCHEMA>.testdb …»)"""
    t = title.upper()
    return ('@%s.' % SCHEMA in t) or ('[%s]' % SCHEMA in t) or (SCHEMA != 'CLIENT' and SCHEMA in t)


def stop():
    if SCHEMA == 'CLIENT':
        subprocess.run(['taskkill', '/IM', 'UniacCLNT.exe', '/F'], capture_output=True)
        return
    for _, pid, title in windows():                # altă schemă: numai clientul ei, clientul CLIENT rămâne
        if mine(title):
            subprocess.run(['taskkill', '/PID', str(pid), '/F'], capture_output=True)


if __name__ == '__main__':
    if sys.argv[1] == 'start':
        start(*(sys.argv[2:3] or ['1']))
    elif sys.argv[1] == 'cmd':
        print(cmd(sys.argv[2]))
    elif sys.argv[1] == 'stop':
        stop()
    elif sys.argv[1] == 'restore':
        _ini(False, '1', default=True)
