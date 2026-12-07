"""Șablonul de import al soldurilor inițiale ale mijloacelor fixe (CLIENT, data de trecere 31.12.2025) pentru contabilitate:
act\\MF_IMPORT_SABLON_31122025.xlsx — foile «Instructiune», «Contabil» (afx00, completată din sistem), «Fiscal» (afx40, de completat).
Coloanele galbene le completează contabilitatea; cele gri vin din sistem și nu se schimbă. Numai citire din bază.
"""
import os as _kos, sys as _ksys  # noqa: E401
_ksys.path.insert(0, _kos.path.dirname(_kos.path.abspath(__file__)))
import kitcfg  # noqa: E402,F401
import sys

from openpyxl import Workbook
from openpyxl.styles import Alignment, Font, PatternFill

sys.path.insert(0, kitcfg.P('project_root', r'Client\scripts'))
import af_conv  # noqa: E402
import chain  # noqa: E402
import hdb  # noqa: E402

sys.stdout.reconfigure(encoding='utf-8', errors='replace')
OUT = kitcfg.P('project_root', r'Client\act\MF_IMPORT_SABLON_31122025.xlsx')
con = hdb.dev()
c = chain.session(con)
rows, _ = af_conv.collect(c)
con.rollback()
GREY, YEL, B = PatternFill('solid', fgColor='E8E4DA'), PatternFill('solid', fgColor='FFF2B3'), Font(bold=True)
wb = Workbook()
s = wb.active
s.title = 'Instructiune'
TXT = [
    ('Șablon de import: soldurile inițiale ale mijloacelor fixe la 31.12.2025 (CLIENT)', 'Шаблон импорта: начальные остатки основных средств на 31.12.2025 (CLIENT)'),
    ('', ''),
    ('Foaia «Contabil» — documentul «afx00 Inregistrare sold». Este completată din sistem: câte un rând pe fiecare obiect cu sold pe 123x / 111x.',
     'Лист «Contabil» — документ «afx00 Inregistrare sold». Заполнен из системы: по строке на каждый объект с остатком на 123x / 111x.'),
    ('Coloanele gri (din sistem) nu se schimbă. În coloanele galbene se scrie valoarea corectă numai acolo unde ea diferă de cea din sistem; celula goală = «se păstrează valoarea din sistem».',
     'Серые колонки (из системы) не меняются. В жёлтых колонках пишется правильное значение только там, где оно отличается от системного; пустая ячейка = «оставить значение из системы».'),
    ('«Sursa parametrilor» = «propunere»: obiectul nu are fișă în modulul vechi; data, norma și contul de cheltuieli sunt propuse după practica firmei și trebuie confirmate sau corectate.',
     '«Sursa parametrilor» = «propunere»: у объекта нет карточки в старом модуле; дата, норма и счёт затрат предложены по практике предприятия, их нужно подтвердить или исправить.'),
    ('«Uzura acumulată corectă la 31.12.2025»: dacă diferă de cea din sistem, diferența trebuie întâi înregistrată în contabilitate (hotărârea contabilului-șef: prin ce cont și cu ce dată); '
     'importul nu schimbă soldurile conturilor 124x.',
     '«Uzura acumulată corectă la 31.12.2025»: если отличается от системной, разницу сначала нужно провести в учёте (решение главного бухгалтера: через какой счёт и какой датой); '
     'импорт не меняет остатки счетов 124x.'),
    ('Foaia «Fiscal» — documentul «afx40 Sold uzura in SF»: valoarea fiscală și uzura fiscală acumulată la 31.12.2025 pe fiecare obiect. Sistemul nu are aceste date; se completează toate coloanele galbene.',
     'Лист «Fiscal» — документ «afx40 Sold uzura in SF»: налоговая стоимость и накопленный налоговый износ на 31.12.2025 по каждому объекту. В системе этих данных нет; заполняются все жёлтые колонки.'),
    ('Rândurile nu se șterg și nu se sortează altfel; coloana «Cod» este cheia. Obiect nou (care lipsește din listă) — rând nou la sfârșit, fără cod, cu denumire și cont.',
     'Строки не удаляются и не пересортировываются; колонка «Cod» — ключ. Новый объект (которого нет в списке) — новая строка в конце, без кода, с названием и счётом.'),
    ('Formatul datelor: ZZ.LL.AAAA. Sume — cu două zecimale. Norma anuală — în procente (de ex. 20). Termenul — în luni.',
     'Формат дат: ДД.ММ.ГГГГ. Суммы — с двумя знаками. Годовая норма — в процентах (например, 20). Срок — в месяцах.'),
    ('Ajutor UNA: https://xwiki.una.md/bin/view/UNA/Uniacc4_HelpGeneral', 'Справка UNA: https://xwiki.una.md/bin/view/UNA/Uniacc4_HelpGeneral'),
]
for ro, ru in TXT:
    s.append([ro, ru])
