"""Capturile rapoartelor (act\\img\\rep_NNN.jpg) în care zona de lucru a clientului a rămas goală (gri): comanda a întors OK,
dar nu s-a deschis nicio fereastră. Scrie ..\\work\\rep_blank.txt (numerele) și arată lista.   python rep_blank.py"""
import os
import sys

from PIL import Image

sys.stdout.reconfigure(encoding='utf-8', errors='replace')
img = os.path.join('..', 'act', 'img')
rows = {}
for l in open(os.path.join('..', 'work', 'rep_try.tsv'), encoding='utf-8'):
    r = l.rstrip('\n').split('\t')
    if len(r) >= 4:
        rows[int(r[0])] = r
blank = []
for n, r in sorted(rows.items()):
    p = os.path.join(img, 'rep_%03d.jpg' % n)
    if r[3] != 'OK' or not os.path.exists(p):
        continue
    im = Image.open(p).convert('RGB').crop((20, 100, 1340, 690)).resize((132, 59))
    px = list(im.getdata())
    grey = sum(1 for a, b, c in px if abs(a - 171) < 8 and abs(b - 171) < 8 and abs(c - 171) < 8) / len(px)
    if grey > 0.9:
        blank.append(n)
        print('%3d | %s | %s' % (n, r[1][:45], r[2][:60]))
open(os.path.join('..', 'work', 'rep_blank.txt'), 'w').write('\n'.join(str(n) for n in blank))
print('goale: %d din %d OK' % (len(blank), sum(1 for r in rows.values() if r[3] == 'OK')))
