# -*- coding: utf-8 -*-
r"""Raportul universal UNA (nodul 754 «01.Универсальный отчет», DLL 4201) construit local, în Python, după o schemă salvată.

Clientul v6 citește schema și interogarea (UN$G_RG1P12.GetQuery), dar nu poate deschide șablonul de stil RG1328C.vts
(Formula One, nu se citește în 64 de biți — constatare). Varianta Python face același raport din schemă:
    ed12Cont  — conturile (prefixe, separate prin spațiu / virgulă; «!» exclude), sl12Dep / sl12Sc — filtre pe depozit / analitic,
    clb12Baza — câmpurile de grupare (01 cont, 91 denumirea contului, 03 / 09 analitic, 12 / 13 / 14 depozit-firmă, 36 data, 44 luna …),
    clb12Corr — câmpurile corespondentului (04 cont corespondent, 01 / 02 nr. document, 03 data), afișate ca detaliere a rulajelor,
    cb12SoldInit / Rulaj / SoldFinal Dt / Ct, cb12Suma / cb12Cant — coloanele.
Se ia numai planul de conturi 1 (NRCM 1, contabilitatea financiară).

    python univ_py.py <schema> [dd.mm.yyyy dd.mm.yyyy]          # un raport -> work\univ\<schema>.json
Folosit de univ_examples.py (cartea Excel, PDF, capturi).
"""
import datetime as dt
import re
import sys

import hdb

sys.stdout.reconfigure(encoding='utf-8', errors='replace')

# câmpurile de bază: cod -> (expresie SQL pe CTE «e», titlu ro, titlu ru)
BASE = {
    '01': ("e.cont", 'Cont', 'Счет'),
    '91': ("pdc.n", 'Denumirea contului', 'Наименование счета'),
    '94': ("substr(e.cont, 1, 3)", 'Cont de gr. 3', 'Счет 3 ур.'),
    '97': ("to_char(e.cont1)", 'Subcont', 'Счет1'),
    '03': ("e.sc", 'Cod analitic', 'Код аналитики'),
    '09': ("usc.denumirea", 'Analitic', 'Аналитика'),
    '12': ("e.dep", 'Cod depozit / firmă', 'Код склада / фирмы'),
    '13': ("udep.denumirea", 'Depozit / firmă', 'Склад / фирма'),
    '14': ("udep.codtva", 'Cod fiscal', 'Фискальный код'),
    '15': ("e.sc1", 'Cod subconto', 'Код субконто'),
    '16': ("usc1.denumirea", 'Subconto', 'Субконто'),
    '36': ("to_char(e.data, 'YYYY-MM-DD')", 'Data documentului', 'Дата документа'),
    '44': ("to_char(e.data, 'YYYY-MM')", 'Luna', 'Месяц'),
}
CORR = {
    '04': ("e.ccont", 'Cont corespondent', 'Корр. счет'),
    '01': ("to_char(e.nrdoc)", 'Nr. document', '№ документа'),
    '02': ("dd.nrmanual", 'Nr. manual', 'Ручной №'),
    '03': ("to_char(e.data, 'YYYY-MM-DD')", 'Data', 'Дата'),
    '14': ("ucdep.denumirea", 'Depozit corespondent', 'Корр. склад'),
    '21': ("to_char(e.data, 'YYYY-MM')", 'Luna', 'Месяц'),
}


def parse(text):
    kv = {}
    for line in text.replace('\r', '').split('\n'):
        m = re.match(r'([\w.]+)=(.*)$', line)
        if m and m.group(1) not in kv:
            kv[m.group(1)] = m.group(2)
    return kv


def fields(spec):
    """«-1:0:"0:09.Аналитика Наименование","0:03.Код аналитики"» -> ['09', '03']"""
    out = []
    for f in re.findall(r'(?:"[^"]*"|[^,]+)', spec or ''):
        m = re.search(r'(\d\d)\.', f)
        if m:
            out.append(m.group(1))
    return out


def acc_cond(col, spec):
    inc, exc = [], []
    for t in re.split(r'[\s,;]+', spec or ''):
        if not t:
            continue
        (exc if t.startswith('!') else inc).append(t.lstrip('!'))
    def rng(p):                                   # conturile CLIENT au 4 cifre: prefixul «124» = 1240…1249 (folosește indexul pe DT / CT)
        p = re.sub(r'\D', '', p)[:4]
        k = 10 ** (4 - len(p))
        return int(p) * k, (int(p) + 1) * k - 1
    c = []
    inc = [x for x in inc if re.sub(r'\D', '', x)]
    if inc:
        c.append('(' + ' or '.join('%s between %d and %d' % ((col,) + rng(x)) for x in inc) + ')')
    for x in exc:
        if re.sub(r'\D', '', x):
            c.append('%s not between %d and %d' % ((col,) + rng(x)))
    return ' and '.join(c) or '1 = 1'


def nums(spec):
    return [int(x) for x in re.findall(r'\d+', spec or '')]


