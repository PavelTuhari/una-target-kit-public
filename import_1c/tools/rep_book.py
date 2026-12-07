r"""Сборник отчётов UNA в одном Excel: опись (кликабельная) + по листу на каждый отчёт.

Источник — папки прогонов самотеста (scenario-rep-univ.ini, scenario-rep-all-*.ini): журнал selftest.log (какое окно
открылось после построения, выгрузки, диалоги), выгрузки xls (FormulaOne) / pdf+xlsx (FastReport), снимки.
Выгрузка засчитывается, только если после построения открылось окно просмотра отчёта (иначе это книга другого окна).

    python tools/rep_book.py <папка прогона> [...]   ->  act\reports\ (файлы), act\UNA_REPORTS_1C.xlsx
"""
import glob
import io
import json
import os
import re
import shutil
import sys

import openpyxl
import xlrd
from openpyxl.styles import Alignment, Font, PatternFill
from openpyxl.utils import get_column_letter

sys.stdout.reconfigure(encoding='utf-8', errors='replace')
HERE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
OUTDIR = os.path.join(HERE, 'act', 'reports')
BOOK = os.path.join(HERE, 'act', 'UNA_REPORTS_1C.xlsx')
PREVIEW = ('TfrmPreviewF1', 'TfrxPreviewForm', 'TfrxDotMatrixPreview', 'TfrmPreview')
MAXROWS, MAXCOLS = 3000, 60


def read_log(path):
    raw = open(path, 'rb').read()
    out = []
    for bl in raw.split(b'\n'):
        try:
            s = bl.decode('utf-8')
            if '�' in s:
                raise UnicodeDecodeError('x', b'', 0, 1, 'x')
        except UnicodeDecodeError:
            s = bl.decode('cp1251', errors='replace')
        out.append(s.rstrip('\r'))
    return out


def parse_run(folder):
    """Блоки журнала по отчётам: ключ R### или U-... -> сведения."""
    res, cur = {}, None
    lines = read_log(os.path.join(folder, 'selftest.log'))
    for s in lines:
        m = re.search(r'=== ((?:R\d{3})|(?:U-[\w-]+))[ :]+(.*?) ===', s)
        if m:
            cur = {'key': m.group(1), 'title': m.group(2).strip(), 'state': '', 'exports': {}, 'dialogs': [],
                   'folder': folder, 'after_run': False}
            res[cur['key']] = cur
            continue
        if not cur:
            continue
        m = re.search(r'treesel: \[\d+\] (.*)$', s)
        if m and 'sel_ok' not in cur:      # узел, реально выбранный в дереве, должен совпасть с отчётом сценария
            cur['sel_ok'] = m.group(1).strip() == cur['title']
        if 'action,aRunReport' in s or re.search(r'step \d+: repstate,', s):
            cur['after_run'] = True
        m = re.search(r'state: (\w+) "(.*?)"', s)
        if m and cur['after_run'] and not cur['state']:
            cur['state'], cur['state_caption'] = m.group(1), m.group(2)
        m = re.search(r'export (xls|pdf|xlsx): OK -> (\S+)', s)
        if m:
            cur['exports'][m.group(1)] = m.group(2)
        m = re.search(r'unexpected dialog "(.*?)": (.*)', s)
        if m:
            cur['dialogs'].append('%s: %s' % (m.group(1), m.group(2)[:300]))
        m = re.search(r'^\S+\s+error: (?:INT-SWC00: )?(.*)', s)
        if m:
            cur['dialogs'].append(m.group(1).strip()[:300])
        m = re.search(r'native dialog \S+ "(.*?)"', s)
        if m:
            cur['dialogs'].append('окно Windows: %s' % m.group(1))
    for k, v in res.items():
        # PDF печатных форм FastReport, сохранённый кнопкой окна просмотра (tools/pdf_collect.ps1 кладёт <R###>.pdf)
        if not v['exports'].get('pdf') and os.path.exists(os.path.join(folder, '%s.pdf' % k)):
            v['exports']['pdf'] = '%s.pdf' % k
            # окна самого экспорта (параметры PDF и «Save As») — не ошибки отчёта
            v['dialogs'] = [x for x in v['dialogs'] if not x.startswith(('Export to PDF', 'окно Windows: Save As'))]
        v['shots'] =sorted(os.path.basename(p) for p in glob.glob(os.path.join(folder, '*-%s-*.jpg' % k)))
    return res


