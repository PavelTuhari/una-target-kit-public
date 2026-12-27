# -*- coding: utf-8 -*-
r"""Documentația schemelor salvate în configurația CLIENT@test (pentru pachetul una_upd D19):
  - fiecare raport cu scheme salvate primește proprietatea «DocScheme» (grupul «Documentatie», memo): lista schemelor —
    numele, cine / când, ce arată — vizibilă în configurator la proprietățile nodului;
  - nodul 754 (raportul universal), pentru fiecare exemplu: A$LOB tip 20 «md:univ/<schema>.md» (descrierea RO / RU / EN) și
    A$LOB tip 21 «doc:<schema>/schema.jpg» (schema aleasă în client), «…/raport.png» (prima pagină), «…/raport.xlsx», «…/raport.pdf».
Se citesc: work\univ\examples.json, act\img\uns_NN_s.jpg, act\img\unp_NN.png, act\univ\pdf\NN.pdf, act\EXEMPLE_RAPORT_UNIVERSAL.xlsx.

    python univ_cfgdocs.py split      # câte un .xlsx pe exemplu (act\univ\xlsx\NN.xlsx), copiat din cartea comună cu formatarea
    python univ_cfgdocs.py rows       # -> work\univ\cfg_rows.json (rândurile A$ADP / A$LOB pentru pachet)
"""
import base64
import datetime as dt
import json
import os
import sys

import hdb

sys.stdout.reconfigure(encoding='utf-8', errors='replace')
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
ACT = os.path.join(ROOT, 'act')
WORK = os.path.join(ROOT, 'work', 'univ')
MODN = {'achizitii': ('Achiziții', 'Закупки', 'Purchases'), 'vanzari': ('Vânzări', 'Продажи', 'Sales'),
        'stocuri': ('Stocuri', 'Запасы', 'Inventory'), 'casa': ('Casa', 'Касса', 'Cash desk'), 'banca': ('Banca', 'Банк', 'Bank'),
        'active': ('Mijloace fixe', 'Основные средства', 'Fixed assets'), 'tva': ('TVA', 'НДС', 'VAT'),
        'alte': ('Alte operații', 'Прочие операции', 'Other operations'), 'salarii': ('Salarii', 'Зарплата', 'Payroll')}


def split():
    import openpyxl
    ex = json.load(open(os.path.join(WORK, 'examples.json'), encoding='utf-8'))
    os.makedirs(os.path.join(ACT, 'univ', 'xlsx'), exist_ok=True)
    src = os.path.join(ACT, 'EXEMPLE_RAPORT_UNIVERSAL.xlsx')
    for e in ex:
        wb = openpyxl.load_workbook(src)
        for ws in list(wb.worksheets):
            if ws.title != e['sheet']:
                wb.remove(ws)
        wb.worksheets[0].title = e['sheet']
        wb.save(os.path.join(ACT, 'univ', 'xlsx', '%s.xlsx' % e['sheet']))
    print('xlsx: %d' % len(ex))


def md(e):
    o = ['# %s' % e['name'], '', 'Raport universal · nodul 754 «01.Универсальный отчет» · planul de conturi 1', '']
    for i, (lg, h) in enumerate((('ro', '## RO'), ('ru', '## RU'), ('en', '## EN'))):
        lab = {'ro': ('Modulul', 'Perioada exemplului', 'Conturi', 'Ce arată', 'Rânduri', 'Fișiere'),
               'ru': ('Модуль', 'Период примера', 'Счета', 'Что показывает', 'Строк', 'Файлы'),
               'en': ('Module', 'Example period', 'Accounts', 'What it shows', 'Rows', 'Files')}[lg]
        o += [h, '', '- %s: %s' % (lab[0], MODN.get(e['mod'], (e['mod'],) * 3)[i]), '- %s: %s' % (lab[1], e['per']),
              '- %s: %s' % (lab[2], e['cont']), '- %s: %s' % (lab[3], e['desc'][lg]), '- %s: %d' % (lab[4], e['rows']),
              '- %s: schema.jpg, raport.png, raport.xlsx, raport.pdf' % lab[5], '']
    return '\n'.join(o)


def rows():
    ex = json.load(open(os.path.join(WORK, 'examples.json'), encoding='utf-8'))
    now = dt.datetime.now().replace(microsecond=0).isoformat(sep=' ')
    enc = lambda b: {'$b': base64.b64encode(b).decode()}
    lob = []
    for e in ex:
        n = e['name']
        lob.append([754, 0, 20, 'md:univ/%s.md' % n, enc(md(e).encode('utf-8')), {'$d': now}])
        for kind, fn in (('schema.jpg', os.path.join(ACT, 'img', 'uns_%s_s.jpg' % e['sheet'])), ('raport.png', os.path.join(ACT, e['png'])),
                         ('raport.xlsx', os.path.join(ACT, 'univ', 'xlsx', '%s.xlsx' % e['sheet'])), ('raport.pdf', os.path.join(ACT, e['pdf']))):
            if os.path.exists(fn):
                lob.append([754, 0, 21, 'doc:%s/%s' % (n, kind), enc(open(fn, 'rb').read()), {'$d': now}])
    # proprietatea «DocScheme» pe fiecare raport cu scheme salvate
    c = hdb.dev().cursor()
    c.execute("select l.obj_id, l.lob_name, l.user_id, to_char(l.time_stamp, 'YYYY-MM-DD') from a$lob l join a$adm a on a.obj_id = l.obj_id "
              "where l.lob_type = 5 and a.obj_type = 3 order by l.obj_id, l.time_stamp desc")
    by = {}
    for oid, n, u, ts in c:
        by.setdefault(oid, []).append((n, u, ts))
    exd = {e['name']: e for e in ex}
    adp = []
    for oid, lst in by.items():
        lines = ['Schemele salvate ale raportului (%d) · Сохранённые схемы отчёта · Saved schemas' % len(lst), '']
        for n, u, ts in lst:
            e = exd.get(n) if oid == 754 else None
            who = 'comună' if u == 0 else 'utilizator %s' % u
            line = '- %s  [%s, %s]' % (n, who, ts)
            if e:
                line += ' — %s / %s (exemplu: %s, foaia %s din EXEMPLE_RAPORT_UNIVERSAL.xlsx; fișierele în A$LOB tip 21 «doc:%s/…»)' % (
                    e['desc']['ro'], MODN.get(e['mod'], (e['mod'],))[0], e['per'], e['sheet'], n)
            lines.append(line)
        adp.append([oid, 'DocScheme', 'Documentatie', 'M', '\n'.join(lines), 'Lista schemelor salvate (documentație, una_upd)'])
    json.dump({'lob': lob, 'adp': adp}, open(os.path.join(WORK, 'cfg_rows.json'), 'w', encoding='utf-8'))
    print('A$LOB: %d, A$ADP: %d noduri' % (len(lob), len(adp)))


if __name__ == '__main__':
    {'split': split, 'rows': rows}[sys.argv[1]]()
