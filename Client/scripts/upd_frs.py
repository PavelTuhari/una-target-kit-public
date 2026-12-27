"""Pachetul una_upd pentru modulul «Formulare cu regim special» (evidența formularelor și a diapazoanelor de numere), MODEL -> CLIENT (copia de test).

    python upd_frs.py export F34
"""
import os as _kos, sys as _ksys  # noqa: E401
_ksys.path.insert(0, _kos.path.dirname(_kos.path.abspath(__file__)))
import kitcfg  # noqa: E402,F401
import sys

sys.path.insert(0, kitcfg.P('project_root', r'una_upd'))
sys.stdout.reconfigure(encoding='utf-8', errors='replace')
import conn  # noqa: E402
import core  # noqa: E402


SPEC = """CREATE OR REPLACE PACKAGE frs_num IS
-- Formulare cu regim special: numarul urmator liber din diapazoanele eliberate operatorului.
-- Tipul formularului (TMS_SYSS S/7): 1 - factura fiscala (fila F: PRTVA_SERIA / PRTVA_NR), 2 - factura de expeditie / aviz (PRFACT_SERIA / PRFACT_NR).
  -- salariatul (MOL) legat de utilizatorul curent: proprietatea utilizatorului FRS_SC_MUNC
  FUNCTION mol RETURN NUMBER;
  -- primul numar liber al salariatului pentru tipul dat, la data documentului; p_id = diapazonul (TF_STRICTPAPERS.ID)
  PROCEDURE next_nr(p_tip IN NUMBER, p_data IN DATE, p_mol IN NUMBER, p_seria OUT VARCHAR2, p_nr OUT NUMBER, p_id OUT NUMBER, p_width OUT NUMBER);
  -- scrie numarul urmator in documentul de vanzare (actiunea documentului)
  PROCEDURE assign(p_nrdoc IN NUMBER, p_tip IN NUMBER DEFAULT 1);
END frs_num;"""

BODY = """CREATE OR REPLACE PACKAGE BODY frs_num IS

  FUNCTION mol RETURN NUMBER IS
    v NUMBER;
  BEGIN
    SELECT MAX(ivalue) INTO v FROM a$adp
     WHERE obj_id = TO_NUMBER(SYS_CONTEXT('envun4', 'A$UTIL.USER.OBJ_ID')) AND key = 'FRS_SC_MUNC';
    IF v IS NULL THEN
      msg(lng('Utilizatorului nu i s-a atribuit salariatul pentru formulare (proprietatea FRS_SC_MUNC).',
              'Пользователю не назначен сотрудник для бланков (свойство FRS_SC_MUNC).'));
    END IF;
    RETURN v;
  END mol;

  PROCEDURE next_nr(p_tip IN NUMBER, p_data IN DATE, p_mol IN NUMBER, p_seria OUT VARCHAR2, p_nr OUT NUMBER, p_id OUT NUMBER, p_width OUT NUMBER) IS
    v NUMBER;
  BEGIN
    -- diapazoanele salariatului, in ordinea eliberarii; randul se blocheaza pana la sfarsitul tranzactiei (doi operatori nu iau acelasi numar)
    FOR r IN (SELECT id, UPPER(TRIM(nr_seria)) seria, nr_min, nr_max FROM tf_strictpapers
               WHERE paper_tip = p_tip AND sc_munc = p_mol AND TRUNC(datastart) <= TRUNC(p_data)
                 AND (dataend IS NULL OR TRUNC(dataend) >= TRUNC(p_data))
               ORDER BY datastart, nr_min
                 FOR UPDATE) LOOP
      SELECT MIN(n) INTO v
        FROM (SELECT r.nr_min + LEVEL - 1 n FROM dual CONNECT BY LEVEL <= r.nr_max - r.nr_min + 1)
       WHERE n NOT IN (SELECT nr_fact FROM tf_strictpapers_d WHERE id_d1 = r.id AND nr_fact IS NOT NULL)
         AND n NOT IN (SELECT TO_NUMBER(TRIM(DECODE(p_tip, 1, z.prtva.nr, z.prfact.nr))) FROM tmdb01m_vinz z
                        WHERE UPPER(TRIM(DECODE(p_tip, 1, z.prtva.seria, z.prfact.seria))) = r.seria
                          AND REGEXP_LIKE(TRIM(DECODE(p_tip, 1, z.prtva.nr, z.prfact.nr)), '^[0-9]{1,15}$'));
      IF v IS NOT NULL THEN
        p_seria := r.seria; p_nr := v; p_id := r.id; p_width := LENGTH(TO_CHAR(r.nr_max));
        RETURN;
      END IF;
    END LOOP;
    p_nr := NULL;
  END next_nr;

  PROCEDURE assign(p_nrdoc IN NUMBER, p_tip IN NUMBER DEFAULT 1) IS
    v_data DATE; v_cnt NUMBER; v_seria VARCHAR2(10); v_nr NUMBER; v_id NUMBER; v_w NUMBER; v_old VARCHAR2(60); v_txt VARCHAR2(50); v_mol NUMBER := mol;
  BEGIN
    SELECT TRUNC(datamanual) INTO v_data FROM vmdb_docs WHERE cod = p_nrdoc;
    SELECT COUNT(*), MAX(TRIM(DECODE(p_tip, 1, z.prtva.nr, z.prfact.nr))) INTO v_cnt, v_old FROM tmdb01m_vinz z WHERE z.cod = p_nrdoc;
    IF v_old IS NOT NULL THEN
      msg(lng('Documentul are deja numar de formular: ', 'У документа уже есть номер бланка: ') || v_old);
    END IF;
    next_nr(p_tip, v_data, v_mol, v_seria, v_nr, v_id, v_w);
    IF v_nr IS NULL THEN
      msg(lng('Nu exista numere libere in diapazoanele eliberate (tipul formularului ', 'Нет свободных номеров в выданных диапазонах (тип бланка ') || p_tip || ').');
    END IF;
    v_txt := LPAD(TO_CHAR(v_nr), v_w, '0');
    IF v_cnt = 0 THEN
      INSERT INTO vmdb01m_vinz (cod) VALUES (p_nrdoc);
    END IF;
    IF p_tip = 1 THEN
      UPDATE vmdb01m_vinz SET prtva_seria = v_seria, prtva_nr = v_txt, prtva_data = v_data WHERE cod = p_nrdoc;
    ELSE
      UPDATE vmdb01m_vinz SET prfact_seria = v_seria, prfact_nr = v_txt, prfact_data = v_data WHERE cod = p_nrdoc;
    END IF;
    UPDATE vmdb_docs SET nrmanual = v_seria || v_txt WHERE cod = p_nrdoc AND TRIM(nrmanual) IS NULL;
  END assign;

END frs_num;"""