def sheet_rows(path):
    if path.lower().endswith('.xls'):
        wb = xlrd.open_workbook(path, logfile=open(os.devnull, 'w'))
        for sh in wb.sheets():
            if sh.nrows:
                return [[sh.cell_value(r, c) for c in range(min(sh.ncols, MAXCOLS))] for r in range(min(sh.nrows, MAXROWS))], sh.nrows
        return [], 0
    wb = openpyxl.load_workbook(path, read_only=True, data_only=True)
    ws = wb.worksheets[0]
    rows = []
    n = 0
    for r in ws.iter_rows(values_only=True):
        n += 1
        if n <= MAXROWS:
            rows.append(list(r[:MAXCOLS]))
    return rows, n


def nonempty(rows):
    return sum(1 for r in rows if any(v not in (None, '') for v in r))


RO = {'Опись': 'Inventar', '№': 'Nr.', 'Код': 'Cod', 'Раздел дерева отчётов': 'Secțiunea arborelui de rapoarte', 'Отчёт': 'Raport',
      'Движок': 'Motor', 'Результат': 'Rezultat', 'Строк': 'Rânduri', 'Лист': 'Foaie', 'Файлы': 'Fișiere', 'Снимки': 'Capturi',
      'Окно после построения': 'Fereastra după construire', 'Сообщения': 'Mesaje', 'лист': 'foaie', 'Итого:': 'Total:',
      'построен, выгружен': 'construit, exportat', 'построен, данных нет': 'construit, fără date', 'не построен': 'neconstruit',
      'не выполнялся': 'nelansat', 'пропущен': 'omis', 'NOT_RUN_': 'NOT_RUN_',
      'построен, без выгрузки': 'construit, fără export',
      'печатная форма FastReport: выгружена в pdf кнопкой окна просмотра':
      'formular de tipar FastReport: exportat în pdf cu butonul ferestrei de vizualizare',
      'печатная форма FastReport: окно просмотра «%s», результат на снимке':
      'formular de tipar FastReport: fereastra de vizualizare «%s», rezultatul pe captură',
      'Универсальные отчёты (CM — RG13, CMX)': 'Rapoarte universale (CM — RG13, CMX)',
      'окно просмотра не открылось (параметры отчёта или ошибка)': 'fereastra de vizualizare nu s-a deschis (parametrii raportului sau eroare)',
      'выгрузка XML для налоговой (диалог сохранения файла) — не запускался': 'export XML pentru fisc (dialog de salvare a fișierului) — nu s-a lansat',
      'клиент UNA падает при построении (Access violation в ntdll.dll, модуль окна отчётов unRMP, отчёт RP030); отчёт помечен NOT_RUN_ и исключён из прогона до исправления':
      'clientul UNA cade la construire (Access violation, modulul ferestrei de rapoarte unRMP, raportul RP030); raportul este marcat NOT_RUN_ și exclus din parcurgere până la corectare',
      'после построения активно окно %s «%s»': 'după construire este activă fereastra %s «%s»',
      'Сборник отчётов UNA на данных заказчика, импортированных из 1С (база TRAINING), период 01.09.2026–30.09.2026':
      'Culegerea rapoartelor UNA pe datele clientului importate din 1C (baza TRAINING), perioada 01.09.2026–30.09.2026',
      'Опись: щелчок по «лист» открывает отчёт; файлы и снимки — в папке reports рядом с книгой. Выгрузка засчитана, только если после построения открылось окно просмотра отчёта.':
      'Inventar: un clic pe «foaie» deschide raportul; fișierele și capturile — în dosarul reports de lângă registru. Exportul se ia în calcul doar dacă după construire s-a deschis fereastra de vizualizare a raportului.'}
LANG = 'ru'


def T(s):
    return RO.get(s, s) if LANG == 'ro' else s


