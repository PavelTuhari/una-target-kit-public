"""Conversia mijloacelor fixe CLIENT (copia de test) în modulul AFIX: documentul «afx00 Inregistrare sold» la data de trecere.

    python af_conv.py plan                 # propunerile pentru toate obiectele -> act\\MF_CONVERSIE_31122025.xlsx (foaia «Conversie»)
    python af_conv.py load [n]             # documentul de sold + rândurile (primele n obiecte care lipsesc; fără n — toate)
    python af_conv.py check                # registrul și fișele față de jurnalul înregistrărilor

Drumul documentului: antetul în VMDB_DOCS (tip 5100), rândul — blocul de inserare al formei afx00 (afixi.rregan + afix_docs.doc_sld),
care creează fișa în TMDB_AFIX și rândul în registrul A; apoi parametrii fișei. Înregistrări contabile NU se generează:
soldurile sunt deja în jurnal (planul de conturi 1). Sursa valorilor: jurnalul, conturile 123x / 111x și 124x / 113x.
Obiectele fără fișă în modulul vechi primesc parametri propuși (practica firmei pe același cont) — marcați «propunere».
"""
import os as _kos, sys as _ksys  # noqa: E401
_ksys.path.insert(0, _kos.path.dirname(_kos.path.abspath(__file__)))
import kitcfg  # noqa: E402,F401
import datetime
import statistics
import sys
from collections import Counter

sys.path.insert(0, kitcfg.P('project_root', r'Client\scripts'))
import chain  # noqa: E402
import hdb  # noqa: E402

sys.stdout.reconfigure(encoding='utf-8', errors='replace')
D = datetime.date(2025, 12, 31)
NRMAN = 'CONV-31.12.2025'
GR2TMP, GR2 = 'AFIX', 'AFIX_ATTR_GENERAL'
XLS = kitcfg.P('project_root', r'Client\act\MF_CONVERSIE_31122025.xlsx')
CARD = ('GR1', 'GR2', 'GR3', 'GR4', 'GR5', 'GR6', 'GR7', 'GR8', 'DATAINCEXPL', 'NORMAUZURII', 'VALOARERADELICHID', 'CONT_UZUR', 'CONT1_UZUR',
        'GRPKAPITALIZ_F_9', 'GRPTIPMASINA_F_14', 'UZUR_SC', 'UZUR_SC1', 'DATE_BUILD', 'NR_MANUFACTER', 'COD_CATALOG', 'ADDRESS', 'ORAS_S_12')


def uz_acc(c):
    c.execute("select number1, number2 from tms_syss where tip = 'F' and cod = 10 and cod1 > 0")
    return {int(a): int(b) for a, b in c if a}


