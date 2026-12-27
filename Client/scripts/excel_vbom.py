# -*- coding: utf-8 -*-
"""Setarea Excel pentru rapoartele UNA cu macro-uri (pe stația de testare): «Centrul de autorizare → Setări macrocomenzi →
Acces de încredere la modelul de obiecte al proiectelor VBA» = AccessVBOM = 1 în HKCU (numai utilizatorul curent).
Fără ea clientul UNA dă «Программный доступ к проекту Visual Basic не является доверенным» la rapoartele IRV / IALS / Anexa.

Este o setare de securitate a Office: scriptul îl pornește PROPRIETARUL (agentul nu schimbă setări de securitate).
    python excel_vbom.py status      # numai citire
    python excel_vbom.py on          # AccessVBOM = 1 (valoarea veche se păstrează în excel_vbom.bak)
    python excel_vbom.py off         # revenire la valoarea veche
Excel trebuie închis înainte; efectul — la următoarea pornire a Excel."""
import json
import os
import sys
import winreg

VERS = ('15.0', '16.0', '12.0', '11.0')       # Excel 2013 este cel folosit de clientul UNA aici
BAK = os.path.join(os.path.dirname(os.path.abspath(__file__)), 'excel_vbom.bak')


def key(v):
    return r'Software\Microsoft\Office\%s\Excel\Security' % v


def get(v):
    try:
        with winreg.OpenKey(winreg.HKEY_CURRENT_USER, key(v)) as k:
            return winreg.QueryValueEx(k, 'AccessVBOM')[0]
    except OSError:
        return None


def present(v):
    try:
        winreg.OpenKey(winreg.HKEY_CURRENT_USER, r'Software\Microsoft\Office\%s\Excel' % v).Close()
        return True
    except OSError:
        return False


cmd = (sys.argv[1:2] or ['status'])[0]
vs = [v for v in VERS if present(v)]
if cmd == 'status':
    for v in vs:
        print('Office %s: AccessVBOM = %s' % (v, get(v)))
elif cmd == 'on':
    old = {v: get(v) for v in vs}
    if not os.path.exists(BAK):
        json.dump(old, open(BAK, 'w'))
    for v in vs:
        with winreg.CreateKeyEx(winreg.HKEY_CURRENT_USER, key(v), 0, winreg.KEY_SET_VALUE) as k:
            winreg.SetValueEx(k, 'AccessVBOM', 0, winreg.REG_DWORD, 1)
        print('Office %s: AccessVBOM %s -> 1' % (v, old[v]))
elif cmd == 'off':
    old = json.load(open(BAK)) if os.path.exists(BAK) else {}
    for v in vs:
        with winreg.CreateKeyEx(winreg.HKEY_CURRENT_USER, key(v), 0, winreg.KEY_SET_VALUE | winreg.KEY_QUERY_VALUE) as k:
            if old.get(v) is None:
                try:
                    winreg.DeleteValue(k, 'AccessVBOM')
                except OSError:
                    pass
            else:
                winreg.SetValueEx(k, 'AccessVBOM', 0, winreg.REG_DWORD, int(old[v]))
        print('Office %s: AccessVBOM -> %s' % (v, old.get(v)))
