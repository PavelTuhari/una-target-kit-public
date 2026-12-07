# -*- coding: utf-8 -*-
r"""Exemplele raportului universal (nodul 754) pentru ghidul contabilului CLIENT: toate schemele salvate ale utilizatorilor
plus schemele noi «GHID …» (câte una pentru verificarea fiecărui modul). Pentru fiecare exemplu: raportul construit în Python
(univ_py.py, planul de conturi 1), o foaie în cartea comună act\EXEMPLE_RAPORT_UNIVERSAL.xlsx (prima foaie — indexul),
un PDF (act\univ\pdf\<nr>.pdf, plus PDF-ul comun) și imaginea primei pagini (act\img\unp_<nr>.png).

    python univ_examples.py schemes      # textele schemelor noi -> work\univ\schemes\*.txt (pentru pachetul una_upd)
    python univ_examples.py build        # rapoartele, cartea Excel, PDF-urile, imaginile, work\univ\examples.json
"""
import datetime as dt
import json
import os
import re
import sys

import hdb
import univ_py as U

sys.stdout.reconfigure(encoding='utf-8', errors='replace')
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
WORK = os.path.join(ROOT, 'work', 'univ')
ACT = os.path.join(ROOT, 'act')
D = dt.datetime
OCT = (D(2026, 10, 1), D(2026, 10, 31))
Y25 = (D(2025, 1, 1), D(2025, 12, 31))
SEP = (D(2026, 9, 1), D(2026, 9, 30))
FN = {'01': '01.Счет', '91': '91.Наимен-ие счета', '03': '03.Код аналитики', '09': '09.Аналитика Наименование',
      '13': '13.Склад/Фирма Наименование', '44': '44.Месяц', 'c04': '04.Корр.Счет', 'c01': '01.Эл.№ документа', 'c03': '03.Дата док-та'}

