# -*- coding: utf-8 -*-
"""Rapoartele UNA de tip «univ» cu Excel (DLL 9002, EXCEL = true) construite LOCAL, în Python, fără macro-ul VBA al clientului
(clientul cere «acces de încredere la proiectul VBA» și un Excel activat). Face același lucru ca macro-ul:
  1. textele SQL din configurație (A$ADP): blocul SQLALLINONE întoarce :SQLHeader / :SQLmaster / :SQLdetail, sau
     SQLHEADER / SQLMASTER / SQLDETAIL direct; se execută într-o sesiune inițializată ca a clientului (chain.session),
     cu :datastart / :dataend = perioada și filtrele / parametrii goi (= «toate»);
  2. șablonul raportului din A$LOB (tip 11: «templ64x» convertit de clientul v6 sau «template» dacă este .xls): coloana A
     este banda (title / header, master, detail, Summary / footer, PARAMS), celulele «_câmp» se înlocuiesc cu valorile
     interogării (title și Summary — rândul antetului, master — fiecare rând master, detail — rândurile detail);
  3. rezultatul — .xlsx cu formatarea șablonului (fonturi, chenare, unificări, lățimi), fără coloana benzilor.

    python xlrep.py <nr din rep_try.tsv | SECȚIUNE> [01.12.2026 31.12.2026]   ->  ..\\work\\rep_xls\\py_<nr>.xlsx
    python xlrep.py all                                                       # toate rapoartele EXCEL = true ale modulului
Numai citire în bază (sesiunea face rollback)."""
import copy
import os
import re
import sys
import tempfile

import openpyxl
import oracledb
from openpyxl.utils import get_column_letter

import chain
import hdb

sys.stdout.reconfigure(encoding='utf-8', errors='replace')
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(ROOT, '..', 'import_1c', 'tools'))
import xl_copy  # noqa: E402

OUT = os.path.join(ROOT, 'work', 'rep_xls')
BAND_ONCE = ('title', 'header', 'summary', 'footer', 'total')


def rep_rows():
    rows = {}
    for l in open(os.path.join(ROOT, 'work', 'rep_try.tsv'), encoding='utf-8'):
        r = l.rstrip('\n').split('\t')
        if len(r) >= 3:
            rows[r[0]] = r
    return rows


def props(c, oid):
    c.execute("select key, nvl(svalue, nvl(to_char(ivalue), bvalue)), lvalue from a$adp where obj_id = :o", o=oid)
    return {k: (lv.read() if lv is not None else v) for k, v, lv in c}


OUTS = ('SQLHEADER', 'SQLMASTER', 'SQLDETAIL', 'RESULT')


def _bare(sql):
    """Textul fără literali (inclusiv q'[…]' și '' dublat) și fără comentarii — numai pentru găsirea variabilelor."""
    s = re.sub(r"q'(.).*?\1'", "''", sql, flags=re.S | re.I)
    s = re.sub(r"'(?:[^']|'')*'", "''", s)
    s = re.sub(r'/\*.*?\*/', ' ', s, flags=re.S)
    return re.sub(r'--[^\n]*', ' ', s)


def binds_for(cs, sql, ctx):
    """Variabilele de legare scrise exact ca în text: cele de ieșire (:SQLHeader / :SQLmaster / :SQLdetail / :result) — variabile
    LONG, celelalte — din context (:datastart, :dataend); filtrele / parametrii goi = «toate»."""
    out, seen = {}, set()
    for b in re.findall(r'(?<![\w:]):([A-Za-z]\w*)', _bare(sql)):
        if b.upper() in seen:
            continue
        seen.add(b.upper())
        out[b] = cs.var(oracledb.DB_TYPE_LONG) if b.upper() in OUTS else ctx.get(b.upper())
    return out


def memo(c, sql):
    """«.MEMO.<secțiune>.<proprietate>» — textul se ia din proprietatea altui nod al configurației."""
    m = re.match(r'\s*\.MEMO\.(.+)\.(\w+)\s*$', sql or '')
    if not m:
        return sql
    c.execute("select obj_id from a$adm where upper(section) = upper(:s) or upper(section) like '%' || upper(:s)", s=m.group(1))
    r = c.fetchone()
    if not r:
        return ''
    return props(c, r[0]).get(m.group(2).upper()) or ''


