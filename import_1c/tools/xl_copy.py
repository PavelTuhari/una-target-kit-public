"""Перенос листа выгрузки в общую книгу ЦЕЛИКОМ, с оформлением: значения, шрифты, заливка, рамки, выравнивание,
формат чисел, объединённые ячейки, ширины столбцов, высоты строк, скрытые строки/столбцы, закрепление областей.
Excel на стенде не активирован (режим только просмотра — сохранять книги через него нельзя), LibreOffice нет,
поэтому копия делается так: .xls (FormulaOne) — xlrd с formatting_info, .xlsx (FastReport) — openpyxl.
Формулы переносятся значениями (кэш результата в файле), картинки и диаграммы не переносятся.
"""
import copy
import datetime

import openpyxl
import xlrd
from openpyxl.styles import Alignment, Border, Font, PatternFill, Side
from openpyxl.utils import get_column_letter

_LINE = {0: None, 1: 'thin', 2: 'medium', 3: 'dashed', 4: 'dotted', 5: 'thick', 6: 'double', 7: 'hair',
         8: 'mediumDashed', 9: 'dashDot', 10: 'mediumDashDot', 11: 'dashDotDot', 12: 'mediumDashDotDot', 13: 'slantDashDot'}
_HOR = {0: 'general', 1: 'left', 2: 'center', 3: 'right', 4: 'fill', 5: 'justify', 6: 'centerContinuous', 7: 'distributed'}
_VER = {0: 'top', 1: 'center', 2: 'bottom', 3: 'justify', 4: 'distributed'}
_UND = {0: None, 1: 'single', 2: 'double', 0x21: 'singleAccounting', 0x22: 'doubleAccounting'}


def _rgb(book, idx):
    c = book.colour_map.get(idx)
    return 'FF%02X%02X%02X' % c if c else None


def _xls_styles(book, xf_index, cache):
    st = cache.get(xf_index)
    if st:
        return st
    xf = book.xf_list[xf_index]
    f = book.font_list[xf.font_index]
    col = _rgb(book, f.colour_index)
    font = Font(name=f.name, size=f.height / 20.0, bold=bool(f.bold), italic=bool(f.italic),
                underline=_UND.get(f.underline_type), strike=bool(f.struck_out), color=col,
                vertAlign={1: 'superscript', 2: 'subscript'}.get(f.escapement))
    b = xf.border

    def side(style, cidx):
        s = _LINE.get(style)
        return Side(style=s, color=_rgb(book, cidx)) if s else Side()
    border = Border(left=side(b.left_line_style, b.left_colour_index), right=side(b.right_line_style, b.right_colour_index),
                    top=side(b.top_line_style, b.top_colour_index), bottom=side(b.bottom_line_style, b.bottom_colour_index))
    bg = xf.background
    fill = PatternFill()
    if bg.fill_pattern == 1:
        c = _rgb(book, bg.pattern_colour_index)
        if c:
            fill = PatternFill('solid', fgColor=c)
    elif bg.fill_pattern > 1:
        c1, c2 = _rgb(book, bg.pattern_colour_index), _rgb(book, bg.background_colour_index)
        if c1 or c2:
            fill = PatternFill('gray125' if bg.fill_pattern == 17 else 'solid', fgColor=c1 or c2, bgColor=c2 or c1)
    a = xf.alignment
    rot = a.rotation if a.rotation <= 180 else 255
    align = Alignment(horizontal=_HOR.get(a.hor_align, 'general'), vertical=_VER.get(a.vert_align, 'bottom'),
                      wrap_text=bool(a.text_wrapped), text_rotation=rot, indent=a.indent_level, shrink_to_fit=bool(a.shrink_to_fit))
    fmt = book.format_map.get(xf.format_key)
    st = (font, border, fill, align, fmt.format_str if fmt else 'General')
    cache[xf_index] = st
    return st