# schemele noi: nume -> (modul, conturi, câmpuri de bază, câmpuri corespondente, coloane (si, r, sf), perioada, scop ro/ru/en)
NEW = [
    ('GHID 5211 Furnizori', 'achizitii', '5211', ['03', '09'], [], (1, 1, 1), OCT,
     {'ro': 'datoria față de fiecare furnizor: sold la început, facturi (Ct), plăți (Dt), sold la sfârșit — se compară cu actele de verificare',
      'ru': 'долг перед каждым поставщиком: сальдо на начало, счета (Кт), оплаты (Дт), сальдо на конец — сверяется с актами сверки',
      'en': 'the debt to each supplier: opening balance, invoices (Ct), payments (Dt), closing balance — compared with reconciliation statements'}),
    ('GHID 2215 Cumparatori', 'vanzari', '2215', ['03', '09'], [], (1, 1, 1), OCT,
     {'ro': 'creanța fiecărui cumpărător: vânzări (Dt) și încasări (Ct) ale lunii', 'ru': 'долг каждого покупателя: продажи (Дт) и поступления (Кт) за месяц',
      'en': 'each customer\'s receivable: the month\'s sales (Dt) and receipts (Ct)'}),
    ('GHID 6115 Venituri pe luni', 'vanzari', '6114 6115 6122', ['01', '91', '44'], [], (0, 1, 0), Y25,
     {'ro': 'veniturile pe conturi și luni ale anului — baza Formei 2', 'ru': 'доходы по счетам и месяцам года — основа формы 2',
      'en': 'income by account and month — the basis of Form 2'}),
    ('GHID 8301 Resortare', 'stocuri', '8301', ['01', '13'], [], (1, 1, 1), OCT,
     {'ro': 'contul de resortare pe depozite: soldul la sfârșitul lunii trebuie să fie zero', 'ru': 'счёт пересортицы по складам: сальдо на конец месяца должно быть нулевым',
      'en': 'the re-grading account by warehouse: the month-end balance must be zero'}),
    ('GHID 2412 Casa centrala', 'casa', '2412', ['01'], ['c04'], (1, 1, 1), OCT,
     {'ro': 'casa centrală: sold, intrări și ieșiri pe conturi corespondente — se compară cu registrul de casă',
      'ru': 'центральная касса: сальдо, приход и расход по корр. счетам — сверяется с кассовой книгой',
      'en': 'central cash desk: balance, inflows and outflows by corresponding account — compared with the cash book'}),
    ('GHID 2417 Casele magazinelor', 'casa', '2417', ['03', '09'], [], (1, 1, 1), OCT,
     {'ro': 'casele magazinelor: încasări și predări pe fiecare magazin; soldul = numerarul din casă', 'ru': 'кассы магазинов: выручка и сдача по каждому магазину; сальдо = наличность в кассе',
      'en': 'store cash desks: takings and hand-overs per store; the balance = cash in the till'}),
    ('GHID 2421 Banca MAIB', 'banca', '2421', ['01'], ['c04'], (1, 1, 1), OCT,
     {'ro': 'contul bancar: sold și rulaje pe conturi corespondente — soldul final = extrasul băncii', 'ru': 'расчётный счёт: сальдо и обороты по корр. счетам — конечное сальдо = выписка банка',
      'en': 'the bank account: balance and turnover by corresponding account — closing balance = the bank statement'}),
    ('GHID 124 Uzura', 'active', '124', ['01', '91'], ['c04'], (1, 1, 1), OCT,
     {'ro': 'uzura mijloacelor fixe: calculul lunii (Ct 124) pe conturi de cheltuieli', 'ru': 'износ основных средств: начисление месяца (Кт 124) по счетам затрат',
      'en': 'fixed-asset depreciation: the month\'s charge (Ct 124) by expense account'}),
    ('GHID 6-7 Inchiderea anului', 'alte', '6 7', ['01', '91'], ['c04'], (0, 1, 1), Y25,
     {'ro': 'închiderea anului: rulajele claselor 6 și 7 și trecerea lor pe 3511 — soldul final al fiecărui cont = 0',
      'ru': 'закрытие года: обороты классов 6 и 7 и их перенос на 3511 — конечное сальдо каждого счёта = 0',
      'en': 'year-end closing: class 6 and 7 turnover and its transfer to 3511 — each account\'s closing balance = 0'}),
    ('GHID 8 Costuri de productie', 'alte', '8', ['01', '91'], ['c04'], (1, 1, 1), OCT,
     {'ro': 'costurile clasei 8 ale lunii și închiderea lor pe 7112 — sold zero la sfârșitul lunii', 'ru': 'затраты класса 8 за месяц и их закрытие на 7112 — нулевое сальдо на конец месяца',
      'en': 'class 8 costs of the month and their closing to 7112 — zero balance at month end'}),
    ('GHID 531 Salarii si contributii', 'salarii', '5311 5331 5333 5347', ['01', '91'], ['c04'], (1, 1, 1), OCT,
     {'ro': 'salariile, contribuțiile și impozitul: calculat (Ct), plătit (Dt), datoria la sfârșit — baza IPC21',
      'ru': 'зарплата, взносы и налог: начислено (Кт), выплачено (Дт), долг на конец — основа IPC21',
      'en': 'wages, contributions and tax: accrued (Ct), paid (Dt), closing debt — the basis of IPC21'}),
]
# schemele utilizatorilor -> modulul ghidului
USERMOD = {'5342': 'tva', 'AVANSURI TVA': 'tva', 'STOC 2171_MARFA': 'stocuri', 'STOC 2171_MARFA HF': 'stocuri', 'stoc butic': 'stocuri',
           'Cont_217 LACTATE corectare pret': 'stocuri', 'tarta': 'stocuri', 'LAPTE_521': 'achizitii', 'INFO_RECEPTIE': 'achizitii',
           '5214_SULUGUNI_2025': 'achizitii', 'casa butic': 'casa', '221 butic': 'vanzari', 'CONTROL AVANSURI': 'casa', 'MICB': 'banca',
           'CREDITE': 'banca', 'AUTOMOBILE cont 123': 'active', 'TAXA UNITATI COMERCIALE': 'alte', 'COMPUSTIBIL': 'alte'}


MEMO_ID = {'01': 'CONT', '91': 'CONT_DENUMIREA', '03': 'SC', '09': 'SC_DENUMIREA', '12': 'DEP', '13': 'DEP_DENUMIREA', '44': 'DATA_MM',
           'c04': 'XCONT', 'c01': 'XNRDOC', 'c03': 'XDATA'}


def _mdec(s):
    return bytes(((ord(s[i]) - 65) << 4) | (ord(s[i + 1]) - 65) for i in range(0, len(s) - 1, 2)).decode('cp1251')


def _menc(t):
    return ''.join(chr(65 + (b >> 4)) + chr(65 + (b & 15)) for b in t.encode('cp1251'))