def _clean(sql):
    sql = re.sub(r'\n/\s*$', '', (sql or '').replace('\r', '').strip())
    return sql if re.match(r'^(begin|declare)\b', sql, re.I) else sql.rstrip(';')


def fetch(c, cs, sql, ctx):
    sql = _clean(memo(c, sql))
    if not sql or sql.strip() == '1':
        return [], []
    b = binds_for(cs, sql, ctx)
    cs.execute(sql, b)
    if re.match(r'^(begin|declare)\b', sql, re.I):         # blocul întoarce textul SQL în :result
        r = next((v.getvalue() for k, v in b.items() if k.upper() == 'RESULT'), None)
        return fetch(c, cs, r, ctx) if r else ([], [])
    cols = [d[0].upper() for d in cs.description]
    return cols, [dict(zip(cols, r)) for r in cs.fetchall()]


def data(con, p, d0, d1):
    c = con.cursor()
    cs = chain.session(con)
    cs.execute("alter session set nls_date_format = 'DD.MM.YYYY'")
    # perioada raportului, cum o pune clientul în contextul sesiunii (get_env('un$repdatastart') în textele SQL)
    cs.execute("begin envun4.envsetvalue('UN$REPDATASTART', :a); envun4.envsetvalue('UN$REPDATAEND', :b); "
               "envun4.envsetvalue('UN$DATACURENT', :b); end;", a=d0, b=d1)
    ctx = {'DATASTART': d0, 'DATAEND': d1, 'DATEBEGIN': d0, 'DATEFINAL': d1}
    ctx.update({'INI_' + k: v for k, v in p.items() if isinstance(v, str)})       # :ini_<proprietate> — ca în client
    sqls = {'H': p.get('SQLHEADER') or '', 'M': p.get('SQLMASTER') or '', 'D': p.get('SQLDETAIL') or ''}
    allin = _clean(memo(c, p.get('SQLALLINONE') or ''))
    if allin.strip():
        b = binds_for(cs, allin, ctx)
        cs.execute(allin, b)
        for k, v in b.items():
            key = {'SQLHEADER': 'H', 'SQLMASTER': 'M', 'SQLDETAIL': 'D'}.get(k.upper())
            if key and v.getvalue():
                sqls[key] = v.getvalue()
    res = {k: fetch(c, cs, s, ctx) for k in ('H', 'M') for s in [sqls[k]]}
    # detaliile legate de rândul master (de ex. «… AND sc_munc = :sc_munc»): câte o interogare pe fiecare rând master
    dsql = _clean(memo(c, sqls['D']))
    mcols = set(res['M'][0])
    link = [b for b in re.findall(r'(?<![\w:]):([A-Za-z]\w*)', _bare(dsql)) if b.upper() in mcols] if dsql and dsql != '1' else []
    if link and res['M'][1]:
        cols, rows = [], []
        for i, m in enumerate(res['M'][1]):
            cx = dict(ctx)
            cx.update(m)
            cc, rr = fetch(c, cs, dsql, cx)
            cols = cols or cc
            rows += [dict(r, __M=i) for r in rr]
        res['D'] = (cols, rows)
    else:
        res['D'] = fetch(c, cs, sqls['D'], ctx)
    con.rollback()
    return res


def template(c, oid):
    c.execute("select lob_name, lob_value from a$lob where obj_id = :o and lob_type = 11 order by decode(lob_name, 'templ64x', 0, 1)", o=oid)
    for n, v in c:
        b = v.read()
        if b[:4] == b'\xd0\xcf\x11\xe0':           # .xls (OLE); formatul vechi .vts nu se poate citi fără FormulaOne
            f = os.path.join(tempfile.gettempdir(), 'una_tpl_%d.xls' % oid)
            open(f, 'wb').write(b)
            return f
    return None


