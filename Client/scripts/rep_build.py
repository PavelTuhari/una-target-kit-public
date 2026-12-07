# -*- coding: utf-8 -*-
"""Construiește un raport în clientul UNA v6 pe luna de probă: report:<secțiune> → perioada 01.12.2026–31.12.2026 →
«Построить» → captură act\\img\\<nume>.jpg. Numai vizualizare.

    python rep_build.py <nr din rep_try.tsv> <nume captură> [așteptare, s] [--noperiod] [--dump]

Perioada: câmpurile de dată ale clientului au mască; se selectează tot (Ctrl+A) și se tastează numai cifrele."""
import ctypes
import os
import sys
import time

import doc_try
import drv
import una6

sys.stdout.reconfigure(encoding='utf-8', errors='replace')
u = ctypes.windll.user32


def ctrl_a():
    u.keybd_event(0x11, 0, 0, 0)
    u.keybd_event(0x41, 0, 0, 0)
    u.keybd_event(0x41, 0, 2, 0)
    u.keybd_event(0x11, 0, 2, 0)
    time.sleep(0.2)


XLS_DIR = os.path.join(una6.ROOT, 'work', 'rep_xls')
REF = os.path.join(una6.ROOT, 'act', 'img', 'ref_result_ro.jpg')


def is_result(img):
    """Fereastra rezultatului (panglica File / Print / Sheet) — comparată cu captura de referință."""
    from PIL import Image, ImageChops, ImageStat
    box = (8, 86, 460, 176)
    a = Image.open(img).convert('L').crop(box)
    b = Image.open(REF).convert('L').crop(box)
    return ImageStat.Stat(ImageChops.difference(a, b)).mean[0] < 8


def save_xlsx(fname):
    """«Salveaza» → tipul «Excel (*.xlsx)» → calea completă → Enter. Formatul .xls din clientul v6 scrie un fișier gol."""
    os.makedirs(XLS_DIR, exist_ok=True)
    path = os.path.join(XLS_DIR, fname + '.xlsx')
    if os.path.exists(path):
        os.replace(path, path + '.old')
    drv.ui.click(105, 120)
    time.sleep(2)
    drv.ui.click(720, 510)                        # lista «Save as type»
    time.sleep(0.6)
    drv.ui.click(640, 542)                        # Excel (*.xlsx)
    time.sleep(0.5)
    drv.ui.click(720, 484)
    drv.ui.typ(path)
    time.sleep(0.4)
    drv.ui.key(0x0D)
    for _ in range(20):
        time.sleep(1)
        if os.path.exists(path) and os.path.getsize(path) > 0:
            return path
    return ''


def schema(name):
    """Alege schema salvată: butonul «…» de jos → fereastra «Схемы отчёта» → căutarea după nume → primul rând → «Открыть»."""
    drv.ui.click(940, 644)
    time.sleep(2)
    drv.ui.click(488, 204)
    drv.ui.typ(name.strip())
    time.sleep(1.5)
    drv.ui.click(480, 287)                        # primul rând după filtrare
    time.sleep(0.5)
    drv.ui.click(978, 590)                        # «Открыть»
    time.sleep(3)


def build(nr, name, wait=20, period=True, dump=False, mode='digits', sch=None, save=True):
    sec = next(l.split('\t')[1] for l in open(os.path.join(una6.ROOT, 'work', 'rep_try.tsv'), encoding='utf-8') if l.split('\t')[0] == str(nr))
    doc_try.ensure()
    before = len(doc_try.errlog())
    drv.run('closeall', 30, quiet=True)
    ok = drv.run('report:' + sec, 60, quiet=True)[0]
    drv.fit()
    if sch:
        schema(sch)
    if dump:
        print(drv.run('dump', 30, quiet=True)[1][-3000:])
    if period:
        # câmpul este un «date picker» pe segmente: clic pe zi, apoi cifrele segmentului și săgeata dreapta.
        # Întâi anul și luna (altfel ziua 31 nu încape în luna veche), apoi ziua.
        for x, (dd, mm, yy) in ((552, ('01', '12', '2026')), (656, ('31', '12', '2026'))):
            drv.ui.click(x, 121)
            time.sleep(0.4)
            drv.ui.key(0x27, 2)                   # → → : anul
            drv.ui.typ(yy)
            drv.ui.key(0x25)                      # ← : luna
            drv.ui.typ(mm)
            drv.ui.key(0x25)                      # ← : ziua
            drv.ui.typ(dd)
            time.sleep(0.4)
        drv.ui.click(505, 121)                    # scoate focusul din câmp: clic pe eticheta «Период» (la (1000,400) unele
                                                  # rapoarte au butonul «Select. cimpurilor», care deschide un dialog modal)
        drv.snap(name + '_p', 0.5, front=False)
    drv.ui.click(1270, 644)                       # «Построить»
    time.sleep(wait)
    drv.snap(name, 1, front=False)
    import dlg
    res = is_result(os.path.join(una6.ROOT, 'act', 'img', name + '.jpg'))
    xl = save_xlsx(name) if (save and res) else ''
    errs = [l.split('\t')[-1][:500] for l in doc_try.errlog()[before:] if 'ClientArchive' not in l and 'StartReport' not in l]
    errs += ['DIALOG «%s»: %s' % d for d in dlg.close()]       # un dialog rămas deschis ar acoperi rapoartele următoare
    for e in errs:
        print('   ERR ' + e)
    build.last = {'result': res, 'xlsx': xl}
    print('   rezultat=%s xlsx=%s' % (res, xl))
    return ok, errs


if __name__ == '__main__':
    a = [x for x in sys.argv[1:] if not x.startswith('--')]
    build(a[0], a[1], int(a[2]) if len(a) > 2 else 20, '--noperiod' not in sys.argv, '--dump' in sys.argv,
          'text' if '--text' in sys.argv else 'digits')