def collect(c):
    """Lista obiectelor de convertit: [dict] cu valoarea, uzura, secția, fișa veche sau propunerea."""
    m = uz_acc(c)
    val, uz, dep, first = {}, {}, {}, {}
    # Soldurile se iau din motorul de solduri al UNA (un$sld, planul de conturi 1), nu din suma rândurilor jurnalului: jurnalul are și
    # rânduri de serviciu ale transferului de solduri (SPTYPE 1 și 2), pe care suma directă le-ar dubla.
    c.execute("begin un$sld.make(pdata => :d, sTableName => 'cv_ff', pFilt => 'ACD', pcont => '123 111', pNrCM => '1'); "
              "un$sld.make(pdata => :d, sTableName => 'cv_uz', pFilt => 'AC', pcont => '124 113', pNrCM => '1'); end;", d=D)
    c.execute("select id, cont, sc, dep, round(sum(suma), 2) from xsld where id in ('cv_ff', 'cv_uz') group by id, cont, sc, dep")
    for i, dt, sc, dp, s in c.fetchall():
        s = s or 0
        if i == 'cv_ff' and dt in m:
            val.setdefault(sc, Counter())[dt] += s
            dep.setdefault(sc, Counter())[dp or 0] += s
        elif i == 'cv_uz':
            uz.setdefault(sc, Counter())[dt] += s
    c.execute("select dtsc, min(data) from tmdb_cm where dtnrcm = 1 and sptype = 0 and suma > 0 and data <= :d "
              "and (dt between 1230 and 1239 or dt between 1110 and 1119) group by dtsc", d=D)
    first = dict(c.fetchall())
    c.execute("select cod, %s from tms_afx" % ', '.join(CARD))
    card = {r[0]: dict(zip(CARD, r[1:])) for r in c}
    c.execute("select cod, denumirea, codvechi from tms_univers where tip in ('F', 'M', 'T')")
    uni = {r[0]: (r[1], r[2]) for r in c}
    # practica firmei pe cont: norma mediană, contul și analitica de cheltuieli cele mai dese, grupa fiscală cea mai deasă
    prac = {}
    for sc, v in val.items():
        k = card.get(sc)
        acc = max(v, key=lambda a: v[a])
        if k and round(sum(v.values()), 2) > 0 and k['NORMAUZURII']:
            prac.setdefault(acc, []).append(k)
    rule = {}
    for acc, ks in prac.items():
        rule[acc] = {'NORMAUZURII': round(statistics.median(k['NORMAUZURII'] for k in ks), 4),
                     'CONT_UZUR': Counter(k['CONT_UZUR'] for k in ks if k['CONT_UZUR']).most_common(1)[0][0],
                     'UZUR_SC': (Counter(k['UZUR_SC'] for k in ks if k['UZUR_SC']).most_common(1) or [(0, 0)])[0][0],
                     'GR5': (Counter(k['GR5'] for k in ks if k['GR5']).most_common(1) or [(0, 0)])[0][0], 'n': len(ks)}
    out = []
    for sc in sorted(val, key=lambda x: (x is None, x)):
        v = {a: round(s, 2) for a, s in val[sc].items() if abs(s) > 0.005}
        if not v or sc is None:
            continue
        acc = max(v, key=lambda a: v[a])
        sv = round(sum(v.values()), 2)
        su = round(-sum(uz.get(sc, {}).values()), 2)
        if sv <= 0:
            continue
        k = card.get(sc)
        o = {'cod': sc, 'den': (uni.get(sc) or ('', ''))[0], 'inv': (uni.get(sc) or ('', ''))[1], 'cont': acc, 'ct': m[acc], 'val': sv, 'uz': su,
             'dep': max(dep[sc], key=lambda x: dep[sc][x]), 'multi': len(v) > 1, 'src': 'fișa veche' if k else 'propunere'}
        if k:
            o.update(k)
            if not o['DATAINCEXPL']:
                o['DATAINCEXPL'] = first.get(sc)
        else:
            r = rule.get(acc) or {'NORMAUZURII': None, 'CONT_UZUR': 0, 'UZUR_SC': 0, 'GR5': 0}
            o.update({x: None for x in CARD})
            o.update({'DATAINCEXPL': first.get(sc), 'NORMAUZURII': r['NORMAUZURII'], 'CONT_UZUR': r['CONT_UZUR'], 'UZUR_SC': r['UZUR_SC'], 'GR5': r['GR5'],
                      'GR3': 1, 'GR6': 1})
        out.append(o)
    return out, rule