def name_formulas(tpl):
    """Celulele cu formula «=_nume» (referință la un nume definit, ptg tName): {(rând, col) 1-based: '_nume'}.
    xlrd nu citește formulele, de aceea se parcurg înregistrările BIFF8 FORMULA (0x0006) din fluxul Workbook."""
    import struct
    import olefile
    import xlrd
    ole = olefile.OleFileIO(tpl)
    data = ole.openstream('Workbook').read()
    names, i = [], 0                                    # înregistrările NAME (0x0018), în ordinea din flux
    while i + 4 <= len(data):
        rt, ln = struct.unpack_from('<HH', data, i)
        if rt == 0x0018:
            b = data[i + 4:i + 4 + ln]
            cch = b[3]
            hi = b[14] & 1
            raw = b[15:15 + (cch * 2 if hi else cch)]
            names.append(raw.decode('utf-16-le' if hi else 'latin-1'))
        i += 4 + ln
    out, i, sheet = {}, 0, -1
    while i + 4 <= len(data):
        rt, ln = struct.unpack_from('<HH', data, i)
        body = data[i + 4:i + 4 + ln]
        if rt == 0x0809 and len(body) >= 4 and struct.unpack_from('<H', body, 2)[0] == 0x10:
            sheet += 1                                  # BOF al unei foi de calcul
        if rt == 0x0006 and sheet == 0 and len(body) >= 23:
            r, c = struct.unpack_from('<HH', body, 0)
            cce = struct.unpack_from('<H', body, 20)[0]
            f = _ptgs(body[22:22 + cce], names)
            if f['names'] or f['refs']:
                out[(r + 1, c + 1)] = f
        i += 4 + ln
    return out


_SZ = {0x20: 7, 0x21: 2, 0x22: 3, 0x23: 4, 0x24: 4, 0x25: 8, 0x26: 6, 0x27: 6, 0x28: 6, 0x29: 2, 0x2A: 4, 0x2B: 8, 0x2C: 4,
       0x2D: 8, 0x39: 6, 0x3A: 6, 0x3B: 10, 0x3C: 6, 0x3D: 10}


def _ptgs(rg, names):
    """Tokenii unei formule BIFF8: numele definite și referințele (rând1, rând2, col1, col2, 1-based) folosite în ea.
    Formularele UNA folosesc formule de însumare (SUM, +, IF(ISERROR …)), de aceea valoarea se calculează ca sumă."""
    import struct
    res, i = {'names': [], 'refs': []}, 0
    while i < len(rg):
        t = rg[i]
        i += 1
        if t in (0x01, 0x02):
            i += 4
        elif 0x03 <= t <= 0x16:
            pass
        elif t == 0x17:
            n, fl = rg[i], rg[i + 1]
            i += 2 + (n * 2 if fl & 1 else n)
        elif t == 0x19:
            typ = rg[i]
            n = struct.unpack_from('<H', rg, i + 1)[0]
            i += 3 + (2 * (n + 1) if typ & 0x04 else 0)
        elif t in (0x1C, 0x1D):
            i += 1
        elif t == 0x1E:
            i += 2
        elif t == 0x1F:
            i += 8
        elif t >= 0x20:
            base = (t & 0x1F) | 0x20
            sz = _SZ.get(base)
            if sz is None:
                break
            if base == 0x23:
                k = struct.unpack_from('<H', rg, i)[0] - 1
                if 0 <= k < len(names):
                    res['names'].append(names[k])
            elif base == 0x24:
                rw, cl = struct.unpack_from('<HH', rg, i)
                res['refs'].append((rw + 1, rw + 1, (cl & 0x3FFF) + 1, (cl & 0x3FFF) + 1))
            elif base == 0x25:
                r1, r2, c1, c2 = struct.unpack_from('<HHHH', rg, i)
                res['refs'].append((r1 + 1, r2 + 1, (c1 & 0x3FFF) + 1, (c2 & 0x3FFF) + 1))
            i += sz
        else:
            break
    return res