def main():
    global LANG, OUTDIR, BOOK
    args = sys.argv[1:]
    if args[:1] == ['--lang']:
        LANG, args = args[1], args[2:]
    if LANG == 'ro':
        OUTDIR = os.path.join(HERE, 'act', 'reports_ro')
        BOOK = os.path.join(HERE, 'act', 'UNA_REPORTS_1C_RO.xlsx')
    folders = args
    tree = {('R%03d' % n['idx']): n for n in json.load(open(os.path.join(HERE, 'act', 'rep_tree.json'), encoding='utf-8'))}
    univ_titles = {}
    runs = {}
    def score(v):   # лучший результат отчёта из всех прогонов; при равенстве — более поздний прогон
        return (2 if v['state'] in PREVIEW and v['exports'] else 1 if v['state'] else 0)
    for f in folders:
        for k, v in parse_run(f).items():
            if v.get('sel_ok') is False:
                continue
            if k not in runs or score(v) >= score(runs[k]):
                runs[k] = v
    sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
    mrs = __import__('mk_rep_scenarios')
    nr = mrs.not_run()                              # узлы с префиксом NOT_RUN_ в базе
    rf = mrs.report_folders()                       # папки, которые сами являются отчётами
    os.makedirs(OUTDIR, exist_ok=True)
    keys = sorted(k for k in runs if k.startswith('U-')) + sorted(k for k in runs if k.startswith('R'))
    leaves = [k for k, n in tree.items() if not n['folder'] or n['caption'] in rf]
    wb = openpyxl.Workbook()
    toc = wb.active
    toc.title = T('Опись')
    head = ['№', 'Код', 'Раздел дерева отчётов', 'Отчёт', 'Движок', 'Результат', 'Строк', 'Лист', 'Файлы', 'Снимки',
            'Окно после построения', 'Сообщения']
    toc.append([T('Сборник отчётов UNA на данных заказчика, импортированных из 1С (база TRAINING), период 01.09.2026–30.09.2026')])
    toc.append([T('Опись: щелчок по «лист» открывает отчёт; файлы и снимки — в папке reports рядом с книгой. '
                  'Выгрузка засчитана, только если после построения открылось окно просмотра отчёта.')])
    head = [T(h) for h in head]
    toc.append(head)
    for c in range(1, len(head) + 1):
        toc.cell(row=3, column=c).font = Font(bold=True)
        toc.cell(row=3, column=c).fill = PatternFill('solid', fgColor='D8ECE9')
    stat = {}
    used = {T('Опись').lower()}
    manifest = []
    n = 0
    all_keys = keys + [k for k in sorted(leaves) if k not in runs]
    for k in all_keys:
        n += 1
        r = runs.get(k)
        node = tree.get(k, {})
        path = node.get('path', '')
        section = ' / '.join(path.split(' / ')[:-1]) if path else ('Универсальные отчёты (CM — RG13, CMX)' if k.startswith('U-') else '')
        title = node.get('caption') or (r['title'] if r else k)
        section = T(section)
        engine, result, nrows, sheetname, files, msg = '', '', '', '', [], ''
        if title in nr or title.startswith('NOT_RUN_'):
            title = title if title.startswith('NOT_RUN_') else 'NOT_RUN_' + title
            result = 'NOT_RUN_'
            msg = T('клиент UNA падает при построении (Access violation в ntdll.dll, модуль окна отчётов unRMP, отчёт RP030); '
                    'отчёт помечен NOT_RUN_ и исключён из прогона до исправления')
            r = None
        elif r is None:
            result = 'пропущен' if any(s in path for s in ('Pentru fisiere XML',)) else 'не выполнялся'
            msg = T('выгрузка XML для налоговой (диалог сохранения файла) — не запускался') if result == 'пропущен' else ''
        else:
            st = r['state']
            ok_view = st in PREVIEW
            if st == 'TfrmPreviewF1':
                engine = 'FormulaOne'
            elif r['exports'].get('pdf') and st != 'TfRep':
                engine = 'FastReport'
            src = None
            if ok_view and engine == 'FormulaOne' and r['exports'].get('xls'):
                src = os.path.join(r['folder'], r['exports']['xls'])
            elif engine == 'FastReport' and r['exports'].get('xlsx'):
                src = os.path.join(r['folder'], r['exports']['xlsx'])
            for kind in ('xls', 'pdf', 'xlsx'):
                fn = r['exports'].get(kind)
                if fn and ((kind == 'xls' and engine == 'FormulaOne') or (kind in ('pdf', 'xlsx') and engine == 'FastReport')):
                    shutil.copy2(os.path.join(r['folder'], fn), os.path.join(OUTDIR, fn))
                    files.append(fn)
            shots = []
            for s in r['shots']:
                dst = re.sub(r'^\d+-', '', s)
                shutil.copy2(os.path.join(r['folder'], s), os.path.join(OUTDIR, dst))
                shots.append(dst)
            r['shots_out'] = shots
            if src and os.path.exists(src):
                rows, total = sheet_rows(src)          # только подсчёт строк для описи; листы копирует Excel целиком
                nrows = nonempty(rows)
                result = 'построен, выгружен' if nrows > 3 else 'построен, данных нет'
                base = re.sub(r'[\[\]\*\?/\\:]', ' ', '%s %s' % (k, title))[:31].strip()
                name, i = base, 1
                while name.lower() in used:
                    i += 1
                    name = (base[:28] + ' %d' % i)
                used.add(name.lower())
                sheetname = name
                manifest.append({'row': toc.max_row + 1, 'sheet': name, 'file': os.path.join(OUTDIR, os.path.basename(src))})
            elif st in ('TfrxPreviewForm', 'TfrxDotMatrixPreview') and not r['dialogs']:
                # печатные формы FastReport (ценники, стикеры) открываются отдельным окном просмотра, которое самотест
                # не выгружает в pdf/xlsx («TfrxReport not found»); результат — снимок окна просмотра
                engine = 'FastReport'
                if r['exports'].get('pdf'):
                    result = 'построен, выгружен'
                    msg = T('печатная форма FastReport: выгружена в pdf кнопкой окна просмотра')
                else:
                    result = 'построен, без выгрузки'
                    msg = T('печатная форма FastReport: окно просмотра «%s», результат на снимке') % r.get('state_caption', '').strip()
            elif st == 'TfRep':
                result = 'не построен'
                msg = T('окно просмотра не открылось (параметры отчёта или ошибка)')
            elif st:
                result = 'не построен'
                msg = T('после построения активно окно %s «%s»') % (st, r.get('state_caption', ''))
            else:
                result = 'не построен'
            if r['dialogs']:
                msg = (msg + '; ' if msg else '') + ' | '.join(dict.fromkeys(r['dialogs']))
            shots_s = ', '.join(r.get('shots_out', []))
        stat[result] = stat.get(result, 0) + 1
        toc.append([n, k, section, title, engine, T(result), nrows, T('лист') if sheetname else '', ', '.join(files),
                    shots_s if r else '', (r['state'] + ' «' + r.get('state_caption', '') + '»') if r and r['state'] else '', msg[:1000]])
        row = toc.max_row

        if files:
            c = toc.cell(row=row, column=9)
            c.hyperlink = 'reports/' + files[0]
            c.font = Font(color='0563C1', underline='single')
        if r and r.get('shots_out'):
            c = toc.cell(row=row, column=10)
            c.hyperlink = 'reports/' + r['shots_out'][-1]
            c.font = Font(color='0563C1', underline='single')
        color = {'построен, выгружен': 'E2F0D9', 'построен, без выгрузки': 'E2F0D9', 'построен, данных нет': 'FFF2CC', 'не построен': 'FBE4E4', 'NOT_RUN_': 'F4CCCC'}.get(result)
        if color:
            toc.cell(row=row, column=6).fill = PatternFill('solid', fgColor=color)
    widths = [5, 8, 46, 46, 12, 20, 7, 7, 22, 30, 34, 70]
    for i, w in enumerate(widths, 1):
        toc.column_dimensions[get_column_letter(i)].width = w
    for row in toc.iter_rows(min_row=4):
        for c in row:
            c.alignment = Alignment(vertical='top', wrap_text=c.column in (3, 4, 11, 12))
    toc.freeze_panes = 'A4'
    toc.auto_filter.ref = 'A3:L%d' % toc.max_row
    toc.append([])
    toc.append([T('Итого:')] + ['%s — %d' % (T(k), v) for k, v in sorted(stat.items())])
    # листы отчётов — копия листа выгрузки целиком, с оформлением (tools/xl_copy.py); в описи — ссылка на лист
    sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
    from xl_copy import copy_file
    for m in manifest:
        try:
            copy_file(m['file'], wb, m['sheet'])
            c = toc.cell(row=m['row'], column=8)
            c.hyperlink = "#'%s'!A1" % m['sheet'].replace("'", "''")
            c.font = Font(color='0563C1', underline='single')
        except Exception as ex:
            toc.cell(row=m['row'], column=8).value = 'не вставлен: %s' % str(ex)[:80]
    json.dump(manifest, open(os.path.join(HERE, 'act', 'rep_manifest%s.json' % ('_ro' if LANG == 'ro' else '')), 'w', encoding='utf-8'), ensure_ascii=False, indent=1)
    wb.save(BOOK)
    json.dump({k: {kk: vv for kk, vv in v.items() if kk != 'folder'} for k, v in runs.items()},
              open(os.path.join(HERE, 'act', 'rep_results%s.json' % ('_ro' if LANG == 'ro' else '')), 'w', encoding='utf-8'), ensure_ascii=False, indent=1)
    print('книга: %s; листов отчётов: %d; итог: %s' % (BOOK, len(manifest), stat))


if __name__ == '__main__':
    main()