def _flags(attr, on):
    """Atributul unui câmp RSE («MPSW{6}V{,,Счет}»): litere-semne, unele cu {…}; semnul «S» = câmp ales."""
    toks, i = [], 0
    while i < len(attr):
        ch = attr[i]
        j = i + 1
        if j < len(attr) and attr[j] == '{':
            depth = 0
            while j < len(attr):
                depth += attr[j] == '{'
                depth -= attr[j] == '}'
                j += 1
                if depth == 0:
                    break
        toks.append(attr[i:j])
        i = j
    toks = [t for t in toks if t != 'S']
    if on:
        k = next((n for n, t in enumerate(toks) if t[:1] in 'WVN'), len(toks))
        toks.insert(k, 'S')
    return ''.join(toks)


def memo_select(memo, ids):
    """Pune semnul «S» pe câmpurile cu ID din `ids`, îl scoate de pe celelalte (câmpurile de grup «grp» rămân neatinse)."""
    import csv
    out = []
    for line in _mdec(memo).split('\r\n') if '\r\n' in _mdec(memo) else _mdec(memo).split('\n'):
        try:
            f = next(csv.reader([line]))
        except Exception:  # noqa: BLE001
            f = []
        if len(f) > 4 and f[1] in ('an', 'ref', 'agr'):
            attr, fid = f[3], f[4]
            new = _flags(attr, fid in ids)
            raw = '"%s"' % attr if ('"%s"' % attr) in line else attr
            line = line.replace(raw, ('"%s"' % new) if raw.startswith('"') else new, 1)
        out.append(line)
    sep = '\r\n' if '\r\n' in _mdec(memo) else '\n'
    return _menc(sep.join(out))


def scheme_text(tpl, name, cont, base, corr, cols):
    """Schema nouă după șablonul schemei «5342» (aceleași secțiuni ale formei), cu conturile, grupările și coloanele cerute."""
    q = lambda c: '"0:%s"' % FN[c] if ' ' in FN[c] else '0:' + FN[c]
    si, r, sf = cols
    val = {'clb12Baza': '0:0:' + ','.join(q(b) for b in base), 'clb12Corr': ('0:0:' + ','.join(q(c) for c in corr)) if corr else '-1:0:',
           'ed12Cont': cont, 'cb12SoldInitDt': str(si), 'cb12SoldInitCt': str(si), 'cb12RulajDt': str(r), 'cb12RulajCt': str(r),
           'cb12SoldFinalDt': str(sf), 'cb12SoldFinalCt': str(sf), 'cb12Suma': '1', 'cb12Cant': '0', '.ReportSchemaName': name,
           'UseSchemaCaption': 'false'}
    mids = {MEMO_ID[b] for b in base}
    dids = {MEMO_ID[c] for c in corr}
    aids = set((['IA', 'IP'] if si else []) + (['DT', 'CT'] if r else []) + (['FA', 'FP'] if sf else []))
    out, seen = [], set()
    for line in tpl.replace('\r', '').split('\n'):
        m = re.match(r'([\w.]+)=(.*)$', line)
        if m and m.group(1).startswith('Memo12rse'):                  # selecția câmpurilor în editorul structurii (RSE)
            ids = {'Memo12rseM': mids, 'Memo12rseD': dids, 'Memo12rseT1': aids, 'Memo12rseT3': mids | dids}.get(m.group(1))
            if ids is not None:
                line = '%s=%s' % (m.group(1), memo_select(m.group(2), ids))
            out.append(line)
            continue
        if m and m.group(1) in val:
            out.append('%s=%s' % (m.group(1), val[m.group(1)]))
            seen.add(m.group(1))
        else:
            out.append(line)
    ins = [k for k in val if k not in seen]
    i = next(k for k, l in enumerate(out) if l.startswith('.ReportNodeName')) if any(l.startswith('.ReportNodeName') for l in out) else len(out)
    out[i:i] = ['%s=%s' % (k, val[k]) for k in ins]
    return '\r\n'.join(out)


def schemes():
    os.makedirs(os.path.join(WORK, 'schemes'), exist_ok=True)
    c = hdb.dev().cursor()
    c.execute("select lob_value from a$lob where obj_id = 754 and lob_type = 5 and lob_name = '5342'")
    tpl = c.fetchone()[0].read().decode('cp1251')
    for name, mod, cont, base, corr, cols, per, desc in NEW:
        txt = scheme_text(tpl, name, cont, base, corr, cols)
        open(os.path.join(WORK, 'schemes', name + '.txt'), 'wb').write(txt.encode('cp1251'))
    print('scheme noi: %d' % len(NEW))