def fill(tpl, res, out, title):
    src = openpyxl.Workbook()
    src.remove(src.active)
    xl_copy.copy_xls(tpl, src, lambda i: 'T%d' % i)
    s = src.worksheets[0]
    try:
        forms = name_formulas(tpl)
    except Exception as e:  # noqa: BLE001
        forms = {}
        print('   (formulele nu s-au citit: %s)' % e)
    for (r, c) in forms:
        s.cell(r, c).value = None                      # se calculează după completare
    omap = {}                                          # rândul șablonului -> rândurile rezultatului
    head = (res['H'][1] or [{}])[0]
    master, detail = res['M'][1], res['D'][1]
    wb = openpyxl.Workbook()
    ws = wb.active
    ws.title = title[:31]
    for col in range(2, s.max_column + 1):
        w = s.column_dimensions[get_column_letter(col)].width
        if w:
            ws.column_dimensions[get_column_letter(col - 1)].width = w
    merges = [m for m in s.merged_cells.ranges]

    def val(v, rowd):
        if not isinstance(v, str) or '_' not in v:
            return v
        t = v.strip()
        if re.fullmatch(r'_\w+', t):
            k = t[1:].upper()
            for d in (rowd, head):
                if d and k in d:
                    return d[k]
            return None
        return re.sub(r'_(\w+)', lambda m: str(next((d[m.group(1).upper()] for d in (rowd, head) if d and m.group(1).upper() in d), m.group(0))), v)

    out_r = [0]

    def emit(r, rowd):
        out_r[0] += 1
        o = out_r[0]
        omap.setdefault(r, []).append((o, rowd))
        for col in range(2, s.max_column + 1):
            a = s.cell(r, col)
            if a.value is None and not a.has_style:
                continue
            d = ws.cell(o, col - 1, val(a.value, rowd))
            if a.has_style:
                d.font, d.border, d.fill = copy.copy(a.font), copy.copy(a.border), copy.copy(a.fill)
                d.number_format, d.alignment = a.number_format, copy.copy(a.alignment)
        h = s.row_dimensions[r].height
        if h:
            ws.row_dimensions[o].height = h
        for m in merges:
            if m.min_row == r == m.max_row and m.min_col > 1:
                ws.merge_cells(start_row=o, end_row=o, start_column=m.min_col - 1, end_column=m.max_col - 1)

    bands = []
    for r in range(1, s.max_row + 1):
        b = str(s.cell(r, 1).value or '').strip().lower()
        bands.append((r, b or (bands[-1][1] if bands else 'title')))
    dblock = [x[0] for x in bands if x[1].startswith('detail')]
    linked = any('__M' in d for d in detail)
    i = 0
    while i < len(bands):
        r, b = bands[i]
        j = i
        while j + 1 < len(bands) and bands[j + 1][1] == b:
            j += 1
        block = [x[0] for x in bands[i:j + 1]]
        if b == 'params':
            pass
        elif b.startswith('master'):
            for k, row in enumerate(master):
                for rr in block:
                    emit(rr, row)
                if linked:                              # detaliile acestui rând master, imediat sub el
                    for d in (x for x in detail if x.get('__M') == k):
                        for rr in dblock:
                            emit(rr, dict(row, **d))
        elif b.startswith('detail'):
            if not linked:
                for row in detail:
                    for rr in block:
                        emit(rr, row)
        else:
            for rr in block:
                emit(rr, master[0] if (b not in BAND_ONCE and master) else {})
        i = j + 1

    def num(v):
        try:
            return float(v)
        except (TypeError, ValueError):
            return 0.0
    # formulele: suma numelor (din rândul curent / antet) și a celulelor referite (în rezultat); de jos în sus nu e nevoie —
    # se calculează în ordinea rândurilor, totalurile stau sub rândurile pe care le adună
    for (r, c) in sorted(forms):
        f = forms[(r, c)]
        for o, rowd in omap.get(r, []):
            tot, seen = 0.0, False
            for n in dict.fromkeys(f['names']):        # IF(ISERROR(x), 0, x): același nume de două ori
                v = val(n, rowd)
                if v is not None:
                    tot += num(v)
                    seen = True
            for r1, r2, c1, c2 in dict.fromkeys(f['refs']):
                for rr in range(r1, r2 + 1):
                    for oo, _ in omap.get(rr, []):
                        for cc in range(c1, c2 + 1):
                            v = ws.cell(oo, cc - 1).value
                            if isinstance(v, (int, float)):
                                tot += v
                                seen = True
            ws.cell(o, c - 1).value = round(tot, 2) if seen else None
    os.makedirs(os.path.dirname(out), exist_ok=True)
    wb.save(out)


def plain(res, out, title):
    """Fără șablon citibil: antetul și rândurile interogărilor, cu titlurile coloanelor."""
    wb = openpyxl.Workbook()
    ws = wb.active
    ws.title = title[:31]
    for k, name in (('H', 'Antet / Шапка'), ('M', 'Master'), ('D', 'Detail')):
        cols, rows = res[k]
        if not cols:
            continue
        ws.append([name])
        ws.append(cols)
        for r in rows:
            ws.append([r[c] for c in cols])
        ws.append([])
    wb.save(out)