def plan(con):
    from openpyxl import Workbook
    c = chain.session(con)
    rows, rule = collect(c)
    con.rollback()
    print('reguli pentru obiectele fără fișă (cont: normă mediană, cont cheltuieli, analitică, grupă fiscală, din câte fișe):')
    for a in sorted(rule):
        print('   ', a, rule[a])
    wb = Workbook()
    s = wb.active
    s.title = 'Sumar'
    s.append(['Registrul de conversie a mijloacelor fixe — CLIENT (copia de test), la %s' % D.strftime('%d.%m.%Y')])
    s.append(['Sursa: soldurile motorului UNA (un$sld), planul de conturi 1; valoarea — 123x / 111x, uzura acumulată — 124x / 113x. Proiect, de confirmat de contabilul-șef.'])
    s.append([])
    s.append(['Cont', 'Obiecte', 'Valoare de intrare', 'Uzură acumulată', 'din care fără fișă veche', 'valoarea lor'])
    for a in sorted({o['cont'] for o in rows}):
        g = [o for o in rows if o['cont'] == a]
        p = [o for o in g if o['src'] == 'propunere']
        s.append([a, len(g), round(sum(o['val'] for o in g), 2), round(sum(o['uz'] for o in g), 2), len(p), round(sum(o['val'] for o in p), 2)])
    p = [o for o in rows if o['src'] == 'propunere']
    s.append(['Total', len(rows), round(sum(o['val'] for o in rows), 2), round(sum(o['uz'] for o in rows), 2), len(p), round(sum(o['val'] for o in p), 2)])
    s.append([])
    s.append(['Parametrii propuși pentru obiectele fără fișă (practica firmei pe același cont):'])
    s.append(['Cont', 'Norma anuală (mediana)', 'Termen, luni', 'Cont cheltuieli', 'Analitica', 'Grupa fiscală', 'Din câte fișe'])
    for a in sorted(rule):
        r = rule[a]
        s.append([a, r['NORMAUZURII'], round(12 / r['NORMAUZURII']), r['CONT_UZUR'], r['UZUR_SC'], r['GR5'], r['n']])
    for col, wd in zip('ABCDEFG', (10, 22, 20, 18, 24, 16, 14)):
        s.column_dimensions[col].width = wd
    w = wb.create_sheet('Conversie')
    head = ['Cod', 'Nr. inventar', 'Denumirea', 'Cont', 'Cont uzură', 'Valoare de intrare', 'Uzură acumulată', 'Secția (cod)', 'Data intrării în exploatare',
            'Norma anuală', 'Termen, luni', 'Cont cheltuieli', 'Analitica cheltuielilor', 'Tip uzură (F/11)', 'Grupa fiscală (F/5)', 'Sursa parametrilor']
    w.append(head)
    for o in rows:
        n = o['NORMAUZURII']
        w.append([o['cod'], o['inv'], o['den'], o['cont'], o['ct'], o['val'], o['uz'], o['dep'], o['DATAINCEXPL'].date() if o['DATAINCEXPL'] else None,
                  n, round(12 / n) if n else None, o['CONT_UZUR'], o['UZUR_SC'], o['GR3'] or 1, o['GR5'], o['src']])
    for i, wd in enumerate((9, 12, 46, 8, 8, 16, 16, 9, 13, 9, 8, 10, 12, 8, 8, 14), 1):
        w.column_dimensions[w.cell(1, i).column_letter].width = wd
    w.freeze_panes = 'D2'
    wb.save(XLS)
    print('obiecte de convertit:', len(rows), 'din care cu propunere:', sum(1 for o in rows if o['src'] == 'propunere'),
          'valoare:', round(sum(o['val'] for o in rows), 2), 'uzură:', round(sum(o['uz'] for o in rows), 2))
    print('fără normă:', [(o['cod'], o['cont'], o['src']) for o in rows if not o['NORMAUZURII']][:20])
    print('pe mai multe conturi:', [o['cod'] for o in rows if o['multi']])
    print('pe conturi:', sorted(Counter(o['cont'] for o in rows).items()))


def doc(con, c):
    c.execute("select cod from tmdb_docs where sysfid = 5100 and nrmanual = :n", n=NRMAN)
    r = c.fetchone()
    if r:
        return r[0]
    v = c.var(int)
    c.execute("insert into vmdb_docs (cod, tip, sysfid, datamanual, nrmanual, valuta, isgfc, nrset, codf) values (ID_TMDB_DOCS.nextval, 'F', 5100, :d, :n, 'LEI', 1, 1, 0) "
              "returning cod into :c", d=D, n=NRMAN, c=v)
    cod = v.getvalue()[0]
    chain.log(c, 'af_conv', 'document nou %s tip 5100 (afx00) din %s, %s' % (cod, D, NRMAN))
    con.commit()
    print('document nou', cod)
    return cod


