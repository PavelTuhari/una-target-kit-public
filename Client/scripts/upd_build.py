r"""Pachetele de actualizare pentru CLIENT@test (noiembrie 2026), construite cu una_upd:
din MODEL (ce are Model și lipsește în CLIENT) și create aici «prin analogie» cu actualizările 1C (calendarul anului următor,
salariul minim, parametrii fiscali ai anului următor).

    python upd_build.py export [cod...]     # scrie pachetele în una_upd\packages
Codurile: L09 situații financiare SNC, F10 forma IPC21, L11 calendarul 2027, L12 salariul minim, P13 politica fiscală 2027 (proiect).
"""
import os as _kos, sys as _ksys  # noqa: E401
_ksys.path.insert(0, _kos.path.dirname(_kos.path.abspath(__file__)))
import kitcfg  # noqa: E402,F401
import calendar as cal
import datetime as dt
import json
import os
import re
import sys

sys.path.insert(0, kitcfg.P('project_root', r'una_upd'))
sys.stdout.reconfigure(encoding='utf-8', errors='replace')
import conn  # noqa: E402
import core  # noqa: E402

D = dt.datetime
FIN = ('BALA2015', 'FORMA2_2015', 'FORMA3_2015', 'FORMA3_2015_2019', 'CASHFLOW_2015', 'ANEXA7_2015')
INL = "rpsid in (%s)" % ', '.join("'%s'" % x for x in FIN)

# 2027: zilele de sărbătoare nelucrătoare (Codul muncii, art. 111); Paștele ortodox 2 mai 2027, Paștele Blajinilor 10 mai
HOL27 = [(D(2027, 1, 1), 'Anul Nou', 'Новый год'), (D(2027, 1, 7), 'Nasterea lui Isus Hristos (Craciunul pe stil vechi)', 'Рождество Христово по старому стилю'),
         (D(2027, 1, 8), 'Nasterea lui Isus Hristos (Craciunul pe stil vechi)', 'Рождество Христово по старому стилю'),
         (D(2027, 3, 8), 'Ziua internationala a femeii', 'Международный женский день'), (D(2027, 5, 1), 'Ziua internationala a solidaritatii oamenilor muncii', 'День международной солидарности трудящихся'),
         (D(2027, 5, 2), 'Pastele (prima zi)', 'Пасха (первый день)'), (D(2027, 5, 3), 'Pastele (a doua zi)', 'Пасха (второй день)'),
         (D(2027, 5, 9), 'Ziua Victoriei si a comemorarii eroilor; Ziua Europei', 'День Победы; День Европы'),
         (D(2027, 5, 10), 'Pastele Blajinilor', 'Радоница (Пасха поминовения)'), (D(2027, 6, 1), 'Ziua Ocrotirii Copilului', 'Международный день защиты детей'),
         (D(2027, 8, 27), 'Ziua Independentei', 'День независимости'), (D(2027, 8, 31), 'Sarbatoarea Limba noastra', 'Праздник «Наш язык»'),
         (D(2027, 12, 25), 'Nasterea lui Isus Hristos (Craciunul pe stil nou)', 'Рождество Христово по новому стилю')]
REG = {1: 8, 2: 4, 3: 7}          # TMS_SYSS R/18 în CLIENT: 1 = 5*8, 2 = 5*4, 3 = 5*7 (ca în sal_setup.py)


def calendar_2027():
    """Zile lucrătoare / nelucrătoare / ore pe lună la 5*8; ultima zi lucrătoare dinaintea unei sărbători — cu o oră mai puțin
    (aceeași regulă ca la calendarul 2026 din sal_setup.py). Transferurile de zile prin hotărâre de Guvern nu sunt incluse."""
    hol = {h[0].date() for h in HOL27} | {dt.date(2028, 1, 1)}
    work = [dt.date(2027, 1, 1) + dt.timedelta(days=i) for i in range(365)]
    work = [d for d in work if d.weekday() < 5 and d not in hol]
    short = set()
    for h in sorted(hol):
        prev = [d for d in work if d < h]
        if prev and (h - prev[-1]).days <= 3:
            short.add(prev[-1])
    out = []
    for m in range(1, 13):
        days = cal.monthrange(2027, m)[1]
        wl = [d for d in work if d.month == m]
        ore = len(wl) * 8 - sum(1 for d in wl if d in short)
        out.append((D(2027, m, 1), len(wl), days - len(wl), ore))
    return out


NOTE = {
    'L09': {
        'ro': "# Situații financiare conform SNC\n\nAduce din MODEL grupul «Rapoarte financiare 2020»: Bilanțul (Forma 1), Situația de profit "
              "și pierdere (Forma 2), Situația modificărilor capitalului propriu (Forma 3), Situația fluxurilor de numerar (Forma 4), "
              "Anexa 7, variantele rotunjite, și forma de setare «2. Setarea rapoartelor financiare». Setările rândurilor (TRP_BTO0 / TRP_BTO1, "
              "rapoartele *_2015) se adaugă numai dacă lipsesc. Formulele rândurilor sunt pe conturile sintetice ale planului general de "
              "conturi — **de verificat de contabil** pe subconturile CLIENT.\n",
        'ru': "# Финансовая отчётность по НСБУ\n\nПереносит из MODEL группу «Rapoarte financiare 2020»: баланс (форма 1), отчёт о прибыли "
              "и убытках (форма 2), отчёт об изменениях собственного капитала (форма 3), отчёт о движении денежных средств (форма 4), "
              "приложение 7, округлённые варианты и форму настройки «2. Настройка финансовых отчетов». Настройки строк (TRP_BTO0 / TRP_BTO1, "
              "отчёты *_2015) добавляются, только если их нет. Формулы строк построены на синтетических счетах общего плана счетов — "
              "**проверить бухгалтеру** на субсчетах CLIENT.\n",
        'en': "# Financial statements under the national accounting standards (SNC)\n\nBrings from MODEL the «Rapoarte financiare 2020» group: "
              "balance sheet (form 1), profit and loss (form 2), changes in equity (form 3), cash flows (form 4), annex 7, the rounded "
              "variants and the settings form «2. Financial report settings». Row settings (TRP_BTO0 / TRP_BTO1, *_2015 reports) are added "
              "only if missing. Row formulas use the synthetic accounts of the general chart — **to be checked by the accountant** "
              "against CLIENT subaccounts.\n"},
    'F10': {
        'ro': "# IPC21: parametrii anuali\n\nForma «IPC21_PARAM_2024» din MODEL (tabela TMS_IPC_PARAM: anul, profitul, impozitul, setul) "
              "pentru datele anuale cerute de declarația IPC21.\n",
        'ru': "# IPC21: годовые параметры\n\nФорма «IPC21_PARAM_2024» из MODEL (таблица TMS_IPC_PARAM: год, прибыль, налог, набор) "
              "для годовых данных декларации IPC21.\n",
        'en': "# IPC21: annual parameters\n\nThe «IPC21_PARAM_2024» form from MODEL (table TMS_IPC_PARAM: year, profit, tax, set) "
              "for the annual data of the IPC21 return.\n"},
    'L11': {
        'ro': "# Calendarul de producție 2027\n\nCa actualizarea anuală a calendarului din 1C: 13 zile de sărbătoare nelucrătoare 2027 "
              "(Codul muncii, art. 111; Paștele 2–3 mai, Paștele Blajinilor 10 mai), normele lunare de zile și ore pentru regimurile "
              "5*8, 5*4, 5*7. Ultima zi lucrătoare dinaintea unei sărbători are o oră mai puțin. Transferurile de zile prin hotărâre de "
              "Guvern pentru 2027 și hramul localității **nu sunt incluse** — se adaugă când se aprobă.\n",
        'ru': "# Производственный календарь 2027\n\nКак ежегодное обновление календаря в 1С: 13 нерабочих праздничных дней 2027 "
              "(Трудовой кодекс, ст. 111; Пасха 2–3 мая, Радоница 10 мая), месячные нормы дней и часов для режимов 5*8, 5*4, 5*7. "
              "Последний рабочий день перед праздником короче на час. Переносы дней постановлением Правительства на 2027 год и "
              "храмовый праздник населённого пункта **не включены** — добавляются после утверждения.\n",
        'en': "# Production calendar 2027\n\nLike the yearly calendar update in 1C: the 13 public holidays of 2027 (Labour Code, art. 111; "
              "Easter 2–3 May, Memorial Easter 10 May), monthly day and hour norms for the 5*8, 5*4 and 5*7 schedules. The last working day "
              "before a holiday is one hour shorter. Government day transfers for 2027 and the local patron-saint day are **not included** — "
              "they are added once approved.\n"},
    'L12': {
        'ro': "# Salariul minim pe țară\n\nRegistrul salariului minim (TMS_CONST, TIP = SLR_SALMIN): 5 500 lei din 01.01.2025, 6 300 lei din "
              "01.01.2026, și view-ul de control YV_SLR_SALMIN_VERIF — salariul tarifar lunar al fiecărui angajat față de minimul "
              "în vigoare, proporțional cu regimul (5*4 = 1/2, 5*7 = 7/8), cu semnul SUB_MINIM. Analog cu registrul «МРОТ» și "
              "verificarea lui din 1C.\n",
        'ru': "# Минимальная зарплата по стране\n\nРегистр минимальной зарплаты (TMS_CONST, TIP = SLR_SALMIN): 5 500 лей с 01.01.2025, "
              "6 300 лей с 01.01.2026, и контрольная вьюха YV_SLR_SALMIN_VERIF — месячный оклад каждого сотрудника против действующего "
              "минимума пропорционально режиму (5*4 = 1/2, 5*7 = 7/8), с признаком SUB_MINIM. Аналог регистра МРОТ и его проверки в 1С.\n",
        'en': "# National minimum wage\n\nMinimum wage register (TMS_CONST, TIP = SLR_SALMIN): 5,500 lei from 01.01.2025, 6,300 lei from "
              "01.01.2026, and the check view YV_SLR_SALMIN_VERIF — each employee's monthly base salary against the minimum in force, "
              "pro rata to the schedule (5*4 = 1/2, 5*7 = 7/8), with the SUB_MINIM flag. The analogue of the 1C minimum wage register and check.\n"},
    'P13': {
        'ro': "# Politica fiscală 2027 — PROIECT\n\nParametrii anuali ai impozitului pe venit pentru 2027 (TSLRPRM_TARIF_AN): scutirea "
              "personală 40 000 lei pe an în loc de 29 700 (proiectul prezentat de Guvern la 06.08.2026). Celelalte valori — ca în 2026, "
              "până la adoptarea legii. **Nu este lege**: în registru are starea «proiect»; se anulează sau se înlocuiește după publicarea "
              "în Monitorul Oficial.\n",
        'ru': "# Налоговая политика 2027 — ПРОЕКТ\n\nГодовые параметры подоходного налога на 2027 (TSLRPRM_TARIF_AN): персональная льгота "
              "40 000 лей в год вместо 29 700 (проект, представленный Правительством 06.08.2026). Остальные значения — как в 2026 до "
              "принятия закона. **Это не закон**: в реестре состояние «проект»; откатывается или заменяется после публикации в "
              "Monitorul Oficial.\n",
        'en': "# Fiscal policy 2027 — DRAFT\n\nAnnual income tax parameters for 2027 (TSLRPRM_TARIF_AN): personal exemption 40,000 lei a year "
              "instead of 29,700 (draft presented by the Government on 06.08.2026). The other values stay as in 2026 until the law is "
              "adopted. **Not law yet**: the registry status is «draft»; it is rolled back or replaced after publication in the Official Gazette.\n"},
}

