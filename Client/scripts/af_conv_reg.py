"""Registrul de conversie a mijloacelor fixe CLIENT la data de trecere (implicit 31.12.2025), numai citire.

Sursa soldurilor: jurnalul înregistrărilor TMDB_CM, planul de conturi 1 (DTNRCM = 1): valoarea de intrare — conturile 123x,
uzura acumulată — 124x, pe obiect (DTSC). Fișa: TMS_AFX. Rezultat: act\\MF_CONVERSIE_<data>.xlsx (sumar, obiecte, probleme).
Fără persoane responsabile (date personale).
"""
import os as _kos, sys as _ksys  # noqa: E401
_ksys.path.insert(0, _kos.path.dirname(_kos.path.abspath(__file__)))
import kitcfg  # noqa: E402,F401
import datetime
import sys

from openpyxl import Workbook
from openpyxl.styles import Alignment, Font, PatternFill
from openpyxl.utils import get_column_letter

sys.path.insert(0, kitcfg.P('project_root', r'Client\scripts'))
import hdb  # noqa: E402

sys.stdout.reconfigure(encoding='utf-8', errors='replace')
D = datetime.date(2025, 12, 31) if len(sys.argv) < 2 else datetime.date.fromisoformat(sys.argv[1])
OUT = kitcfg.P('project_root', r'Client\act\MF_CONVERSIE_%s.xlsx') % D.strftime('%d%m%Y')

con = hdb.dev()
c = con.cursor()
# soldurile pe cont și obiect
c.execute("select dt, dtsc, round(sum(suma), 2) from tmdb_cm where dtnrcm = 1 and dt between 1230 and 1249 and data <= :d group by dt, dtsc having abs(sum(suma)) > 0.005", d=D)
val, uz = {}, {}
for dt, sc, s in c:
    (val if dt < 1240 else uz).setdefault(sc, {})[dt] = s
c.execute("select cod, dataincexpl, normauzurii, valoareradelichid, cont_afx, cont_uzur, cod_catalog, gr5, term from tms_afx")
card = {r[0]: r[1:] for r in c}
codes = sorted(set(val) | set(uz), key=lambda x: (x is None, x))
names = {}
lst = [x for x in codes if x is not None]
for i in range(0, len(lst), 500):
    part = lst[i:i + 500]
    c.execute("select cod, denumirea from tms_univers where cod in (%s)" % ','.join(str(int(x)) for x in part))
    names.update(dict(c.fetchall()))
# mișcările de după data de trecere (se vor reface în modulul nou)
c.execute("select dtsc, count(*) from tmdb_cm where dtnrcm = 1 and dt between 1230 and 1239 and data > :d and suma > 0 group by dtsc", d=D)
later = dict(c.fetchall())
c.execute("select d.sysfid, count(*) from tmdb_docs d where d.sysfid between 5100 and 5199 and d.datamanual > :d group by d.sysfid order by 1", d=D)
docs_after = c.fetchall()
con.rollback()

rows, prob = [], []
for sc in codes:
    v, u = val.get(sc, {}), uz.get(sc, {})
    sv, su = round(sum(v.values()), 2), round(-sum(u.values()), 2)
    k = card.get(sc)
    why = []
    if k is None:
        why.append('fără fișă TMS_AFX')
    if len(v) > 1:
        why.append('valoare pe mai multe conturi')
    if sv <= 0 and su != 0:
        why.append('uzură fără valoare')
    if su > sv + 0.005 and sv > 0:
        why.append('uzura depășește valoarea')
    if su < -0.005:
        why.append('uzură cu semn invers')
    if k is not None and sv > 0 and not k[1] and not k[7]:
        why.append('fără normă / termen')
    r = [sc, names.get(sc, ''), '/'.join(str(x) for x in sorted(v)), sv, '/'.join(str(x) for x in sorted(u)), su, round(sv - su, 2),
         k[0].date() if k and k[0] else None, k[1] if k else None, k[7] if k else None, k[4] if k else None, k[5] if k else None, k[6] if k else None,
         later.get(sc, 0), '; '.join(why)]
    rows.append(r)
    if why:
        prob.append(r)

