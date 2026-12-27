# -*- coding: utf-8 -*-
r"""Pachetele una_upd pentru IPC21 și planul de conturi CLIENT (copia CLIENT@test), răspunsul contabilului din 08.12.2026.

    python upd_ipc21.py export C54   # R/205: codurile CNAS (NUMBER2) ale tipurilor de absențe CLIENT — cerute de IPC21 / REV5
    python upd_ipc21.py export C55   # SL_IPC21: conturile scrise în cod -> constante în antet, redefinite prin TMS_CONST IPC21 (§8)
    python upd_ipc21.py export C56   # TMS_PDC: analitica 1 a conturilor 8112 / 8113 = articolul de cheltuieli (T/COST), ca 8131

Apoi: python upd.py plan packages\<cod> CLIENT@test ; python upd.py apply packages\<cod> CLIENT@test --git
"""
import os as _kos, sys as _ksys  # noqa: E401
_ksys.path.insert(0, _kos.path.dirname(_kos.path.abspath(__file__)))
import kitcfg  # noqa: E402,F401
import sys

sys.path.append(kitcfg.P('project_root', r'Client\scripts'))
sys.path.insert(0, kitcfg.P('project_root', r'una_upd'))      # întâi una_upd: în Client\scripts există alt ddl.py
sys.stdout.reconfigure(encoding='utf-8', errors='replace')


def note(ro, ru, en):
    return {'ro': ro, 'ru': ru, 'en': en}


def src(cur, name, typ):
    cur.execute("select text from user_source where name = :n and type = :t order by line", n=name, t=typ)
    return ''.join(r[0] for r in cur.fetchall())


def patch(text, repl, name):
    for old, new in repl:
        n = text.count(old)
        if n != 1:
            sys.exit('%s: textul de înlocuit apare de %d ori: %s' % (name, n, old[:80]))
        text = text.replace(old, new)
    return text


def ddl(text):
    return 'CREATE OR REPLACE ' + text.rstrip().rstrip('/') + '\n'


# ============================================================================ C54
# Codurile CNAS (formularul REV5 / IPC21, tabelul 2) — clasificator public, după semnificația tipului de absență CLIENT
R205 = [(2, 171, 'Zile de odihna'), (3, 96, 'Concediul medical'), (4, 101, 'Deplasari'), (5, 16011, 'Concedii studii'),
        (6, 159, 'Concediu cont propriu'), (7, 160, 'Concediul anual'), (8, 159, 'Absente motivate'), (9, 159, 'Absente nemotivate'),
        (10, 171, 'Zile de sarbatoare'), (11, 98, 'Concediu de maternitate')]


def c54_sql(new=True):
    out = ["BEGIN\n  envun4.envsetvalue('iniparam_ADMINLEVEL', '1');  -- clasificatorul se editează la nivel de administrator\n"]
    for cod1, n2, den in R205:
        out.append("  UPDATE tms_syss SET number2 = %s WHERE tip = 'R' AND cod = 205 AND cod1 = %d%s;  -- %s\n"
                   % (n2 if new else 'NULL', cod1, ' AND number2 IS NULL' if new else ' AND number2 = %d' % n2, den))
    out.append("  envun4.envsetvalue('iniparam_ADMINLEVEL', NULL);\nEND;\n")
    return ''.join(out)


def export_c54(tgt, cfg, core):
    core.export_package(tgt, {
        'id': 'CLIENT-2026.12-C54', 'kind': 'fix', 'status': 'lege', 'effective': '2026-01-01',
        'title': note('R/205: codurile CNAS ale tipurilor de absente (pentru IPC21, tabelul 2)',
                      'R/205: коды CNAS видов отсутствий (для IPC21, таблица 2)',
                      'R/205: CNAS codes of absence types (for IPC21, table 2)'),
        'legal': note('Clasificatorul CNAS al perioadelor (formularul IPC21 / REV5); parametri publici',
                      'Классификатор периодов CNAS (форма IPC21 / REV5); публичные параметры',
                      'CNAS period classifier (IPC21 / REV5 form); public parameters'),
        'sql': [{'name': '01_r205_number2', 'title': 'TMS_SYSS R/205: NUMBER2 = codul CNAS', 'text': c54_sql(True), 'undo_text': c54_sql(False)}],
        'note': note(
            '# R/205: codurile CNAS\n\nActiunea «Заполннение данных Tab.2» a documentului IPC21 se oprea: «complectati cod 98 — concediu de maternitate '
            'in vms_syss R 205». In CLIENT tipurile de absente nu aveau codul CNAS (NUMBER2). Se completeaza dupa semnificatie: odihna / sarbatoare 171, '
            'medical 96, deplasari 101, studii 16011, concediu fara plata / absente 159, anual 160, maternitate 98. Codurile sunt ale clasificatorului '
            'public, nu setari ale altui client.\n',
            '# R/205: коды CNAS\n\nДействие «Заполннение данных Tab.2» документа IPC21 останавливалось: «complectati cod 98 — concediu de maternitate '
            'in vms_syss R 205». У видов отсутствий CLIENT не было кода CNAS (NUMBER2). Заполнено по смыслу: выходные / праздники 171, больничный 96, '
            'командировки 101, учебный 16011, отпуск без сохранения / отсутствия 159, ежегодный 160, декретный 98. Коды — из публичного '
            'классификатора, не настройки другого клиента.\n',
            '# R/205: CNAS codes\n\nThe IPC21 action «Заполннение данных Tab.2» stopped: «complectati cod 98 — concediu de maternitate in vms_syss R 205». '
            'CLIENT absence types had no CNAS code (NUMBER2). Filled by meaning: rest days / holidays 171, sick 96, business trips 101, study 16011, '
            'unpaid leave / absences 159, annual 160, maternity 98. The codes come from the public classifier, not another client\'s settings.\n')},
        cfg['packages_dir'], None)


