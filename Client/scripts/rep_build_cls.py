"""Clasifică capturile de după «Построить» (act\\img\\rb_NNN.jpg): «rezultat» (fereastra raportului cu panglica File / Print),
«parametri» (a rămas forma de parametri) sau «altceva» (dialog, altă fereastră) — prin comparare cu două capturi de referință.
Scrie ..\\work\\rep_build_cls.tsv (nr, clasă, alb%) — alb% = cât din foaia raportului este goală.   python rep_build_cls.py"""
import os
import sys
from collections import Counter

from PIL import Image, ImageChops, ImageStat

sys.stdout.reconfigure(encoding='utf-8', errors='replace')
IMG = os.path.join('..', 'act', 'img')
BOX = (8, 86, 460, 176)           # panglica raportului / începutul arborelui de rapoarte


def crop(name):
    return Image.open(os.path.join(IMG, name)).convert('L').crop(BOX)


ref_res, ref_par = crop('rb_003.jpg'), crop('rb_003_p.jpg')
out = []
for f in sorted(os.listdir(IMG)):
    if not (f.startswith('rb_') and f.endswith('.jpg') and '_p' not in f):
        continue
    c = crop(f)
    d1 = ImageStat.Stat(ImageChops.difference(c, ref_res)).mean[0]
    d2 = ImageStat.Stat(ImageChops.difference(c, ref_par)).mean[0]
    cls = 'rezultat' if d1 < 6 else ('parametri' if d2 < d1 and d2 < 25 else 'altceva')
    sheet = Image.open(os.path.join(IMG, f)).convert('L').crop((10, 185, 1350, 640))
    white = sum(1 for p in sheet.resize((134, 46)).getdata() if p > 245) / (134 * 46)
    out.append((int(f[3:6]), cls, d1, d2, white))
print(dict(Counter(o[1] for o in out)))
with open(os.path.join('..', 'work', 'rep_build_cls.tsv'), 'w', encoding='utf-8') as fh:
    for n, cls, d1, d2, w in out:
        fh.write('%d\t%s\t%.0f\n' % (n, cls, w * 100))
        if cls != 'rezultat':
            print(n, cls, '%.1f %.1f' % (d1, d2))