s['A1'].font = s['B1'].font = Font(bold=True, size=13)
for col in 'AB':
    s.column_dimensions[col].width = 95
for r in s.iter_rows():
    for cell in r:
        cell.alignment = Alignment(wrap_text=True, vertical='top')


def sheet(title, head, data, nsys):
    w = wb.create_sheet(title)
    w.append([h[0] for h in head])
    w.append([h[1] for h in head])
    for i, h in enumerate(head, 1):
        for rr in (1, 2):
            cell = w.cell(rr, i)
            cell.font, cell.fill = B, (GREY if i <= nsys else YEL)
            cell.alignment = Alignment(wrap_text=True, vertical='top')
        w.column_dimensions[w.cell(1, i).column_letter].width = h[2]
    for r in data:
        w.append(r)
    for row in w.iter_rows(min_row=3, min_col=nsys + 1, max_col=len(head)):
        for cell in row:
            cell.fill = YEL
    w.freeze_panes = 'D3'
    return w


H1 = [('Cod', 'Код', 9), ('Nr. inventar', 'Инв. №', 12), ('Denumirea', 'Наименование', 44), ('Cont', 'Счёт', 7), ('Valoare de intrare (sistem)', 'Первонач. стоимость (система)', 16),
      ('Uzură acumulată (sistem)', 'Накопл. износ (система)', 15), ('Data intrării în exploatare (sistem / propusă)', 'Дата ввода (система / предложена)', 14),
      ('Norma anuală, % (sistem / propusă)', 'Годовая норма, % (система / предложена)', 12), ('Termen, luni', 'Срок, мес.', 9),
      ('Cont cheltuieli', 'Счёт затрат', 10), ('Secția (cod)', 'Отдел (код)', 9), ('Sursa parametrilor', 'Источник параметров', 13),
      ('Data intrării corectă', 'Правильная дата ввода', 14), ('Termen corect, luni', 'Правильный срок, мес.', 12),
      ('Uzura acumulată corectă la 31.12.2025', 'Правильный накопл. износ на 31.12.2025', 17), ('Cont cheltuieli corect', 'Правильный счёт затрат', 12),
      ('Cod catalog HG 338/2003', 'Код каталога ПП 338/2003', 15), ('Observații', 'Примечания', 30)]
d1 = []
for o in rows:
    n = o['NORMAUZURII']
    d1.append([o['cod'], o['inv'], o['den'], o['cont'], o['val'], o['uz'], o['DATAINCEXPL'].date() if o['DATAINCEXPL'] else None,
               round(n * 100, 2) if n else None, round(12 / n) if n else None, o['CONT_UZUR'], o['dep'], o['src']])
w1 = sheet('Contabil', H1, d1, 12)
n = len(d1) + 2
w1.append([None, None, 'TOTAL', None, '=SUM(E3:E%d)' % n, '=SUM(F3:F%d)' % n])
H2 = [('Cod', 'Код', 9), ('Nr. inventar', 'Инв. №', 12), ('Denumirea', 'Наименование', 44), ('Cont', 'Счёт', 7), ('Valoare de intrare contabilă (sistem)', 'Бух. стоимость (система)', 16),
      ('Data intrării în exploatare (sistem / propusă)', 'Дата ввода (система / предложена)', 14),
      ('Categoria de proprietate (I–V) sau cod catalog', 'Категория собственности (I–V) или код каталога', 16),
      ('Valoarea fiscală (baza valorică) la 31.12.2025', 'Налоговая стоимость (стоимостной базис) на 31.12.2025', 18),
      ('Uzura fiscală acumulată la 31.12.2025', 'Накопл. налоговый износ на 31.12.2025', 17),
      ('Durata de funcționare fiscală, ani', 'Налоговый срок службы, лет', 13), ('Metoda (liniară / alta)', 'Метод (линейный / другой)', 13),
      ('Nu se include în scopuri fiscale (da)', 'Не включается в налоговых целях (да)', 14), ('Observații', 'Примечания', 30)]
d2 = [[o['cod'], o['inv'], o['den'], o['cont'], o['val'], o['DATAINCEXPL'].date() if o['DATAINCEXPL'] else None] for o in rows]
w2 = sheet('Fiscal', H2, d2, 6)
w2.append([None, None, 'TOTAL', None, '=SUM(E3:E%d)' % n, None, None, '=SUM(H3:H%d)' % n, '=SUM(I3:I%d)' % n])
wb.save(OUT)
print(OUT, len(d1), 'obiecte; valoare', round(sum(r[4] for r in d1), 2), 'uzură', round(sum(r[5] for r in d1), 2),
      '| uzură zero:', sum(1 for r in d1 if not r[5]), 'valoarea lor', round(sum(r[4] for r in d1 if not r[5]), 2))