VIEW = """CREATE OR REPLACE VIEW YV_SLR_SALMIN_VERIF AS
SELECT d.sc_munc, u.codvechi nr_tabel, u.denumirea, d.datastart, d.dataend, d.calc_saltar salariu_tarifar, d.regim_r_18 regim,
       to_number(m.value) salariu_minim, m.datastart minim_din,
       round(to_number(m.value) * decode(d.regim_r_18, 2, 0.5, 3, 0.875, 1), 2) minim_regim,
       case when d.calc_saltar < round(to_number(m.value) * decode(d.regim_r_18, 2, 0.5, 3, 0.875, 1), 2) then 'DA' else 'NU' end sub_minim
  FROM vslrprm_docs d
  JOIN tms_univers u ON u.cod = d.sc_munc
  JOIN tms_const m ON m.tip = 'SLR_SALMIN' AND m.id = 'SALARIU_MINIM'
       AND m.datastart <= least(d.dataend, nvl(m.dataend, d.dataend)) AND nvl(m.dataend, date '3000-12-31') >= d.datastart
 WHERE d.calc_tip_r_61 = 1 AND d.calc_saltar > 0
"""


FIXDZ = """UPDATE VSLRPRM_CALENDDZ z SET tip = 'O', ore = 0
 WHERE z.tip = 'L' AND NVL(z.oras_s_12, 0) = 0 AND z.dd >= DATE '2026-01-01'
   AND TO_CHAR(z.dd, 'DY', 'NLS_DATE_LANGUAGE=AMERICAN') IN ('SAT', 'SUN')
   AND EXISTS (SELECT 1 FROM tslrprm_calend_prazdn p WHERE p.dd = z.dd + 1 AND NVL(p.oras_s_12, 0) = 0)
"""
UNDODZ = """UPDATE VSLRPRM_CALENDDZ z SET tip = 'L', ore = 7
 WHERE z.tip = 'O' AND z.ore = 0 AND NVL(z.oras_s_12, 0) = 0 AND z.dd >= DATE '2026-01-01' AND z.tip_r_18 = 1
   AND TO_CHAR(z.dd, 'DY', 'NLS_DATE_LANGUAGE=AMERICAN') IN ('SAT', 'SUN')
   AND EXISTS (SELECT 1 FROM tslrprm_calend_prazdn p WHERE p.dd = z.dd + 1 AND NVL(p.oras_s_12, 0) = 0)
"""
NOTE['C14'] = {
    'ro': "# Calendar: ajunul sărbătorii numai în zi lucrătoare\n\nDefect găsit la testarea actualizării L11 (calendarul 2027): view-ul "
          "VSLRPRM_CALEND_PRAZDN1 punea ziua scurtată (-1 oră) pe ziua calendaristică dinaintea sărbătorii, chiar dacă era sâmbătă sau "
          "duminică; triggerul calendarului o scria în TSLRPRM_CALENDDZ ca zi lucrătoare de 7 ore, iar norma lunii la regimul 5*8 creștea "
          "cu o zi (martie 2027: 23 de zile în loc de 22). Corecția: (1) view-ul alege ajunul numai de luni până vineri; (2) zilele de "
          "sâmbătă / duminică puse greșit în 2026–2027 devin zile libere (tip «O»), normele lunare se recalculează de trigger. "
          "Ambii pași au script de anulare. Decembrie 2026 (exemplele de calcul) nu se schimbă.\n",
    'ru': "# Календарь: предпраздничный день только в рабочий день\n\nДефект найден при проверке обновления L11 (календарь 2027): вьюха "
          "VSLRPRM_CALEND_PRAZDN1 ставила сокращённый день (−1 час) на календарный день перед праздником, даже если это суббота или "
          "воскресенье; триггер календаря записывал его в TSLRPRM_CALENDDZ как рабочий день на 7 часов, и норма месяца в режиме 5*8 "
          "росла на день (март 2027: 23 дня вместо 22). Исправление: (1) вьюха выбирает канун только с понедельника по пятницу; "
          "(2) ошибочно поставленные субботы / воскресенья 2026–2027 становятся выходными (тип «O»), месячные нормы пересчитывает "
          "триггер. У обоих шагов есть скрипт отката. Декабрь 2026 (примеры расчёта) не меняется.\n",
    'en': "# Calendar: holiday eve only on a working day\n\nDefect found while testing update L11 (calendar 2027): the view "
          "VSLRPRM_CALEND_PRAZDN1 put the shortened day (−1 hour) on the calendar day before a holiday even when it was a Saturday or "
          "Sunday; the calendar trigger wrote it into TSLRPRM_CALENDDZ as a 7-hour working day, and the monthly norm of the 5*8 schedule "
          "grew by one day (March 2027: 23 days instead of 22). The fix: (1) the view picks the eve only Monday to Friday; (2) the wrongly "
          "set Saturdays / Sundays of 2026–2027 become days off (type «O»), the monthly norms are recalculated by the trigger. Both steps "
          "have an undo script. December 2026 (the calculation examples) does not change.\n"}