CFG = """DECLARE
  v_doc NUMBER; v_src NUMBER; v_new NUMBER; v_usr NUMBER; v_emp NUMBER;
  PROCEDURE act(p_dbid NUMBER, p_tip NUMBER, p_sec VARCHAR2, p_name VARCHAR2, p_ru VARCHAR2) IS
  BEGIN
    SELECT MAX(a.obj_id) INTO v_doc FROM a$adm a JOIN a$adp p ON p.obj_id = a.obj_id
     WHERE p.name = 'DB ID' AND p.ivalue = p_dbid AND a.date_final IS NULL AND a.obj_type = 1;
    IF v_doc IS NULL THEN RETURN; END IF;
    SELECT MAX(obj_id) INTO v_new FROM a$adm WHERE section = p_sec;
    IF v_new IS NOT NULL THEN
      UPDATE a$adm SET date_final = NULL WHERE obj_id = v_new;
      RETURN;
    END IF;
    -- modelul: o actiune existenta a aceluiasi document (subtip 2, cu SQL1)
    SELECT MIN(a.obj_id) INTO v_src FROM a$adm a WHERE a.parent_id = v_doc AND a.obj_subtype = 2 AND a.date_final IS NULL
       AND EXISTS (SELECT 1 FROM a$adp p WHERE p.obj_id = a.obj_id AND p.name = 'SQL1');
    IF v_src IS NULL THEN raise_application_error(-20001, 'documentul ' || p_dbid || ' nu are nicio actiune-model'); END IF;
    SELECT a$adm$sq.nextval INTO v_new FROM dual;
    INSERT INTO a$adm (obj_id, sys_id, obj_type, obj_subtype, link_id, parent_id, template_id, name0, name1, name2, section, nrord)
    SELECT v_new, sys_id, obj_type, obj_subtype, link_id, parent_id, template_id, p_name, p_ru, p_name, p_sec, v_new FROM a$adm WHERE obj_id = v_src;
    INSERT INTO a$adp (obj_id, key, name, hint, gr, vtype, value0, value1, value2, svalue, ivalue, bvalue, dvalue, lvalue, attr, fvalue)
    SELECT v_new, key, name, hint, gr, vtype, value0, value1, value2, svalue, ivalue, bvalue, dvalue, lvalue, attr, fvalue FROM a$adp
     WHERE obj_id = v_src AND key IN ('ACTIONTYPE', 'ID', 'IDB', 'F', 'U', 'NEXTACTIONID', 'REFRESHDDOCNEED', 'SQL1', 'TEXTFORUSER', 'VISIBLE', 'DELETEFCFROMCM', 'DELETEALLFCFROMCM');
    UPDATE a$adp SET svalue = NULL, lvalue = 'begin frs_num.assign(:nrdoc, ' || p_tip || '); end;' WHERE obj_id = v_new AND key = 'SQL1';
    UPDATE a$adp SET svalue = p_name WHERE obj_id = v_new AND key = 'TEXTFORUSER';
    UPDATE a$adp SET bvalue = '0' WHERE obj_id = v_new AND key IN ('DELETEFCFROMCM', 'DELETEALLFCFROMCM');   -- actiunea nu sterge inregistrarile contabile
  END;
BEGIN
  act(48309, 1, 'FRS_NUM:48309:1', 'Numar din diapazon (factura fiscala)', 'Номер из диапазона (налоговая накладная)');
  act(48309, 2, 'FRS_NUM:48309:2', 'Numar din diapazon (aviz)', 'Номер из диапазона (avize)');
  act(48117, 1, 'FRS_NUM:48117:1', 'Numar din diapazon (factura fiscala)', 'Номер из диапазона (налоговая накладная)');
  -- utilizatorul de serviciu Automat -> salariatul de test (pentru proba pe copia de test)
  SELECT MAX(u.obj_id) INTO v_usr FROM a$adm u WHERE u.obj_type = 7 AND u.obj_subtype = 0
     AND EXISTS (SELECT 1 FROM a$adp p WHERE p.obj_id = u.obj_id AND p.key = 'USERNAME' AND UPPER(p.svalue) = 'AUTOMAT');
  SELECT MIN(cod) INTO v_emp FROM tms_univers WHERE tip = 'O' AND gr1 = 'R' AND codvechi LIKE 'T90%';
  IF v_usr IS NOT NULL AND v_emp IS NOT NULL THEN
    MERGE INTO a$adp p USING (SELECT v_usr obj_id, 'FRS_SC_MUNC' key FROM dual) s ON (p.obj_id = s.obj_id AND p.key = s.key)
    WHEN MATCHED THEN UPDATE SET ivalue = v_emp
    WHEN NOT MATCHED THEN INSERT (obj_id, key, name, gr, vtype, ivalue, hint)
      VALUES (v_usr, 'FRS_SC_MUNC', 'FRS_SC_MUNC', 'Общая', 'I', v_emp, 'Salariatul (MOL) ale carui diapazoane de formulare le foloseste utilizatorul');
  END IF;
END;"""