# ============================================================================ C55
SPEC_OLD = "---tm tiket de masa\nconttm int :=5322;\nsctm int :=70419;--181406; --44790;\n"
SPEC_NEW = """/* CLIENT-2026.12-C55 — Conturi (AGENTS.md §8). Valorile implicite = conturile bazei CLIENT (planul TMS_PDC, rulajele);
   se redefinesc fara recompilare prin constanta datata TMS_CONST, tip 'IPC21', ID de mai jos (UN$FUNCTS.GET_CONST / SET_CONST). */
cCont_Plata     CONSTANT NUMBER := 5313; -- 'CONT_PLATA':     Ct 5313 datoriile salariale de plata (salariul net, buletinele)
cCont_Tichete   CONSTANT NUMBER := 5322; -- 'CONT_TICHETE':   Ct 5322 alte datorii fata de personal (tichete de masa, CNAM retinut)
cSc_Tichete     CONSTANT NUMBER := 0;    -- 'SC_TICHETE':     analitica tichetelor de masa pe 5322 (MODEL: 70419; CLIENT nu are — 0 = fara)
cCont_Dividende CONSTANT NUMBER := 5361; -- 'CONT_DIVIDENDE': Dt 5361 dividendele (CLIENT nu are rulaje; valoarea formularului)
-- contul pentru ID la data data: constanta TMS_CONST daca exista, altfel valoarea implicita din antet
FUNCTION cont(p_id VARCHAR2, p_def NUMBER, p_data DATE := NULL) RETURN NUMBER;
---tm tiket de masa
conttm int := cCont_Tichete;
sctm int := cSc_Tichete;
"""
BODY_FUNC = """FUNCTION cont(p_id VARCHAR2, p_def NUMBER, p_data DATE := NULL) RETURN NUMBER IS
  v VARCHAR2(100);
BEGIN
  v := Un$functs.get_const('IPC21', p_id, NVL(p_data, SYSDATE), 0);
  RETURN NVL(TO_NUMBER(TRIM(v)), p_def);
EXCEPTION WHEN VALUE_ERROR OR INVALID_NUMBER THEN
  RETURN p_def;
END cont;
------------------------------------------------------------
PROCEDURE doc_tbl1(vnrdoc number) IS"""
R_BODY = [
    ("PROCEDURE doc_tbl1(vnrdoc number) IS", BODY_FUNC),
    (" AND dt in (5313,5322)\n",
     " AND dt in ('||cont('CONT_PLATA', cCont_Plata, vdataend)||','||cont('CONT_TICHETE', cCont_Tichete, vdataend)||') -- C55\n"),
    ("r.ct='||conttm||' and r.ctsc='||sctm||'",
     "r.ct='||cont('CONT_TICHETE', conttm)||' and r.ctsc='||cont('SC_TICHETE', sctm)||'"),
    (" vContDiv number :=5361;", " vContDiv number := cont('CONT_DIVIDENDE', cCont_Dividende, vdatadoc); -- C55"),
    (" vCont5313 varchar2(100):=5313; --SL_ini.get('cont5313_2');",
     " vCont5313 varchar2(100):=cont('CONT_PLATA', cCont_Plata, vdatadoc); -- C55 (SL_ini.get('cont5313_2'))"),
    (" vCont5313bul varchar2(100):=5313; --",
     " vCont5313bul varchar2(100):=cont('CONT_PLATA', cCont_Plata, vdatadoc); -- C55 --"),
    ("  AND ct=5313\n  AND m.SC_CR=ctsc", "  AND ct='||cont('CONT_PLATA', cCont_Plata)||' -- C55\n  AND m.SC_CR=ctsc"),
]


