# -*- coding: utf-8 -*-
"""Verifică complectul înainte de git / zip: nu trebuie să conțină parole, adrese IP, nume de gazdă, detalii DSN.

Valorile secrete se citesc din fișierele locale ale proprietarului (date ca argumente: fișiere «cheie: valoare»,
tnsnames.ora, una_archive.json) și se caută în complect; se afișează numai fișierul și tipul potrivirii, niciodată valoarea.

    python tools\\check_secrets.py <una_kit> <fișier secret> [<fișier secret> ...]
Codul de ieșire: 0 = curat, 1 = găsit ceva.
"""
import json
import os
import re
import sys

IPV4 = re.compile(rb'(?<![\d.])(?:(?:25[0-5]|2[0-4]\d|1?\d?\d)\.){3}(?:25[0-5]|2[0-4]\d|1?\d?\d)(?![\d.])')
BAD_NAMES = re.compile(r'(\.psw$|connection.*\.txt$|^tnsnames\.ora$|^sqlnet\.ora$|^cwallet\.sso$|^ewallet\.p12$|^una_archive\.json$|^profiles\.json$|^kit_config\.json$)', re.I)
DSN_RX = re.compile(rb'\(\s*HOST\s*=|\(\s*ADDRESS\s*=|DESCRIPTION\s*=\s*\(', re.I)
PATH_RX = re.compile(rb'(?i)(?<![A-Za-z])[FM]:\\\\?(?:projects|client|marks|!V6|oracle|UNA-v6)|C:\\\\?Users\\\\?User')
# versiuni de program care seamănă cu IP (de ex. 6.80.1.128) — permise
IP_OK = re.compile(rb'^(6\.80\.\d+\.\d+|\d+\.\d+\.\d+\.\d+)$')


def secrets_from(path):
    out = []
    try:
        raw = open(path, 'rb').read().decode('utf-8-sig', 'replace')
    except OSError:
        return out
    if path.lower().endswith('.json'):
        try:
            d = json.loads(raw)
            for k, v in d.items():
                if isinstance(v, str) and k in ('ssh_host',) and v:
                    out.append(('host', v))
        except ValueError:
            pass
        return out
    for m in re.finditer(r'(?i)HOST\s*=\s*([^)\s]+)', raw):
        out.append(('host', m.group(1)))
    for m in re.finditer(r'(?i)SERVICE_NAME\s*=\s*([^)\s]+)', raw):
        if '.' in m.group(1):                   # numele scurte (= numele bazei) sunt publice în documentație
            out.append(('service', m.group(1)))
    for line in raw.splitlines():
        if ':' in line and not line.strip().startswith('#'):
            v = line.split(':', 1)[1].strip()
            if len(v) >= 6 and ' ' not in v:
                out.append(('password', v))
        elif '=' in line and re.match(r'\s*\w+\s*=', line):
            v = line.split('=', 1)[1].strip()
            if len(v) >= 6 and ' ' not in v and '(' not in v:
                out.append(('value', v))
    return out


def main():
    kit = sys.argv[1]
    secrets = []
    for p in sys.argv[2:]:
        secrets += secrets_from(p)
    # nume publice (numele bazelor, utilizatorul de serviciu UNA, numele db link-ului) — apar intenționat în documentație
    public = {'localhost', '127.0.0.1', 'testdb', 'proddb', 'automat', 'client1.world',
              'available'}                       # cuvânt obișnuit din textele lipite de proprietar
    secrets = list(dict.fromkeys((k, v) for k, v in secrets if v.lower() not in public
                                 and not (k == 'host' and len(v) < 3)))   # aliasuri SQL de 2 litere
    print('valori secrete încărcate: %d' % len(secrets))
    found = 0
    hits = {}
    for root, dirs, files in os.walk(kit):
        dirs[:] = [d for d in dirs if d not in ('.git', '__pycache__')]
        for f in files:
            p = os.path.join(root, f)
            rel = os.path.relpath(p, kit)
            if BAD_NAMES.search(f):
                print('FIȘIER INTERZIS: %s' % rel)
                found += 1
                continue
            if rel.replace('\\', '/') in ('tools/check_secrets.py', 'tools/build_kit.py'):
                continue
            data = open(p, 'rb').read()
            low = data.lower()
            for kind, v in secrets:
                for enc in ('utf-8', 'cp1251'):
                    try:
                        b = v.encode(enc).lower()
                    except UnicodeEncodeError:
                        continue
                    if b not in low:                       # filtrul rapid; expresia regulată numai unde textul apare
                        if v.isascii():
                            break                          # utf-8 = cp1251, a doua căutare nu aduce nimic
                        continue
                    if kind in ('host', 'service'):
                        # numele scurte de gazdă se caută ca cuvânt întreg (altfel orice text le conține)
                        ok = re.search(rb'(?<![a-z0-9_.-])' + re.escape(b) + rb'(?![a-z0-9_-])', low) is not None
                    else:
                        ok = b in low
                    if ok:
                        hits.setdefault((kind, v), []).append(rel)
                        break
            for m in IPV4.finditer(data):
                s = m.group(0)
                ctx = data[max(0, m.start() - 12):m.start()].lower()
                if s in (b'127.0.0.1', b'11.2.0.4', b'19.0.0.0') or b'vers' in ctx or b'win64' in ctx or b'6.80' in s or s.startswith(b'2026.') or s.startswith(b'2027.'):
                    continue
                if s.startswith(b'0.') or s.startswith(b'1.') and s.count(b'.') == 3 and s.endswith(b'.0'):
                    continue
                print('IP? %s: %s' % (rel, s.decode()))
                found += 1
            if DSN_RX.search(data):
                print('DSN: %s' % rel)
                found += 1
            for m in PATH_RX.finditer(data):
                print('CALE LOCALĂ: %s: %s' % (rel, m.group(0).decode('latin-1')))
                found += 1
                break
    for i, ((kind, v), fl) in enumerate(sorted(hits.items(), key=lambda x: x[0][0])):
        # valoarea nu se afișează niciodată, nici parțial — numai tipul, lungimea și fișierele
        print('SECRET %s #%d (lungimea %d): %d fișiere: %s' % (kind, i, len(v), len(fl), ', '.join(fl[:5])))
        found += 1
    print('rezultat: %s' % ('CURAT' if not found else '%d probleme' % found))
    sys.exit(1 if found else 0)


if __name__ == '__main__':
    main()