CFG_UNDO = """BEGIN
  UPDATE a$adm SET date_final = TRUNC(SYSDATE) - 1 WHERE section LIKE 'FRS_NUM:%';
  UPDATE a$adp SET ivalue = NULL WHERE key = 'FRS_SC_MUNC';
END;"""


def main(a):
    cfg = conn.load()
    src, tgt = conn.Env('MODEL@prod', cfg), conn.Env('CLIENT@test', cfg)
    if a == ['export', 'F36']:
        core.export_package(tgt, {
            'id': 'CLIENT-2026.11-F36', 'kind': 'functional', 'status': 'lege', 'effective': '2026-11-22',
            'title': {'ro': 'Formulare cu regim special: numărul următor din diapazonul operatorului în documentul de vânzare (acțiunea «Numar din diapazon»)',
                      'ru': 'Бланки строгой отчётности: следующий номер из диапазона оператора в документе продажи (действие «Numar din diapazon»)',
                      'en': 'Strict-accountability forms: next number from the operator\'s range in the sales document (action «Numar din diapazon»)'},
            'legal': {'ro': 'Hotărârea proprietarului din 22.11.2026', 'ru': 'Решение владельца от 22.11.2026', 'en': 'Owner decision of 22.11.2026'},
            'sql': [{'name': '01_frs_num_spec', 'title': 'pachetul FRS_NUM (specificația)', 'text': SPEC},
                    {'name': '02_frs_num_body', 'title': 'pachetul FRS_NUM (corpul)', 'text': BODY},
                    {'name': '03_actiuni', 'title': 'acțiunile pe documentele de vânzare și salariatul utilizatorului de test', 'text': CFG, 'undo_text': CFG_UNDO}],
            'note': {'ro': '# Numărul din diapazon\n\nPachetul FRS_NUM găsește primul număr liber din diapazoanele eliberate salariatului legat de utilizator '
                           '(proprietatea utilizatorului FRS_SC_MUNC) și îl scrie în fila «F» a documentului de vânzare (seria și numărul facturii fiscale sau ale '
                           'avizului) și în numărul documentului, dacă acesta este gol. Număr folosit = număr scris deja într-un document de vânzare sau trecut în '
                           'evidența formularelor (casat, anulat). Acțiunile «Numar din diapazon» sunt adăugate la tipurile de vânzare 48309 și 48117.\n',
                     'ru': '# Номер из диапазона\n\nПакет FRS_NUM находит первый свободный номер в диапазонах, выданных сотруднику, связанному с пользователем '
                           '(свойство пользователя FRS_SC_MUNC), и записывает его на вкладку «F» документа продажи (серия и номер налоговой накладной или avize) '
                           'и в номер документа, если он пуст. Использованный номер = уже записанный в документе продажи или проведённый по учёту бланков '
                           '(списан, аннулирован). Действия «Numar din diapazon» добавлены к типам продажи 48309 и 48117.\n',
                     'en': '# Number from the range\n\nPackage FRS_NUM finds the first free number in the ranges issued to the employee linked to the user '
                           '(user property FRS_SC_MUNC) and writes it to the «F» tab of the sales document (series and number of the fiscal invoice or the '
                           'delivery note) and to the document number if empty. A used number = already written in a sales document or recorded in the forms '
                           'register (written off, cancelled). The «Numar din diapazon» actions are added to sales types 48309 and 48117.\n'}},
            cfg['packages_dir'], None)
        return
    if a == ['export', 'C39']:
        import ddl as DD
        old = DD.Dict(tgt).get('PAPERS', 'PACKAGE BODY')
        x, y = "and get_nrset(d.nrset) in (2,3)", "and (get_nrset(d.nrset) in (2,3) or (get_nrset(d.nrset) is null and d.nrset in (1,3)))  -- CLIENT: seturi de o cifra"
        if old.count(x) != 1:
            sys.exit('PAPERS: condiția seturilor nu are forma așteptată (%d)' % old.count(x))
        new = old.replace(x, y)
        l1, l2 = '(5108,1408,1229,1501,12190,40,41,10062,10065,5117,45617)', '(5108,5107,5172,1403,1414,1408,1213,1238,1229,1418,1501,12190,36,10062,10065,5117,45617)'
        hz = '(48309,48117,48316,48344)'
        rep = ("DECLARE v NUMBER;\nBEGIN\n  SELECT MAX(obj_id) INTO v FROM a$adm WHERE section = 'STRICT_PAPP' AND date_final IS NULL;\n"
               "  UPDATE a$adp SET svalue = REPLACE(REPLACE(svalue, '{a}', '{h}'), '{b}', '{h}'), lvalue = REPLACE(REPLACE(lvalue, '{a}', '{h}'), '{b}', '{h}')\n"
               "   WHERE obj_id = v AND name = 'SQLAllinOne';\nEND;")
        core.export_package(tgt, {
            'id': 'CLIENT-2026.11-C39', 'kind': 'corectie', 'status': 'lege', 'effective': '2026-11-22',
            'title': {'ro': 'Formulare cu regim special: adaptarea la CLIENT (seturile de o cifră în casare, tipurile de vânzare CLIENT în raport)',
                      'ru': 'Бланки строгой отчётности: адаптация к CLIENT (однозначные наборы в списании, типы продаж CLIENT в отчёте)',
                      'en': 'Strict-accountability forms: adaptation to CLIENT (one-digit sets in write-off, CLIENT sales types in the report)'},
            'legal': {'ro': 'Constatare la probă (22.11.2026)', 'ru': 'Замечание при проверке (22.11.2026)', 'en': 'Test finding (22.11.2026)'},
            'sql': [{'name': '01_papers_seturi', 'title': 'PAPERS.cassation: seturile CLIENT', 'text': new, 'undo_text': old},
                    {'name': '02_raport_tipuri', 'title': 'raportul STRICT_PAPP: tipurile de vânzare CLIENT',
                     'text': rep.format(a=l1, b=l2, h=hz),
                     'undo_text': "BEGIN\n  NULL;  -- listele MODEL nu se readuc: tipurile lor nu exista in CLIENT\nEND;"}],
            'note': {'ro': '# Adaptarea la CLIENT\n\n1. Casarea (PAPERS.cassation) lua numai vânzările cu get_nrset(set) în (2, 3); în CLIENT seturile au o cifră și funcția '
                           'întoarce gol, deci nu găsea nimic. Se acceptă și seturile CLIENT 1 și 3.\n2. Raportul pe formulare căuta facturile în tipurile de documente '
                           'ale MODEL; se pun tipurile de vânzare CLIENT care au factură fiscală: 48309, 48117, 48316, 48344.\n',
                     'ru': '# Адаптация к CLIENT\n\n1. Списание (PAPERS.cassation) брало только продажи с get_nrset(набор) в (2, 3); в CLIENT наборы однозначные и функция '
                           'возвращает пусто, поэтому ничего не находилось. Принимаются и наборы CLIENT 1 и 3.\n2. Отчёт по бланкам искал фактуры в типах документов '
                           'MODEL; подставлены типы продаж CLIENT с налоговой накладной: 48309, 48117, 48316, 48344.\n',
                     'en': '# Adaptation to CLIENT\n\n1. The write-off (PAPERS.cassation) took only sales with get_nrset(set) in (2, 3); CLIENT sets are one-digit and the '
                           'function returns empty, so nothing was found. CLIENT sets 1 and 3 are accepted too.\n2. The forms report looked for invoices in MODEL '
                           'document types; CLIENT sales types with a fiscal invoice are set: 48309, 48117, 48316, 48344.\n'}},
            cfg['packages_dir'], None)
        return
    if a == ['export', 'C41']:
        x, y = 'group by :nrdoc,9512,d.ctsc,', 'group by :nrdoc,9512,d.ct1,d.ctsc,'
        sql = ("DECLARE v NUMBER;\nBEGIN\n  SELECT MAX(k.obj_id) INTO v FROM a$adm k JOIN a$adm d ON d.obj_id = k.parent_id\n"
               "   WHERE d.name0 LIKE '(37)%%' AND d.date_final IS NULL AND k.name0 = 'FC';\n"
               "  UPDATE a$adp SET svalue = REPLACE(svalue, '%s', '%s'), lvalue = REPLACE(lvalue, '%s', '%s') WHERE obj_id = v AND name = 'SQL1';\nEND;")
        core.export_package(tgt, {
            'id': 'CLIENT-2026.11-C41', 'kind': 'corectie', 'status': 'lege', 'effective': '2026-11-22',
            'title': {'ro': 'Formulare cu regim special: corecția textului acțiunii «FC» a casării (37) — câmp lipsă în GROUP BY',
                      'ru': 'Бланки строгой отчётности: исправление текста действия «FC» списания (37) — пропущено поле в GROUP BY',
                      'en': 'Strict-accountability forms: fix of the write-off (37) «FC» action text — field missing in GROUP BY'},
            'legal': {'ro': 'Constatare la probă (22.11.2026)', 'ru': 'Замечание при проверке (22.11.2026)', 'en': 'Test finding (22.11.2026)'},
            'sql': [{'name': '01_fc_casare', 'title': 'acțiunea FC a documentului (37): d.ct1 în GROUP BY', 'text': sql % (x, y, x, y),
                     'undo_text': sql % (y, x, y, x)}],
            'note': {'ro': '# Acțiunea «FC» a casării\n\nTextul adus din MODEL selectează d.ct1, dar nu îl are în GROUP BY: acțiunea dădea ORA-00979 '
                           '(în MODEL documentul (37) nu a fost folosit). Se adaugă câmpul.\n',
                     'ru': '# Действие «FC» списания\n\nТекст из MODEL выбирает d.ct1, но его нет в GROUP BY: действие давало ORA-00979 (в MODEL документ (37) '
                           'не использовался). Поле добавлено.\n',
                     'en': '# The write-off «FC» action\n\nThe text from MODEL selects d.ct1 but lacks it in GROUP BY: the action raised ORA-00979 (document (37) was '
                           'never used in MODEL). The field is added.\n'}},
            cfg['packages_dir'], None)
        return
    if a == ['export', 'C40']:
        core.export_package(src, {
            'id': 'CLIENT-2026.11-C40', 'kind': 'corectie', 'status': 'lege', 'effective': '2026-11-22',
            'title': {'ro': 'Formulare cu regim special: triggerul de numerotare al rândurilor de detaliu (TMDB_ST201DE), necesar casării',
                      'ru': 'Бланки строгой отчётности: триггер нумерации строк детализации (TMDB_ST201DE), нужен для списания',
                      'en': 'Strict-accountability forms: numbering trigger of the detail rows (TMDB_ST201DE), needed by the write-off'},
            'legal': {'ro': 'Constatare la probă (22.11.2026)', 'ru': 'Замечание при проверке (22.11.2026)', 'en': 'Test finding (22.11.2026)'},
            'ddl': [{'name': 'TRG_TMDB_ST201DE_BI', 'mode': 'replace'}],
            'note': {'ro': '# Triggerul rândurilor de detaliu\n\nProcedura de casare (PAPERS.cassation) scrie lista formularelor folosite în TMDB_ST201DE fără COD1; '
                           'în MODEL îl pune triggerul TRG_TMDB_ST201DE_BI, care în CLIENT lipsea (ORA-01400).\n',
                     'ru': '# Триггер строк детализации\n\nПроцедура списания (PAPERS.cassation) записывает перечень использованных бланков в TMDB_ST201DE без COD1; '
                           'в MODEL его заполняет триггер TRG_TMDB_ST201DE_BI, которого в CLIENT не было (ORA-01400).\n',
                     'en': '# Detail-row trigger\n\nThe write-off procedure (PAPERS.cassation) writes the list of used forms to TMDB_ST201DE without COD1; in MODEL '
                           'trigger TRG_TMDB_ST201DE_BI fills it, CLIENT lacked it (ORA-01400).\n'}},
            cfg['packages_dir'], tgt)
        return
    if a == ['export', 'C38']:
        add = ['DATASTART', 'DATA_END', 'CONT_TEHNIC', 'PRM', 'COMENT', 'ESPRIT', 'IFRS', 'PARTNER_CODE']
        chk = ' + '.join('COUNT("%s")' % x for x in add)
        sql = ("DECLARE n NUMBER;\nBEGIN\n  SELECT %s INTO n FROM tms_pdc;\n"
               "  IF n <> 0 THEN raise_application_error(-20001, 'coloanele nu sunt goale'); END IF;\n"
               "  EXECUTE IMMEDIATE 'ALTER SESSION SET ddl_lock_timeout = 120';\n"
               "  EXECUTE IMMEDIATE 'ALTER TABLE tms_pdc DROP (%s)';\nEND;" % (chk, ', '.join('\"%s\"' % x for x in add)))
        core.export_package(tgt, {
            'id': 'CLIENT-2026.11-C38', 'kind': 'corectie', 'status': 'lege', 'effective': '2026-11-22',
            'title': {'ro': 'TMS_PDC: scoaterea celor 8 coloane goale adăugate din greșeală la încercarea F37 (structura planului de conturi ca înainte)',
                      'ru': 'TMS_PDC: удаление 8 пустых колонок, ошибочно добавленных при попытке F37 (структура плана счетов как раньше)',
                      'en': 'TMS_PDC: removal of the 8 empty columns added by mistake during the F37 attempt (chart-of-accounts structure as before)'},
            'legal': {'ro': 'Corecția unei greșeli a instrumentului (22.11.2026)', 'ru': 'Исправление ошибки инструмента (22.11.2026)',
                      'en': 'Tool mistake correction (22.11.2026)'},
            'sql': [{'name': '01_pdc_coloane', 'title': 'TMS_PDC fără coloanele adăugate', 'text': sql}],
            'note': {'ro': '# Structura TMS_PDC\n\nLa aplicarea F37 instrumentul a aliniat toată structura tabelului TMS_PDC la MODEL (8 coloane noi), deși pachetul '
                           'cerea numai câteva coloane; inserarea a eșuat apoi. Coloanele sunt goale și se scot. Instrumentul aliniază de acum numai coloanele cerute. '
                           'Lărgirea coloanelor TIP_1 și SC1GR1 (la 45 de caractere) rămâne — nu se poate anula și nu schimbă datele.\n',
                     'ru': '# Структура TMS_PDC\n\nПри применении F37 инструмент выровнял всю структуру таблицы TMS_PDC по MODEL (8 новых колонок), хотя пакет '
                           'запрашивал только несколько колонок; вставка затем не прошла. Колонки пустые и удаляются. Инструмент теперь выравнивает только '
                           'запрошенные колонки. Расширение колонок TIP_1 и SC1GR1 (до 45 символов) остаётся — его нельзя откатить, данные оно не меняет.\n',
                     'en': '# TMS_PDC structure\n\nWhen applying F37 the tool aligned the whole TMS_PDC structure to MODEL (8 new columns) although the package asked '
                           'for a few columns only; the insert then failed. The columns are empty and are removed. The tool now aligns only the requested columns. '
                           'The widening of TIP_1 and SC1GR1 (to 45 characters) stays — it cannot be undone and does not change data.\n'}},
            cfg['packages_dir'], None)
        return
    if a == ['export', 'F37']:
        cols = ['ATTR1', 'ATTR2', 'CONT', 'DENUMIREA', 'TIP', 'TIP_1', 'TIPD', 'TIPD_1', 'TIP1', 'TIP1_1', 'BIL', 'AP', 'CACCESS', 'CONT1',
                'SC0TIP', 'SC0GR1', 'SC1TIP', 'SC1GR1', 'SC2TIP', 'SC2GR1', 'DENUMIREA2']
        c_ = src.cur()
        c_.execute("select %s from %s where cont in (9511, 9512) or (cont = 2610 and cont1 = 0) order by cont" % (', '.join(cols), src.t('TMS_PDC')))
        ins = []
        for r in c_.fetchall():
            vals = ', '.join('NULL' if v is None else (str(v) if isinstance(v, (int, float)) else "'%s'" % str(v).replace("'", "''")) for v in r)
            ins.append("  INSERT INTO tms_pdc (%s)\n  SELECT %s FROM dual WHERE NOT EXISTS (SELECT 1 FROM tms_pdc WHERE cont = %s AND cont1 = %s);"
                       % (', '.join(cols), vals, r[cols.index('CONT')], r[cols.index('CONT1')]))
        # triggerul TRG_TMS_PDC lasă modificarea planului de conturi numai sesiunii de administrator (iniparam_ADMINLEVEL = 1)
        pdc = ("BEGIN\n  envun4.envsetvalue('iniparam_ADMINLEVEL', '1');\n" + '\n'.join(ins) + "\n  envun4.envsetvalue('iniparam_ADMINLEVEL', '');\nEND;")
        core.export_package(src, {
            'id': 'CLIENT-2026.11-F37', 'kind': 'functional', 'status': 'proiect', 'effective': '2026-11-22',
            'title': {'ro': 'Formulare cu regim special: conturile modulului în planul de conturi (9511, 9512 extrabilanțiere și 2610) — proiect',
                      'ru': 'Бланки строгой отчётности: счета модуля в плане счетов (забалансовые 9511, 9512 и 2610) — проект',
                      'en': 'Strict-accountability forms: the module accounts in the chart (off-balance 9511, 9512 and 2610) — draft'},
            'legal': {'ro': 'Proiect, de confirmat de contabilul-șef (planul de conturi al întreprinderii)',
                      'ru': 'Проект, на подтверждение главному бухгалтеру (план счетов предприятия)',
                      'en': 'Draft, to be confirmed by the chief accountant (the company chart of accounts)'},
            'sql': [{'name': '01_conturi', 'title': 'conturile 9511, 9512, 2610 în TMS_PDC', 'text': pdc}],
            'note': {'ro': '# Conturile modulului\n\nÎnregistrările documentelor de formulare folosesc conturile 9511 «Formulare cu regim special aflate in stoc», '
                           '9512 «Formulare cu regim special in folosinta» (analitica: secția, pachetul, salariatul) și 2610 «Formulare de stricta evidenta». '
                           'În planul CLIENT ele lipseau. Se adaugă numai pe copia de test, ca proiect; pe baza de lucru hotărăște contabilul-șef.\n',
                     'ru': '# Счета модуля\n\nПроводки документов по бланкам используют счета 9511 «Formulare cu regim special aflate in stoc», 9512 «Formulare cu regim '
                           'special in folosinta» (аналитика: подразделение, пачка, сотрудник) и 2610 «Formulare de stricta evidenta». В плане CLIENT их не было. '
                           'Добавляются только на тестовой копии, как проект; для рабочей базы решает главный бухгалтер.\n',
                     'en': '# The module accounts\n\nEntries of the forms documents use accounts 9511 (forms in stock), 9512 (forms in use; analytics: department, '
                           'pack, employee) and 2610 (strict-accountability forms). The CLIENT chart lacked them. They are added on the test copy only, as a draft; '
                           'for production the chief accountant decides.\n'}},
            cfg['packages_dir'], None)
        return
    if a == ['export', 'C35']:
        core.export_package(src, {
            'id': 'CLIENT-2026.11-C35', 'kind': 'corectie', 'status': 'lege', 'effective': '2026-11-22',
            'title': {'ro': 'Formulare cu regim special: triggerele de numerotare ale tabelelor TF_STRICTPAPERS (ID din secvența ID_PAPER)',
                      'ru': 'Бланки строгой отчётности: триггеры нумерации таблиц TF_STRICTPAPERS (ID из последовательности ID_PAPER)',
                      'en': 'Strict-accountability forms: numbering triggers of the TF_STRICTPAPERS tables (ID from sequence ID_PAPER)'},
            'legal': {'ro': 'Constatare la probă (22.11.2026)', 'ru': 'Замечание при проверке (22.11.2026)', 'en': 'Test finding (22.11.2026)'},
            'ddl': [{'name': 'TR_TF_STRICTPAPERS', 'mode': 'replace'}, {'name': 'TR_TF_STRICTPAPERS_D', 'mode': 'replace'}],
            'note': {'ro': '# Triggerele de numerotare\n\nÎn MODEL câmpul ID al diapazonului îl pune un trigger BEFORE INSERT; în CLIENT el lipsea și acțiunea '
                           'documentului de eliberare dădea ORA-01400. Triggerul de control al suprapunerii din CLIENT (TRIG_TF_STRICTPAPERS) rămâne.\n',
                     'ru': '# Триггеры нумерации\n\nВ MODEL поле ID диапазона заполняет триггер BEFORE INSERT; в CLIENT его не было, и действие документа '
                           'выдачи давало ORA-01400. Триггер контроля пересечений CLIENT (TRIG_TF_STRICTPAPERS) остаётся.\n',
                     'en': '# Numbering triggers\n\nIn MODEL the range ID is filled by a BEFORE INSERT trigger; CLIENT lacked it and the issue document action '
                           'raised ORA-01400. The CLIENT overlap-check trigger (TRIG_TF_STRICTPAPERS) stays.\n'}},
            cfg['packages_dir'], tgt)
        return
    if a != ['export', 'F34']:
        sys.exit(__doc__)
    core.export_package(src, {
        'id': 'CLIENT-2026.11-F34', 'kind': 'functional', 'status': 'lege', 'effective': '2026-11-22',
        'title': {'ro': 'Formulare cu regim special: evidența formularelor și a diapazoanelor de numere (facturi fiscale, avize)',
                  'ru': 'Бланки строгой отчётности: учёт бланков и диапазонов номеров (налоговые накладные, avize)',
                  'en': 'Strict-accountability forms: tracking of forms and number ranges (fiscal invoices, delivery notes)'},
        'legal': {'ro': 'Hotărârea proprietarului din 22.11.2026; HG 294/1998 (formulare tipizate de documente primare cu regim special)',
                  'ru': 'Решение владельца от 22.11.2026; ПП 294/1998 (типовые формы первичных документов строгой отчётности)',
                  'en': 'Owner decision of 22.11.2026; GD 294/1998 (standard primary documents with special regime)'},
        'roots': [{'key': '7258'}, {'key': '7486', 'parent_section': 'FORMS GROUP:5'}, {'key': '7491', 'parent_section': 'JOURNALS GROUP'}, {'key': '7489'}],
        'ddl': [{'name': n, 'mode': 'replace'} for n in ('TF_STRICTPAPERS', 'TF_STRICTPAPERS_D', 'VTF_STRICTPAPERS', 'VTF_STRICTPAPERS_D', 'PAPERS', 'YMDEL_BA_DOCS')],
        'note': {'ro': '# Formulare cu regim special\n\nModulul standard UNA din MODEL: grupul de documente «Formulare cu regim special» (procurare, mișcare / '
                       'eliberare, anulare, casare, realizare — tipurile 35–41), forma «Учет бланков строгой отчетности» (diapazoanele: tip, serie, de la / până la, '
                       'cui i s-a eliberat), jurnalul «Бланки строгой отчетности» și raportul pe formulare. Tabelele TF_STRICTPAPERS există deja în CLIENT; '
                       'se aduc configurația și versiunile MODEL ale pachetelor (cu copie de rezervă).\n',
                 'ru': '# Бланки строгой отчётности\n\nШтатный модуль UNA из MODEL: группа документов «Formulare cu regim special» (приобретение, движение / '
                       'выдача, аннулирование, списание, реализация — типы 35–41), форма «Учет бланков строгой отчетности» (диапазоны: тип, серия, с / по, '
                       'кому выдан), журнал «Бланки строгой отчетности» и отчёт по бланкам. Таблицы TF_STRICTPAPERS в CLIENT уже есть; переносятся конфигурация '
                       'и версии пакетов MODEL (с резервной копией).\n',
                 'en': '# Strict-accountability forms\n\nThe standard UNA module from MODEL: the document group «Formulare cu regim special» (purchase, movement / '
                       'issue, cancellation, write-off, sale — types 35–41), the form «Учет бланков строгой отчетности» (ranges: type, series, from / to, issued to), '
                       'the journal and the report on forms. The TF_STRICTPAPERS tables already exist in CLIENT; the configuration and the MODEL package '
                       'versions are brought over (with backup).\n'}},
        cfg['packages_dir'], tgt)


if __name__ == '__main__':
    main(sys.argv[1:])
