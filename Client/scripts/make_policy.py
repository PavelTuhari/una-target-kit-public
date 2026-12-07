# -*- coding: utf-8 -*-
"""Generează documentația contabilă a clientului din datele bazei (CLIENT@test, copia producției) și din sursele deschise:
politica contabilă (proiect), afacerea clientului, analiza rulajelor Dt / Ct (raportul universal aplicat pe corespondențele
existente), colecția «Alte operații» și câte o fișă pe tip de document. Fiecare fișier în trei limbi: *_RO.md, *_RU.md, *_EN.md.

    python rulaj_dtct.py          # întâi datele (..\\work\\rulaj\\*.tsv)
    python make_policy.py         # apoi fișierele -> ..\\politica\\
Datele personale (nume de persoane) nu intră în fișiere; magazinele apar cu denumirea punctului de vânzare."""
import os
import sys
from collections import defaultdict

import pdc_names

sys.stdout.reconfigure(encoding='utf-8', errors='replace')
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
DATA = os.path.join(ROOT, 'work', 'rulaj')
OUT = os.path.join(ROOT, 'politica')
LANGS = ('RO', 'RU', 'EN')
HELP = 'https://xwiki.una.md/bin/view/UNA/Uniacc4_HelpGeneral'
DATE = '13.11.2026'
PERIOD = ('01.01.2024 – 12.11.2026', '01.01.2024 – 12.11.2026', '01.01.2024 – 12.11.2026')
CO = {'name': '<CLIENT>', 'idno': '<IDNO>', 'reg': '<DATA_INREG>'}


def rd(name):
    return [l.rstrip('\n').split('\t') for l in open(os.path.join(DATA, name), encoding='utf-8') if l.strip()]


def num(x):
    try:
        return float(x)
    except ValueError:
        return 0.0


def fm(x, dec=2):
    s = ('{:,.%df}' % dec).format(x).replace(',', ' ')
    return s.replace('.', ',') if dec else s


ACC = {int(r[0]): r for r in rd('conturi.tsv')}           # cont, denumirea (ru), tip, ap, bil, val, n_dt, n_ct …
DTCT = [(int(r[0] or 0), int(r[1] or 0), int(r[2]), num(r[3]), int(r[4])) for r in rd('dtct.tsv')]
DOCS = rd('docs.tsv')                                       # sysfid, name0, name1, n, users, d0, d1
DD = rd('docs_dtct.tsv')                                    # sysfid, name0, name1, dt, ct, n, sum, docs
SUB = rd('subconturi.tsv')
YEAR = rd('dtct_an.tsv')