def build(con, text, d0, d1):
    kv = parse(text)
    cont = kv.get('ed12Cont', '')
    flt = []
    deps, scs = nums(kv.get('sl12Dep')), nums(kv.get('sl12Sc'))
    if deps:
        flt.append('dep in (%s)' % ','.join(map(str, deps)))
    if scs:
        flt.append('sc in (%s)' % ','.join(map(str, scs)))
    bf = [f for f in fields(kv.get('clb12Baza')) if f in BASE] or ['01']
    cf = [f for f in fields(kv.get('clb12Corr')) if f in CORR]
    unknown = [f for f in fields(kv.get('clb12Baza')) + fields(kv.get('clb12Corr')) if f not in BASE and f not in CORR]
    flag = lambda k, d='1': kv.get(k, d) == '1'
    cols = {'si': flag('cb12SoldInitDt') or flag('cb12SoldInitCt'), 'r': flag('cb12RulajDt') or flag('cb12RulajCt'),
            'sf': flag('cb12SoldFinalDt') or flag('cb12SoldFinalCt')}
    qty = kv.get('cb12Cant') == '1'
    amt = kv.get('cb12Suma', '1') != '0' or not qty
    cte = ("with e as (select data, nrdoc, suma, nvl(cant, 0) cant, 1 sg, to_char(dt) cont, dt1 cont1, dtsc sc, dtdep dep, dtsc1 sc1, "
           "to_char(ct) ccont, ctdep cdep from tmdb_cm where sptype = 0 and dtnrcm = 1 and data <= :d1 and %s "
           "union all select data, nrdoc, suma, nvl(cant, 0), -1, to_char(ct), ct1, ctsc, ctdep, ctsc1, to_char(dt), dtdep from tmdb_cm "
           "where sptype = 0 and ctnrcm = 1 and data <= :d1 and %s) " % (acc_cond('dt', cont), acc_cond('ct', cont)))
    flt = ['e.' + x for x in flt]
    if set(bf) & {'36', '44'}:                    # grupare pe date: numai rulajele perioadei (soldurile pe zile / luni nu au sens)
        flt.append('e.data >= :d0')
        cols['si'] = cols['sf'] = False
    where = (' where ' + ' and '.join(flt)) if flt else ''
    joins = (' left join tms_univers usc on usc.cod = e.sc left join tms_univers udep on udep.cod = e.dep left join tms_univers usc1 on usc1.cod = e.sc1'
             ' left join (select to_char(cont) c, max(denumirea) n from tms_pdc group by to_char(cont)) pdc on pdc.c = e.cont'
             ' left join tms_univers ucdep on ucdep.cod = e.cdep left join tmdb_docs dd on dd.cod = e.nrdoc')
    g = [BASE[f][0] for f in bf]
    agg = ("sum(case when e.data < :d0 then e.sg * e.suma else 0 end) si, sum(case when e.data >= :d0 and e.sg = 1 then e.suma else 0 end) rd, "
           "sum(case when e.data >= :d0 and e.sg = -1 then e.suma else 0 end) rc, "
           "sum(case when e.data < :d0 then e.sg * e.cant else 0 end) qi, sum(case when e.data >= :d0 and e.sg = 1 then e.cant else 0 end) qd, "
           "sum(case when e.data >= :d0 and e.sg = -1 then e.cant else 0 end) qc")
    sql = cte + 'select %s, %s from e%s%s group by %s order by %s' % (
        ', '.join('%s f%d' % (x, i) for i, x in enumerate(g)), agg, joins, where, ', '.join(g), ', '.join(str(i + 1) for i in range(len(g))))
    c = con.cursor()
    c.execute(sql, d0=d0, d1=d1)
    rows = []
    for r in c:
        key = list(r[:len(g)])
        si, rd, rc, qi, qd, qc = [float(x or 0) for x in r[len(g):]]
        if not any(abs(x) > 0.004 for x in (si, rd, rc, qi, qd, qc)):
            continue
        rows.append({'key': key, 'si': si, 'rd': rd, 'rc': rc, 'sf': si + rd - rc, 'qi': qi, 'qd': qd, 'qc': qc, 'qf': qi + qd - qc})
    det = []
    if cf and cols['r']:
        gc = g + [CORR[f][0] for f in cf]
        sql2 = cte + ('select %s, sum(case when e.sg = 1 then e.suma else 0 end), sum(case when e.sg = -1 then e.suma else 0 end) '
                      'from e%s where e.data >= :d0%s group by %s order by %s') % (
            ', '.join(gc), joins, (' and ' + ' and '.join(flt)) if flt else '', ', '.join(gc), ', '.join(str(i + 1) for i in range(len(gc))))
        c.execute(sql2, d0=d0, d1=d1)
        det = [{'key': list(r[:len(gc)]), 'rd': float(r[-2] or 0), 'rc': float(r[-1] or 0)} for r in c]
    return {'name': kv.get('.ReportSchemaName'), 'cont': cont, 'deps': deps, 'scs': scs, 'base': bf, 'corr': cf, 'unknown': unknown,
            'cols': cols, 'amt': amt, 'qty': qty, 'rows': rows, 'det': det, 'd0': d0, 'd1': d1}


def head(f, lg, corr=False):
    t = (CORR if corr else BASE)[f]
    return t[1] if lg == 'ro' else t[2]


if __name__ == '__main__':
    import json
    con = hdb.dev()
    c = con.cursor()
    c.execute("select lob_value from a$lob where obj_id = 754 and lob_type = 5 and lob_name = :n", n=sys.argv[1])
    txt = c.fetchone()[0].read().decode('cp1251', 'replace')
    d0 = dt.datetime.strptime(sys.argv[2], '%d.%m.%Y') if len(sys.argv) > 2 else dt.datetime(2026, 10, 1)
    d1 = dt.datetime.strptime(sys.argv[3], '%d.%m.%Y') if len(sys.argv) > 3 else dt.datetime(2026, 10, 31)
    r = build(con, txt, d0, d1)
    print(r['name'], r['cont'], r['base'], r['corr'], 'rânduri', len(r['rows']), 'detaliu', len(r['det']), 'necunoscute', r['unknown'])
    for x in r['rows'][:8]:
        print('  ', x['key'], round(x['si'], 2), round(x['rd'], 2), round(x['rc'], 2), round(x['sf'], 2), x['qf'])