def build(key, d0='01.12.2026', d1='31.12.2026', con=None):
    con = con or hdb.dev()
    c = con.cursor()
    rows = rep_rows()
    sec = rows[key][1] if key in rows else key
    nr = key if key in rows else sec.replace(':', '_')
    c.execute("select obj_id, name0 from a$adm where section = :s", s=sec)
    oid, name = c.fetchone()
    p = props(c, oid)
    res = data(con, p, d0, d1)
    tpl = template(c, oid)
    out = os.path.join(OUT, 'py_%s.xlsx' % (nr.zfill(3) if nr.isdigit() else nr))
    (fill(tpl, res, out, name) if tpl else plain(res, out, name))
    n = len(res['M'][1]) + len(res['D'][1])
    print('%s %s: antet %d, master %d, detail %d rânduri, șablon %s -> %s' % (nr, name, len(res['H'][1]), len(res['M'][1]), len(res['D'][1]),
                                                                          'da' if tpl else 'nu', out))
    return out, n, len(res['H'][1])


def excel_reports(con):
    c = con.cursor()
    rows = rep_rows()
    c.execute("""select a.section from a$adm a where exists (select 1 from a$adp p where p.obj_id = a.obj_id and p.key = 'EXCEL' and lower(nvl(p.svalue, p.bvalue)) in ('true', '1'))
               and exists (select 1 from a$adp p where p.obj_id = a.obj_id and p.key = 'DLL ID' and nvl(p.svalue, to_char(p.ivalue)) = '9002')""")
    secs = {r[0] for r in c}
    return [k for k, r in sorted(rows.items(), key=lambda x: int(x[0])) if r[1] in secs]


if __name__ == '__main__':
    a = sys.argv[1:]
    con = hdb.dev()
    if a[0] == 'all':
        # rapoartele cu macro ale modulului (decembrie 2026) + registrele TVA proprii CLIENT (octombrie 2026 — ultima lună cu date)
        rows = rep_rows()
        # formele TVA (din MODEL, trecute pe codurile CLIENT — tva_adapt.py) se construiesc pe octombrie 2026, ca registrele CLIENT
        tva = {'TVAFACX', '1:7:CARTELA CLIENT CONTRACT', 'TVAFACY', 'TVAFACZ', 'TVALIVV', '2:0:CARTELA CLIENT CONTRACT', 'TVALIVW', 'TVALIVX',
               '2:0:CARTEA_PROC', '2:1:CARTEA_PROC', '2:2:CARTEA_PROC', '2:3:CARTEA_PROC', '2:4:CARTEA_PROC', '2:5:CARTEA_PROC', 'TVA2013', 'R_TVC'}
        jobs = [(k, '01.12.2026', '31.12.2026') for k in excel_reports(con) if rows[k][1] not in tva]
        jobs += [(s, '01.10.2026', '31.10.2026') for s in sorted(tva)]
        jobs += [(s, '01.10.2026', '31.10.2026') for s in ('1:3:CARTELA CLIENT CONTRACT', '1:2:ZZZ', '1:4:ZZZ', '1:1:UNIVERSALABSTRACTREPORT1:77:77:77:0:8')]
        with open(os.path.join(ROOT, 'work', 'rep_export_py.tsv'), 'w', encoding='utf-8') as fh:
            for k, d0, d1 in jobs:
                if k in rows:
                    name = rows[k][2]
                else:
                    cc = con.cursor()
                    cc.execute("select name0 from a$adm where section = :s", s=k)
                    name = (cc.fetchone() or [k])[0]
                try:
                    f, n, h = build(k, d0, d1, con=con)
                    st = 'OK' if n else 'FARA_DATE'
                except Exception as e:  # noqa: BLE001
                    f, st = '', 'ERR: ' + ' | '.join(str(e).splitlines()[:2])[:300]
                    print('%s EROARE: %s' % (k, st))
                fh.write('\t'.join([k, name, 'Python (fără macro)', '%s–%s' % (d0, d1), st, f, '']) + '\n')
    else:
        build(a[0], *(a[1:3] or []), con=con)