USERS_SQL = """DECLARE
  v_grp INT;
  PROCEDURE prop(p_obj INT, p_name VARCHAR2, p_vt VARCHAR2, p_s VARCHAR2 := NULL, p_i NUMBER := NULL, p_b VARCHAR2 := NULL) IS
  BEGIN
    UPDATE a$adp SET svalue = p_s, ivalue = p_i, bvalue = p_b WHERE obj_id = p_obj AND key = UPPER(p_name);
    IF SQL%ROWCOUNT = 0 THEN
      INSERT INTO a$adp (obj_id, name, gr, vtype, svalue, ivalue, bvalue) VALUES (p_obj, p_name, 'Общая', p_vt, p_s, p_i, p_b);
    END IF;
  END;
  PROCEDURE usr(p_login VARCHAR2, p_fio VARCHAR2) IS
    v_obj INT;
    v_id INT;
  BEGIN
    SELECT MAX(p.obj_id) INTO v_obj FROM a$adp p JOIN a$adm a ON a.obj_id = p.obj_id
     WHERE a.obj_type = 7 AND a.obj_subtype = 0 AND p.key = 'USERNAME' AND UPPER(p.svalue) = UPPER(p_login);
    IF v_obj IS NULL THEN
      SELECT NVL(MAX(p.ivalue), 0) + 1 INTO v_id FROM a$adp p JOIN a$adm a ON a.obj_id = p.obj_id
       WHERE a.obj_type = 7 AND p.key = 'ID' AND NVL(p.ivalue, 0) < 20000;
      INSERT INTO a$adm (obj_type, obj_subtype, parent_id, name0, name1) VALUES (7, 0, v_grp, p_login, p_login) RETURNING obj_id INTO v_obj;
      prop(v_obj, 'ID', 'I', p_i => v_id);
      prop(v_obj, 'UserName', 'S', p_login);
      prop(v_obj, 'Admin', 'I', p_i => 1);
      prop(v_obj, 'groupid', 'I', p_i => 0);
    END IF;
    UPDATE a$adm SET date_final = NULL WHERE obj_id = v_obj;
    prop(v_obj, 'Enabled', 'B', p_b => '1');
    prop(v_obj, 'Familia Numele Prenumele', 'S', p_fio);
    prop(v_obj, 'periodstart', 'S', '01.01.2026');
    prop(v_obj, 'periodfinish', 'S', '31.12.2027');
    prop(v_obj, 'XDEF_BGFILTER', 'S', '333');
    prop(v_obj, 'XDEF_NRSET', 'I', p_i => 3);
  END;
BEGIN
  SELECT obj_id INTO v_grp FROM a$adm WHERE obj_type = 7 AND obj_subtype = -1 AND section = 'USERS GROUP';
  usr('gc', 'Consultant UNA gc');
  usr('rc', 'Consultant UNA rc');
  usr('mo', 'Consultant UNA mo');
  usr('rm', 'Consultant UNA rm');
END;
"""
USERS_UNDO = """BEGIN
  UPDATE a$adm a SET date_final = TRUNC(SYSDATE) - 1 WHERE a.obj_type = 7 AND a.obj_subtype = 0 AND EXISTS
    (SELECT 1 FROM a$adp p WHERE p.obj_id = a.obj_id AND p.key = 'USERNAME' AND LOWER(p.svalue) IN ('gc', 'rc', 'mo'));
  UPDATE a$adp p SET svalue = '31.12.2024' WHERE p.key = 'PERIODFINISH' AND p.obj_id IN
    (SELECT q.obj_id FROM a$adp q WHERE q.key = 'USERNAME' AND LOWER(q.svalue) = 'rm');
END;
"""


def docs_rows(tgt):
    """A$LOB tip 20 («documentație md»): ghidul și politica pe nodul COMPANY, instrucțiunea fiecărui modul pe nodurile documentelor lui."""
    import glob
    root = kitcfg.P('project_root', r'Client\politica')
    data = json.load(open(kitcfg.P('project_root', r'Client\work\manual\data.json'), encoding='utf-8'))
    c = tgt.cur()
    c.execute("select obj_id from a$adm where section = 'COMPANY'")
    company = c.fetchone()[0]
    now = D.now().replace(microsecond=0)
    rows = []
    for f in sorted(glob.glob(os.path.join(root, 'ghid_contabil_*.md')) + glob.glob(os.path.join(root, 'politica_contabila_*.md'))):
        rows.append([company, 0, 20, 'md:' + os.path.basename(f), open(f, 'rb').read(), now])
    for m in data['modules']:
        files = sorted(glob.glob(os.path.join(root, 'instructiune', 'modul_%s_*.md' % m['id'])))
        for d in m['docs']:
            if d['node']:
                for f in files:
                    rows.append([d['node'], 0, 20, 'md:instructiune/' + os.path.basename(f), open(f, 'rb').read(), now])
    return rows


NOTE['D15'] = {
    'ro': "# Ghidul contabilului CLIENT\n\nPolitica contabilă (proiect, 15 capitole și lista «de verificat») și instrucțiunea pe toate modulele care au "
          "făcut înregistrări în 2024–2026 (achiziții, vânzări, stocuri, casă, bancă, mijloace fixe, TVA, alte operații, salarii), cu "
          "înregistrările tipice din date, calendarul contabilului și conturile proprii. Fișierele md (RO / RU / EN) se pun în A$LOB tip 20: "
          "ghidul și politica pe nodul COMPANY, instrucțiunea modulului pe nodul fiecărui document al lui. Politica din 13.11 se înlocuiește "
          "(copia veche rămâne în registrul actualizărilor).\n",
    'ru': "# Руководство бухгалтера CLIENT\n\nУчётная политика (проект, 15 глав и список «проверить») и инструкция по всем модулям, которые "
          "формировали проводки в 2024–2026 (закупки, продажи, запасы, касса, банк, ОС, НДС, прочие операции, зарплата), с типовыми "
          "проводками по данным, календарём бухгалтера и собственными счетами. Md-файлы (RO / RU / EN) кладутся в A$LOB тип 20: руководство "
          "и политика — на узел COMPANY, инструкция модуля — на узел каждого его документа. Политика от 13.11 заменяется (старая копия "
          "остаётся в реестре обновлений).\n",
    'en': "# CLIENT accountant guide\n\nThe accounting policy (draft, 15 chapters and a «to check» list) and a guide to every module that produced "
          "entries in 2024–2026 (purchases, sales, inventory, cash, bank, fixed assets, VAT, other operations, payroll), with typical entries "
          "from the data, the accountant calendar and CLIENT's own accounts. The md files (RO / RU / EN) go to A$LOB type 20: the guide and "
          "policy on the COMPANY node, each module's guide on the node of each of its documents. The 13.11 policy is replaced (the old copy "
          "stays in the update registry).\n"}


