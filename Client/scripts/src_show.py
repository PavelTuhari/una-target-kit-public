"""Arată din copie sursa unui subprogram de pachet (de la «procedure|function <nume>» N rânduri) sau rândurile care conțin un text.
    python src_show.py SL_OTHER fill_sf_patron_2015 [rânduri]"""
import sys

import hdb

sys.stdout.reconfigure(encoding='utf-8', errors='replace')
pkg, name = sys.argv[1].upper(), sys.argv[2].lower()
n = int(sys.argv[3]) if len(sys.argv) > 3 else 120
c = hdb.dev().cursor()
c.execute("select line, text from user_source where name = :p and type = 'PACKAGE BODY' order by line", p=pkg)
rows = c.fetchall()
if '-' in name and name.replace('-', '').isdigit():        # interval de rânduri: 330-400
    a, b = (int(x) for x in name.split('-'))
    for l, t in rows:
        if a <= l <= b:
            print(l, t.rstrip())
    sys.exit(0)
start = next((l for l, t in rows if name in (t or '').lower() and ('procedure' in t.lower() or 'function' in t.lower())), None)
if start is None:
    for l, t in rows:
        if name in (t or '').lower():
            print(l, t.rstrip())
else:
    for l, t in rows:
        if start <= l < start + n:
            print(l, t.rstrip())
