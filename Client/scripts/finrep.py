r"""Rapoartele financiare UNA (DLL 5003: bilanț, forma 2–4, anexa 7) construite local, în Python, ca în client:
PK_DDD.rFinance2(perioada 1, perioada 2, RpID) umple Z_RP_BTO1 (SID -> valoare; «_2» = perioada a doua), apoi macheta
raportului din A$LOB (xls în .vts) se copiază cu formatarea (import_1c\tools\xl_copy.py) și locurile «[SID]» primesc valorile,
iar antetul («[Company]», «[_DateE]» …) — valorile din SQLHeader. Clientul v6 calculează aceste rapoarte, dar nu deschide
fereastra rezultatului (constatare), de aceea varianta Python dă fișierul raportului.

    python finrep.py <OBJ_ID nod> <data sfârșit perioada 1 AAAA-LL-ZZ> [data început perioada 1] [--out fisier.xlsx]
Implicit: perioada 1 = anul datei date; perioada 2 = anul precedent (bilanțul: începutul anului = sfârșitul anului trecut).
"""
import os as _kos, sys as _ksys  # noqa: E401
_ksys.path.insert(0, _kos.path.dirname(_kos.path.abspath(__file__)))
import kitcfg  # noqa: E402,F401
import datetime as dt
import os
import re
import sys

sys.path.insert(0, kitcfg.P('project_root', r'import_1c\tools'))
import chain  # noqa: E402
import hdb  # noqa: E402

sys.stdout.reconfigure(encoding='utf-8', errors='replace')
NRCM = 1                                  # planul de conturi principal (NRCM 2 = copia făcută de documentele de casă / bancă)
OUT = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), 'work', 'rep_xls')


def props(c, oid):
    c.execute("select name, nvl(svalue, nvl(to_char(ivalue), dbms_lob.substr(lvalue, 4000, 1))) from a$adp where obj_id = :o", o=oid)
    return {n.upper(): v for n, v in c}


def raw_formulas(tpl):
    """{(rând, col) 1-based: rgce} — formulele primei foi din fluxul BIFF8 (înregistrările FORMULA 0x0006)."""
    import struct
    import olefile
    data = olefile.OleFileIO(tpl).openstream('Workbook').read()
    out, i, sheet = {}, 0, -1
    while i + 4 <= len(data):
        rt, ln = struct.unpack_from('<HH', data, i)
        body = data[i + 4:i + 4 + ln]
        if rt == 0x0809 and len(body) >= 4 and struct.unpack_from('<H', body, 2)[0] == 0x10:
            sheet += 1
        if rt == 0x0006 and sheet == 0 and len(body) >= 23:
            r, c = struct.unpack_from('<HH', body, 0)
            cce = struct.unpack_from('<H', body, 20)[0]
            out[(r + 1, c + 1)] = body[22:22 + cce]
        i += 4 + ln
    return out