def export_c55(tgt, cfg, core):
    c = tgt.cur()
    spec, body = src(c, 'SL_IPC21', 'PACKAGE'), src(c, 'SL_IPC21', 'PACKAGE BODY')
    if 'C55' in spec or 'C55' in body:
        sys.exit('SL_IPC21 conține deja C55')
    core.export_package(tgt, {
        'id': 'CLIENT-2026.12-C55', 'kind': 'fix', 'status': 'lege', 'effective': '2026-01-01',
        'title': note('SL_IPC21: conturile scrise in cod -> constante in antet, redefinite prin TMS_CONST IPC21',
                      'SL_IPC21: зашитые счета -> константы в шапке, переопределяются через TMS_CONST IPC21',
                      'SL_IPC21: hard-coded accounts -> header constants, overridable via TMS_CONST IPC21'),
        'legal': note('AGENTS.md §8 (conturile scrise in cod)', 'AGENTS.md §8 (зашитые счета)', 'AGENTS.md §8 (hard-coded accounts)'),
        'sql': [{'name': '01_sl_ipc21_spec', 'title': 'SL_IPC21 (specificatia): blocul «Conturi», functia cont',
                 'text': ddl(patch(spec, [(SPEC_OLD, SPEC_NEW)], 'SL_IPC21 spec')), 'undo_text': ddl(spec)},
                {'name': '02_sl_ipc21_body', 'title': 'SL_IPC21 (corpul): fara conturi literale',
                 'text': ddl(patch(body, R_BODY, 'SL_IPC21 body')), 'undo_text': ddl(body)}],
        'note': note(
            '# SL_IPC21: conturile in antet\n\nPachetul IPC21 venit din MODEL avea conturi scrise in cod: 5313 (de 4 ori), 5322, 5361 si analitica '
            '70419 (tichetele de masa MODEL, inexistenta in CLIENT). Ele devin constante in antet: `cCont_Plata` 5313, `cCont_Tichete` 5322, '
            '`cSc_Tichete` 0 (fara tichete), `cCont_Dividende` 5361, si se redefinesc prin TMS_CONST tip `IPC21`, ID `CONT_PLATA` / `CONT_TICHETE` / '
            '`SC_TICHETE` / `CONT_DIVIDENDE`. Valorile implicite sunt ale CLIENT (5313 si 5322 exista in plan si au rulaje).\n',
            '# SL_IPC21: счета в шапке\n\nПакет IPC21 из MODEL содержал зашитые счета: 5313 (4 раза), 5322, 5361 и аналитику 70419 (талоны на питание '
            'MODEL, в CLIENT её нет). Они стали константами в шапке: `cCont_Plata` 5313, `cCont_Tichete` 5322, `cSc_Tichete` 0 (без талонов), '
            '`cCont_Dividende` 5361; переопределяются через TMS_CONST тип `IPC21`, ID `CONT_PLATA` / `CONT_TICHETE` / `SC_TICHETE` / `CONT_DIVIDENDE`. '
            'Значения по умолчанию — счета CLIENT (5313 и 5322 есть в плане и имеют обороты).\n',
            '# SL_IPC21: accounts in the header\n\nThe IPC21 package from MODEL had hard-coded accounts: 5313 (4 times), 5322, 5361 and analytic 70419 '
            '(MODEL meal tickets, absent in CLIENT). They are now header constants: `cCont_Plata` 5313, `cCont_Tichete` 5322, `cSc_Tichete` 0 (no '
            'tickets), `cCont_Dividende` 5361, overridable via TMS_CONST type `IPC21`, IDs `CONT_PLATA` / `CONT_TICHETE` / `SC_TICHETE` / '
            '`CONT_DIVIDENDE`. Defaults are the CLIENT accounts (5313 and 5322 exist in the chart and have turnovers).\n')},
        cfg['packages_dir'], None)


# ============================================================================ C56
def c56_sql(new=True):
    t, t1, wt = ('T', 'COST', 'P') if new else ('P', '2161', 'T')
    return ("BEGIN\n  envun4.envsetvalue('iniparam_ADMINLEVEL', '1');  -- planul de conturi se editeaza la nivel de administrator (TRG_TMS_PDC)\n"
            "  UPDATE tms_pdc SET tip = '%s', tip_1 = '%s' WHERE cont IN (8112, 8113) AND tip = '%s';\n"
            "  envun4.envsetvalue('iniparam_ADMINLEVEL', NULL);\nEND;\n" % (t, t1, wt))