def specs(tgt):
    import ddl as DD
    c = tgt.cur()
    old_view = DD.Dict(tgt).view('VSLRPRM_CALEND_PRAZDN1')
    new_view = old_view.rstrip() + "\n    WHERE TO_CHAR(A.DD - 1, 'DY', 'NLS_DATE_LANGUAGE=AMERICAN') NOT IN ('SAT', 'SUN')\n"
    c.execute("select an, suma_p, suma_s, suma_m, suma_h, suma_1, at1, at2, at3, ap1, ap2, ap3, limit_baza_socfond, suma_sm "
              "from TSLRPRM_TARIF_AN where an = date '2026-01-01'")
    r26 = list(c.fetchone())
    r27 = [D(2027, 1, 1), 40000] + r26[2:]
    calm = calendar_2027()
    return {
        'L09': ('MODEL@prod', {
            'id': 'CLIENT-2026.11-L09', 'kind': 'legislativ', 'status': 'lege', 'effective': '2020-01-01',
            'title': {'ro': 'Situații financiare SNC: Bilanț (F1), F2, F3, F4, Anexa 7 și setările rândurilor',
                      'ru': 'Финансовая отчётность НСБУ: баланс (Ф1), Ф2, Ф3, Ф4, приложение 7 и настройки строк',
                      'en': 'SNC financial statements: balance sheet (F1), F2, F3, F4, annex 7 and row settings'},
            'legal': {'ro': 'Legea contabilității și raportării financiare nr. 287/2017; SNC «Prezentarea situațiilor financiare»',
                      'ru': 'Закон о бухгалтерском учёте и финансовой отчётности № 287/2017; НСБУ «Представление финансовых отчётов»',
                      'en': 'Accounting and Financial Reporting Law no. 287/2017; SNC «Presentation of financial statements»'},
            'roots': [{'key': '9002', 'parent_section': 'FIN'}, {'key': 'F_FINANCIAL_REPS', 'parent_section': 'FORMS GROUP:5'}],
            'rows': [{'table': 'TRP_BTO0', 'key': ['RPSID'], 'where': INL, 'mode': 'insert_missing'},
                     {'table': 'TRP_BTO1', 'key': ['RPSID'], 'where': INL, 'mode': 'group_missing'}],
            'note': NOTE['L09']}),
        'F10': ('MODEL@prod', {
            'id': 'CLIENT-2026.11-F10', 'kind': 'functional', 'status': 'lege', 'effective': '2024-01-01',
            'title': {'ro': 'IPC21: forma parametrilor anuali (ediția 2024)', 'ru': 'IPC21: форма годовых параметров (редакция 2024)',
                      'en': 'IPC21: annual parameters form (2024 edition)'},
            'legal': {'ro': 'Declarația IPC21 (formularul SFS în vigoare)', 'ru': 'Декларация IPC21 (действующая форма ГНС)',
                      'en': 'IPC21 return (current State Tax Service form)'},
            'roots': [{'key': 'IPC21_PARAM', 'parent_section': 'FORMS GROUP:5'}], 'note': NOTE['F10']}),
        'L11': ('CLIENT@test', {
            'id': 'CLIENT-2026.11-L11', 'kind': 'legislativ', 'status': 'lege', 'effective': '2027-01-01',
            'title': {'ro': 'Calendarul de producție 2027 (sărbători, norme de zile și ore)', 'ru': 'Производственный календарь 2027 (праздники, нормы дней и часов)',
                      'en': 'Production calendar 2027 (holidays, day and hour norms)'},
            'legal': {'ro': 'Codul muncii nr. 154/2003, art. 95 și art. 111', 'ru': 'Трудовой кодекс № 154/2003, ст. 95 и ст. 111',
                      'en': 'Labour Code no. 154/2003, art. 95 and art. 111'},
            'rows': [{'table': 'TSLRPRM_CALEND_PRAZDN', 'key': ['DD'], 'cols': ['DD', 'ORAS_S_12', 'COMENT'], 'mode': 'insert_missing',
                      'data': [[h[0], 0, h[1]] for h in HOL27]},
                     {'table': 'TSLRPRM_CALENDM', 'key': ['DD'], 'cols': ['DD', 'ZILE_L', 'ZILE_O', 'ORE_L'], 'mode': 'insert_missing',
                      'data': [list(x) for x in calm]},
                     {'table': 'TSLRPRM_CALENDDL', 'key': ['TIP_R_18', 'DD'], 'cols': ['TIP_R_18', 'DD', 'ZILE', 'ORE'], 'mode': 'insert_missing',
                      'data': [[reg, x[0], x[1], x[3] if h == 8 else x[1] * h] for x in calm for reg, h in REG.items()]}],
            'note': NOTE['L11']}),
        'L12': ('CLIENT@test', {
            'id': 'CLIENT-2026.11-L12', 'kind': 'legislativ', 'status': 'lege', 'effective': '2026-01-01',
            'title': {'ro': 'Salariul minim pe țară 2025–2026 și verificarea salariilor tarifare', 'ru': 'Минимальная зарплата по стране 2025–2026 и проверка окладов',
                      'en': 'National minimum wage 2025–2026 and base salary check'},
            'legal': {'ro': 'Hotărârile Guvernului privind cuantumul salariului minim pe țară (5 500 lei din 2025, 6 300 lei din 2026)',
                      'ru': 'Постановления Правительства о минимальной зарплате по стране (5 500 лей с 2025, 6 300 лей с 2026)',
                      'en': 'Government decisions on the national minimum wage (5,500 lei from 2025, 6,300 lei from 2026)'},
            'rows': [{'table': 'TMS_CONST', 'key': ['TIP', 'ID', 'DATASTART'], 'cols': ['TIP', 'ID', 'DATASTART', 'DATAEND', 'VALUE', 'DENUMIREA'],
                      'mode': 'merge',
                      'data': [['SLR_SALMIN', 'SALARIU_MINIM', D(2025, 1, 1), D(2025, 12, 31), '5500', 'Salariul minim pe tara, lei pe luna'],
                               ['SLR_SALMIN', 'SALARIU_MINIM', D(2026, 1, 1), D(3000, 12, 31), '6300', 'Salariul minim pe tara, lei pe luna']]}],
            'sql': [{'name': '01_YV_SLR_SALMIN_VERIF', 'title': 'view de control', 'text': VIEW}],
            'note': NOTE['L12']}),
        'C14': ('CLIENT@test', {
            'id': 'CLIENT-2026.11-C14', 'kind': 'corectie', 'status': 'lege', 'effective': '2026-01-01',
            'title': {'ro': 'Calendar: ajunul sărbătorii (−1 oră) numai în zi lucrătoare; normele 2026–2027 recalculate',
                      'ru': 'Календарь: предпраздничный день (−1 час) только в рабочий день; нормы 2026–2027 пересчитаны',
                      'en': 'Calendar: holiday eve (−1 hour) only on a working day; 2026–2027 norms recalculated'},
            'legal': {'ro': 'Codul muncii nr. 154/2003: reducerea cu o oră a zilei de muncă din ajunul sărbătorii nelucrătoare',
                      'ru': 'Трудовой кодекс № 154/2003: сокращение на час рабочего дня накануне нерабочего праздника',
                      'en': 'Labour Code no. 154/2003: one-hour shorter working day on the eve of a public holiday'},
            'sql': [{'name': '01_VSLRPRM_CALEND_PRAZDN1', 'title': 'view', 'text': new_view, 'undo_text': old_view},
                    {'name': '02_CALENDDZ_weekend', 'title': 'date 2026-2027', 'text': FIXDZ, 'undo_text': UNDODZ}],
            'note': NOTE['C14']}),
        'D15': ('CLIENT@test', {
            'id': 'CLIENT-2026.11-D15', 'kind': 'functional', 'status': 'lege', 'effective': '2026-11-14',
            'title': {'ro': 'Ghidul contabilului: politica contabilă și instrucțiunea pe module (documentație în configurație)',
                      'ru': 'Руководство бухгалтера: учётная политика и инструкция по модулям (документация в конфигурации)',
                      'en': 'Accountant guide: accounting policy and module guide (documentation in the configuration)'},
            'legal': {'ro': 'Legea nr. 287/2017 (politicile contabile); SNC', 'ru': 'Закон № 287/2017 (учётная политика); НСБУ',
                      'en': 'Law no. 287/2017 (accounting policies); SNC'},
            'rows': [{'table': 'A$LOB', 'key': ['OBJ_ID', 'USER_ID', 'LOB_TYPE', 'LOB_NAME'],
                      'cols': ['OBJ_ID', 'USER_ID', 'LOB_TYPE', 'LOB_NAME', 'LOB_VALUE', 'TIME_STAMP'], 'mode': 'merge', 'data': docs_rows(tgt)}],
            'note': NOTE['D15']}),
        'P13': ('CLIENT@test', {
            'id': 'CLIENT-2027.01-P13', 'kind': 'legislativ', 'status': 'proiect', 'effective': '2027-01-01',
            'title': {'ro': 'Politica fiscală 2027 (proiect): scutirea personală 40 000 lei pe an', 'ru': 'Налоговая политика 2027 (проект): персональная льгота 40 000 лей в год',
                      'en': 'Fiscal policy 2027 (draft): personal exemption 40,000 lei a year'},
            'legal': {'ro': 'Proiectul politicii fiscale și vamale 2027 (Guvern, 06.08.2026) — neadoptat',
                      'ru': 'Проект налогово-таможенной политики 2027 (Правительство, 06.08.2026) — не принят',
                      'en': 'Draft fiscal and customs policy 2027 (Government, 06.08.2026) — not adopted'},
            'rows': [{'table': 'TSLRPRM_TARIF_AN', 'key': ['AN'],
                      'cols': ['AN', 'SUMA_P', 'SUMA_S', 'SUMA_M', 'SUMA_H', 'SUMA_1', 'AT1', 'AT2', 'AT3', 'AP1', 'AP2', 'AP3', 'LIMIT_BAZA_SOCFOND', 'SUMA_SM'],
                      'mode': 'merge', 'data': [r27]}],
            'note': NOTE['P13']}),
    }


