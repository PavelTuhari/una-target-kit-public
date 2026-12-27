# -*- coding: utf-8 -*-
r"""Verificarea inaintea recalcularii costului 2171 (principiile UNA «Principii FIFO. Costul efectiv»: stocul >= 0 la sfarsitul lunii,
clasa 8 inchisa, documentele reinregistrate cer recalcularea din nou) — productie CLIENT@prod, NUMAI CITIRE.

    python cost_check.py 2026-10 2026-11     # -> Client\act\COST_VERIFICARE_2026-10_2026-11.xlsx (+ copie in <SECRETS_DIR>\act)

Foile: «Index» (RO / RU / EN), «Intrari» (intrarile in 2171 pe luni si tipuri de documente, iulie .. ultima luna), «Stoc negativ»
(pozitiile cu cantitate < 0 la sfarsitul fiecarei luni, pe loc si articol), «Suspecte» (randuri cu cantitate >= 10 000 sau
pret unitar de 5 ori peste / sub pretul mediu al articolului in luna; documentele numite «DE STERS»), «811» (rulajele clasei 8).
"""
import os as _kos, sys as _ksys  # noqa: E401
_ksys.path.insert(0, _kos.path.dirname(_kos.path.abspath(__file__)))
import kitcfg  # noqa: E402,F401
import calendar
import datetime
import shutil
import sys

from openpyxl import Workbook
from openpyxl.styles import Alignment, Font, PatternFill
from openpyxl.utils import get_column_letter

sys.path.insert(0, kitcfg.P('project_root', r'Client\scripts'))
sys.stdout.reconfigure(encoding='utf-8', errors='replace')
import hdb  # noqa: E402

HELP = 'https://xwiki.una.md/bin/view/UNA/Uniacc4_HelpGeneral'
FIFO = 'https://xwiki.una.md/bin/view/UNA/Instructiune_FIFO'


def sheet(wb, title, cols, rows):
    ws = wb.create_sheet(title)
    for j, (h, w) in enumerate(cols, 1):
        cl = ws.cell(1, j, h)
        cl.font, cl.fill = Font(bold=True), PatternFill('solid', fgColor='DDE6F0')
        cl.alignment = Alignment(wrap_text=True, vertical='top')
        ws.column_dimensions[get_column_letter(j)].width = w
    ws.row_dimensions[1].height = 48
    for i, r in enumerate(rows, 2):
        for j, v in enumerate(r, 1):
            cl = ws.cell(i, j, v)
            if isinstance(v, float):
                cl.number_format = '#,##0.00'
    ws.freeze_panes = 'A2'
    if rows:
        ws.auto_filter.ref = 'A1:%s%d' % (get_column_letter(len(cols)), len(rows) + 1)
    return ws