def export_c56(tgt, cfg, core):
    core.export_package(tgt, {
        'id': 'CLIENT-2026.12-C56', 'kind': 'fix', 'status': 'lege', 'effective': '2026-10-01',
        'title': note('Planul de conturi: analitica 1 a conturilor 8112 / 8113 = articolul de cheltuieli (in loc de produs)',
                      'План счетов: первая аналитика 8112 / 8113 = статья затрат (вместо товара)',
                      'Chart of accounts: analytic 1 of 8112 / 8113 = expense article (instead of product)'),
        'legal': note('Cererea contabilului din 08.12.2026 (salariile fabricii pe 8112 / 8113 din 01.10.2026)',
                      'Просьба бухгалтера от 08.12.2026 (зарплата фабрики на 8112 / 8113 с 01.10.2026)',
                      'Accountant request of 08.12.2026 (factory payroll on 8112 / 8113 from 01.10.2026)'),
        'sql': [{'name': '01_tms_pdc_8112_8113', 'title': 'TMS_PDC 8112 / 8113: TIP / TIP_1 = T / COST',
                 'text': c56_sql(True), 'undo_text': c56_sql(False)}],
        'note': note(
            '# 8112 / 8113: articolul de cheltuieli\n\nIn planul de conturi CLIENT prima analitica a conturilor 8112 «Costuri directe privind retribuirea '
            'muncii» si 8113 «Contributii la asigurari sociale» era produsul (P / 2161). Contabilul cere articolul de cheltuieli, ca la 8131 (T / COST): '
            'salariul fabricii se tine pe articole (5727 «Salariu de baza**», 27379 «24% ASIGURARE SOCIALSA PRODUCERE»). Planul de conturi se editeaza '
            'numai de un utilizator UNA cu nivel de administrator (parametrul ADMINLEVEL = 1; trigger-ul TRG_TMS_PDC); pe copia de test pachetul face '
            'schimbarea ca administratorul. In productie — administratorul bazei, in fereastra «Planul de conturi».\n',
            '# 8112 / 8113: статья затрат\n\nВ плане счетов CLIENT первой аналитикой счетов 8112 «Прямые затраты на оплату труда» и 8113 «Отчисления на '
            'социальное страхование» была продукция (P / 2161). Бухгалтер просит статью затрат, как у 8131 (T / COST): зарплата фабрики ведётся по статьям '
            '(5727 «Salariu de baza**», 27379 «24% ASIGURARE SOCIALSA PRODUCERE»). План счетов меняет только пользователь UNA с уровнем администратора '
            '(параметр ADMINLEVEL = 1; триггер TRG_TMS_PDC); на тестовой копии пакет делает изменение как администратор. В рабочей базе — администратор '
            'базы, в окне «План счетов».\n',
            '# 8112 / 8113: expense article\n\nIn the CLIENT chart of accounts analytic 1 of 8112 «Direct labour costs» and 8113 «Social insurance '
            'contributions» was the product (P / 2161). The accountant asks for the expense article, as on 8131 (T / COST): factory payroll is kept by '
            'article (5727, 27379). The chart is editable only by a UNA user with administrator level (parameter ADMINLEVEL = 1; trigger TRG_TMS_PDC); '
            'on the test copy the package makes the change as the administrator. In production — the database administrator, in the «Chart of accounts» window.\n')},
        cfg['packages_dir'], None)


# ============================================================================ C57
# Tipuri de absențe cu codurile CNAS pe care SL_IPC21 (Tab.2) le cere obligatoriu; în CLIENT nu existau (nu s-au folosit).
# Denumirile și UM după clasificatorul public (aceleași ca în formularul REV5); cod1 = următoarele libere.
R205_NOI = [(155, 'Prelungirea concediilor in cazul rechemarii / buletine', 'C'),
            (157, 'Concediu pentru ingrijirea copilului pina la 3 ani', 'Cc'),
            (158, 'Concediu pentru ingrijirea copilului de la 3 pina la 4 ani', 'Cc'),
            (165, 'Concediu paternal', 'BP'),
            (100, 'Rechemare din concediu', 'LC'),
            (99, 'Rechemare din concediul pentru ingrijirea copilului de la 3 pina la 6 ani', 'LC'),
            (156, 'Rechemare din concediul pentru ingrijirea copilului pina la 3 ani', 'LC')]


R205_NOI2 = [(3, 'Contract suspendat', 'CS'),
             (97, 'Buletin neprezentat', 'BN'),
             (15300, 'Buletin medical neachitat', 'BN'),
             (16012, 'Concediu suplimentar (deces, nastere, casatorie)', 'CSP')]


def c59_sql(new=True):
    """C59: aceleași rânduri ca C57, pentru codurile din listele SL_IPC21 Tab.2 care se pun direct în SQL (fără ele SQL-ul e invalid)."""
    global R205_NOI
    keep = R205_NOI
    R205_NOI = R205_NOI2
    try:
        txt = c57_sql(new)
    finally:
        R205_NOI = keep
    return txt.replace("  UPDATE tms_syss SET number1 = 5109 WHERE tip = 'R' AND cod = 205 AND cod1 = 7 AND number1 IS NULL;\n", '') \
              .replace("  -- concediul anual (160): NUMBER1 = codul calculului «Concediu anual» al CLIENT (T/SAL 5109)\n", '') \
              .replace("  UPDATE tms_syss SET number1 = NULL WHERE tip = 'R' AND cod = 205 AND cod1 = 7 AND number1 = 5109;\n", '')