def describe(r, lg):
    """Descrierea automată a unei scheme (pentru schemele utilizatorilor)."""
    lab = {'ro': ('Conturi', 'grupare', 'corespondent', 'depozite', 'analitice', 'cantitate'),
           'ru': ('Счета', 'группировка', 'корреспондент', 'склады', 'аналитика', 'количество'),
           'en': ('Accounts', 'grouping', 'counterpart', 'warehouses', 'analytics', 'quantity')}[lg]
    hl = 'ro' if lg == 'ro' else 'ru'
    s = '%s %s; %s: %s' % (lab[0], r['cont'] or '—', lab[1], ', '.join(U.head(f, hl) for f in r['base']))
    if r['corr']:
        s += '; %s: %s' % (lab[2], ', '.join(U.head(f, hl, True) for f in r['corr']))
    if r['deps']:
        s += '; %s: %d' % (lab[3], len(r['deps']))
    if r['scs']:
        s += '; %s: %d' % (lab[4], len(r['scs']))
    if r['qty']:
        s += '; ' + lab[5]
    return s


COLS = [('si', 'Sold inițial Dt', 'Sold inițial Ct'), ('r', 'Rulaj Dt', 'Rulaj Ct'), ('sf', 'Sold final Dt', 'Sold final Ct')]


def _z(v):
    v = float(v)
    return 0.0 if abs(v) < 0.005 else v


def table(r):
    """-> (anteturi, rânduri, total) pentru foaia Excel și PDF."""
    hdr = [U.head(f, 'ro') for f in r['base']]
    keys = []
    for k, a, b in COLS:
        if r['cols'][k]:
            if r['amt']:
                keys += [(k, 'D', a), (k, 'C', b)]
            if r['qty']:
                keys += [(k, 'QD', a + ' (cant.)'), (k, 'QC', b + ' (cant.)')]
    hdr += [x[2] for x in keys]

    def val(row, k, side):
        if k == 'r':
            return {'D': row['rd'], 'C': row['rc'], 'QD': row['qd'], 'QC': row['qc']}[side]
        v = row['si' if k == 'si' else 'sf'] if side in ('D', 'C') else row['qi' if k == 'si' else 'qf']
        return max(v, 0) if side in ('D', 'QD') else max(-v, 0)
    rows = [[('' if x is None else x) for x in row['key']] + [_z(round(val(row, k, s), 2 if s in ('D', 'C') else 3)) for k, s, _ in keys]
            for row in r['rows']]
    tot = ['TOTAL'] + [''] * (len(r['base']) - 1) + [round(sum(x[len(r['base']) + i] for x in rows), 2) for i in range(len(keys))]
    return hdr, rows, tot