def copy_xls(path, wb, names):
    """Все листы .xls -> новые листы wb с именами names(i). Возвращает число скопированных листов."""
    book = xlrd.open_workbook(path, formatting_info=True, logfile=open('nul', 'w'))
    cache = {}
    n = 0
    for si in range(book.nsheets):
        sh = book.sheet_by_index(si)
        if sh.nrows == 0 and si > 0:
            continue
        ws = wb.create_sheet(names(n))
        n += 1
        for r in range(sh.nrows):
            for c in range(sh.row_len(r)):
                t = sh.cell_type(r, c)
                xi = sh.cell_xf_index(r, c)
                if t == xlrd.XL_CELL_EMPTY:
                    continue
                cell = ws.cell(row=r + 1, column=c + 1)
                v = sh.cell_value(r, c)
                if t == xlrd.XL_CELL_TEXT:
                    cell.value = v
                elif t == xlrd.XL_CELL_NUMBER:
                    cell.value = v
                elif t == xlrd.XL_CELL_DATE:
                    try:
                        cell.value = xlrd.xldate_as_datetime(v, book.datemode)
                    except Exception:
                        cell.value = v
                elif t == xlrd.XL_CELL_BOOLEAN:
                    cell.value = bool(v)
                elif t == xlrd.XL_CELL_ERROR:
                    cell.value = xlrd.error_text_from_code.get(v, '#ERR')
                font, border, fill, align, fmt = _xls_styles(book, xi, cache)
                cell.font, cell.border, cell.fill, cell.alignment, cell.number_format = font, border, fill, align, fmt
        for (rlo, rhi, clo, chi) in sh.merged_cells:
            if rhi - rlo > 1 or chi - clo > 1:
                ws.merge_cells(start_row=rlo + 1, end_row=rhi, start_column=clo + 1, end_column=chi)
        defw = (sh.standardwidth or (sh.defcolwidth or 8) * 256) / 256.0
        maxc = max(sh.ncols, max(sh.colinfo_map) + 1 if sh.colinfo_map else 0)
        for c in range(maxc):
            ci = sh.colinfo_map.get(c)
            d = ws.column_dimensions[get_column_letter(c + 1)]
            d.width = (ci.width / 256.0) if ci else defw
            if ci and ci.hidden:
                d.hidden = True
        for r, ri in sh.rowinfo_map.items():
            d = ws.row_dimensions[r + 1]
            if ri.height and not ri.has_default_height:
                d.height = ri.height / 20.0
            if ri.hidden:
                d.hidden = True
        if sh.panes_are_frozen and (sh.horz_split_pos or sh.vert_split_pos):
            ws.freeze_panes = ws.cell(row=sh.horz_split_pos + 1, column=sh.vert_split_pos + 1)
        ws.sheet_view.showGridLines = bool(sh.show_grid_lines)
    return n


def copy_xlsx(path, wb, names):
    src = openpyxl.load_workbook(path)
    n = 0
    for s in src.worksheets:
        ws = wb.create_sheet(names(n))
        n += 1
        for row in s.iter_rows():
            for c in row:
                if c.value is None and not c.has_style:
                    continue
                d = ws.cell(row=c.row, column=c.column, value=c.value)
                if c.has_style:
                    d.font, d.border, d.fill = copy.copy(c.font), copy.copy(c.border), copy.copy(c.fill)
                    d.number_format, d.alignment, d.protection = c.number_format, copy.copy(c.alignment), copy.copy(c.protection)
        for m in s.merged_cells.ranges:
            ws.merge_cells(str(m))
        for k, dim in s.column_dimensions.items():
            ws.column_dimensions[k].width = dim.width
            ws.column_dimensions[k].hidden = dim.hidden
        for k, dim in s.row_dimensions.items():
            if dim.height:
                ws.row_dimensions[k].height = dim.height
            ws.row_dimensions[k].hidden = dim.hidden
        ws.freeze_panes = s.freeze_panes
        ws.sheet_view.showGridLines = s.sheet_view.showGridLines
        ws.sheet_format = copy.copy(s.sheet_format)
        ws.page_setup.orientation = s.page_setup.orientation
    return n


def copy_file(path, wb, base):
    """Скопировать все листы файла; первый лист получает имя base, следующие — base p2, p3..."""
    def names(i):
        return base if i == 0 else (base[:27] + ' p%d' % (i + 1))
    if path.lower().endswith('.xls'):
        return copy_xls(path, wb, names)
    return copy_xlsx(path, wb, names)


if __name__ == '__main__':      # проба: python tools/xl_copy.py <файл> <выход.xlsx>
    import sys
    w = openpyxl.Workbook()
    w.remove(w.active)
    print('листов:', copy_file(sys.argv[1], w, 'test'))
    w.save(sys.argv[2])
    _ = datetime
