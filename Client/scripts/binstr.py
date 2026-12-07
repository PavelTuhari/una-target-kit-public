"""Caută un text în binarele clientului UNA v6 (ANSI și UTF-16) și arată șirurile vecine.
    python binstr.py TEXT [context_octeti]"""
import os as _kos, sys as _ksys  # noqa: E401
_ksys.path.insert(0, _kos.path.dirname(_kos.path.abspath(__file__)))
import kitcfg  # noqa: E402,F401
import glob
import os
import re
import sys

sys.stdout.reconfigure(encoding='utf-8', errors='replace')
APP = kitcfg.P('una_v6_dir', r'app')
needle = sys.argv[1]
ctx = int(sys.argv[2]) if len(sys.argv) > 2 else 600
for f in glob.glob(APP + r'\*'):
    if not f.lower().endswith(('.exe', '.bpl', '.dll')):
        continue
    b = open(f, 'rb').read()
    for enc, n in (('ansi', needle.encode('cp1251')), ('utf16', needle.encode('utf-16le'))):
        pos = 0
        k = 0
        while k < 3:
            i = b.find(n, pos)
            if i < 0:
                break
            chunk = b[max(0, i - ctx):i + ctx]
            if enc == 'utf16':
                s = re.findall(r'[\x20-\x7e\u0400-\u04ff]{3,}', chunk.decode('utf-16le', 'ignore'))
            else:
                s = [x.decode('cp1251', 'replace') for x in re.findall(rb'[\x20-\x7e\xc0-\xff]{3,}', chunk)]
            print('== %s [%s @%d]\n%s' % (os.path.basename(f), enc, i, ' | '.join(s)))
            pos = i + len(n)
            k += 1