AFX_SKIP = re.compile(r'^(TEMP_|YMAGR_|YMTC_|T_AFX22|YTEMP_|AFIX_UPGR|AFIXI1|AFX1_JIN)')
NOTE['M23'] = {
    'ro': "# Mijloacele fixe: modulul AFIX din MODEL\n\nCLIENT avea versiunea veche a modulului (7 tipuri de documente, grupul «Active fixe» "
          "460:0:FS_AFX). Se aduce versiunea MODEL: documentele afx00–afx42 (sold, intrare în exploatare, calculul uzurii, mișcare internă, "
          "vânzare, lichidare, reevaluare, inventariere, **uzura în scopuri fiscale** afx40 / afx42, grupa «alte», terenuri, impozite), "
          "rapoartele «09.Active Fixe», forma de setări «Ajustari FF», jurnalul «01. Active fixe», pachetele și view-urile AFIX. Datele "
          "existente (TMS_AFX, documentele 5100 / 5101 / 5104) rămân; grupul vechi de documente se dezactivează (nu se șterge).\n",
    'ru': "# Основные средства: модуль AFIX из MODEL\n\nВ CLIENT стояла старая версия модуля (7 типов документов, группа «Active fixe» "
          "460:0:FS_AFX). Переносится версия MODEL: документы afx00–afx42 (сальдо, ввод в эксплуатацию, расчёт износа, внутреннее "
          "перемещение, продажа, ликвидация, переоценка, инвентаризация, **износ в налоговых целях** afx40 / afx42, группа «прочие», земля, "
          "налоги), отчёты «09.Active Fixe», форма настроек «Ajustari FF», журнал «01. Active fixe», пакеты и вьюхи AFIX. Существующие "
          "данные (TMS_AFX, документы 5100 / 5101 / 5104) остаются; старая группа документов отключается (не удаляется).\n",
    'en': "# Fixed assets: the AFIX module from MODEL\n\nCLIENT had the old module version (7 document types, group «Active fixe» "
          "460:0:FS_AFX). The MODEL version is brought over: documents afx00–afx42 (opening balance, commissioning, depreciation, internal "
          "move, sale, disposal, revaluation, stock-taking, **tax depreciation** afx40 / afx42, the «other» group, land, taxes), the "
          "«09.Active Fixe» reports, the «Ajustari FF» settings form, the «01. Active fixe» journal, the AFIX packages and views. Existing "
          "data (TMS_AFX, documents 5100 / 5101 / 5104) stay; the old document group is deactivated (not deleted).\n"}


def afix_spec(src, tgt):
    """Specificația pachetului M23: rădăcinile de configurație AFIX și toate obiectele DB AFIX ale sursei (înlocuire cu copie de rezervă)."""
    import ddl as DD
    objs = DD.Dict(src).objects()
    names = sorted({n for n, t in objs if re.search(r'AFIX|AFX', n) and not AFX_SKIP.search(n)})
    c = tgt.cur()
    c.execute("select section from a$adm where obj_id = (select parent_id from a$adm where obj_id = 86)")
    jpar = c.fetchone()[0]
    c.execute("select count(*) from a$adm where section = 'RG13_MAIN_NEW' or name0 like '01.Raport universal-NOU%'")
    return {
        'id': 'CLIENT-2026.11-M23', 'kind': 'functional', 'status': 'lege', 'effective': '2026-11-18',
        'title': {'ro': 'Mijloacele fixe: modulul AFIX din MODEL (documente, rapoarte, setări, uzura în scopuri fiscale)',
                  'ru': 'Основные средства: модуль AFIX из MODEL (документы, отчёты, настройки, износ в налоговых целях)',
                  'en': 'Fixed assets: the AFIX module from MODEL (documents, reports, settings, tax depreciation)'},
        'legal': {'ro': 'Codul fiscal, art. 26¹ (amortizarea în scopuri fiscale); SNC «Imobilizări necorporale și corporale»',
                  'ru': 'Налоговый кодекс, ст. 26¹ (амортизация в налоговых целях); НСБУ «Долгосрочные нематериальные и материальные активы»',
                  'en': 'Tax Code, art. 26¹ (tax depreciation); SNC «Intangible and tangible non-current assets»'},
        'roots': [{'key': '2772'}, {'key': '1551'}, {'key': '5080', 'parent_section': 'AFIX_RP'}, {'key': '1205', 'parent_section': 'FORMS GROUP:5'},
                  {'key': '1212', 'parent_section': jpar}],
        'ddl': [{'name': n, 'mode': 'replace'} for n in names],
        'sql': [{'name': '01_grupul_vechi', 'title': 'dezactivarea grupului vechi',
                 'text': "UPDATE a$adm SET date_final = TRUNC(SYSDATE) - 1 WHERE section = '460:0:FS_AFX' AND obj_type = 1 AND date_final IS NULL",
                 'undo_text': "UPDATE a$adm SET date_final = NULL WHERE section = '460:0:FS_AFX' AND obj_type = 1"}],
        'note': NOTE['M23']}