def evaluate(rg, cell):
    """Formula BIFF8 în notație poloneză inversă; cell(r, c) dă valoarea celulei (1-based). Operatori + - * /, minus unar,
    paranteze, numere, referințe și zone, SUM / IF / ISERROR / ROUND / ABS. Ce nu se cunoaște -> None."""
    import struct
    st, i = [], 0

    def num(v):
        return v if isinstance(v, (int, float)) else 0.0
    try:
        while i < len(rg):
            t = rg[i]
            i += 1
            b = ((t & 0x1F) | 0x20) if t >= 0x20 else -1
            if t in (0x03, 0x04, 0x05, 0x06):
                y, x = st.pop(), st.pop()
                x, y = num(x), num(y)
                st.append(x + y if t == 0x03 else x - y if t == 0x04 else x * y if t == 0x05 else (x / y if y else 0.0))
            elif t == 0x13:
                st.append(-num(st.pop()))
            elif t in (0x12, 0x15):
                pass
            elif t == 0x1E:
                st.append(float(struct.unpack_from('<H', rg, i)[0]))
                i += 2
            elif t == 0x1F:
                st.append(struct.unpack_from('<d', rg, i)[0])
                i += 8
            elif t == 0x17:
                n, fl = rg[i], rg[i + 1]
                i += 2 + (n * 2 if fl & 1 else n)
                st.append(0.0)
            elif t == 0x19:                           # tAttr: SUM cu un argument (bit 0x10), restul — fără efect de calcul
                typ = rg[i]
                n = struct.unpack_from('<H', rg, i + 1)[0]
                i += 3 + (2 * (n + 1) if typ & 0x04 else 0)
                if typ & 0x10:
                    v = st.pop()
                    st.append(sum(num(x) for x in v) if isinstance(v, list) else num(v))
            elif t in (0x1C, 0x1D):
                st.append(0.0)
                i += 1
            elif b in (0x24, 0x2C):          # ref / refN
                rw, cl = struct.unpack_from('<HH', rg, i)
                i += 4
                st.append(cell(rw + 1, (cl & 0x3FFF) + 1))
            elif b in (0x25, 0x2D):          # zonă
                r1, r2, c1, c2 = struct.unpack_from('<HHHH', rg, i)
                i += 8
                st.append([cell(r, c) for r in range(r1 + 1, r2 + 2) for c in range((c1 & 0x3FFF) + 1, (c2 & 0x3FFF) + 2)])
            elif b == 0x23:                  # nume definit (data raportului) — nu intră în calcule
                i += 4
                st.append(None)
            elif b in (0x21, 0x22):          # funcție fixă / variabilă
                if b == 0x22:
                    argc = rg[i] & 0x7F
                    fn = struct.unpack_from('<H', rg, i + 1)[0] & 0x7FFF
                    i += 3
                else:
                    fn = struct.unpack_from('<H', rg, i)[0]
                    i += 2
                    argc = {1: 3, 3: 1, 24: 1, 27: 2, 2: 1}.get(fn, 1)
                args = [st.pop() for _ in range(argc)][::-1]
                if fn == 4:                           # SUM
                    st.append(sum(sum(num(y) for y in a) if isinstance(a, list) else num(a) for a in args))
                elif fn == 1:                         # IF
                    st.append(args[1] if (args[0] not in (0, 0.0, None, False)) else (args[2] if len(args) > 2 else 0.0))
                elif fn in (2, 3):                    # ISNA / ISERROR
                    st.append(False)
                elif fn == 24:
                    st.append(abs(num(args[0])))
                elif fn == 27:
                    st.append(round(num(args[0]), int(num(args[1]))))
                else:
                    return None
            else:
                return None
        v = st.pop() if st else None
        return round(sum(num(x) for x in v), 2) if isinstance(v, list) else (round(v, 2) if isinstance(v, (int, float)) else None)
    except Exception:  # noqa: BLE001
        return None