# Blocul de inserare al formei (afix_docs.doc_sld cu rsqa_ins) creează fișa numai pentru un cod nou sau pentru un cod care are deja
# o fișă AFIX; pentru codurile existente ale CLIENT (pe ele stau soldurile din jurnal) lasă COD gol și cade. De aceea fișa se creează
# direct în TMDB_AFIX (valorile implicite le pune triggerul TR_TMDB_AFIX_CHECK), iar rândul registrului — cum îl scrie sagi_rega.
INS = """begin
 insert into tmdb_afix (nrdoc, cod, dataincexpl) values (:nrdoc, :cod, :dexp);
 insert into tmdb_reg_a (nrdoc, nrdoc1, dt, dt1, dtsc0, dtsc1, ct, suma0, suma1, dtstr0, ctstr9)
 values (:nrdoc, :cod, :dt, 0, :cod, :dep, :ct, :val, :uz, :den, :inv);
end;"""
UPD = """update tmdb_afix set fgr1 = nvl(:g1, fgr1), fgr2 = nvl(:g2, fgr2), fgr3 = :g3, fgr4 = nvl(:g4, fgr4), fgr5 = nvl(:g5, fgr5), fgr6 = :g6,
 fgr7 = nvl(:g7, fgr7), fgr8 = nvl(:g8, fgr8), dataincexpl = :dexp, datastart = :dd, normauzurii = :norm, term = :term, coef = 0,
 valoareradelichid = nvl(:lich, 0), cont_uzur = nvl(:cu, 0), cont1_uzur = nvl(:cu1, 0), uzur_sc = nvl(:usc, 0), uzur_sc1 = nvl(:usc1, 0),
 grpkapitaliz_f_9 = nvl(:kap, grpkapitaliz_f_9), grptipmasina_f_14 = nvl(:tm, grptipmasina_f_14), date_build = :db, nr_manufacter = :nm,
 cod_catalog = nvl(:cat, cod_catalog), address = :adr, oras_s_12 = nvl(:oras, oras_s_12), data_incep_term = null,
 dtdep_uz = (select nvl(max(dtsc1), 0) from tmdb_reg_a r where r.nrdoc = :nrdoc and r.nrdoc1 = :cod)
 where nrdoc = :nrdoc and cod = :cod"""