def main(a):
    if not a or a[0] != 'export':
        sys.exit(__doc__)
    if a[1:] == ['R27']:                         # readucerea obiectelor de mijloace fixe la starea producției CLIENT (sursa: CLIENT@prod, numai citire)
        import ddl as DD
        cfg = conn.load()
        tgt = conn.Env('CLIENT@test', cfg)
        src = conn.Env('CLIENT@prod', cfg)
        sd = DD.Dict(src)
        objs = sd.objects()
        names = {n for n, t in objs if re.search(r'AFIX|AFX', n) and t != 'TABLE'}
        names |= set(sd.triggers_of(['VMS_AFX', 'VMS_AFX_CAT_2004', 'VMS_UNIV_AFX', 'TMS_AFX', 'TMS_AFX_CAT_2004', 'TMDB_5100AFX', 'TMDB_AFXA', 'TMDB_AFIX']))
        core.export_package(src, {
            'id': 'CLIENT-2026.11-R27', 'kind': 'corectie', 'status': 'lege', 'effective': '2026-11-18',
            'title': {'ro': 'Mijloacele fixe: obiectele DB readuse la starea producției CLIENT (după anularea M23)',
                      'ru': 'Основные средства: объекты БД возвращены к состоянию рабочей базы CLIENT (после отката M23)',
                      'en': 'Fixed assets: DB objects restored to the CLIENT production state (after the M23 rollback)'},
            'legal': {'ro': 'Corecție tehnică', 'ru': 'Техническое исправление', 'en': 'Technical fix'},
            'ddl': [{'name': n, 'mode': 'replace'} for n in sorted(names)],
            'note': {'ro': '# Readucerea la starea producției\n\nLa înlocuirea unui view Oracle șterge triggerele INSTEAD OF ale lui; anularea M23 a readus '
                           'textele, dar nu și aceste triggere. Toate obiectele de mijloace fixe (nume cu AFIX / AFX și triggerele tabelelor și '
                           'view-urilor modulului) se compară cu CLIENT@prod și se aduc la aceeași stare.\n',
                     'ru': '# Возврат к состоянию рабочей базы\n\nПри замене представления Oracle удаляет его триггеры INSTEAD OF; откат M23 вернул тексты, '
                           'но не эти триггеры. Все объекты основных средств (имена с AFIX / AFX и триггеры таблиц и представлений модуля) '
                           'сверяются с CLIENT@prod и приводятся к тому же состоянию.\n',
                     'en': '# Restore to the production state\n\nWhen a view is replaced Oracle drops its INSTEAD OF triggers; the M23 rollback restored '
                           'the texts but not those triggers. All fixed-asset objects (names with AFIX / AFX and the triggers of the module\'s '
                           'tables and views) are compared with CLIENT@prod and brought to the same state.\n'}},
            cfg['packages_dir'], None)
        return
    if a[1:] == ['C26']:
        cfg = conn.load()
        tgt = conn.Env('CLIENT@test', cfg)
        core.export_package(tgt, {
            'id': 'CLIENT-2026.11-C26', 'kind': 'corectie', 'status': 'lege', 'effective': '2026-11-18',
            'title': {'ro': 'Mijloacele fixe: grupul vechi de documente rămâne cel de lucru; documentele AFIX noi — după conversia datelor',
                      'ru': 'Основные средства: рабочей остаётся старая группа документов; новые документы AFIX — после конвертации данных',
                      'en': 'Fixed assets: the old document group stays the working one; the new AFIX documents wait for data conversion'},
            'legal': {'ro': 'Constatare la probă (18.11.2026)', 'ru': 'Замечание при проверке (18.11.2026)', 'en': 'Test finding (18.11.2026)'},
            'sql': [{'name': '01_grupuri', 'title': 'grupul vechi activ, cel nou în așteptare',
                     'text': "BEGIN\n  UPDATE a$adm SET date_final = NULL WHERE section = '460:0:FS_AFX' AND obj_type = 1;\n"
                             "  UPDATE a$adm SET date_final = TRUNC(SYSDATE) - 1 WHERE section = 'AFIX_DOC' AND obj_type = 1 AND date_final IS NULL;\nEND;",
                     'undo_text': "BEGIN\n  UPDATE a$adm SET date_final = TRUNC(SYSDATE) - 1 WHERE section = '460:0:FS_AFX' AND obj_type = 1;\n"
                                  "  UPDATE a$adm SET date_final = NULL WHERE section = 'AFIX_DOC' AND obj_type = 1;\nEND;"}],
            'note': {'ro': '# Două modele de date\n\nModulul vechi CLIENT ține fișele și uzura în TMS_AFX / TMDB_5100AFX / TMDB_AFXA (456 de fișe, 18 106 '
                           'rânduri), modulul MODEL — în TMDB_AFIX și registrul VMDB_REG_A. Documentele vechi deschise cu formele noi apar goale. '
                           'Până la conversia datelor grupul vechi «Active fixe» rămâne cel de lucru, iar grupul nou AFIX_DOC este dezactivat '
                           '(instalat, nu șters). Rapoartele, forma de setări și jurnalul noi rămân vizibile.\n',
                     'ru': '# Две модели данных\n\nСтарый модуль CLIENT хранит карточки и износ в TMS_AFX / TMDB_5100AFX / TMDB_AFXA (456 карточек, '
                           '18 106 строк), модуль MODEL — в TMDB_AFIX и регистре VMDB_REG_A. Старые документы в новых формах открываются пустыми. '
                           'До конвертации данных рабочей остаётся старая группа «Active fixe», новая группа AFIX_DOC отключена (установлена, не '
                           'удалена). Новые отчёты, форма настроек и журнал остаются видимыми.\n',
                     'en': '# Two data models\n\nThe old CLIENT module keeps asset cards and depreciation in TMS_AFX / TMDB_5100AFX / TMDB_AFXA (456 cards, '
                           '18,106 rows), the MODEL module — in TMDB_AFIX and the VMDB_REG_A register. Old documents opened with the new forms '
                           'look empty. Until the data is converted the old «Active fixe» group stays the working one and the new AFIX_DOC group '
                           'is deactivated (installed, not deleted). The new reports, settings form and journal stay visible.\n'}},
            cfg['packages_dir'], None)
        return
    if a[1:] == ['C25']:
        cfg = conn.load()
        tgt = conn.Env('CLIENT@test', cfg)
        c = tgt.cur()
        c.execute("select obj_id from a$adm where section = 'J_AF' and date_final is null")
        j = c.fetchone()[0]
        core.export_package(tgt, {
            'id': 'CLIENT-2026.11-C25', 'kind': 'corectie', 'status': 'lege', 'effective': '2026-11-18',
            'title': {'ro': 'Jurnalul «01. Active fixe»: filtrul pe codurile CLIENT (fără tipul 48101)',
                      'ru': 'Журнал «01. Active fixe»: фильтр на кодах CLIENT (без типа 48101)',
                      'en': 'Journal «01. Active fixe»: filter on CLIENT codes (without type 48101)'},
            'legal': {'ro': 'Corecție tehnică', 'ru': 'Техническое исправление', 'en': 'Technical fix'},
            'rows': [{'table': 'A$ADP', 'key': ['OBJ_ID', 'NAME'], 'cols': ['OBJ_ID', 'NAME', 'LVALUE'], 'mode': 'merge',
                      'data': [[j, 'SQLFilter', 'SYSFID>=5100 and SYSFID<=5199'], [j, 'DocTypesFilter', 'ID>=5100 and ID<=5199']]}],
            'note': {'ro': '# Filtrul jurnalului\n\nÎn MODEL jurnalul includea tipul 48101; în CLIENT 48101 este «Procurarea mărfurilor de la firme RM».\n',
                     'ru': '# Фильтр журнала\n\nВ MODEL журнал включал тип 48101; в CLIENT 48101 — «Приобретение товаров от фирм РМ».\n',
                     'en': '# Journal filter\n\nIn MODEL the journal included type 48101; in CLIENT 48101 is «Purchase of goods from Moldovan firms».\n'}},
            cfg['packages_dir'], None)
        return
    if a[1:] == ['C24']:
        cfg = conn.load()
        tgt = conn.Env('CLIENT@test', cfg)
        src = conn.Env('MODEL@prod', cfg)
        core.export_package(src, {
            'id': 'CLIENT-2026.11-C24', 'kind': 'corectie', 'status': 'lege', 'effective': '2026-11-18',
            'title': {'ro': 'Mijloacele fixe: corecții după M23 (corpul PKG_AFX, BG_UTIL, BG_UZURA_NULA)',
                      'ru': 'Основные средства: исправления после M23 (тело PKG_AFX, BG_UTIL, BG_UZURA_NULA)',
                      'en': 'Fixed assets: fixes after M23 (PKG_AFX body, BG_UTIL, BG_UZURA_NULA)'},
            'legal': {'ro': 'Corecție tehnică', 'ru': 'Техническое исправление', 'en': 'Technical fix'},
            'ddl': [{'name': 'PKG_AFX', 'mode': 'replace'}, {'name': 'BG_UTIL', 'mode': 'replace'}, {'name': 'BG_UZURA_NULA', 'mode': 'replace'},
                    {'name': 'BG_AFX', 'mode': 'replace'}],
            'note': {'ro': '# Corecții după M23\n\nCorpul pachetului PKG_AFX fusese tăiat la aplicare (instrumentul scotea «/» de la sfârșitul unui '
                           'comentariu «*/» — corectat în una_upd); BG_AFX cerea pachetul BG_UTIL și tabela BG_UZURA_NULA, care lipseau.\n',
                     'ru': '# Исправления после M23\n\nТело пакета PKG_AFX обрезалось при применении (инструмент убирал «/» в конце комментария '
                           '«*/» — исправлено в una_upd); BG_AFX требовал пакет BG_UTIL и таблицу BG_UZURA_NULA, которых не было.\n',
                     'en': '# Fixes after M23\n\nThe PKG_AFX package body was cut on apply (the tool stripped the «/» ending a «*/» comment — fixed '
                           'in una_upd); BG_AFX needed the BG_UTIL package and the BG_UZURA_NULA table, which were missing.\n'}},
            cfg['packages_dir'], tgt)
        return
    if a[1:] == ['M23']:
        cfg = conn.load()
        tgt = conn.Env('CLIENT@test', cfg)
        src = conn.Env('MODEL@prod', cfg)
        core.export_package(src, afix_spec(src, tgt), cfg['packages_dir'], tgt)
        return
    cfg = conn.load()
    tgt = conn.Env('CLIENT@test', cfg)
    sp = specs(tgt)
    import copy                                  # D16: aceeași documentație, redacția finală a politicii (decizii luate)
    d16 = copy.deepcopy(sp['D15'][1])
    d16['id'] = 'CLIENT-2026.11-D16'
    d16['title'] = {'ro': 'Ghidul contabilului — redacția finală a politicii contabile (decizii luate, planul 1 de conturi)',
                    'ru': 'Руководство бухгалтера — итоговая редакция учётной политики (решения приняты, план счетов 1)',
                    'en': 'Accountant guide — final accounting policy (decisions made, ledger 1)'}
    d16['note'] = {k: v.replace('Politica contabilă (proiect', 'Politica contabilă (redacția finală pentru ordin')
                   .replace('Учётная политика (проект', 'Учётная политика (итоговая редакция для приказа')
                   .replace('The accounting policy (draft', 'The accounting policy (final text for the order') for k, v in d16['note'].items()}
    sp['D16'] = ('CLIENT@test', d16)
    d20 = copy.deepcopy(sp['D15'][1])           # D20: politica cu capitolul 16 (schemele raportului universal) și exemplele în module
    d20['id'] = 'CLIENT-2026.11-D20'
    d20['title'] = {'ro': 'Ghidul contabilului: capitolul 16 «Controlul prin raportul universal» și exemplele schemelor în module',
                    'ru': 'Руководство бухгалтера: глава 16 «Контроль универсальным отчётом» и примеры схем в модулях',
                    'en': 'Accountant guide: chapter 16 «Control with the universal report» and schema examples in the modules'}
    sp['D20'] = ('CLIENT@test', d20)
    # U22: perioadele de lucru deschise pentru toți (copie de test): utilizatori, grupuri și perioada globală
    c = tgt.cur()
    c.execute("select a.obj_id, p.name, p.gr, p.vtype from a$adm a left join a$adp p on p.obj_id = a.obj_id and p.key in ('PERIODSTART', 'PERIODFINISH') "
              "where a.obj_type = 7")
    have = {}
    for oid, n, gr, vt in c:
        have.setdefault(oid, {})
        if n:
            have[oid][n.upper()] = (n, gr, vt)
    prow = []
    for oid, d in sorted(have.items()):
        for k, dflt, v in (('PERIODSTART', 'periodstart', '01.01.2000'), ('PERIODFINISH', 'periodfinish', '31.12.2099')):
            n, gr, vt = d.get(k, (dflt, 'Общая', 'S'))
            prow.append([oid, n, gr, vt, v])
    c.execute("select p.obj_id, p.name, p.gr, p.vtype from a$adp p join a$adm a on a.obj_id = p.obj_id where a.section = 'GENERAL' "
              "and p.key in ('GLOBALPERIODSTART', 'GLOBALPERIODFINISH')")
    for oid, n, gr, vt in c:
        prow.append([oid, n, gr, vt, '01.01.2000' if n.upper().endswith('START') else '31.12.2099'])
    sp['U22'] = ('CLIENT@test', {
        'id': 'CLIENT-2026.11-U22', 'kind': 'functional', 'status': 'lege', 'effective': '2026-11-18',
        'title': {'ro': 'Copia de test: perioadele de lucru deschise pentru toți utilizatorii (01.01.2000–31.12.2099)',
                  'ru': 'Тестовая копия: рабочие периоды открыты всем пользователям (01.01.2000–31.12.2099)',
                  'en': 'Test copy: working periods opened for all users (01.01.2000–31.12.2099)'},
        'legal': {'ro': 'Cererea proprietarului din 18.11.2026', 'ru': 'Поручение владельца от 18.11.2026', 'en': 'Owner request of 18.11.2026'},
        'rows': [{'table': 'A$ADP', 'key': ['OBJ_ID', 'NAME'], 'cols': ['OBJ_ID', 'NAME', 'GR', 'VTYPE', 'SVALUE'], 'mode': 'merge', 'data': prow}],
        'note': {'ro': '# Perioadele deschise\n\nMesajul «Redactarea documentului este interzisa» vine din triggerul TRIG_BFALL_TMDB_DOCS2: data '
                       'documentului trebuie să fie în perioada utilizatorului (PeriodStart / PeriodFinish; dacă lipsesc — ale grupului; pentru '
                       'administratori — perioada globală). Grupul «Операторы» avea 01.01.2019–31.12.2020. Toți utilizatorii, toate grupurile și '
                       'perioada globală primesc 01.01.2000–31.12.2099. Numai pe copia de test; valorile vechi rămân în UNA_UPD_BAK.\n',
                 'ru': '# Открытые периоды\n\nСообщение «Redactarea documentului este interzisa» выдаёт триггер TRIG_BFALL_TMDB_DOCS2: дата документа '
                       'должна попадать в период пользователя (PeriodStart / PeriodFinish; если их нет — группы; для администраторов — глобальный '
                       'период). У группы «Операторы» было 01.01.2019–31.12.2020. Все пользователи, все группы и глобальный период получают '
                       '01.01.2000–31.12.2099. Только на тестовой копии; старые значения остаются в UNA_UPD_BAK.\n',
                 'en': '# Open periods\n\nThe message «Redactarea documentului este interzisa» comes from trigger TRIG_BFALL_TMDB_DOCS2: the document '
                       'date must fall in the user\'s period (PeriodStart / PeriodFinish; if absent — the group\'s; for administrators — the global '
                       'period). The «Операторы» group had 01.01.2019–31.12.2020. All users, all groups and the global period get '
                       '01.01.2000–31.12.2099. Test copy only; the old values stay in UNA_UPD_BAK.\n'}})
    sp['U21'] = ('CLIENT@test', {             # utilizatorii consultanților (fără parole: acestea se pun cu consultants_pw.py)
        'id': 'CLIENT-2026.11-U21', 'kind': 'functional', 'status': 'lege', 'effective': '2026-11-16',
        'title': {'ro': 'Utilizatorii consultanților c1, c2, c3, c4 (grupul administratorilor)',
                  'ru': 'Пользователи консультантов c1, c2, c3, c4 (группа администраторов)',
                  'en': 'Consultant users c1, c2, c3, c4 (administrators group)'},
        'legal': {'ro': 'Cererea proprietarului din 16.11.2026', 'ru': 'Поручение владельца от 16.11.2026', 'en': 'Owner request of 16.11.2026'},
        'sql': [{'name': '01_consultanti', 'title': 'utilizatori', 'text': USERS_SQL, 'undo_text': USERS_UNDO}],
        'note': {'ro': '# Utilizatorii consultanților\n\ngc, rc, mo — noduri noi în «Admin user group» (Admin = 1, ID nou, filtrele implicite ca la '
                       'Automat: XDEF_BGFILTER 333, XDEF_NRSET 3, perioada 01.01.2026–31.12.2027); rm — nodul existent, perioada prelungită. '
                       'Parola temporară se pune separat (scripts\\consultants_pw.py) și se schimbă la prima intrare (PassDate gol).\n',
                 'ru': '# Пользователи консультантов\n\ngc, rc, mo — новые узлы в «Admin user group» (Admin = 1, новый ID, фильтры по умолчанию '
                       'как у Automat: XDEF_BGFILTER 333, XDEF_NRSET 3, период 01.01.2026–31.12.2027); rm — существующий узел, период продлён. '
                       'Временный пароль ставится отдельно (scripts\\consultants_pw.py) и меняется при первом входе (PassDate пуст).\n',
                 'en': '# Consultant users\n\ngc, rc, mo — new nodes in «Admin user group» (Admin = 1, new ID, default filters as for Automat: '
                       'XDEF_BGFILTER 333, XDEF_NRSET 3, period 01.01.2026–31.12.2027); rm — the existing node, period extended. The temporary '
                       'password is set separately (scripts\\consultants_pw.py) and changed at first login (empty PassDate).\n'}})
    import glob                                  # D17: schemele «GHID …» ale raportului universal (nodul 754), comune (USER_ID 0)
    now = D.now().replace(microsecond=0)
    srows = [[754, 0, 5, os.path.basename(f)[:-4], open(f, 'rb').read(), now]
             for f in sorted(glob.glob(kitcfg.P('project_root', r'Client\work\univ\schemes\*.txt')))]
    sp['D17'] = ('CLIENT@test', {
        'id': 'CLIENT-2026.11-D17', 'kind': 'functional', 'status': 'lege', 'effective': '2026-11-14',
        'title': {'ro': 'Raportul universal: 11 scheme «GHID …» pentru verificarea fiecărui modul',
                  'ru': 'Универсальный отчёт: 11 схем «GHID …» для проверки каждого модуля',
                  'en': 'Universal report: 11 «GHID …» schemas to check each module'},
        'legal': {'ro': 'Politica contabilă CLIENT, Partea II', 'ru': 'Учётная политика CLIENT, часть II', 'en': 'CLIENT accounting policy, Part II'},
        'rows': [{'table': 'A$LOB', 'key': ['OBJ_ID', 'USER_ID', 'LOB_TYPE', 'LOB_NAME'],
                  'cols': ['OBJ_ID', 'USER_ID', 'LOB_TYPE', 'LOB_NAME', 'LOB_VALUE', 'TIME_STAMP'], 'mode': 'merge', 'data': srows}],
        'note': {'ro': '# Schemele «GHID …» ale raportului universal\n\nScheme salvate comune (USER_ID 0) pe nodul 754 «01.Универсальный отчет»: '
                       'furnizori 5211, cumpărători 2215, venituri pe luni, resortare 8301, casa centrală 2412, casele magazinelor 2417, '
                       'banca 2421, uzura 124, închiderea anului (clasele 6–7), costurile clasei 8, salarii și contribuții. Fiecare este '
                       'numită în politica contabilă la modulul pe care îl verifică.\n',
                 'ru': '# Схемы «GHID …» универсального отчёта\n\nОбщие сохранённые схемы (USER_ID 0) на узле 754 «01.Универсальный отчет»: '
                       'поставщики 5211, покупатели 2215, доходы по месяцам, пересортица 8301, центральная касса 2412, кассы магазинов 2417, '
                       'банк 2421, износ 124, закрытие года (классы 6–7), затраты класса 8, зарплата и взносы. Каждая названа в учётной '
                       'политике в модуле, который она проверяет.\n',
                 'en': '# The «GHID …» universal report schemas\n\nShared saved schemas (USER_ID 0) on node 754 «01.Универсальный отчет»: '
                       'suppliers 5211, customers 2215, income by month, re-grading 8301, central cash 2412, store cash desks 2417, bank 2421, '
                       'depreciation 124, year-end closing (classes 6–7), class 8 costs, payroll and contributions. Each is named in the '
                       'accounting policy under the module it checks.\n'}})
    d18 = copy.deepcopy(sp['D17'][1])            # D18: aceleași scheme cu selecția câmpurilor în blocurile RSE (Memo12rse*)
    d18['id'] = 'CLIENT-2026.11-D18'
    d18['kind'] = 'corectie'
    d18['title'] = {'ro': 'Schemele «GHID …»: selecția câmpurilor și a coloanelor în editorul structurii (RSE)',
                    'ru': 'Схемы «GHID …»: выбор полей и колонок в редакторе структуры (RSE)',
                    'en': '«GHID …» schemas: field and column selection in the structure editor (RSE)'}
    for lg, s in (('ro', '\n\nCorecție: clientul ia câmpurile alese din blocurile Memo12rseM / D / T1 / T3 (semnul «S»), nu din clb12Baza; '
                         'în D17 rămăseseră câmpurile șablonului «5342».\n'),
                  ('ru', '\n\nИсправление: клиент берёт выбранные поля из блоков Memo12rseM / D / T1 / T3 (признак «S»), а не из clb12Baza; '
                         'в D17 оставались поля шаблона «5342».\n'),
                  ('en', '\n\nFix: the client takes the selected fields from the Memo12rseM / D / T1 / T3 blocks (the «S» flag), not from '
                         'clb12Baza; D17 still had the fields of the «5342» template.\n')):
        d18['note'][lg] = d18['note'][lg].rstrip('\n') + s
    sp['D18'] = ('CLIENT@test', d18)
    cr = kitcfg.P('project_root', r'Client\work\univ\cfg_rows.json')
    if os.path.exists(cr):                       # D19: documentația schemelor în configurație (univ_cfgdocs.py rows)
        R = json.load(open(cr, encoding='utf-8'))
        sp['D19'] = ('CLIENT@test', {
            'id': 'CLIENT-2026.11-D19', 'kind': 'functional', 'status': 'lege', 'effective': '2026-11-14',
            'title': {'ro': 'Documentația schemelor salvate în configurator: liste de scheme, capturi, exemple Excel și PDF',
                      'ru': 'Документация сохранённых схем в конфигураторе: списки схем, скриншоты, примеры Excel и PDF',
                      'en': 'Saved schema documentation in the configurator: schema lists, screenshots, Excel and PDF examples'},
            'legal': {'ro': 'Politica contabilă CLIENT, Partea II', 'ru': 'Учётная политика CLIENT, часть II', 'en': 'CLIENT accounting policy, Part II'},
            'rows': [{'table': 'A$ADP', 'key': ['OBJ_ID', 'NAME'], 'cols': ['OBJ_ID', 'NAME', 'GR', 'VTYPE', 'LVALUE', 'HINT'], 'mode': 'merge',
                      'data': R['adp']},
                     {'table': 'A$LOB', 'key': ['OBJ_ID', 'USER_ID', 'LOB_TYPE', 'LOB_NAME'],
                      'cols': ['OBJ_ID', 'USER_ID', 'LOB_TYPE', 'LOB_NAME', 'LOB_VALUE', 'TIME_STAMP'], 'mode': 'merge', 'data': R['lob']}],
            'note': {'ro': '# Documentația schemelor salvate\n\nFiecare raport cu scheme salvate are proprietatea «DocScheme» (grupul «Documentatie»): '
                           'lista schemelor, cine și când le-a salvat, ce arată. Pe nodul 754 «01.Универсальный отчет», pentru fiecare schemă: '
                           'descrierea (A$LOB 20 «md:univ/…»), captura schemei alese în client, imaginea raportului, raportul în Excel și PDF '
                           '(A$LOB 21 «doc:<schema>/…»). Se văd în configurator și în fila «Schemele rapoartelor» a ferestrei una_upd.\n',
                     'ru': '# Документация сохранённых схем\n\nУ каждого отчёта с сохранёнными схемами есть свойство «DocScheme» (группа «Documentatie»): '
                           'список схем, кто и когда сохранил, что показывает. На узле 754 «01.Универсальный отчет» для каждой схемы: описание '
                           '(A$LOB 20 «md:univ/…»), скриншот схемы, выбранной в клиенте, картинка отчёта, отчёт в Excel и PDF (A$LOB 21 '
                           '«doc:<схема>/…»). Видно в конфигураторе и на вкладке «Схемы отчётов» окна una_upd.\n',
                     'en': '# Saved schema documentation\n\nEvery report with saved schemas gets the «DocScheme» property (group «Documentatie»): the '
                           'schema list, who saved each and when, what it shows. On node 754 «01.Универсальный отчет», for every schema: the '
                           'description (A$LOB 20 «md:univ/…»), a screenshot of the schema selected in the client, the report image, the report in '
                           'Excel and PDF (A$LOB 21 «doc:<schema>/…»). Visible in the configurator and in the «Report schemas» tab of the una_upd window.\n'}})
    envs = {}
    for code in (a[1:] or list(sp)):
        prof, spec = sp[code]
        src = envs.get(prof) or envs.setdefault(prof, tgt if prof == 'CLIENT@test' else conn.Env(prof, cfg))
        core.export_package(src, spec, cfg['packages_dir'], tgt if prof != 'CLIENT@test' else None)


if __name__ == '__main__':
    main(sys.argv[1:])