def build():
    import openpyxl
    from openpyxl.styles import Alignment, Border, Font, PatternFill, Side
    from openpyxl.utils import get_column_letter
    con = hdb.dev()
    c = con.cursor()
    c.execute("select lob_name, lob_value, to_char(time_stamp, 'YYYY-MM-DD') from a$lob where obj_id = 754 and lob_type = 5 order by time_stamp desc")
    user = [(n, v.read().decode('cp1251', 'replace'), ts) for n, v, ts in c]
    ex = []
    for name, mod, cont, base, corr, cols, per, desc in NEW:
        ex.append({'name': name, 'mod': mod, 'new': True, 'per': per, 'desc': desc,
                   'text': open(os.path.join(WORK, 'schemes', name + '.txt'), 'rb').read().decode('cp1251')})
    for name, txt, ts in user:
        if name.startswith('GHID '):
            continue
        ex.append({'name': name, 'mod': USERMOD.get(name, 'alte'), 'new': False, 'per': OCT, 'desc': None, 'text': txt, 'ts': ts})
    os.makedirs(os.path.join(ACT, 'univ', 'pdf'), exist_ok=True)
    wb = openpyxl.Workbook()
    ix = wb.active
    ix.title = 'Index'
    thin = Side(style='thin', color='BBBBBB')
    hfill = PatternFill('solid', fgColor='EFE7E8')
    out = []
    for n, e in enumerate(ex, 1):
        r = U.build(con, e['text'], *e['per'])
        moved = lambda r: any(abs(x['rd']) + abs(x['rc']) > 0.004 for x in r['rows'])
        for alt in (SEP, Y25):                            # fără mișcări în octombrie 2026 -> septembrie 2026 -> anul 2025
            if e['per'] == OCT and not moved(r):
                r2 = U.build(con, e['text'], *alt)
                if moved(r2) or alt == Y25:
                    e['per'], r = alt, r2
                    if moved(r2):
                        break
        e['nomove'] = not moved(r)
        hdr, rows, tot = table(r)
        sh = wb.create_sheet('%02d' % n)
        per = '%s–%s' % (e['per'][0].strftime('%d.%m.%Y'), e['per'][1].strftime('%d.%m.%Y'))
        sh['A1'] = 'Raport universal · schema «%s»' % e['name']
        sh['A1'].font = Font(bold=True, size=13)
        sh['A2'] = '<CLIENT> · perioada %s · planul de conturi 1 (contabilitatea financiară) · %s' % (per, describe(r, 'ro'))
        sh['A2'].font = Font(italic=True, color='555555')
        for j, h in enumerate(hdr, 1):
            cl = sh.cell(4, j, h)
            cl.font, cl.fill, cl.border = Font(bold=True), hfill, Border(bottom=thin, top=thin)
            cl.alignment = Alignment(wrap_text=True, vertical='top')
        for i, row in enumerate(rows, 5):
            for j, v in enumerate(row, 1):
                cl = sh.cell(i, j, v)
                if isinstance(v, float):
                    cl.number_format = '#,##0.00'
        tr = len(rows) + 5
        for j, v in enumerate(tot, 1):
            cl = sh.cell(tr, j, v)
            cl.font, cl.border = Font(bold=True), Border(top=thin)
            if isinstance(v, float):
                cl.number_format = '#,##0.00'
        if r['det']:
            dr = tr + 2
            sh.cell(dr, 1, 'Detalierea rulajelor pe corespondent').font = Font(bold=True)
            dh = [U.head(f, 'ro') for f in r['base']] + [U.head(f, 'ro', True) for f in r['corr']] + ['Rulaj Dt', 'Rulaj Ct']
            for j, h in enumerate(dh, 1):
                cl = sh.cell(dr + 1, j, h)
                cl.font, cl.fill = Font(bold=True), hfill
            for i, d in enumerate(r['det'][:3000], dr + 2):
                for j, v in enumerate(d['key'] + [round(d['rd'], 2), round(d['rc'], 2)], 1):
                    cl = sh.cell(i, j, '' if v is None else v)
                    if isinstance(v, float):
                        cl.number_format = '#,##0.00'
        for j in range(1, max(len(hdr), 6) + 1):
            sh.column_dimensions[get_column_letter(j)].width = 42 if j <= len(r['base']) and r['base'][j - 1] in ('09', '13', '91') else 17
        sh.freeze_panes = 'A5'
        pdf = os.path.join(ACT, 'univ', 'pdf', '%02d.pdf' % n)
        make_pdf(pdf, e['name'], per, describe(r, 'ro'), hdr, rows, tot, r)
        png = os.path.join(ACT, 'img', 'unp_%02d.png' % n)
        import fitz
        doc = fitz.open(pdf)
        doc[0].get_pixmap(dpi=110).save(png)
        doc.close()
        tots = dict(zip(hdr[len(r['base']):], tot[len(r['base']):]))
        out.append({'nr': n, 'name': e['name'], 'mod': e['mod'], 'new': e['new'], 'per': per, 'cont': r['cont'],
                    'desc': e['desc'] or {lg: describe(r, lg) for lg in ('ro', 'ru', 'en')}, 'rows': len(rows), 'det': len(r['det']),
                    'tot': tots, 'sheet': '%02d' % n, 'pdf': 'univ/pdf/%02d.pdf' % n, 'png': 'img/unp_%02d.png' % n,
                    'unknown': r['unknown'], 'ts': e.get('ts'), 'nomove': e.get('nomove')})
        print('%02d %-34s %-9s %s rânduri %d, detaliu %d' % (n, e['name'], e['mod'], per, len(rows), len(r['det'])))
    # indexul
    ih = ['Nr.', 'Schema (nodul 754 «01.Универсальный отчет»)', 'Modulul ghidului', 'Perioada', 'Conturi', 'Ce arată', 'Rânduri', 'Foaia']
    for j, h in enumerate(ih, 1):
        cl = ix.cell(3, j, h)
        cl.font, cl.fill = Font(bold=True), hfill
    ix['A1'] = 'Exemplele raportului universal · <CLIENT> · planul de conturi 1 · construite în Python după schemele salvate (univ_py.py)'
    ix['A1'].font = Font(bold=True, size=13)
    for i, o in enumerate(out, 4):
        vals = [o['nr'], o['name'], o['mod'], o['per'], o['cont'], o['desc']['ro'], o['rows'], o['sheet']]
        for j, v in enumerate(vals, 1):
            ix.cell(i, j, v)
        ix.cell(i, 8).hyperlink = '#\'%s\'!A1' % o['sheet']
        ix.cell(i, 8).font = Font(color='9C1C2B', underline='single')
    for j, w in enumerate((5, 34, 12, 22, 22, 80, 9, 7), 1):
        ix.column_dimensions[get_column_letter(j)].width = w
    fn = os.path.join(ACT, 'EXEMPLE_RAPORT_UNIVERSAL.xlsx')
    wb.save(fn)
    # PDF-ul comun
    import fitz
    allp = fitz.open()
    for o in out:
        allp.insert_pdf(fitz.open(os.path.join(ACT, o['pdf'])))
    allp.save(os.path.join(ACT, 'EXEMPLE_RAPORT_UNIVERSAL.pdf'))
    json.dump(out, open(os.path.join(WORK, 'examples.json'), 'w', encoding='utf-8'), ensure_ascii=False, indent=1)
    print(fn, len(out))


