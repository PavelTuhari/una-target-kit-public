# -*- coding: utf-8 -*-
"""Cartea Excel a rapoartelor testate (regula din AGENTS.md §6): foaia 1 — indexul, apoi câte o foaie pe raport, copiată
întreagă cu formatarea (import_1c\\tools\\xl_copy.py). Rapoartele salvate numai în PDF trec PDF → Word (pdf2docx) → tabelele
din Word → foaie Excel.

Intrarea: ..\\work\\rep_export.tsv — nr, raport, schema, perioada, starea, fișierul salvat (.xls / .xlsx / .pdf), captura.
    python rep_book.py      ->  ..\\act\\RAPOARTE_CLIENT.xlsx"""
import os
import sys

import openpyxl
from openpyxl.styles import Alignment, Font, PatternFill
from openpyxl.utils import get_column_letter

sys.stdout.reconfigure(encoding='utf-8', errors='replace')
HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
sys.path.insert(0, os.path.join(ROOT, '..', 'import_1c', 'tools'))
import xl_copy  # noqa: E402

TSV = os.path.join(ROOT, 'work', 'rep_export.tsv')
BOOK = os.path.join(ROOT, 'act', 'RAPOARTE_CLIENT.xlsx')
DOCX_DIR = os.path.join(ROOT, 'work', 'rep_docx')


def pdf_sheet(pdf, wb, name):
    """PDF → Word (pdf2docx) → tabelele și paragrafele din Word → foaie nouă."""
    from pdf2docx import Converter
    import docx
    os.makedirs(DOCX_DIR, exist_ok=True)
    dx = os.path.join(DOCX_DIR, os.path.splitext(os.path.basename(pdf))[0] + '.docx')
    cv = Converter(pdf)
    cv.convert(dx)
    cv.close()
    d = docx.Document(dx)
    ws = wb.create_sheet(name)
    r = 1
    for p in d.paragraphs:                       # titlul și textul din afara tabelelor
        if p.text.strip():
            ws.cell(r, 1, p.text.strip()).font = Font(bold=any(x.bold for x in p.runs))
            r += 1
    for t in d.tables:
        r += 1
        for row in t.rows:
            seen = set()
            for j, cell in enumerate(row.cells, 1):
                if id(cell._tc) in seen:         # celule unite: textul o singură dată
                    continue
                seen.add(id(cell._tc))
                v = cell.text.strip()
                try:
                    v = float(v.replace(' ', '').replace(' ', '').replace(',', '.')) if v and v.replace(' ', '').replace(',', '').replace('.', '').replace('-', '').isdigit() else v
                except ValueError:
                    pass
                ws.cell(r, j, v)
            r += 1
    for j in range(1, ws.max_column + 1):
        ws.column_dimensions[get_column_letter(j)].width = 16
    return 1


def main():
    rows = [l.rstrip('\n').split('\t') for l in open(TSV, encoding='utf-8') if l.strip()]
    py = os.path.join(ROOT, 'work', 'rep_export_py.tsv')            # varianta Python a rapoartelor cu macro (xlrep.py)
    if os.path.exists(py):
        rows += [l.rstrip('\n').split('\t') for l in open(py, encoding='utf-8') if l.strip()]
    wb = openpyxl.Workbook()
    idx = wb.active
    idx.title = 'Index'
    hdr = ['Nr.', 'Raportul / Отчёт', 'Schema / Схема', 'Perioada / Период', 'Starea / Состояние', 'Foaia / Лист', 'Fișierul / Файл']
    idx.append(['Cartea rapoartelor CLIENT (copia de test CLIENT@test, client UNA v6) / Сборник отчётов CLIENT'])
    idx['A1'].font = Font(bold=True, size=13)
    idx.append(['Ajutorul UNA / Справка UNA: https://xwiki.una.md/bin/view/UNA/Uniacc4_HelpGeneral'])
    idx.append([])
    idx.append(hdr)
    for c in idx[4]:
        c.font = Font(bold=True, color='FFFFFF')
        c.fill = PatternFill('solid', fgColor='1F4E78')
    for k, r in enumerate(rows, 1):
        nr, rep, sch, per, st, f = (r + [''] * 7)[:6]
        name = ('%02d %s' % (k, (sch or rep)))[:31]
        for ch in '[]:*?/\\':
            name = name.replace(ch, ' ')
        sheet = ''
        if f and os.path.exists(f):
            try:
                n = pdf_sheet(f, wb, name) if f.lower().endswith('.pdf') else xl_copy.copy_file(f, wb, name)
                sheet = name if n else ''
            except Exception as e:  # noqa: BLE001
                st = '%s; foaia nu s-a copiat: %s' % (st, str(e)[:80])
        idx.append([nr, rep, sch, per, st, sheet, os.path.basename(f)])
        if sheet:
            c = idx.cell(idx.max_row, 6)
            c.hyperlink = "#'%s'!A1" % sheet
            c.font = Font(color='0563C1', underline='single')
    for j, w in enumerate((6, 44, 36, 22, 30, 28, 30), 1):
        idx.column_dimensions[get_column_letter(j)].width = w
    for row in idx.iter_rows(min_row=5):
        for c in row:
            c.alignment = Alignment(vertical='top', wrap_text=True)
    idx.freeze_panes = 'A5'
    wb.save(BOOK)
    print('carte:', BOOK, 'foi:', len(wb.sheetnames))


if __name__ == '__main__':
    main()