def export_c59(tgt, cfg, core):
    core.export_package(tgt, {
        'id': 'CLIENT-2026.12-C59', 'kind': 'fix', 'status': 'lege', 'effective': '2026-01-01',
        'title': note('R/205: tipurile de absente cu codurile CNAS 3, 97, 15300, 16012 (folosite direct in SQL-ul IPC21 Tab.2)',
                      'R/205: виды отсутствий с кодами CNAS 3, 97, 15300, 16012 (используются прямо в SQL IPC21 Tab.2)',
                      'R/205: absence types with CNAS codes 3, 97, 15300, 16012 (used directly in the IPC21 Tab.2 SQL)'),
        'legal': note('Clasificatorul CNAS al perioadelor (IPC21, OMF 94/2020 cu modificarile OMF 56/2026)',
                      'Классификатор периодов CNAS (IPC21, OMF 94/2020 с изменениями OMF 56/2026)',
                      'CNAS period classifier (IPC21, OMF 94/2020 as amended by OMF 56/2026)'),
        'sql': [{'name': '01_r205_noi2', 'title': 'TMS_SYSS R/205: 4 tipuri noi', 'text': c59_sql(True), 'undo_text': c59_sql(False)}],
        'note': note(
            '# R/205: inca 4 coduri CNAS\n\nDupa C57 actiunea «Tab.2» se oprea cu ORA-00936: lista codurilor «contract suspendat» (3) era goala si SQL-ul '
            'construit nu era valid. Se adauga tipurile 3 (contract suspendat), 97 (buletin neprezentat), 15300 (buletin neachitat), 16012 (concediu '
            'suplimentar) — nefolosite pana acum in CLIENT.\n',
            '# R/205: ещё 4 кода CNAS\n\nПосле C57 действие «Tab.2» падало с ORA-00936: список кодов «договор приостановлен» (3) был пуст, и собранный SQL '
            'был неверен. Добавлены виды 3 (договор приостановлен), 97 (больничный не представлен), 15300 (больничный не оплачен), 16012 (дополнительный '
            'отпуск) — в CLIENT пока не используются.\n',
            '# R/205: 4 more CNAS codes\n\nAfter C57 the «Tab.2» action failed with ORA-00936: the «suspended contract» (3) code list was empty and the '
            'generated SQL was invalid. Types 3 (suspended contract), 97 (sick note not submitted), 15300 (unpaid sick note), 16012 (additional leave) '
            'are added — not used in CLIENT so far.\n')},
        cfg['packages_dir'], None)


def export_f60(tgt, cfg, core):
    """F60: view-ul YIPC21_TMDB_ST201M (tabelul 1.1 al IPC21, art. 87 alin. (1¹) CF) din MODEL — lipsea la mutarea modulului."""
    import hdb
    p = hdb.prod().cursor()
    p.execute("select text from all_views where owner = 'MODEL' and view_name = 'YIPC21_TMDB_ST201M'")
    txt = p.fetchone()[0].rstrip().rstrip(';')
    c = tgt.cur()
    c.execute("select count(*) from user_objects where object_name = 'YIPC21_TMDB_ST201M'")
    if c.fetchone()[0]:
        sys.exit('YIPC21_TMDB_ST201M există deja')
    core.export_package(tgt, {
        'id': 'CLIENT-2026.12-F60', 'kind': 'functional', 'status': 'lege', 'effective': '2026-04-30',
        'title': note('IPC21: view-ul tabelului 1.1 (YIPC21_TMDB_ST201M) — lipsea, actiunea «xml» se oprea',
                      'IPC21: представление таблицы 1.1 (YIPC21_TMDB_ST201M) — отсутствовало, действие «xml» останавливалось',
                      'IPC21: table 1.1 view (YIPC21_TMDB_ST201M) — was missing, the «xml» action stopped'),
        'legal': note('OMF 94/2020 cu modificarile OMF 56/2026 (tabelul 1.1, art. 87 alin. (1¹) Cod fiscal)',
                      'OMF 94/2020 с изменениями OMF 56/2026 (таблица 1.1, ст. 87 ч. (1¹) НК)',
                      'OMF 94/2020 as amended by OMF 56/2026 (table 1.1, art. 87 (1¹) Tax Code)'),
        'sql': [{'name': '01_yipc21_view', 'title': 'CREATE VIEW YIPC21_TMDB_ST201M (textul din MODEL)',
                 'text': 'CREATE OR REPLACE VIEW YIPC21_TMDB_ST201M AS\n' + txt + '\n',
                 'undo_text': "BEGIN\n  NULL; -- view-ul ramane (nu se sterge, AGENTS.md §2); nu are date proprii\nEND;\n"}],
        'note': note(
            '# IPC21: tabelul 1.1\n\nActiunea «xml» a documentului IPC21 citeste tabelul 1.1 (profitul, dividendele si impozitul 2023–2025, art. 87 '
            'alin. (1¹) CF) din view-ul YIPC21_TMDB_ST201M, care la mutarea modulului din MODEL n-a fost adus (ORA-00942). Se creeaza cu acelasi '
            'text (peste TMDB_ST201M, fara setari ale altui client). CLIENT nu completeaza tabelul 1.1 — view-ul da randuri goale.\n',
            '# IPC21: таблица 1.1\n\nДействие «xml» документа IPC21 читает таблицу 1.1 (прибыль, дивиденды и налог 2023–2025, ст. 87 ч. (1¹) НК) из '
            'представления YIPC21_TMDB_ST201M, которое при переносе модуля из MODEL не взяли (ORA-00942). Создано с тем же текстом (над TMDB_ST201M, '
            'без настроек другого клиента). CLIENT таблицу 1.1 не заполняет — представление пустое.\n',
            '# IPC21: table 1.1\n\nThe IPC21 «xml» action reads table 1.1 (profit, dividends and tax 2023–2025, art. 87 (1¹) TC) from the view '
            'YIPC21_TMDB_ST201M, which was not brought over from MODEL (ORA-00942). Created with the same text (over TMDB_ST201M, no other client '
            'settings). CLIENT does not fill table 1.1 — the view returns empty rows.\n')},
        cfg['packages_dir'], None)