def load(con, limit=None):
    c = chain.session(con)
    c.execute("alter session set nls_date_format = 'DD.MM.YYYY'")
    rows, _ = collect(c)
    nr = doc(con, c)
    dd = datetime.datetime(D.year, D.month, D.day)
    c.execute("begin envun4.envsetvalue('UN$NRDOC', :n); envun4.envsetvalue('UN$SYSFID', '5100'); envun4.envsetvalue('UN$DATADOC', :d); "
              "envun4.envsetvalue('UN$DOCNRSET', '1'); afix_ini.load; end;", n=str(nr), d=D.strftime('%d.%m.%Y') + ' 00:00:00')
    c.execute("select nrdoc1 from tmdb_reg_a where nrdoc = :n", n=nr)
    have = {r[0] for r in c}
    todo = [o for o in rows if o['cod'] not in have]
    if limit:
        todo = todo[:limit]
    ok = 0
    for o in todo:
        try:
            # GR2 = setul de atribute al fișei; coloana are 5 caractere până la pachetul C29, deci valoare provizorie scurtă (GR2TMP),
            # care se înlocuiește cu «AFIX_ATTR_GENERAL» prin «python af_conv.py gr2» după lărgirea coloanei
            c.execute("update tms_univers set gr2 = :g where cod = :c and gr2 is null", g=GR2TMP, c=o['cod'])
            c.execute(INS, nrdoc=nr, cod=o['cod'], dexp=o['DATAINCEXPL'] or dd, val=o['val'], uz=o['uz'], dt=o['cont'], dep=o['dep'],
                      den=(o['den'] or '')[:250], ct=o['ct'], inv=o['inv'])
            n = o['NORMAUZURII']
            c.execute(UPD, g1=o['GR1'], g2=o['GR2'], g3=o['GR3'] or 1, g4=o['GR4'], g5=o['GR5'], g6=o['GR6'] or 1, g7=o['GR7'], g8=o['GR8'],
                      dexp=o['DATAINCEXPL'] or dd, dd=dd, norm=n or 0, term=round(12 / n) if n else 0, lich=o['VALOARERADELICHID'], cu=o['CONT_UZUR'],
                      cu1=o['CONT1_UZUR'], usc=o['UZUR_SC'], usc1=o['UZUR_SC1'], kap=o['GRPKAPITALIZ_F_9'], tm=o['GRPTIPMASINA_F_14'], db=o['DATE_BUILD'],
                      nm=o['NR_MANUFACTER'], cat=o['COD_CATALOG'], adr=o['ADDRESS'], oras=o['ORAS_S_12'], nrdoc=nr, cod=o['cod'])
            if c.rowcount != 1:
                raise RuntimeError('fișa TMDB_AFIX nu a fost creată (rânduri: %s)' % c.rowcount)
            con.commit()
            ok += 1
        except Exception as e:  # noqa: BLE001
            con.rollback()
            print('EROARE la', o['cod'], o['den'][:40], '|', ' | '.join(str(e).splitlines()[:4])[:500])
            if ok == 0:
                break
    chain.log(c, 'af_conv', 'documentul %s: %d rânduri de sold încărcate (afx00, %s)' % (nr, ok, NRMAN))
    con.commit()
    print('încărcate:', ok, 'din', len(todo))


def fix(con):
    """Aduce documentul deja încărcat la soldurile motorului UNA: sumele și parametrii obiectelor cu sold; obiectele fără sold rămân
    ca fișe «nu funcționează» (FGR6 = 2) cu sume zero — nimic nu se șterge."""
    c = chain.session(con)
    c.execute("alter session set nls_date_format = 'DD.MM.YYYY'")
    rows, _ = collect(c)
    con.rollback()
    nr = doc(con, c)
    dd = datetime.datetime(D.year, D.month, D.day)
    c.execute("begin envun4.envsetvalue('UN$NRDOC', :n); envun4.envsetvalue('UN$SYSFID', '5100'); envun4.envsetvalue('UN$DATADOC', :d); "
              "envun4.envsetvalue('UN$DOCNRSET', '1'); afix_ini.load; end;", n=str(nr), d=D.strftime('%d.%m.%Y') + ' 00:00:00')
    c.execute("select nrdoc1 from tmdb_reg_a where nrdoc = :n", n=nr)
    have = {r[0] for r in c}
    want = {o['cod']: o for o in rows}
    n1 = n0 = 0
    for cod in sorted(have):
        o = want.get(cod)
        if o:
            c.execute("update tmdb_reg_a set dt = :dt, ct = :ct, dtsc1 = :dep, suma0 = :val, suma1 = :uz where nrdoc = :n and nrdoc1 = :c",
                      dt=o['cont'], ct=o['ct'], dep=o['dep'], val=o['val'], uz=o['uz'], n=nr, c=cod)
            n = o['NORMAUZURII']
            c.execute(UPD, g1=o['GR1'], g2=o['GR2'], g3=o['GR3'] or 1, g4=o['GR4'], g5=o['GR5'], g6=o['GR6'] or 1, g7=o['GR7'], g8=o['GR8'],
                      dexp=o['DATAINCEXPL'] or dd, dd=dd, norm=n or 0, term=round(12 / n) if n else 0, lich=o['VALOARERADELICHID'], cu=o['CONT_UZUR'],
                      cu1=o['CONT1_UZUR'], usc=o['UZUR_SC'], usc1=o['UZUR_SC1'], kap=o['GRPKAPITALIZ_F_9'], tm=o['GRPTIPMASINA_F_14'], db=o['DATE_BUILD'],
                      nm=o['NR_MANUFACTER'], cat=o['COD_CATALOG'], adr=o['ADDRESS'], oras=o['ORAS_S_12'], nrdoc=nr, cod=cod)
            n1 += 1
        else:
            c.execute("update tmdb_reg_a set suma0 = 0, suma1 = 0 where nrdoc = :n and nrdoc1 = :c", n=nr, c=cod)
            c.execute("update tmdb_afix set fgr6 = 2 where nrdoc = :n and cod = :c", n=nr, c=cod)
            n0 += 1
    chain.log(c, 'af_conv', 'documentul %s adus la soldurile un$sld: %d obiecte cu sold actualizate, %d fără sold trecute «nu funcționează» cu sume zero' % (nr, n1, n0))
    con.commit()
    print('actualizate:', n1, '| fără sold (FGR6 = 2, sume zero):', n0, '| de încărcat:', len(set(want) - have))