def an(c, i):
    """Denumirea contului în limba i (0 RO, 1 RU, 2 EN)."""
    if not c:
        return ('— (fără corespondent)', '— (без корреспонденции)', '— (no counter-account)')[i]
    if i == 1:
        return (ACC.get(c) or ['', '?'])[1]
    t = pdc_names.N.get(c)
    return t[i // 2] if t else (ACC.get(c) or ['', '?'])[1]


def acc(c, i):
    return '%s %s' % (c or '', an(c, i)) if c else an(c, i)


# ---------------------------------------------------------------- categoriile operațiilor (după clasele conturilor)
CAT = [
    ('inchidere', lambda d, t: str(d) in ('3511', '3331') or str(t) in ('3511', '3331') or (str(d) == '7112' and str(t)[:2] == '81'),
     ('Închiderea conturilor: rezultatul financiar, repartizarea costurilor de producție', 'Закрытие счетов: финансовый результат, распределение производственных затрат', 'Closing entries: financial result, allocation of production costs')),
    ('transfer', lambda d, t: str(d)[:2] == '21' and str(t)[:2] == '21',
     ('Reclasificarea stocurilor între conturi', 'Перевод запасов между счетами', 'Reclassification of stocks between accounts')),
    ('consum', lambda d, t: str(d)[:2] in ('81', '71', '72', '73', '83') and str(t)[:2] in ('21', '25') and str(d) not in ('8300', '8301'),
     ('Consumul stocurilor (materiale, piese, mărfuri) în producție și cheltuieli', 'Списание запасов (материалы, запчасти, товары) в производство и расходы', 'Write-off of stocks (materials, parts, goods) to production and expenses')),
    ('productie', lambda d, t: str(d)[:3] in ('215', '216', '211', '217') and str(t)[:2] == '81',
     ('Producția și restituirea în stoc (Dt stoc / Ct 81xx)', 'Выпуск и возврат на склад (Дт запасы / Кт 81xx)', 'Production output and returns to stock (Dt stock / Ct 81xx)')),
    ('salarii', lambda d, t: str(t)[:3] in ('531',) and str(d)[:1] in ('7', '8', '2'),
     ('Calculul salariilor înregistrat manual (Ct 531x)', 'Начисление зарплаты, проведённое вручную (Кт 531x)', 'Payroll accruals posted manually (Ct 531x)')),
    ('retineri', lambda d, t: str(d)[:3] == '531',
     ('Rețineri și achitări din salarii (Dt 531x)', 'Удержания и выплаты из зарплаты (Дт 531x)', 'Payroll deductions and settlements (Dt 531x)')),
    ('contributii', lambda d, t: str(t) in ('5331', '5333') and str(d)[:1] in ('7', '8'),
     ('Contribuțiile angajatorului (CAS, CNAM)', 'Взносы работодателя (соцфонд, медстрах)', 'Employer contributions (social, health)')),
    ('incasari', lambda d, t: str(d)[:2] == '24' and str(t)[:2] == '24',
     ('Mișcarea banilor între case, POS și bancă', 'Движение денег между кассами, POS и банком', 'Cash movements between tills, POS and bank')),
    ('impozite', lambda d, t: str(t)[:3] in ('534',) or str(d)[:3] in ('534', '225', '226'),
     ('Impozite și TVA (corecții, regularizări)', 'Налоги и НДС (корректировки, взаимозачёты)', 'Taxes and VAT (adjustments, offsets)')),
    ('mijloace_fixe', lambda d, t: str(d)[:2] in ('12', '13') or str(t)[:2] in ('12', '13') or str(t) in ('2141',) or str(d) in ('2132',),
     ('Mijloace fixe, OMVSD și investiții', 'Основные средства, МБП и капвложения', 'Fixed assets, low-value items and investments')),
    ('corectari', lambda d, t: str(d) in ('8300', '8301', '8888', '3312', '3311', '7311') or str(t) in ('8300', '8301', '8888', '3312', '3311'),
     ('Corectări, resortare și conturi intermediare', 'Корректировки, пересортица и промежуточные счета', 'Corrections, re-grading and intermediate accounts')),
    ('decontari', lambda d, t: str(d)[:2] in ('52', '22', '51', '41') or str(t)[:2] in ('52', '22', '51', '41'),
     ('Decontări cu furnizori, clienți, avansuri și împrumuturi', 'Расчёты с поставщиками, покупателями, авансы и займы', 'Settlements with suppliers, customers, advances and loans')),
    ('venituri', lambda d, t: str(t)[:1] == '6' or str(d)[:1] == '6',
     ('Venituri din alte operații', 'Доходы по прочим операциям', 'Income from other operations')),
    ('altele', lambda d, t: True, ('Alte corespondențe', 'Прочие корреспонденции', 'Other combinations')),
]


def cat_of(d, t):
    for k, f, _ in CAT:
        if f(d, t):
            return k
    return 'altele'


CATN = {k: n for k, _, n in CAT}


# ---------------------------------------------------------------- scrierea
def head(i, title):
    sub = ('Întreprinderea: **%s**, IDNO %s · baza CLIENT (copia de test CLIENT@test, date din producție) · perioada analizată %s · generat %s'
           % (CO['name'], CO['idno'], PERIOD[0], DATE),
           'Предприятие: **%s**, IDNO %s · база CLIENT (тестовая копия CLIENT@test, данные прода) · анализируемый период %s · создано %s'
           % (CO['name'], CO['idno'], PERIOD[1], DATE),
           'Company: **%s**, IDNO %s · CLIENT database (test copy CLIENT@test, production data) · period analysed %s · generated %s'
           % (CO['name'], CO['idno'], PERIOD[2], DATE))[i]
    lnk = ('Ajutorul UNA', 'Справка UNA', 'UNA help')[i]
    return '# %s\n\n%s\n\n[%s](%s)\n\n' % (title, sub, lnk, HELP)


def foot(i):
    return '\n---\n\n%s: [%s](%s)\n' % (('Ajutorul UNA', 'Справка UNA', 'UNA help')[i], HELP, HELP)


def table(hdr, rows):
    s = '| ' + ' | '.join(hdr) + ' |\n|' + '---|' * len(hdr) + '\n'
    for r in rows:
        s += '| ' + ' | '.join(str(x).replace('|', '/') for x in r) + ' |\n'
    return s + '\n'


def save(rel, texts):
    """texts: (ro, ru, en) -> <rel>_RO.md …"""
    os.makedirs(os.path.dirname(os.path.join(OUT, rel)), exist_ok=True)
    for i, L in enumerate(LANGS):
        with open(os.path.join(OUT, '%s_%s.md' % (rel, L)), 'w', encoding='utf-8') as fh:
            fh.write(texts[i])
    FILES.append(rel)


FILES = []
T = lambda ro, ru, en: (ro, ru, en)    # noqa: E731


def doc_name(sid, i):
    for r in DOCS:
        if r[0] == str(sid):
            return r[2] if i == 0 and r[2] else r[1]
    return str(sid)


TOTAL_N = sum(r[2] for r in DTCT)
DOCN = {r[0]: r for r in DOCS}


# ================================================================ 1. afacerea clientului
def afacerea():
    shops = [s for s in SUB if s[0] == '2417' and int(s[3]) + int(s[4]) > 0]
    vat = [s for s in SUB if s[0] == '5342' and int(s[3]) + int(s[4]) > 0]
    top = sorted(DOCS, key=lambda r: -int(r[3]))[:15]
    out = []
    for i in range(3):
        s = head(i, T('Afacerea clientului', 'Бизнес заказчика', 'The customer\'s business')[i])
        s += '## %s\n\n' % T('1. Date de identificare', '1. Идентификационные данные', '1. Identification')[i]
        s += table(T(('Ce', 'Valoare', 'Sursa'), ('Что', 'Значение', 'Источник'), ('Item', 'Value', 'Source'))[i], [
            (T('Denumirea', 'Название', 'Name')[i], CO['name'], T('configurator, nodul COMPANY', 'конфигуратор, узел COMPANY', 'configurator, node COMPANY')[i]),
            ('IDNO', CO['idno'], 'COMPANY.CODFISCAL; idno.md'),
            (T('Cod TVA', 'Код НДС', 'VAT code')[i], T('există în configurator (plătitor de TVA)', 'есть в конфигураторе (плательщик НДС)', 'present in the configurator (VAT payer)')[i], 'COMPANY.CODTVA'),
            (T('Înregistrată', 'Зарегистрирована', 'Registered')[i], CO['reg'], 'https://www.idno.md/companie?idno=<IDNO>'),
            (T('Sediul', 'Адрес', 'Seat')[i], T('mun. Chișinău, sectorul Centru', 'мун. Кишинёв, сектор Центр', 'Chișinău, Centru district')[i], 'idno.md'),
        ])
        s += '## %s\n\n' % T('2. Genuri de activitate declarate (CAEM)', '2. Заявленные виды деятельности (CAEM)', '2. Declared activities (CAEM)')[i]
        s += T('Conform idno.md (codurile vechi CAEM-1 și noi CAEM-2 amestecate; activitatea principală nu este indicată):\n\n',
               'По данным idno.md (старые коды CAEM-1 и новые CAEM-2 вперемешку; основной вид не указан):\n\n',
               'According to idno.md (old CAEM-1 and new CAEM-2 codes mixed; the main activity is not indicated):\n\n')[i]
        s += table(T(('Cod', 'Activitate'), ('Код', 'Деятельность'), ('Code', 'Activity'))[i], [
            ('1051', T('Fabricarea produselor lactate și a brânzeturilor', 'Производство молочных продуктов и сыров', 'Dairy products and cheese')[i]),
            ('4633', T('Comerț cu ridicata al produselor lactate, ouălor, uleiurilor', 'Оптовая торговля молочными продуктами, яйцами, маслами', 'Wholesale of dairy products, eggs, oils')[i]),
            ('15890', T('Fabricarea altor produse alimentare', 'Производство прочих пищевых продуктов', 'Other food products')[i]),
            ('51380', T('Comerț cu ridicata al altor produse alimentare', 'Оптовая торговля прочими продуктами питания', 'Wholesale of other food')[i]),
            ('52110', T('Comerț cu amănuntul în magazine nespecializate (alimente)', 'Розница в неспециализированных магазинах (продукты)', 'Retail in non-specialised stores (food)')[i]),
            ('50100–50300', T('Vânzarea, deservirea și repararea autovehiculelor, piese', 'Продажа, обслуживание и ремонт авто, запчасти', 'Sale, service and repair of vehicles, parts')[i]),
            ('55300, 63300, 72200, 74400', T('Restaurante, agenții de turism, software, publicitate', 'Рестораны, турагентства, ПО, реклама', 'Restaurants, travel agencies, software, advertising')[i]),
            (T('licențiat', 'лицензия', 'licensed')[i], T('Construcția clădirilor și rețelelor, reconstrucție', 'Строительство зданий и сетей, реконструкция', 'Construction of buildings and networks, reconstruction')[i]),
        ])
        s += '## %s\n\n' % T('3. Ce face întreprinderea, după datele din bază', '3. Чем занимается предприятие — по данным базы', '3. What the company does — from the database')[i]
        n2171 = ACC[2171][6:8]
        s += '\n'.join('- ' + x for x in T(
            ['**Comerț cu produse alimentare, în principal lactate**: contul de mărfuri 2171 are %s înregistrări în perioadă; vânzările se înregistrează cu TVA 8 %% (cota produselor lactate) mult mai des decât cu 20 %%; schemele salvate ale utilizatorilor poartă nume de produse (lapte, unt, sulguni, «lactate»).' % fm(int(n2171[0]) + int(n2171[1]), 0),
             '**Rețea de puncte de vânzare cu amănuntul (buticuri, gherete în piețe)**: contul de casă 2417 are %d subconturi, %d cu rulaje în perioadă; încasările cu cardul trec prin 2451 «bani în drum».' % (len([x for x in SUB if x[0] == '2417']), len(shops)),
             '**Comerț cu ridicata** către persoane juridice (documentul «Продажа без Прайс-Листа ЮРИДИЧЕСКИЕ ЛИЦА»), achiziții de la firme din RM și import cu vămuire.',
             '**Producție proprie**: materie primă 2111, producție în curs 2151, costuri directe 8111 — consumul și producția se înregistrează prin documentul «01-ПРОЧИЕ ОПЕРАЦИИ (R)».',
             '**Alte venituri**: arenda curentă (6122), venituri «Passepartout» (6114), diferențe de curs (6223); credite bancare pe termen lung (4111) cu dobânzi (7145).',
             '**Salarii**: în bază nu se folosește modulul de salarii; calculul se face în afara sistemului și se înregistrează manual (Ct 5311, 5331, 5333, 5347) prin «Alte operații».'],
            ['**Торговля продуктами питания, в основном молочными**: товарный счёт 2171 — %s проводок за период; продажи проводятся с НДС 8 %% (ставка молочной продукции) намного чаще, чем с 20 %%; сохранённые схемы пользователей названы по товарам (молоко, масло, сулугуни, «lactate»).' % fm(int(n2171[0]) + int(n2171[1]), 0),
             '**Сеть розничных точек (бутики, киоски на рынках)**: у кассового счёта 2417 — %d субсчетов, с оборотами за период — %d; оплаты картой идут через 2451 «переводы в пути».' % (len([x for x in SUB if x[0] == '2417']), len(shops)),
             '**Оптовая торговля** с юрлицами (документ «Продажа без Прайс-Листа ЮРИДИЧЕСКИЕ ЛИЦА»), закупки у фирм РМ и импорт с растаможкой.',
             '**Собственное производство**: сырьё 2111, незавершённое производство 2151, прямые затраты 8111 — списание и выпуск проводятся документом «01-ПРОЧИЕ ОПЕРАЦИИ (R)».',
             '**Прочие доходы**: текущая аренда (6122), доходы «Passepartout» (6114), курсовые разницы (6223); долгосрочные банковские кредиты (4111) с процентами (7145).',
             '**Зарплата**: модуль зарплаты в базе не используется; расчёт делается вне системы и проводится вручную (Кт 5311, 5331, 5333, 5347) через «Прочие операции».'],
            ['**Food trade, mainly dairy**: goods account 2171 has %s entries in the period; sales are posted with 8 %% VAT (the dairy rate) far more often than with 20 %%; users\' saved report schemas are named after products (milk, butter, suluguni, «lactate»).' % fm(int(n2171[0]) + int(n2171[1]), 0),
             '**Retail network (boutiques, market kiosks)**: cash account 2417 has %d sub-accounts, %d with turnover in the period; card payments go through 2451 «cash in transit».' % (len([x for x in SUB if x[0] == '2417']), len(shops)),
             '**Wholesale** to legal entities (document «Продажа без Прайс-Листа ЮРИДИЧЕСКИЕ ЛИЦА»), purchases from Moldovan firms and imports with customs clearance.',
             '**Own production**: raw materials 2111, work in progress 2151, direct costs 8111 — consumption and output are posted with the document «01-ПРОЧИЕ ОПЕРАЦИИ (R)».',
             '**Other income**: current lease (6122), «Passepartout» revenue (6114), FX differences (6223); long-term bank loans (4111) with interest (7145).',
             '**Payroll**: the payroll module is not used; payroll is computed outside the system and posted manually (Ct 5311, 5331, 5333, 5347) through «Other operations».'])[i]) + '\n\n'
        s += '### %s\n\n' % T('Punctele de vânzare cu rulaje (subconturile 2417)', 'Торговые точки с оборотами (субсчета 2417)', 'Sales points with turnover (2417 sub-accounts)')[i]
        s += table(T(('Subcont', 'Punct de vânzare', 'Înregistrări Dt', 'Înregistrări Ct'), ('Субсчёт', 'Точка', 'Проводок Дт', 'Проводок Кт'), ('Sub-account', 'Sales point', 'Dt entries', 'Ct entries'))[i],
                   [(x[1], x[2], fm(int(x[3]), 0), fm(int(x[4]), 0)) for x in shops])
        s += '### %s\n\n' % T('Cotele TVA folosite (subconturile 5342)', 'Применяемые ставки НДС (субсчета 5342)', 'VAT rates used (5342 sub-accounts)')[i]
        s += table(T(('Subcont', 'Cota', 'Înregistrări Dt', 'Înregistrări Ct'), ('Субсчёт', 'Ставка', 'Проводок Дт', 'Проводок Кт'), ('Sub-account', 'Rate', 'Dt entries', 'Ct entries'))[i],
                   [(x[1], x[2], fm(int(x[3]), 0), fm(int(x[4]), 0)) for x in vat])
        s += '## %s\n\n' % T('4. Documentele cele mai folosite', '4. Самые используемые документы', '4. Most used documents')[i]
        s += table(T(('DB ID', 'Document', 'Număr', 'Utilizatori'), ('DB ID', 'Документ', 'Количество', 'Пользователей'), ('DB ID', 'Document', 'Count', 'Users'))[i],
                   [(r[0], r[2] or r[1], fm(int(r[3]), 0), r[4]) for r in top])
        s += '## %s\n\n' % T('5. Ce nu s-a găsit în surse deschise', '5. Что не найдено в открытых источниках', '5. Not found in open sources')[i]
        s += T('Numărul de angajați, cifra de afaceri, statutul TVA în registrul public, adresele magazinelor (cele de mai sus sunt din planul de conturi al bazei). '
               'Site-ul client.md este o pagină veche (2007) cu secțiunile «Client Imagine», «Passepartout», «Comert». **Profilul de mai sus este dedus din date și trebuie confirmat de client.**\n',
               'Численность, оборот, статус НДС в открытом реестре, адреса магазинов (те, что выше, — из плана счетов базы). '
               'Сайт client.md — старая страница (2007) с разделами «Client Imagine», «Passepartout», «Comert». **Профиль выше выведен из данных и должен быть подтверждён клиентом.**\n',
               'Headcount, turnover, VAT status in the public register, shop addresses (those above come from the database chart of accounts). '
               'The site client.md is an old page (2007) with sections «Client Imagine», «Passepartout», «Comert». **The profile above is inferred from data and must be confirmed by the customer.**\n')[i]
        out.append(s + foot(i))
    save('afacerea_clientului', out)


# ================================================================ 2. politica contabilă (proiect)
def politica():
    out = []
    for i in range(3):
        s = head(i, T('Politica contabilă — proiect', 'Учётная политика — проект', 'Accounting policy — draft')[i])
        s += '> ' + T('**Proiect generat de agent** din datele bazei, configurator și surse deschise. Nu este aprobat: îl aprobă administratorul prin ordin, la propunerea contabilului-șef. Punctele marcate «de confirmat» cer decizia întreprinderii.',
                      '**Проект, созданный агентом** по данным базы, конфигуратора и открытых источников. Не утверждён: утверждается приказом руководителя по предложению главного бухгалтера. Пункты «уточнить» требуют решения предприятия.',
                      '**Draft generated by the agent** from the database, the configurator and open sources. Not approved: it is approved by order of the manager on the chief accountant\'s proposal. Items marked «to confirm» need the company\'s decision.')[i] + '\n\n'
        rows = T([
            ('1. Cadrul normativ', 'Legea contabilității și raportării financiare nr. 287/2017; Standardele Naționale de Contabilitate (Ordinul MF nr. 118/2013); Planul general de conturi contabile (Ordinul MF nr. 119/2013, în vigoare din 01.01.2014); Codul fiscal.', 'de verificat redacțiile în vigoare'),
            ('2. Planul de conturi', 'Baza folosește conturi cu 4 cifre din planul vechi (2171, 5311, 8111 …) plus conturi proprii (2215 «Dt Marfa», 8300, 8301, 8888) și subconturi pe magazine (2417), pe cote TVA (5342). Raportarea financiară se face după planul din 2014.', 'de confirmat: corespondența conturilor cu planul din 2014 sau trecerea la planul nou'),
            ('3. Organizarea', 'Contabilitatea se ține în UNA: documente → înregistrări (jurnalul TMDB_CM, câte un rând pe corespondență). Operațiile care nu au document specializat se înregistrează prin «01-ПРОЧИЕ ОПЕРАЦИИ (R)» — vezi colecția «Alte operații».', ''),
            ('4. Stocuri', 'Mărfuri — 2171; materiale — 2111, 2113, 2115, 2118, 2119; OMVSD — 2131 / 2132 cu uzura 2141; producția în curs — 2151. Diferențele de sortiment — actul de resortare (contul 8301); marfa neconformă și reciclarea — 8114. Metoda de evaluare la ieșire: cost identificat, cost mediu ponderat sau FIFO (LIFO nu este permis).', 'de confirmat metoda (în bază nu este fixată ca parametru)'),
            ('5. Mijloace fixe', 'Conturile 1231–1237, uzura 1242–1246; punerea în funcțiune — documentul «02.Ввод в эксплуатацию»; uzura lunar — «09.Расчет износа ОС и НМА» (aprox. un document pe lună). Construcții în curs — 1211, utilaje de instalat — 1212.', 'de confirmat: metoda (liniară), pragul de capitalizare, duratele de utilizare'),
            ('6. Venituri', 'Vânzarea mărfurilor — 6115 (în majoritate prin casele punctelor de vânzare 2417 și POS 2451); persoane juridice — documentul de vânzare fără listă de prețuri; arenda — 6122; alte venituri operaționale — 6126. Venitul se recunoaște la transferul mărfii (bon de casă / factură).', ''),
            ('7. TVA', 'Plătitor de TVA. Cote folosite: 8 % (majoritatea vânzărilor — produse lactate), 20 %, 0 %, TVA la import; fiecare cotă are subcontul ei în 5342. Declarația — lunar (documentul DeclTVA).', 'de verificat cotele 2026 pe grupe de produse'),
            ('8. Retribuirea muncii', 'Până în 2026 salariile s-au calculat în afara UNA și s-au înregistrat manual prin «Alte operații»: Dt 7128 / 7139 / 8131 / 8133 Ct 5311; reținerile Dt 5311 Ct 5333 (CNAM), 5347 (impozit); contribuțiile angajatorului Ct 5331. Din decembrie 2026 se probează modulul de salarii (copia de test).', 'de confirmat cotele 2026 (în copie: CAS 24 %, CNAM 9 % — valori de test)'),
            ('9. Mijloace bănești', 'Case — 2412, 2417 (pe puncte de vânzare); bancă — 2421 (MAIB); valută — 2431 (cumpărare valută, plăți în valută); bani în drum — 2451. Diferențele de curs — 6223 / 7223.', ''),
            ('10. Credite și împrumuturi', 'Credite bancare pe termen lung — 4111, dobânzile — 7145; împrumuturi de la părți neafiliate — 4131, 5131.', ''),
            ('11. Erori și corectări', 'Erorile perioadelor precedente — 3311 / 3312 (corectarea profitului / pierderii); corectările curente — 8300, conturile intermediare 8888, 2177.', 'de stabilit pragul erorii semnificative'),
            ('12. Inventarierea', 'Stocurile din punctele de vânzare și depozite — periodic (resortările frecvente arată inventarieri lunare); toate activele și datoriile — la sfârșitul anului.', 'de confirmat graficul'),
            ('13. Analitica', 'Analitica conturilor (clienți, furnizori, mărfuri, secții) — dicționarele TMS_UNIVERS; denumirile în română în DENUMIREA, rusa în NAMERUS (regula proiectului). Planul de conturi TMS_PDC are denumirile în rusă.', 'de tradus planul de conturi în română'),
        ], [
            ('1. Нормативная база', 'Закон о бухгалтерском учёте и финансовой отчётности № 287/2017; Национальные стандарты бухучёта (Приказ МФ № 118/2013); Общий план счетов (Приказ МФ № 119/2013, действует с 01.01.2014); Налоговый кодекс.', 'проверить действующие редакции'),
            ('2. План счетов', 'В базе 4-значные счета старого плана (2171, 5311, 8111 …) плюс собственные счета (2215 «Dt Marfa», 8300, 8301, 8888) и субсчета по магазинам (2417), по ставкам НДС (5342). Финансовая отчётность — по плану 2014 г.', 'уточнить: соответствие счетов плану 2014 г. или переход на новый план'),
            ('3. Организация', 'Учёт ведётся в UNA: документы → проводки (журнал TMDB_CM, строка на корреспонденцию). Операции без специализированного документа проводятся «01-ПРОЧИЕ ОПЕРАЦИИ (R)» — см. коллекцию «Прочие операции».', ''),
            ('4. Запасы', 'Товары — 2171; материалы — 2111, 2113, 2115, 2118, 2119; МБП — 2131 / 2132 с износом 2141; незавершённое производство — 2151. Пересортица — акт пересортицы (счёт 8301); некондиция и переработка — 8114. Метод оценки при списании: идентифицированная стоимость, средневзвешенная или FIFO (LIFO не допускается).', 'уточнить метод (в базе как параметр не зафиксирован)'),
            ('5. Основные средства', 'Счета 1231–1237, износ 1242–1246; ввод в эксплуатацию — документ «02.Ввод в эксплуатацию»; износ ежемесячно — «09.Расчет износа ОС и НМА» (примерно документ в месяц). Незавершённое строительство — 1211, оборудование к установке — 1212.', 'уточнить: метод (линейный), порог капитализации, сроки'),
            ('6. Доходы', 'Продажа товаров — 6115 (в основном через кассы точек 2417 и POS 2451); юрлица — документ продажи без прайс-листа; аренда — 6122; прочие операционные доходы — 6126. Доход признаётся при передаче товара (чек / счёт-фактура).', ''),
            ('7. НДС', 'Плательщик НДС. Ставки: 8 % (большинство продаж — молочная продукция), 20 %, 0 %, НДС на импорт; у каждой ставки свой субсчёт 5342. Декларация — ежемесячно (документ DeclTVA).', 'проверить ставки 2026 по группам товаров'),
            ('8. Оплата труда', 'До 2026 г. зарплата считалась вне UNA и проводилась вручную через «Прочие операции»: Дт 7128 / 7139 / 8131 / 8133 Кт 5311; удержания Дт 5311 Кт 5333 (медстрах), 5347 (налог); взносы работодателя Кт 5331. С декабря 2026 г. проверяется модуль зарплаты (тестовая копия).', 'уточнить ставки 2026 (в копии: соцфонд 24 %, медстрах 9 % — тестовые)'),
            ('9. Денежные средства', 'Кассы — 2412, 2417 (по точкам); банк — 2421 (MAIB); валюта — 2431 (покупка валюты, валютные платежи); в пути — 2451. Курсовые разницы — 6223 / 7223.', ''),
            ('10. Кредиты и займы', 'Долгосрочные банковские кредиты — 4111, проценты — 7145; займы от несвязанных сторон — 4131, 5131.', ''),
            ('11. Ошибки и корректировки', 'Ошибки прошлых периодов — 3311 / 3312; текущие корректировки — 8300, промежуточные счета 8888, 2177.', 'установить порог существенной ошибки'),
            ('12. Инвентаризация', 'Запасы точек и складов — периодически (частые пересортицы говорят о ежемесячных инвентаризациях); все активы и обязательства — на конец года.', 'уточнить график'),
            ('13. Аналитика', 'Аналитика счетов (клиенты, поставщики, товары, отделы) — справочники TMS_UNIVERS; румынское название в DENUMIREA, русское в NAMERUS (правило проекта). План счетов TMS_PDC — с русскими названиями.', 'перевести план счетов на румынский'),
        ], [
            ('1. Legal framework', 'Law on accounting and financial reporting No 287/2017; National Accounting Standards (MoF Order No 118/2013); General chart of accounts (MoF Order No 119/2013, in force from 01.01.2014); Tax Code.', 'check the versions in force'),
            ('2. Chart of accounts', 'The database uses 4-digit accounts of the old chart (2171, 5311, 8111 …) plus own accounts (2215 «Dt Marfa», 8300, 8301, 8888) and sub-accounts per shop (2417) and per VAT rate (5342). Financial statements follow the 2014 chart.', 'to confirm: mapping to the 2014 chart or migration to the new chart'),
            ('3. Organisation', 'Accounting is kept in UNA: documents → entries (journal TMDB_CM, one row per combination). Operations without a dedicated document are posted with «01-ПРОЧИЕ ОПЕРАЦИИ (R)» — see the «Other operations» collection.', ''),
            ('4. Inventories', 'Goods — 2171; materials — 2111, 2113, 2115, 2118, 2119; low-value items — 2131 / 2132 with wear 2141; work in progress — 2151. Re-grading — re-grading act (account 8301); non-conforming goods and recycling — 8114. Cost formula: specific identification, weighted average or FIFO (LIFO not allowed).', 'to confirm the formula (not fixed as a parameter in the database)'),
            ('5. Fixed assets', 'Accounts 1231–1237, depreciation 1242–1246; commissioning — document «02.Ввод в эксплуатацию»; monthly depreciation — «09.Расчет износа ОС и НМА» (about one per month). Construction in progress — 1211, equipment to install — 1212.', 'to confirm: method (straight-line), threshold, useful lives'),
            ('6. Revenue', 'Sale of goods — 6115 (mostly through the shop tills 2417 and POS 2451); legal entities — sale document without price list; lease — 6122; other operating income — 6126. Revenue is recognised on transfer of goods (receipt / invoice).', ''),
            ('7. VAT', 'VAT payer. Rates used: 8 % (most sales — dairy products), 20 %, 0 %, import VAT; each rate has its own 5342 sub-account. Return — monthly (document DeclTVA).', 'check 2026 rates per product group'),
            ('8. Payroll', 'Until 2026 payroll was computed outside UNA and posted manually through «Other operations»: Dt 7128 / 7139 / 8131 / 8133 Ct 5311; deductions Dt 5311 Ct 5333 (health), 5347 (tax); employer contributions Ct 5331. From December 2026 the payroll module is being tested (test copy).', 'to confirm 2026 rates (copy: social 24 %, health 9 % — test values)'),
            ('9. Cash', 'Tills — 2412, 2417 (per shop); bank — 2421 (MAIB); currency — 2431 (currency purchase, payments); in transit — 2451. FX differences — 6223 / 7223.', ''),
            ('10. Loans', 'Long-term bank loans — 4111, interest — 7145; loans from unrelated parties — 4131, 5131.', ''),
            ('11. Errors and corrections', 'Prior-period errors — 3311 / 3312; current corrections — 8300, intermediate accounts 8888, 2177.', 'set the materiality threshold'),
            ('12. Stock counts', 'Shop and warehouse stocks — periodically (frequent re-grading suggests monthly counts); all assets and liabilities — at year end.', 'to confirm the schedule'),
            ('13. Analytics', 'Account analytics (customers, suppliers, goods, departments) — TMS_UNIVERS dictionaries; Romanian name in DENUMIREA, Russian in NAMERUS (project rule). The chart TMS_PDC has Russian names.', 'translate the chart of accounts to Romanian'),
        ])[i]
        s += table(T(('Capitol', 'Prevederea (după date)', 'De confirmat'), ('Раздел', 'Положение (по данным)', 'Уточнить'), ('Section', 'Provision (from data)', 'To confirm'))[i], rows)
        s += '## %s\n\n' % T('Surse', 'Источники', 'Sources')[i]
        s += '\n'.join('- ' + x for x in [
            T('datele bazei: jurnalul înregistrărilor TMDB_CM, documentele TMDB_DOCS, planul de conturi TMS_PDC, configuratorul (nodul COMPANY) — numai citire',
              'данные базы: журнал проводок TMDB_CM, документы TMDB_DOCS, план счетов TMS_PDC, конфигуратор (узел COMPANY) — только чтение',
              'database: entries journal TMDB_CM, documents TMDB_DOCS, chart TMS_PDC, configurator (node COMPANY) — read only')[i],
            'https://www.idno.md/companie?idno=<IDNO>',
            'https://www.mf.gov.md/sites/default/files/legislatie/Planul%20general%20de%20conturi%20contabile.pdf',
            'https://monitorul.fisc.md/en/editorial/cum-se-aplica-metoda-costului-mediu.html',
            T('ajutorul UNA: «Справочник бухгалтерских счетов» (103102), «Проводки по документам» (102202), «Универсальный отчёт» (104202–104207)',
              'справка UNA: «Справочник бухгалтерских счетов» (103102), «Проводки по документам» (102202), «Универсальный отчёт» (104202–104207)',
              'UNA help: «Chart of accounts» (103102), «Entries by documents» (102202), «Universal report» (104202–104207)')[i] + ' — ' + HELP,
        ]) + '\n'
        out.append(s + foot(i))
    save('politica_contabila', out)


# ================================================================ 3. raportul universal aplicat pe corespondențe
def rulaj():
    by_cls = defaultdict(lambda: [0, 0.0])
    for d, t, n, sm, nd in DTCT:
        k = (str(d)[:1] if d else '–', str(t)[:1] if t else '–')
        by_cls[k][0] += n
        by_cls[k][1] += sm
    years = defaultdict(lambda: [0, 0.0])
    for y, d, t, n, sm in YEAR:
        years[y][0] += int(n)
        years[y][1] += num(sm)
    top = sorted(DTCT, key=lambda r: -r[2])[:50]
    used = [r for r in ACC.values() if int(r[6]) + int(r[7]) > 0]
    cls_n = T({'1': 'Active pe termen lung', '2': 'Active circulante', '3': 'Capital propriu', '4': 'Datorii pe termen lung', '5': 'Datorii curente', '6': 'Venituri', '7': 'Cheltuieli', '8': 'Conturi de gestiune', '9': 'Extrabilanțiere', '–': '—'},
              {'1': 'Долгосрочные активы', '2': 'Оборотные активы', '3': 'Собственный капитал', '4': 'Долгосрочные обязательства', '5': 'Текущие обязательства', '6': 'Доходы', '7': 'Расходы', '8': 'Управленческие счета', '9': 'Забалансовые', '–': '—'},
              {'1': 'Long-term assets', '2': 'Current assets', '3': 'Equity', '4': 'Long-term liabilities', '5': 'Current liabilities', '6': 'Income', '7': 'Expenses', '8': 'Management accounts', '9': 'Off-balance', '–': '—'})
    out = []
    for i in range(3):
        s = head(i, T('Registrul universal al soldurilor și rulajelor aplicat pe corespondențele existente',
                      'Универсальная оборотная ведомость на существующих корреспонденциях Дт / Кт',
                      'Universal turnover statement applied to the existing Dt / Ct combinations')[i])
        s += '## %s\n\n' % T('1. Ce este raportul universal', '1. Что такое универсальный отчёт', '1. What the universal report is')[i]
        s += T('Raportul universal (ajutorul UNA, paginile 104202–104207) este instrumentul de bază pentru datele contabile: citește jurnalul înregistrărilor, unde fiecare înregistrare are contul și contul corespondent cu subconturi, câte trei niveluri de analitică pe fiecare parte (analitică, centru de cost, subconto), câmpuri suplimentare (partida, data, numărul documentului legat, text), cantitate, preț și sumă. '
               'Se configurează cu **filtre** — principal (contul: orice nivel sau clasă, listă cu spațiu, excludere cu «!», ex. `21 !2111`; subcont, analitică) și corespondent, suplimentar (documentul, data, partida) — și cu **stilul**: câmpurile contului principal și ale celui corespondent (cu totaluri intermediare) și indicatorii dintre ele (solduri, rulaje, cantități, sume, prețuri). Opțiuni: «numai cu rulaje», «sold roșu», soldurile înregistrate, tabel pivot. '
               'Setul de condiții se salvează ca **schemă** (F2 salvează, F3 alege, F6 resetează). '
               'Raportul vechi de tip «RAPORT UNIVERSAL» (BDE) nu se mai folosește; în clientul v6 se folosesc rapoartele structurale moderne (de ex. «01. Raport universal SALARIU22»).\n\n',
               'Универсальный отчёт (справка UNA, страницы 104202–104207) — основной инструмент получения бухгалтерских данных: читает журнал проводок, где у каждой проводки счёт и корр. счёт с субсчетами, по три уровня аналитики с каждой стороны (аналитика, центр затрат, субконто), дополнительные поля (партия, дата, номер связанного документа, текст), количество, цена и сумма. '
               'Настраивается **фильтрами** — основной (счёт: любой уровень или класс, перечень через пробел, исключение «!», напр. `21 !2111`; субсчёт, аналитика) и корреспондирующий, дополнительный (документ, дата, партия) — и **стилем**: поля основного и корр. счёта (с промежуточными итогами) и показатели между ними (остатки, обороты, количества, суммы, цены). Опции: «только с оборотами», «красное сальдо», зарегистрированные остатки, сводная таблица. '
               'Набор условий сохраняется как **схема** (F2 сохранить, F3 выбрать, F6 сбросить). '
               'Старый отчёт типа «RAPORT UNIVERSAL» (BDE) больше не используется; в клиенте v6 — современные структурные отчёты (напр. «01. Raport universal SALARIU22»).\n\n',
               'The universal report (UNA help, pages 104202–104207) is the main tool for accounting data: it reads the entries journal, where each entry has the account and counter-account with sub-accounts, three analytic levels on each side (analytic, cost centre, sub-conto), extra fields (batch, date, linked document number, text), quantity, price and amount. '
               'It is configured by **filters** — main (account: any level or class, list separated by spaces, exclusion with «!», e.g. `21 !2111`; sub-account, analytics) and corresponding, additional (document, date, batch) — and by **style**: fields of the main and the corresponding account (with subtotals) and the measures between them (balances, turnover, quantities, amounts, prices). Options: «only with turnover», «red balance», registered balances, pivot table. '
               'The set of conditions is saved as a **schema** (F2 save, F3 choose, F6 reset). '
               'The old «RAPORT UNIVERSAL» report type (BDE) is no longer used; the v6 client uses the modern structural reports (e.g. «01. Raport universal SALARIU22»).\n\n')[i]
        s += '## %s\n\n' % T('2. Volumul pe ani', '2. Объём по годам', '2. Volume by year')[i]
        s += table(T(('An', 'Înregistrări', 'Suma, lei'), ('Год', 'Проводок', 'Сумма, лей'), ('Year', 'Entries', 'Amount, MDL'))[i],
                   [(y, fm(v[0], 0), fm(v[1])) for y, v in sorted(years.items())])
        s += '## %s\n\n' % T('3. Corespondențele pe clase de conturi', '3. Корреспонденции по классам счетов', '3. Combinations by account class')[i]
        s += T('Rândul este clasa contului debitat, coloana — clasa contului creditat. Arată unde lucrează contabilitatea: stocuri ↔ datorii (achiziții), stocuri → cheltuieli (vânzări, consum), bani ↔ decontări.\n\n',
               'Строка — класс дебетуемого счёта, колонка — класс кредитуемого. Показывает, где работает учёт: запасы ↔ обязательства (закупки), запасы → расходы (продажи, списание), деньги ↔ расчёты.\n\n',
               'Row = class of the debited account, column = class of the credited account. Shows where accounting works: stocks ↔ payables (purchases), stocks → expenses (sales, consumption), cash ↔ settlements.\n\n')[i]
        s += table(T(('Dt (clasa)', 'Ct (clasa)', 'Înregistrări', 'Suma, lei'), ('Дт (класс)', 'Кт (класс)', 'Проводок', 'Сумма, лей'), ('Dt (class)', 'Ct (class)', 'Entries', 'Amount, MDL'))[i],
                   [('%s %s' % (k[0], cls_n[i].get(k[0], '')), '%s %s' % (k[1], cls_n[i].get(k[1], '')), fm(v[0], 0), fm(v[1]))
                    for k, v in sorted(by_cls.items(), key=lambda x: -x[1][0])[:25]])
        s += '## %s\n\n' % T('4. Cele mai frecvente 50 de corespondențe', '4. 50 самых частых корреспонденций', '4. The 50 most frequent combinations')[i]
        s += table(T(('Dt', 'Ct', 'Înregistrări', 'Suma, lei', 'Documente', 'Grupa'), ('Дт', 'Кт', 'Проводок', 'Сумма, лей', 'Документов', 'Группа'), ('Dt', 'Ct', 'Entries', 'Amount, MDL', 'Documents', 'Group'))[i],
                   [(acc(d, i), acc(t, i), fm(n, 0), fm(sm), fm(nd, 0), CATN[cat_of(d, t)][i]) for d, t, n, sm, nd in top])
        s += '## %s\n\n' % T('5. Conturile folosite (planul TMS_PDC)', '5. Используемые счета (план TMS_PDC)', '5. Accounts used (chart TMS_PDC)')[i]
        s += table(T(('Cont', 'Denumirea', 'A / P', 'Înregistrări Dt', 'Înregistrări Ct'), ('Счёт', 'Название', 'А / П', 'Проводок Дт', 'Проводок Кт'), ('Account', 'Name', 'A / L', 'Dt entries', 'Ct entries'))[i],
                   [(r[0], an(int(r[0]), i), r[3], fm(int(r[6]), 0), fm(int(r[7]), 0)) for r in sorted(used, key=lambda r: int(r[0]))])
        s += '## %s\n\n' % T('6. Cum se folosește în testare', '6. Как использовать при тестировании', '6. How to use it in testing')[i]
        s += '\n'.join('- ' + x for x in T(
            ['Rapoartele moderne cu scheme salvate se probează pe cel puțin 5 scheme salvate de utilizatori (toate, dacă sunt mai puține).',
             'Dacă un raport nu are scheme salvate, schema de probă se alcătuiește din corespondențele de mai sus: de ex. «2171 / 5211» (achiziții de mărfuri), «7112 / 2171» (costul vânzărilor), «2417 / 6115» (încasările punctelor de vânzare), «8111 / 2111» (consumul în producție), «7128 / 5311» (salarii).',
             'Rezultatul raportului se compară cu sumele din tabelul 4 (aceeași perioadă).'],
            ['Современные отчёты с сохранёнными схемами проверяются минимум на 5 сохранённых схемах пользователей (на всех, если их меньше).',
             'Если у отчёта нет сохранённых схем, проверочная схема составляется по корреспонденциям выше: напр. «2171 / 5211» (закупки товаров), «7112 / 2171» (себестоимость продаж), «2417 / 6115» (выручка точек), «8111 / 2111» (списание в производство), «7128 / 5311» (зарплата).',
             'Результат отчёта сверяется с суммами таблицы 4 (тот же период).'],
            ['Modern reports with saved schemas are tested on at least 5 users\' saved schemas (all of them if fewer).',
             'If a report has no saved schemas, the test schema is built from the combinations above: e.g. «2171 / 5211» (goods purchases), «7112 / 2171» (cost of sales), «2417 / 6115» (shop takings), «8111 / 2111» (consumption in production), «7128 / 5311» (payroll).',
             'The report result is compared with the amounts of table 4 (same period).'])[i]) + '\n'
        out.append(s + foot(i))
    save('rulaj_universal_dtct', out)


# ================================================================ 4. colecția «Alte operații»
ALTE = ('48110', '45733', '481111')


def alte_operatii():
    rows = [r for r in DD if r[0] in ALTE]
    groups = defaultdict(list)
    for r in rows:
        groups[cat_of(int(r[3] or 0), int(r[4] or 0))].append(r)
    order = [k for k, _, _ in CAT if k in groups]
    index = [[], [], []]
    for nr, k in enumerate(order, 1):
        g = sorted(groups[k], key=lambda r: -int(r[5]))
        tn, ts = sum(int(r[5]) for r in g), sum(num(r[6]) for r in g)
        out = []
        for i in range(3):
            s = head(i, '%02d. %s' % (nr, CATN[k][i]))
            s += T('Operații înregistrate prin documentele «Alte operații» (%s): %s înregistrări, %s lei în perioadă. Contabilul alege conturile Dt / Ct în rândul documentului; mai jos — combinațiile reale, cu frecvența lor.\n\n',
                   'Операции, проведённые документами «Прочие операции» (%s): %s проводок, %s лей за период. Бухгалтер выбирает счета Дт / Кт в строке документа; ниже — реальные комбинации с частотой.\n\n',
                   'Operations posted with the «Other operations» documents (%s): %s entries, MDL %s in the period. The accountant picks the Dt / Ct accounts in the document line; below are the real combinations with their frequency.\n\n')[i] % (
                ', '.join(sorted({doc_name(r[0], i) for r in g})), fm(tn, 0), fm(ts))
            s += table(T(('Document', 'Dt', 'Ct', 'Înregistrări', 'Suma, lei', 'Documente'), ('Документ', 'Дт', 'Кт', 'Проводок', 'Сумма, лей', 'Документов'), ('Document', 'Dt', 'Ct', 'Entries', 'Amount, MDL', 'Documents'))[i],
                       [(r[0], acc(int(r[3] or 0), i), acc(int(r[4] or 0), i), fm(int(r[5]), 0), fm(num(r[6])), fm(int(r[7]), 0)) for r in g[:40]])
            if len(g) > 40:
                s += T('… și încă %d combinații rare.\n\n', '… и ещё %d редких комбинаций.\n\n', '… and %d more rare combinations.\n\n')[i] % (len(g) - 40)
            s += '### %s\n\n' % T('Cum se înregistrează', 'Как проводится', 'How to post')[i]
            s += T('Jurnalul documentelor → «Новый» → tipul «01-ПРОЧИЕ ОПЕРАЦИИ (R)» → data → în rânduri: contul Dt, subcontul și analitica, contul Ct, analitica, suma (și cantitatea pentru stocuri) → salvare. '
                   'Dacă o combinație de mai sus se repetă lunar, merită un document specializat sau o acțiune de completare automată.\n',
                   'Журнал документов → «Новый» → тип «01-ПРОЧИЕ ОПЕРАЦИИ (R)» → дата → в строках: счёт Дт, субсчёт и аналитика, счёт Кт, аналитика, сумма (и количество для запасов) → сохранить. '
                   'Если комбинация выше повторяется ежемесячно, для неё стоит сделать специализированный документ или действие автозаполнения.\n',
                   'Document journal → «Новый» → type «01-ПРОЧИЕ ОПЕРАЦИИ (R)» → date → in the lines: Dt account, sub-account and analytics, Ct account, analytics, amount (and quantity for stocks) → save. '
                   'If a combination above repeats monthly, it deserves a dedicated document or an auto-fill action.\n')[i]
            out.append(s + foot(i))
            index[i].append(('[%02d. %s](%02d_%s_%s.md)' % (nr, CATN[k][i], nr, k, LANGS[i]), fm(tn, 0), fm(ts)))
        save('alte_operatii/%02d_%s' % (nr, k), out)
    out = []
    for i in range(3):
        s = head(i, T('Colecția «Alte operații»', 'Коллекция «Прочие операции»', 'The «Other operations» collection')[i])
        s += T('Documentele «01-ПРОЧИЕ ОПЕРАЦИИ (R)», «10-ПРОЧИЕ ОПЕРАЦИИ» și «ПРОЧИЕ ОПЕРАЦИИ В ВАЛЮТЕ» sunt înregistrări contabile manuale: prin ele trec operații de natură foarte diferită (consum în producție, salarii, corectări, mijloace fixe …). '
               'Colecția le grupează după clasele conturilor; fiecare fișier are combinațiile Dt / Ct reale.\n\n',
               'Документы «01-ПРОЧИЕ ОПЕРАЦИИ (R)», «10-ПРОЧИЕ ОПЕРАЦИИ» и «ПРОЧИЕ ОПЕРАЦИИ В ВАЛЮТЕ» — ручные бухгалтерские проводки: через них идут операции самого разного рода (списание в производство, зарплата, корректировки, основные средства …). '
               'Коллекция группирует их по классам счетов; в каждом файле — реальные комбинации Дт / Кт.\n\n',
               'The documents «01-ПРОЧИЕ ОПЕРАЦИИ (R)», «10-ПРОЧИЕ ОПЕРАЦИИ» and «ПРОЧИЕ ОПЕРАЦИИ В ВАЛЮТЕ» are manual accounting entries: very different operations go through them (consumption in production, payroll, corrections, fixed assets …). '
               'The collection groups them by account class; each file has the real Dt / Ct combinations.\n\n')[i]
        s += table(T(('Grupa', 'Înregistrări', 'Suma, lei'), ('Группа', 'Проводок', 'Сумма, лей'), ('Group', 'Entries', 'Amount, MDL'))[i], index[i])
        out.append(s + foot(i))
    save('alte_operatii/00_index', out)


# ================================================================ 5. fișe pe tip de document
def fise_documente():
    for r in DOCS:
        if int(r[3]) < 10 or r[0] in ('0',):
            continue
        g = sorted([x for x in DD if x[0] == r[0]], key=lambda x: -int(x[5]))
        if not g:
            continue
        out = []
        for i in range(3):
            s = head(i, '%s — %s' % (T('Documentul', 'Документ', 'Document')[i], r[2] or r[1]))
            s += table(T(('Ce', 'Valoare'), ('Что', 'Значение'), ('Item', 'Value'))[i], [
                ('DB ID', r[0]),
                (T('Documente în perioadă', 'Документов за период', 'Documents in the period')[i], fm(int(r[3]), 0)),
                (T('Utilizatori care le introduc', 'Пользователей, которые их вводят', 'Users entering them')[i], r[4]),
                (T('Primul / ultimul', 'Первый / последний', 'First / last')[i], '%s / %s' % (r[5][:10], r[6][:10])),
            ])
            s += '## %s\n\n' % T('Înregistrările pe care le formează', 'Какие проводки формирует', 'Entries it produces')[i]
            s += table(T(('Dt', 'Ct', 'Înregistrări', 'Suma, lei', 'Grupa'), ('Дт', 'Кт', 'Проводок', 'Сумма, лей', 'Группа'), ('Dt', 'Ct', 'Entries', 'Amount, MDL', 'Group'))[i],
                       [(acc(int(x[3] or 0), i), acc(int(x[4] or 0), i), fm(int(x[5]), 0), fm(num(x[6])), CATN[cat_of(int(x[3] or 0), int(x[4] or 0))][i]) for x in g[:25]])
            if r[0] in ALTE:
                s += T('Vezi și colecția [«Alte operații»](../alte_operatii/00_index_RO.md).\n', 'См. также коллекцию [«Прочие операции»](../alte_operatii/00_index_RU.md).\n',
                       'See also the [«Other operations»](../alte_operatii/00_index_EN.md) collection.\n')[i]
            out.append(s + foot(i))
        save('documente/doc_%s' % r[0], out)


if __name__ == '__main__':
    afacerea()
    politica()
    rulaj()
    alte_operatii()
    fise_documente()
    with open(os.path.join(OUT, 'files.txt'), 'w', encoding='utf-8') as fh:
        fh.write('\n'.join(FILES) + '\n')
    print('fișiere:', len(FILES), '×3 ->', OUT)