def build(oid, e1, s1=None, out=None):
    import openpyxl
    import xl_copy
    con = hdb.dev()
    c = chain.session(con)
    p = props(c, oid)
    c.execute("select name0 from a$adm where obj_id = :o", o=oid)
    title = c.fetchone()[0]
    e1 = dt.datetime.fromisoformat(e1)
    s1 = dt.datetime.fromisoformat(s1) if s1 else dt.datetime(e1.year, 1, 1)
    s2, e2 = dt.datetime(s1.year - 1, s1.month, s1.day), dt.datetime(e1.year - 1, e1.month, e1.day)
    rp = p['RPID']
    c.execute("begin pk_ddd.mode_NRCM := ' '; end;")        # rezultatul pe planuri de conturi (NRCM), ca să se ia numai planul 1
    c.execute("begin pk_ddd.rFinance2(:s1, :e1, :s2, :e2, :rp); end;", s1=s1, e1=e1, s2=s2, e2=e2, rp=rp)
    c.execute("select distinct nvl(nrcm, 0) from z_rp_bto1")
    build.nrcms = sorted(r[0] for r in c)
    c.execute("select sid, svalue from z_rp_bto1 where nvl(nrcm, 0) = :n", n=NRCM if NRCM in build.nrcms else build.nrcms[0])
    val = {s.upper(): v for s, v in c}
    # rândurile «T» (totaluri din alte variabile) procedura le calculează numai fără împărțirea pe planuri: se calculează aici
    c.execute("select upper(sid), acc from trp_bto1 where rpsid = :r and trim(calctype) = 'T' and nvl(isinactive, 0) = 0", r=rp)
    tdef = dict(c.fetchall())
    for _ in range(6):
        for sid, expr in tdef.items():
            for suf in ('', '_2'):
                tot = 0.0
                for sg, name in re.findall(r'([+-]?)\s*([A-Za-z]\w*)', expr or ''):
                    v = val.get(name.upper() + suf) or 0
                    tot += -v if sg == '-' else v
                val[sid + suf] = round(tot, 2)
    head = {}
    if p.get('SQLHEADER'):
        sql = p['SQLHEADER']
        binds = {b: (s1 if 'DATES' in b.upper() else e1).strftime('%d.%m.%Y') for b in set(re.findall(r':(\w+)', sql))}
        c.execute("alter session set nls_date_format = 'DD.MM.YYYY'")
        try:
            c.execute(sql, binds)
            head = {d[0].upper(): v for d, v in zip(c.description, c.fetchone())}
        except Exception as e:  # noqa: BLE001
            print('   SQLHeader: %s' % str(e).splitlines()[0])
    c.execute("select lob_value from a$lob where obj_id = :o and lob_type = 11 order by decode(lob_name, 'templ64x', 0, 1)", o=oid)
    tpl = os.path.join(OUT, '_tpl_%d.xls' % oid)
    os.makedirs(OUT, exist_ok=True)
    open(tpl, 'wb').write(c.fetchone()[0].read())
    wb = openpyxl.Workbook()
    wb.remove(wb.active)
    xl_copy.copy_xls(tpl, wb, lambda i: title[:31])
    ws = wb.worksheets[0]
    used = miss = 0
    for row in ws.iter_rows():
        for cell in row:
            v = cell.value
            if isinstance(v, str) and v.strip() == '#NAME?':          # formula «=_DateE» a machetei
                cell.value = e1.strftime('%d.%m.%Y')
                continue
            if isinstance(v, str) and '[' not in v and '_' in v:       # câmpurile antetului «_Company», «_DATES»
                hv = {k.upper(): x for k, x in head.items()}
                cell.value = re.sub(r'_(\w+)', lambda mm: str(hv[mm.group(1).upper()]) if mm.group(1).upper() in hv else mm.group(0), v)
                continue
            if not isinstance(v, str) or '[' not in v:
                continue
            m = re.fullmatch(r'\s*\[(\w+)\]\s*', v)
            if m:
                k = m.group(1).upper().lstrip('_')
                if m.group(1).upper() in val:
                    cell.value = round(val[m.group(1).upper()] or 0, 2)
                    used += 1
                elif k in head or ('_' + k) in head:
                    cell.value = head.get(k, head.get('_' + k))
                else:
                    cell.value = None
                    miss += 1
            else:
                cell.value = re.sub(r'\[(\w+)\]', lambda mm: str(head.get(mm.group(1).upper().lstrip('_'), val.get(mm.group(1).upper(), ''))), v)
    # totalurile machetei sunt formule (SUM / +): se calculează din celulele referite, în ordinea rândurilor
    try:
        forms = raw_formulas(tpl)
    except Exception as e:  # noqa: BLE001
        forms = {}
        print('   formulele nu s-au citit: %s' % e)
    totals = {}

    def cell(r, k):
        v = ws.cell(r, k).value
        return v if isinstance(v, (int, float)) else None
    for (r, cc) in sorted(forms):                 # în ordinea rândurilor: totalurile stau sub rândurile pe care le folosesc
        v = evaluate(forms[(r, cc)], cell)
        if v is not None or not isinstance(ws.cell(r, cc).value, str):
            ws.cell(r, cc).value = v
        lab = ' '.join(str(ws.cell(r, k).value) for k in range(2, cc) if isinstance(ws.cell(r, k).value, str))
        totals[(r, cc)] = (lab.strip(), ws.cell(r, cc).value)
    build.totals = totals
    ws.delete_cols(1)                         # coloana benzilor (title / master …)
    out = out or os.path.join(OUT, 'py_fin_%d_%s.xlsx' % (oid, e1.strftime('%Y%m%d')))
    wb.save(out)
    print('%s (%s, %s–%s): %d valori, %d locuri fără valoare -> %s' % (title, rp, s1.date(), e1.date(), used, miss, out))
    return out, val


if __name__ == '__main__':
    a = [x for x in sys.argv[1:] if not x.startswith('--')]
    o = sys.argv[sys.argv.index('--out') + 1] if '--out' in sys.argv else None
    if o in a:
        a.remove(o)
    build(int(a[0]), a[1], a[2] if len(a) > 2 else None, o)