def make_pdf(fn, name, per, desc, hdr, rows, tot, r):
    from reportlab.lib import colors
    from reportlab.lib.pagesizes import A4, landscape
    from reportlab.lib.styles import ParagraphStyle
    from reportlab.lib.units import mm
    from reportlab.pdfbase import pdfmetrics
    from reportlab.pdfbase.ttfonts import TTFont
    from reportlab.platypus import Paragraph, SimpleDocTemplate, Spacer, Table, TableStyle
    if 'Arial' not in pdfmetrics.getRegisteredFontNames():
        pdfmetrics.registerFont(TTFont('Arial', r'C:\Windows\Fonts\arial.ttf'))
        pdfmetrics.registerFont(TTFont('Arial-Bold', r'C:\Windows\Fonts\arialbd.ttf'))
    st = ParagraphStyle('t', fontName='Arial-Bold', fontSize=12, leading=15)
    sm = ParagraphStyle('s', fontName='Arial', fontSize=8, leading=10, textColor=colors.HexColor('#555555'))
    cell = ParagraphStyle('c', fontName='Arial', fontSize=7, leading=8.5)
    nb = len(r['base'])
    fmt = lambda v: ('{:,.2f}'.format(v).replace(',', ' ') if isinstance(v, float) else str(v))
    lim = 250
    data = [[Paragraph(h, cell) for h in hdr]] + [[Paragraph(fmt(v), cell) if j < nb else fmt(v) for j, v in enumerate(row)] for row in rows[:lim]]
    data.append([fmt(v) for v in tot])
    w = landscape(A4)[0] - 20 * mm
    nv = len(hdr) - nb
    cw = [max(38 * mm, (w - nv * 26 * mm) / max(nb, 1))] * nb + [26 * mm] * nv
    t = Table(data, colWidths=cw, repeatRows=1)
    t.setStyle(TableStyle([('FONT', (0, 0), (-1, -1), 'Arial', 7), ('FONT', (0, 0), (-1, 0), 'Arial-Bold', 7),
                           ('BACKGROUND', (0, 0), (-1, 0), colors.HexColor('#EFE7E8')), ('ALIGN', (nb, 1), (-1, -1), 'RIGHT'),
                           ('LINEBELOW', (0, 0), (-1, 0), 0.5, colors.grey), ('LINEABOVE', (0, -1), (-1, -1), 0.5, colors.grey),
                           ('FONT', (0, -1), (-1, -1), 'Arial-Bold', 7), ('VALIGN', (0, 0), (-1, -1), 'TOP')]))
    story = [Paragraph('Raport universal · schema «%s»' % name, st), Spacer(1, 2 * mm),
             Paragraph('<CLIENT> · perioada %s · planul de conturi 1 · %s' % (per, desc), sm), Spacer(1, 4 * mm), t]
    if len(rows) > lim:
        story.append(Paragraph('… primele %d din %d rânduri; raportul întreg — în cartea Excel.' % (lim, len(rows)), sm))
    SimpleDocTemplate(fn, pagesize=landscape(A4), leftMargin=10 * mm, rightMargin=10 * mm, topMargin=10 * mm, bottomMargin=10 * mm,
                      title='Raport universal ' + name).build(story)


if __name__ == '__main__':
    {'schemes': schemes, 'build': build}[sys.argv[1]]()