def l61_sql():
    old, new = 511001012026, 511001012027
    return ("DECLARE\n  n NUMBER;\nBEGIN\n"
            "  -- 5110 (PN): versiunea %d din 01.01.2027 = versiunea %d + 29079 «Indemnizatie boala din contul angajatorului»\n" % (new, old) +
            "  SELECT COUNT(*) INTO n FROM tslrprm_linkm WHERE id = %d;\n  IF n = 0 THEN\n" % new +
            "    INSERT INTO tslrprm_linkm (sc_cr, cr_type, coef_def, oper_def, cont_def, contsource, ishmt, prioritet, rev5_codchelt, id, datastart, suma_def)\n"
            "    SELECT sc_cr, cr_type, coef_def, oper_def, cont_def, contsource, ishmt, prioritet, rev5_codchelt, %d, DATE '2027-01-01', suma_def\n" % new +
            "      FROM tslrprm_linkm WHERE id = %d;\n" % old +
            "    INSERT INTO tslrprm_linkm_cont (sc_cr, nrset, cont_def, id) SELECT sc_cr, nrset, cont_def, %d FROM tslrprm_linkm_cont WHERE id = %d;\n" % (new, old) +
            "    INSERT INTO tslrprm_linkd (id, sc_cr, sc_d_cr, coef) SELECT %d, sc_cr, sc_d_cr, coef FROM tslrprm_linkd WHERE id = %d;\n  END IF;\n" % (new, old) +
            "  INSERT INTO tslrprm_linkd (id, sc_cr, sc_d_cr, coef)\n"
            "  SELECT %d, 5110, 29079, 1 FROM dual WHERE NOT EXISTS (SELECT 1 FROM tslrprm_linkd WHERE id = %d AND sc_d_cr = 29079);\n" % (new, new) +
            "END;\n")


def export_l61(tgt, cfg, core):
    core.export_package(tgt, {
        'id': 'CLIENT-2027.01-L61', 'kind': 'legislative', 'status': 'lege', 'effective': '2027-01-01',
        'title': note('Din 2027: indemnizatia de boala din contul angajatorului (primele 5 zile) intra in baza impozitului pe venit; CAS si CNAM — nu',
                      'С 2027: пособие по болезни за счёт работодателя (первые 5 дней) входит в базу подоходного налога; CAS и CNAM — нет',
                      'From 2027: employer-paid sick benefit (first 5 days) is in the income tax base; CAS and CNAM are not'),
        'legal': note('Cod fiscal art. 18, art. 20, art. 88; pozitia SFS privind indemnizatia platita din mijloacele angajatorului; hotararea contabilului din 08.12.2026',
                      'НК ст. 18, ст. 20, ст. 88; позиция ГНС о пособии за счёт работодателя; решение бухгалтера от 08.12.2026',
                      'Tax Code art. 18, 20, 88; SFS position on the employer-paid benefit; accountant decision of 08.12.2026'),
        'sql': [{'name': '01_linkm_pn_2027', 'title': 'TSLRPRM_LINKM / LINKD: 5110 (PN) din 01.01.2027 + 29079',
                 'text': l61_sql(),
                 'undo_text': "BEGIN\n  -- versiunea noua nu se sterge: se muta in 3000 (nu mai e in vigoare)\n"
                              "  UPDATE tslrprm_linkm SET datastart = DATE '3000-01-01' WHERE id = 511001012027;\nEND;\n"}],
        'note': note(
            '# Boala din contul angajatorului: impozit din 2027\n\nHotararea contabilului (08.12.2026): din 01.01.2027 partea indemnizatiei platita de '
            'angajator (primele 5 zile, codul 29079) intra in venitul impozabil si se impoziteaza impreuna cu salariul, cu scutirile; partea CNAS (BASS, '
            'codul 5108) nu se impoziteaza; CAS si CNAM nu se calculeaza pe indemnizatie. In UNA: versiune noua a bazei 5110 (PN) din 01.01.2027 cu '
            '29079; bazele CNAM (5111) si CAS (5115) raman fara indemnizatie. Noiembrie 2026 ramane ca in 1C. Nota: SFS considera partea angajatorului '
            'impozabila si azi (nu e venit neimpozabil dupa art. 20); consultantul unisim-soft — neimpozabila. De confirmat de contabil.\n',
            '# Больничный за счёт работодателя: налог с 2027\n\nРешение бухгалтера (08.12.2026): с 01.01.2027 часть пособия, оплаченная работодателем '
            '(первые 5 дней, код 29079), входит в облагаемый доход и облагается вместе с зарплатой, с учётом освобождений; часть CNAS (BASS, код 5108) не '
            'облагается; CAS и CNAM на пособие не начисляются. В UNA: новая версия базы 5110 (PN) с 01.01.2027 с кодом 29079; базы CNAM (5111) и CAS '
            '(5115) остаются без пособия. Ноябрь 2026 — как в 1С. Примечание: ГНС считает часть работодателя облагаемой уже сейчас (не необлагаемый доход '
            'по ст. 20); консультант unisim-soft — что не облагается. Подтвердить бухгалтеру.\n',
            '# Employer-paid sick benefit: taxed from 2027\n\nAccountant decision (08.12.2026): from 01.01.2027 the employer-paid part (first 5 days, '
            'code 29079) is taxable income taxed with the salary, with exemptions; the CNAS part (BASS, code 5108) is not taxed; no CAS or CNAM on the '
            'benefit. In UNA: a new 5110 (PN) base version from 01.01.2027 with 29079; the CNAM (5111) and CAS (5115) bases stay without the benefit. '
            'November 2026 stays as in 1C. Note: the SFS treats the employer part as taxable already (not exempt under art. 20); the unisim-soft '
            'consultant — as not taxable. To be confirmed by the accountant.\n')},
        cfg['packages_dir'], None)