def main():
    months = sys.argv[1:]
    ends = []
    for m in months:
        y, mo = map(int, m.split('-'))
        ends.append((m, datetime.date(y, mo, 1), datetime.date(y, mo, calendar.monthrange(y, mo)[1])))
    c = hdb.prod().cursor()
    c.execute("""select to_char(x.data,'YYYY-MM'), d.sysfid, x.ct, count(distinct d.cod), round(sum(x.cant),3), round(sum(x.suma),2)
                 from tmdb_cm x join tmdb_docs d on d.cod = x.nrdoc
                 where x.dt = 2171 and x.ct <> 2171 and x.sptype = 0 and x.isvalid is null and x.dtnrcm in (1,3)
                   and x.data between date '2026-07-01' and :e group by to_char(x.data,'YYYY-MM'), d.sysfid, x.ct order by 1, 6 desc""",
              e=ends[-1][2])
    intr = [list(r) for r in c.fetchall()]
    neg = []
    for m, b, e in ends:
        c.execute("""select :m, x.dep, (select denumirea from tms_univers where cod = x.dep), x.sc, (select denumirea from tms_univers where cod = x.sc),
                            round(x.q,3), round(x.s,2) from (
                       select sc, dep, sum(q) q, sum(s) s from (
                         select dtsc sc, dtdep dep, cant q, suma s from tmdb_cm where dt = 2171 and dtnrcm in (1,3) and sptype = 0 and isvalid is null and data <= :e
                         union all select ctsc, ctdep, -cant, -suma from tmdb_cm where ct = 2171 and ctnrcm in (1,3) and sptype = 0 and isvalid is null and data <= :e)
                       group by sc, dep having sum(q) < -0.0005) x order by x.q""", m=m, e=e)
        neg += [list(r) for r in c.fetchall()]
    sus = []
    for m, b, e in ends:
        c.execute("""select :m, d.cod, d.sysfid, to_char(d.datamanual,'DD.MM.YYYY'), d.nrmanual, x.dt, x.ct, x.dtsc,
                            (select denumirea from tms_univers where cod = x.dtsc), x.dtdep, x.cant, x.suma, round(x.suma/nullif(x.cant,0),4), a.p,
                            case when upper(d.nrmanual) like '%STERS%' then 'DE STERS' when abs(x.cant) >= 10000 then 'cantitate >= 10 000'
                                 else 'pret de 5 ori fata de mediu' end
                     from tmdb_cm x join tmdb_docs d on d.cod = x.nrdoc
                     left join (select dtsc, sum(suma)/nullif(sum(cant),0) p from tmdb_cm where dt = 2171 and ct <> 2171 and sptype = 0 and isvalid is null
                                and dtnrcm in (1,3) and data between :b and :e and cant > 0 group by dtsc) a on a.dtsc = x.dtsc
                     where x.dt = 2171 and x.ct <> 2171 and x.sptype = 0 and x.isvalid is null and x.dtnrcm in (1,3) and x.data between :b and :e
                       and (upper(d.nrmanual) like '%STERS%' or abs(x.cant) >= 10000
                            or (a.p > 0 and x.cant > 0 and (x.suma/x.cant > 5*a.p or x.suma/x.cant < a.p/5)))
                     order by x.suma desc""", m=m, b=b, e=e)
        sus += [list(r) for r in c.fetchall()]
    c.execute("""select to_char(x.data,'YYYY-MM'), round(sum(case when x.dt like '811%' then x.suma else 0 end),2),
                        round(sum(case when x.ct like '811%' then x.suma else 0 end),2)
                 from tmdb_cm x where x.sptype = 0 and x.isvalid is null and x.dtnrcm in (1,3) and x.data between date '2026-07-01' and :e
                 and (x.dt like '811%' or x.ct like '811%') group by to_char(x.data,'YYYY-MM') order by 1""", e=ends[-1][2])
    c811 = [list(r) + [round((r[1] or 0) - (r[2] or 0), 2)] for r in c.fetchall()]
    c.execute("select to_char(sysdate,'DD.MM.YYYY HH24:MI') from dual")
    now = c.fetchone()[0]
    wb = Workbook()
    ws = wb.active
    ws.title = 'Index'
    ws.column_dimensions['A'].width, ws.column_dimensions['B'].width = 6, 125
    txt = [('RO', 'Verificarea inaintea recalcularii costului marfurilor 2171, lunile %s (baza de lucru CLIENT, %s). Dupa principiile UNA: la '
                  'sfarsitul lunii stocul trebuie sa fie >= 0, productia (48110, 1217) introdusa, clasa 8 inchisa; altfel recalcularea da preturi '
                  'gresite (si negative). Stoc negativ: %d pozitii; randuri suspecte: %d.'),
           ('RU', 'Проверка перед пересчётом себестоимости товаров 2171, месяцы %s (рабочая база CLIENT, %s). По принципам UNA: на конец месяца '
                  'остаток должен быть >= 0, производство (48110, 1217) внесено, 8-й класс закрыт; иначе пересчёт даёт неверные (и отрицательные) '
                  'цены. Отрицательных остатков: %d позиций; подозрительных строк: %d.'),
           ('EN', 'Check before recalculating the cost of goods 2171, months %s (CLIENT production database, %s). UNA principles: at month end '
                  'stock must be >= 0, production (48110, 1217) entered, class 8 closed; otherwise the recalculation gives wrong (even negative) '
                  'prices. Negative stock: %d positions; suspicious rows: %d.')]
    for i, (l, t) in enumerate(txt, 1):
        ws.cell(i, 1, l).font = Font(bold=True)
        ws.cell(i, 2, t % (', '.join(months), now, len(neg), len(sus))).alignment = Alignment(wrap_text=True, vertical='top')
        ws.row_dimensions[i].height = 62
    ws.cell(5, 2, 'Principii FIFO / Принципы FIFO: ' + FIFO).hyperlink = FIFO
    ws.cell(6, 2, 'Ajutorul UNA / Справка UNA / UNA help: ' + HELP).hyperlink = HELP
    sheet(wb, 'Intrari', [('Luna\nМесяц\nMonth', 9), ('Tip doc.\nТип док.\nDoc type', 10), ('Ct', 7), ('Documente\nДокументов\nDocs', 11),
                          ('Cantitate\nКоличество\nQty', 14), ('Suma\nСумма\nAmount', 16)], intr)
    sheet(wb, 'Stoc negativ', [('Luna\nМесяц\nMonth', 9), ('Loc\nМесто\nPlace', 9), ('Denumirea locului\nМесто\nPlace name', 28),
                               ('Articol\nТовар\nItem', 9), ('Denumirea\nНаименование\nName', 40), ('Cantitate\nКоличество\nQty', 13),
                               ('Suma\nСумма\nAmount', 14)], neg)
    sheet(wb, 'Suspecte', [('Luna\nМесяц\nMonth', 9), ('Document\nДокумент\nDoc', 10), ('Tip\nТип\nType', 9), ('Data\nДата\nDate', 11),
                           ('Nr.', 16), ('Dt', 6), ('Ct', 6), ('Articol\nТовар\nItem', 9), ('Denumirea\nНаименование\nName', 36),
                           ('Loc\nМесто\nPlace', 8), ('Cantitate\nКол-во\nQty', 12), ('Suma\nСумма\nAmount', 15), ('Pret\nЦена\nPrice', 10),
                           ('Pret mediu\nСредняя\nAvg price', 10), ('Motivul\nПричина\nReason', 24)], sus)
    sheet(wb, '811', [('Luna\nМесяц\nMonth', 9), ('Dt 811 (consum)\nДт 811\nDr 811', 16), ('Ct 811 (productie)\nКт 811\nCr 811', 16),
                      ('Sold lunii\nОстаток месяца\nMonth balance', 16)], c811)
    out = kitcfg.P('project_root', r'Client\act\COST_VERIFICARE_%s.xlsx') % '_'.join(months)
    wb.save(out)
    try:
        shutil.copy2(out, kitcfg.P('secrets_dir', r'act'))
    except OSError as e:
        print('copia pe M: nu s-a facut:', e)
    print('stoc negativ: %d, suspecte: %d -> %s' % (len(neg), len(sus), out))


if __name__ == '__main__':
    main()