def check(con):
    c = chain.session(con)
    rows, _ = collect(c)
    con.rollback()
    c.execute("select cod from tmdb_docs where sysfid = 5100 and nrmanual = :n", n=NRMAN)
    nr = c.fetchone()[0]
    c.execute("select count(*), round(sum(suma0), 2), round(sum(suma1), 2) from tmdb_reg_a where nrdoc = :n", n=nr)
    print('registrul A (rânduri, valoare, uzură):', c.fetchone())
    print('jurnal            (obiecte, valoare, uzură):', (len(rows), round(sum(o['val'] for o in rows), 2), round(sum(o['uz'] for o in rows), 2)))
    c.execute("select count(*), sum(case when fgr6 = 1 then 1 else 0 end), min(dataincexpl), max(dataincexpl) from tmdb_afix where nrdoc = :n", n=nr)
    print('fișe TMDB_AFIX (total, în funcțiune, prima / ultima dată de intrare):', c.fetchone())
    c.execute("select count(*) from tmdb_reg_a a where nrdoc = :n and suma0 <> 0", n=nr)
    print('rânduri de registru cu valoare:', c.fetchone()[0])
    c.execute("select dt, count(*), round(sum(suma0), 2), round(sum(suma1), 2) from tmdb_reg_a where nrdoc = :n group by dt order by dt", n=nr)
    for r in c:
        print('   ', r)
    c.execute("select count(*) from tmdb_cm where nrdoc = :n", n=nr)
    print('înregistrări contabile ale documentului (trebuie 0):', c.fetchone()[0])


if __name__ == '__main__':
    con = hdb.dev()
    a = sys.argv[1:]
    if a[:1] == ['plan']:
        plan(con)
    elif a[:1] == ['load']:
        load(con, int(a[1]) if len(a) > 1 else None)
    elif a[:1] == ['check']:
        check(con)
    elif a[:1] == ['fix']:
        fix(con)
    elif a[:1] == ['gr2']:                       # după pachetul C29 (GR2 de 30 de caractere): numele întreg al setului de atribute
        c = con.cursor()
        c.execute("update tms_univers set gr2 = :g where gr2 = :t and cod in (select cod from tmdb_afix)", g=GR2, t=GR2TMP)
        n = c.rowcount
        chain.log(c, 'af_conv', 'TMS_UNIVERS.GR2: %s -> %s la %d obiecte' % (GR2TMP, GR2, n))
        con.commit()
        print('GR2 actualizat la', n, 'obiecte')
    else:
        sys.exit(__doc__)