def c57_sql(new=True):
    out = ["DECLARE\n  n NUMBER;\n  k NUMBER;\nBEGIN\n  envun4.envsetvalue('iniparam_ADMINLEVEL', '1');\n"]
    if new:
        out.append("  -- concediul anual (160): NUMBER1 = codul calculului «Concediu anual» al CLIENT (T/SAL 5109)\n"
                   "  UPDATE tms_syss SET number1 = 5109 WHERE tip = 'R' AND cod = 205 AND cod1 = 7 AND number1 IS NULL;\n")
        for n2, den, um in R205_NOI:
            out.append("  SELECT COUNT(*) INTO n FROM tms_syss WHERE tip = 'R' AND cod = 205 AND number2 = %d;\n"
                       "  IF n = 0 THEN\n    SELECT NVL(MAX(cod1), 0) + 1 INTO k FROM tms_syss WHERE tip = 'R' AND cod = 205;\n"
                       "    INSERT INTO tms_syss (tip, cod, cod1, denumirea, um, number2, pret) VALUES ('R', 205, k, '%s', '%s', %d, 5);\n  END IF;\n"
                       % (n2, den, um, n2))
    else:
        out.append("  UPDATE tms_syss SET number1 = NULL WHERE tip = 'R' AND cod = 205 AND cod1 = 7 AND number1 = 5109;\n"
                   "  -- rândurile noi nu se șterg (AGENTS.md §2): numai codul CNAS se scoate, tipul rămâne nefolosit\n")
        for n2, den, um in R205_NOI:
            out.append("  UPDATE tms_syss SET number2 = NULL WHERE tip = 'R' AND cod = 205 AND number2 = %d AND denumirea = '%s';\n" % (n2, den))
    out.append("  envun4.envsetvalue('iniparam_ADMINLEVEL', NULL);\nEND;\n")
    return ''.join(out)


def export_c57(tgt, cfg, core):
    core.export_package(tgt, {
        'id': 'CLIENT-2026.12-C57', 'kind': 'fix', 'status': 'lege', 'effective': '2026-01-01',
        'title': note('R/205: tipurile de absente cu coduri CNAS cerute de IPC21 (155, 157, 158, 165, 100, 99, 156) si codul concediului anual',
                      'R/205: виды отсутствий с кодами CNAS, обязательные для IPC21 (155, 157, 158, 165, 100, 99, 156), и код ежегодного отпуска',
                      'R/205: absence types with CNAS codes required by IPC21 (155, 157, 158, 165, 100, 99, 156) and the annual leave code'),
        'legal': note('Clasificatorul CNAS al perioadelor (IPC21, OMF 94/2020 cu modificarile OMF 56/2026)',
                      'Классификатор периодов CNAS (IPC21, OMF 94/2020 с изменениями OMF 56/2026)',
                      'CNAS period classifier (IPC21, OMF 94/2020 as amended by OMF 56/2026)'),
        'sql': [{'name': '01_r205_noi', 'title': 'TMS_SYSS R/205: 7 tipuri noi, NUMBER1 al concediului anual = 5109',
                 'text': c57_sql(True), 'undo_text': c57_sql(False)}],
        'note': note(
            '# R/205: tipuri de absente pentru IPC21\n\nDupa C54 actiunea «Tab.2» cerea si codurile 155 (prelungirea concediilor), 157 / 158 '
            '(ingrijirea copilului), 165 (paternal), 100 / 99 / 156 (rechemari) — CLIENT nu avea asemenea tipuri. Se adauga ca tipuri noi (nefolosite '
            'pana acum), cu denumirea clasificatorului public. Concediul anual (160) primeste NUMBER1 = 5109, codul calculului «Concediu anual» al CLIENT.\n',
            '# R/205: виды отсутствий для IPC21\n\nПосле C54 действие «Tab.2» требовало ещё коды 155 (продление отпусков), 157 / 158 (уход за ребёнком), '
            '165 (отцовский), 100 / 99 / 156 (отзывы) — таких видов в CLIENT не было. Добавлены как новые виды (пока не используются) с названиями '
            'публичного классификатора. Ежегодный отпуск (160) получил NUMBER1 = 5109 — код начисления «Concediu anual» CLIENT.\n',
            '# R/205: absence types for IPC21\n\nAfter C54 the «Tab.2» action also required codes 155 (leave extension), 157 / 158 (child care), 165 '
            '(paternal), 100 / 99 / 156 (recalls) — CLIENT had no such types. Added as new (unused so far) types with public classifier names. Annual '
            'leave (160) gets NUMBER1 = 5109, the CLIENT «Concediu anual» accrual code.\n')},
        cfg['packages_dir'], None)