wb = Workbook()
ws = wb.active
ws.title = 'Sumar'
hf, fill = Font(bold=True), PatternFill('solid', fgColor='E8E4DA')
ws.append(['Registrul de conversie a mijloacelor fixe — CLIENT (copia de test), la %s' % D.strftime('%d.%m.%Y')])
ws['A1'].font = Font(bold=True, size=13)
ws.append(['Sursa: jurnalul înregistrărilor, planul de conturi 1; valoarea — 123x, uzura acumulată — 124x. Proiect, de confirmat de contabilul-șef.'])
ws.append([])
ws.append(['Cont', 'Obiecte', 'Sold'])
for cell in ws[4]:
    cell.font, cell.fill = hf, fill
acc = {}
for d in (val, uz):
    for sc, m in d.items():
        for a, s in m.items():
            x = acc.setdefault(a, [0, 0.0])
            x[0] += 1
            x[1] += s
for a in sorted(acc):
    ws.append([a, acc[a][0], round(acc[a][1], 2)])
ws.append([])
tv, tu = sum(r[3] for r in rows), sum(r[5] for r in rows)
for lab, v in (('Obiecte cu sold', len(rows)), ('Valoare de intrare, total', round(tv, 2)), ('Uzură acumulată, total', round(tu, 2)),
               ('Valoare contabilă, total', round(tv - tu, 2)), ('Obiecte cu observații', len(prob)),
               ('din care fără fișă TMS_AFX', sum(1 for r in prob if 'fără fișă' in r[-1])),
               ('valoarea obiectelor fără fișă', round(sum(r[3] for r in prob if 'fără fișă' in r[-1]), 2)),
               ('Documente de mijloace fixe după data de trecere (tip: nr.)', ', '.join('%s: %s' % x for x in docs_after))):
    ws.append([lab, v])
ws.column_dimensions['A'].width, ws.column_dimensions['B'].width, ws.column_dimensions['C'].width = 58, 22, 18
head = ['Cod', 'Denumirea', 'Cont valoare', 'Valoare de intrare', 'Cont uzură', 'Uzură acumulată', 'Valoare contabilă', 'Data intrării în exploatare',
        'Norma uzurii', 'Termen', 'Cont uzură (cheltuieli)', 'Cod catalog', 'Grupa fiscală', 'Intrări după data de trecere', 'Observații']
for title, data in (('Obiecte', rows), ('Probleme', prob)):
    w = wb.create_sheet(title)
    w.append(head)
    for cell in w[1]:
        cell.font, cell.fill, cell.alignment = hf, fill, Alignment(wrap_text=True, vertical='top')
    for r in data:
        w.append(r)
    for i, wd in enumerate((9, 46, 12, 16, 11, 16, 16, 14, 9, 8, 12, 14, 9, 11, 44), 1):
        w.column_dimensions[get_column_letter(i)].width = wd
    for row in w.iter_rows(min_row=2, min_col=4, max_col=7):
        for cell in row:
            cell.number_format = '#,##0.00'
    w.freeze_panes = 'C2'
    w.auto_filter.ref = w.dimensions
wb.save(OUT)

print('obiecte:', len(rows), 'valoare:', round(tv, 2), 'uzură:', round(tu, 2), 'observații:', len(prob))
kinds = {}
for r in prob:
    for k in r[-1].split('; '):
        x = kinds.setdefault(k, [0, 0.0, 0.0])
        x[0] += 1
        x[1] += r[3]
        x[2] += r[5]
for k, (n, s, u) in sorted(kinds.items(), key=lambda x: -x[1][0]):
    print('   %-32s %4d  valoare %14.2f  uzură %14.2f' % (k, n, s, u))
nc = [r for r in prob if 'fără fișă' in r[-1]]
by = {}
for r in nc:
    x = by.setdefault(r[2], [0, 0.0])
    x[0] += 1
    x[1] += r[3]
print('fără fișă pe conturi:', {k: (v[0], round(v[1], 2)) for k, v in by.items()})
for r in sorted(nc, key=lambda r: -r[3])[:8]:
    print('     ', r[0], r[1][:44], r[2], r[3], r[5])
print('documente după data de trecere:', docs_after)
print(OUT)