# ============================================================================ L58
# Scutirile 2027 (Legea nr. 247 din 22.10.2026, MO 543-544 din 31.10.2026; art. 33 alin. (1), (2), art. 35 alin. (1) CF)
TARIF_2027 = {'SUMA_P': (40020, 40000), 'SUMA_M': (46680, 34620), 'SUMA_1': (11040, 9900)}


def l58_sql(new=True):
    i = 0 if new else 1
    sets = ', '.join('%s = %d' % (k, v[i]) for k, v in TARIF_2027.items())
    return "BEGIN\n  UPDATE tslrprm_tarif_an SET %s WHERE an = DATE '2027-01-01';\nEND;\n" % sets


def export_l58(tgt, cfg, core):
    core.export_package(tgt, {
        'id': 'CLIENT-2027.01-L58', 'kind': 'legislative', 'status': 'lege', 'effective': '2027-01-01',
        'title': note('Scutirile la impozitul pe venit din 2027: personala 40 020, majorata 46 680, persoana intretinuta 11 040 lei pe an',
                      'Освобождения по подоходному налогу с 2027: личное 40 020, повышенное 46 680, на иждивенца 11 040 лей в год',
                      'Income tax exemptions from 2027: personal 40 020, increased 46 680, dependant 11 040 lei per year'),
        'legal': note('Legea nr. 247 din 22.10.2026 (MO 543-544 din 31.10.2026), art. 33 alin. (1), (2) si art. 35 alin. (1) Cod fiscal — de verificat textul din MO',
                      'Закон № 247 от 22.10.2026 (МО 543-544 от 31.10.2026), ст. 33 ч. (1), (2) и ст. 35 ч. (1) НК — сверить с текстом МО',
                      'Law no. 247 of 22.10.2026 (OG 543-544 of 31.10.2026), art. 33 (1), (2) and art. 35 (1) Tax Code — to be checked against the OG text'),
        'sql': [{'name': '01_tarif_an_2027', 'title': 'TSLRPRM_TARIF_AN 2027: SUMA_P / SUMA_M / SUMA_1', 'text': l58_sql(True), 'undo_text': l58_sql(False)}],
        'note': note(
            '# Scutirile 2027\n\nPe copie anul 2027 avea valori de test (P 40 000 — cifra propunerii Guvernului; M 34 620 si 9 900 — valorile 2026). '
            'Legea nr. 247/2026: P = 40 020 (3 335 pe luna), M = 46 680 (3 890), persoana intretinuta = 11 040 (920). Scutirea pentru persoana intretinuta '
            'cu dizabilitate severa (H, 21 780) nu se schimba. Scutirile se aleg in UNA prin cod (P, M, P1 = P + o persoana intretinuta, P2 …), suma vine '
            'din acest tabel pe ani — de aceea codurile nu se schimba la 01.01.2027.\n',
            '# Освобождения 2027\n\nНа копии в 2027 году стояли тестовые значения (P 40 000 — цифра предложения Правительства; M 34 620 и 9 900 — значения '
            '2026). Закон № 247/2026: P = 40 020 (3 335 в месяц), M = 46 680 (3 890), иждивенец = 11 040 (920). Освобождение на иждивенца с тяжёлой '
            'инвалидностью (H, 21 780) не меняется. Освобождения в UNA задаются кодом (P, M, P1 = P + один иждивенец, P2 …), сумма берётся из этой таблицы '
            'по годам — поэтому коды 01.01.2027 менять не нужно.\n',
            '# Exemptions 2027\n\nOn the copy 2027 had test values (P 40 000 — the Government proposal figure; M 34 620 and 9 900 — the 2026 values). Law '
            'no. 247/2026: P = 40 020 (3 335 a month), M = 46 680 (3 890), dependant = 11 040 (920). The severe-disability dependant exemption (H, 21 780) '
            'is unchanged. Exemptions are chosen in UNA by code (P, M, P1 = P + one dependant, P2 …); the amount comes from this yearly table — so the codes '
            'need no change on 01.01.2027.\n')},
        cfg['packages_dir'], None)


if __name__ == '__main__':
    import conn
    import core
    if len(sys.argv) < 3 or sys.argv[1] != 'export':
        sys.exit(__doc__)
    cfg = conn.load()
    tgt = conn.Env('CLIENT@test', cfg)
    {'C54': export_c54, 'C55': export_c55, 'C56': export_c56, 'C57': export_c57, 'L58': export_l58, 'C59': export_c59, 'F60': export_f60, 'L61': export_l61}[sys.argv[2]](tgt, cfg, core)
    print('gata', sys.argv[2])
