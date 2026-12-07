"""Pachetele una_upd pentru trecerea CLIENT (copia de test) la modulul AFIX din MODEL.

    python upd_afix_conv.py export F28     # nodul de parametri «AFIX» pe conturile CLIENT + catalogul mijloacelor fixe (HG 338/2003)
    python upd_afix_conv.py params         # tabelul parametrilor (MODEL → CLIENT) în work\\afix_params.tsv

Regula: codurile de analitică și conturile altui client nu se copiază. Conturile se păstrează numai dacă există în planul CLIENT,
codurile de analitică se pun 0 (de completat), parametrii publici (limite, coeficienți, tipuri de uzură) rămân.
"""
import os as _kos, sys as _ksys  # noqa: E401
_ksys.path.insert(0, _kos.path.dirname(_kos.path.abspath(__file__)))
import kitcfg  # noqa: E402,F401
import re
import sys

sys.path.insert(0, kitcfg.P('project_root', r'una_upd'))
sys.stdout.reconfigure(encoding='utf-8', errors='replace')
import conn  # noqa: E402
import core  # noqa: E402

# valorile hotărâte pentru CLIENT (planul de conturi CLIENT: nemateriale 111x / 113x, corporale 123x / 124x; tipurile de uzură din TMS_SYSS F/11)
OVR = {
    'CONT_FF': '123 111', 'CONT_FF_UZ': '124 113', 'CONT_MF': '123', 'CONT_MF_UZ': '124', 'CONT_BEFORE_AFIX': '121', 'CONT_TEREN': '122',
    'UZ_MF_SC': '3176', 'UZ_AN_SC': '3176',
    'GR3_LINIAR': '1', 'GR3_SLD_ANUAL': '2', 'GR3_SLD_LUNAR': '3', 'GR3_PRODUCERE': '4', 'GR3_TERMEN': '9', 'GR3_CUMULATIV': '40',
    'GR3_NEUZURABIL': '99', 'SCHEMA_SEQ': None, 'CREATE_BARCODE': '0',
}
SC = re.compile(r'^(SC_GRSF\d|.*_SC\d?(MAT)?|SALE_SC\d|LIQ_SC\d\w*|REEVAL_SC\d|IMOB_(CT|DT)SC_IMP|DEF_DTSC_IMP|DEF_DTDEP_IMP|UZ_SC_\w+|LIQ_SC7_TVA)$')
ACC = re.compile(r'(^|_)CONT(\d|_|$)|^(REEVAL|SALE|LIQ)_CONT|^IMOB_(CT|DT)_IMP$|^DEF_DT_IMP$|^IMOB_(CONT|FILT)$')


def params(src, tgt):
    """[(grup, nume, tip, valoare MODEL, valoare CLIENT, observație)]."""
    s, d = src.cur(), tgt.cur()
    d.execute("select to_char(cont) from tms_pdc")
    pdc = [r[0] for r in d]
    s.execute("select p.gr, p.name, p.vtype, p.svalue, p.ivalue from %s p join %s a on a.obj_id = p.obj_id where a.section = 'AFIX' order by p.gr, p.name"
              % (src.t('A$ADP'), src.t('A$ADM')))
    out = []
    for gr, name, vt, sv, iv in s:
        old = sv if sv is not None else (str(iv) if iv is not None else None)
        u = name.upper()
        if u in OVR:
            new, why = OVR[u], 'valoare CLIENT'
        elif SC.match(u):
            new, why = '0', 'cod de analitică — de completat'
        elif ACC.search(u) and 'CONT1' not in u and old:
            keep = [t for t in old.split() if any(p == t or p.startswith(t) for p in pdc)]
            new = ' '.join(keep) if keep else None
            why = 'cont existent în planul CLIENT' if new == old else ('conturi absente în planul CLIENT: %s' % ' '.join(t for t in old.split() if t not in keep))
        else:
            new, why = old, 'parametru general'
        out.append((gr, name, vt, old, new, why))
    return out


def q(v):
    return 'NULL' if v is None else "'%s'" % str(v).replace("'", "''")


def main(a):
    cfg = conn.load()
    src, tgt = conn.Env('MODEL@prod', cfg), conn.Env('CLIENT@test', cfg)
    par = params(src, tgt)
    if a[:1] == ['params']:
        with open(kitcfg.P('project_root', r'Client\work\afix_params.tsv'), 'w', encoding='utf-8') as fh:
            fh.write('grup\tparametru\ttip\tMODEL\tCLIENT\tobservatie\n')
            for r in par:
                fh.write('\t'.join('' if x is None else str(x) for x in r) + '\n')
        for r in par:
            if r[3] != r[4]:
                print('%-24s %-18s -> %-12s %s' % (r[1], r[3], r[4], r[5]))
        print(len(par), 'parametri;', sum(1 for r in par if r[3] != r[4]), 'schimbați')
        return
    if a == ['export', 'C29']:
        core.export_package(tgt, {
            'id': 'CLIENT-2026.11-C29', 'kind': 'corectie', 'status': 'lege', 'effective': '2026-11-18',
            'title': {'ro': 'Mijloacele fixe: coloana TMS_UNIVERS.GR2 lărgită la 30 de caractere (setul de atribute al fișei AFIX)',
                      'ru': 'Основные средства: колонка TMS_UNIVERS.GR2 расширена до 30 символов (набор атрибутов карточки AFIX)',
                      'en': 'Fixed assets: column TMS_UNIVERS.GR2 widened to 30 characters (attribute set of the AFIX card)'},
            'legal': {'ro': 'Constatare la conversie (18.11.2026)', 'ru': 'Замечание при конвертации (18.11.2026)', 'en': 'Conversion finding (18.11.2026)'},
            'sql': [{'name': '01_gr2_30', 'title': 'TMS_UNIVERS.GR2 VARCHAR2(30)', 'text': "BEGIN\n  EXECUTE IMMEDIATE 'ALTER SESSION SET ddl_lock_timeout = 120';\n"
                             "  EXECUTE IMMEDIATE 'ALTER TABLE tms_univers MODIFY (gr2 VARCHAR2(30))';\nEND;"}],
            'note': {'ro': '# GR2 de 30 de caractere\n\nModulul AFIX ține în TMS_UNIVERS.GR2 numele setului de atribute al fișei («AFIX_ATTR_GENERAL»). '
                           'În CLIENT coloana are 5 caractere (în MODEL — 30) și crearea fișei dă ORA-06502. Coloana se lărgește; valorile existente '
                           'nu se schimbă. Lărgirea nu se anulează (o coloană cu date nu se poate îngusta).\n',
                     'ru': '# GR2 на 30 символов\n\nМодуль AFIX хранит в TMS_UNIVERS.GR2 имя набора атрибутов карточки («AFIX_ATTR_GENERAL»). В CLIENT '
                           'колонка на 5 символов (в MODEL — 30), и создание карточки даёт ORA-06502. Колонка расширяется; существующие значения '
                           'не меняются. Расширение не откатывается (колонку с данными нельзя сузить).\n',
                     'en': '# GR2 of 30 characters\n\nThe AFIX module keeps the card attribute-set name («AFIX_ATTR_GENERAL») in TMS_UNIVERS.GR2. In CLIENT '
                           'the column has 5 characters (30 in MODEL) and creating a card raises ORA-06502. The column is widened; existing values '
                           'do not change. The widening is not rolled back (a column with data cannot be narrowed).\n'}},
            cfg['packages_dir'], None)
        return
    if a == ['export', 'F33']:
        docs = ("BEGIN\n  envun4.envsetvalue('dont_fire_trigger', '1');  -- fără controlul perioadei utilizatorului (sesiunea instrumentului nu are utilizator UNA)\n  UPDATE tmdb_docs SET sysfid = sysfid + 1000 WHERE sysfid IN (5100, 5101, 5104, 5106)\n"
                "     AND cod NOT IN (SELECT nrdoc FROM tmdb_reg_a WHERE nrdoc IS NOT NULL)\n"
                "     AND cod NOT IN (SELECT nrdoc FROM tmdb_afix WHERE nrdoc IS NOT NULL);\n  envun4.envsetvalue('dont_fire_trigger', '');\nEND;")
        docs_undo = ("BEGIN\n  envun4.envsetvalue('dont_fire_trigger', '1');\n  UPDATE tmdb_docs SET sysfid = sysfid - 1000 WHERE sysfid IN (6100, 6101, 6104, 6106);\n"
                     "  envun4.envsetvalue('dont_fire_trigger', '');\nEND;")
        secs = ("'460:0:FS_AFX5100','460:0:FS_AFX5104','460:0:FS_AFX5106','460:0:FS_AFX5107','460:0:FS_AFX5108',"
                "'460:0:DOCSAFXCHANGINGPARAMETERS','460:0:ALFA ACTIVEFIXE:5101:45'")
        forms = ("BEGIN\n  UPDATE a$adp SET ivalue = ivalue + 1000 WHERE name = 'DB ID' AND ivalue BETWEEN 5100 AND 5199\n"
                 "     AND obj_id IN (SELECT obj_id FROM a$adm WHERE section IN (%s));\n"
                 "  UPDATE a$adm SET date_final = NULL, name0 = 'old_OS Active fixe (istoric pana la 31.12.2025)', "
                 "name1 = 'old_OS Основные средства (история до 31.12.2025)', name2 = 'old_OS Fixed assets (history to 31.12.2025)'\n"
                 "   WHERE section = '460:0:FS_AFX' AND obj_type = 1;\nEND;" % secs)
        forms_undo = ("BEGIN\n  UPDATE a$adp SET ivalue = ivalue - 1000 WHERE name = 'DB ID' AND ivalue BETWEEN 6100 AND 6199\n"
                      "     AND obj_id IN (SELECT obj_id FROM a$adm WHERE section IN (%s));\n"
                      "  UPDATE a$adm SET date_final = TRUNC(SYSDATE) - 1, name0 = 'Active fixe', name1 = 'Active fixe', name2 = 'Active fixe'\n"
                      "   WHERE section = '460:0:FS_AFX' AND obj_type = 1;\nEND;" % secs)
        jrn = ("DECLARE s NUMBER; v NUMBER;\nBEGIN\n"
               "  SELECT MAX(obj_id) INTO s FROM a$adm WHERE section = 'J_AF' AND date_final IS NULL;\n"
               "  SELECT MAX(obj_id) INTO v FROM a$adm WHERE section = 'J_OLD_OS';\n"
               "  IF v IS NULL THEN\n"
               "    SELECT a$adm$sq.nextval INTO v FROM dual;\n"
               "    INSERT INTO a$adm (obj_id, sys_id, obj_type, obj_subtype, link_id, parent_id, template_id, name0, name1, name2, section, nrord)\n"
               "    SELECT v, sys_id, obj_type, obj_subtype, link_id, parent_id, template_id, 'old_OS', 'old_OS', 'old_OS', 'J_OLD_OS', nrord + 1\n"
               "      FROM a$adm WHERE obj_id = s;\n"
               "    INSERT INTO a$adp (obj_id, key, name, hint, gr, vtype, value0, value1, value2, svalue, ivalue, bvalue, dvalue, lvalue, attr, fvalue)\n"
               "    SELECT v, key, name, hint, gr, vtype, value0, value1, value2, svalue, ivalue, bvalue, dvalue, lvalue, attr, fvalue FROM a$adp WHERE obj_id = s;\n"
               "    INSERT INTO a$lob (obj_id, user_id, lob_type, lob_name, lob_value, time_stamp)\n"
               "    SELECT v, user_id, lob_type, lob_name, lob_value, SYSDATE FROM a$lob WHERE obj_id = s;\n"
               "  ELSE\n    UPDATE a$adm SET date_final = NULL WHERE obj_id = v;\n  END IF;\n"
               "  UPDATE a$adp SET svalue = 'old_OS: Active fixe, istoric pana la 31.12.2025', lvalue = NULL WHERE obj_id = v AND name = 'Caption';\n"
               "  UPDATE a$adp SET svalue = 'SYSFID>=6100 and SYSFID<=6199', lvalue = NULL WHERE obj_id = v AND name = 'SQLFilter';\n"
               "  UPDATE a$adp SET svalue = 'ID>=6100 and ID<=6199', lvalue = NULL WHERE obj_id = v AND name = 'DocTypesFilter';\nEND;")
        jrn_undo = "BEGIN\n  UPDATE a$adm SET date_final = TRUNC(SYSDATE) - 1 WHERE section = 'J_OLD_OS';\nEND;"
        core.export_package(tgt, {
            'id': 'CLIENT-2026.11-F33', 'kind': 'functional', 'status': 'lege', 'effective': '2026-11-18',
            'title': {'ro': 'Mijloacele fixe: documentele vechi pe codurile 61xx, formele vechi și jurnalul «old_OS» pentru istoric',
                      'ru': 'Основные средства: старые документы на кодах 61xx, старые формы и журнал «old_OS» для истории',
                      'en': 'Fixed assets: old documents on codes 61xx, the old forms and the «old_OS» journal for history'},
            'legal': {'ro': 'Hotărârea proprietarului din 18.11.2026 (practica obișnuită: SYSFID + 1000 și jurnal separat old_OS)',
                      'ru': 'Решение владельца от 18.11.2026 (обычная практика: SYSFID + 1000 и отдельный журнал old_OS)',
                      'en': 'Owner decision of 18.11.2026 (usual practice: SYSFID + 1000 and a separate old_OS journal)'},
            'sql': [{'name': '01_documente_61xx', 'title': 'documentele vechi 5100/5101/5104/5106 -> 6100/6101/6104/6106', 'text': docs, 'undo_text': docs_undo},
                    {'name': '02_formele_vechi', 'title': 'formele vechi: DB ID + 1000, grupul activ cu numele old_OS', 'text': forms, 'undo_text': forms_undo},
                    {'name': '03_jurnal_old_os', 'title': 'jurnalul old_OS (SYSFID 6100-6199)', 'text': jrn, 'undo_text': jrn_undo}],
            'note': {'ro': '# Istoricul mijloacelor fixe\n\nDupă trecerea la modulul AFIX documentele vechi (tipurile 5100, 5101, 5104, 5106 ale modulului CLIENT) '
                           'se deschideau cu formele noi și apăreau goale. Ele primesc codurile 6100, 6101, 6104, 6106 (SYSFID + 1000), formele vechi '
                           'primesc aceleași coduri (DB ID + 1000) și grupul lor se activează cu numele «old_OS». Jurnalul nou «old_OS» arată tipurile 6100–6199. '
                           'Documentele modulului nou (cu rânduri în TMDB_AFIX / TMDB_REG_A) nu se ating. Înregistrările contabile nu se schimbă '
                           '(TMDB_5100AFX păstrează OPERID-ul vechi, pe care îl citește PKG_AFX).\n',
                     'ru': '# История основных средств\n\nПосле перехода на модуль AFIX старые документы (типы 5100, 5101, 5104, 5106 модуля CLIENT) '
                           'открывались новыми формами и выглядели пустыми. Они получают коды 6100, 6101, 6104, 6106 (SYSFID + 1000), старые формы — те же '
                           'коды (DB ID + 1000), их группа включается с названием «old_OS». Новый журнал «old_OS» показывает типы 6100–6199. Документы нового '
                           'модуля (со строками в TMDB_AFIX / TMDB_REG_A) не трогаются. Проводки не меняются (TMDB_5100AFX хранит прежний OPERID, '
                           'который читает PKG_AFX).\n',
                     'en': '# Fixed-asset history\n\nAfter moving to the AFIX module the old documents (types 5100, 5101, 5104, 5106 of the CLIENT module) '
                           'opened with the new forms and looked empty. They get codes 6100, 6101, 6104, 6106 (SYSFID + 1000), the old forms get the same codes '
                           '(DB ID + 1000) and their group is activated under the name «old_OS». The new «old_OS» journal shows types 6100–6199. New-module '
                           'documents (with rows in TMDB_AFIX / TMDB_REG_A) are not touched. Accounting entries do not change (TMDB_5100AFX keeps the old '
                           'OPERID, which PKG_AFX reads).\n'}},
            cfg['packages_dir'], None)
        return
    if a == ['export', 'C32']:
        sql = ("DECLARE v NUMBER;\nBEGIN\n  SELECT MAX(obj_id) INTO v FROM a$adm WHERE section = 'J_AF' AND date_final IS NULL;\n"
               "  IF v IS NULL THEN raise_application_error(-20001, 'nodul J_AF lipseste'); END IF;\n"
               "  UPDATE a$adp SET svalue = 'SYSFID>=5100 and SYSFID<=5199', lvalue = NULL WHERE obj_id = v AND name = 'SQLFilter';\n"
               "  UPDATE a$adp SET svalue = 'ID>=5100 and ID<=5199', lvalue = NULL WHERE obj_id = v AND name = 'DocTypesFilter';\nEND;")
        undo = ("DECLARE v NUMBER;\nBEGIN\n  SELECT MAX(obj_id) INTO v FROM a$adm WHERE section = 'J_AF';\n"
                "  UPDATE a$adp SET lvalue = NULL, svalue = 'SYSFID>=5100 and SYSFID<=5145' || CHR(10) || 'or sysfid=5170 or sysfid=48101' || CHR(10) WHERE obj_id = v AND name = 'SQLFilter';\n"
                "  UPDATE a$adp SET lvalue = NULL, svalue = 'ID>=5100 and ID<=5145' || CHR(10) || 'or id=5170' || CHR(10) || 'or id=48101' WHERE obj_id = v AND name = 'DocTypesFilter';\nEND;")
        core.export_package(tgt, {
            'id': 'CLIENT-2026.11-C32', 'kind': 'corectie', 'status': 'lege', 'effective': '2026-11-18',
            'title': {'ro': 'Jurnalul «01. Active fixe»: filtrul pe codurile CLIENT (fără tipul 48101), pe nodul instalat din nou',
                      'ru': 'Журнал «01. Active fixe»: фильтр по кодам CLIENT (без типа 48101), на заново установленном узле',
                      'en': 'Journal «01. Active fixe»: filter on CLIENT codes (without type 48101), on the reinstalled node'},
            'legal': {'ro': 'Constatare la proba în client (18.11.2026)', 'ru': 'Замечание при проверке в клиенте (18.11.2026)',
                      'en': 'Client test finding (18.11.2026)'},
            'sql': [{'name': '01_filtru_j_af', 'title': 'filtrul jurnalului J_AF', 'text': sql, 'undo_text': undo}],
            'note': {'ro': '# Filtrul jurnalului\n\nC25 corectase filtrul pe nodul jurnalului cu OBJ_ID-ul primei instalări a M23. După anulare și reinstalare '
                           'nodul are alt OBJ_ID și jurnalul arăta din nou «Procurarea mărfurilor» (48101). Corecția caută acum nodul după secțiune (J_AF).\n',
                     'ru': '# Фильтр журнала\n\nC25 исправлял фильтр на узле журнала с OBJ_ID первой установки M23. После отката и повторной установки у узла '
                           'другой OBJ_ID, и журнал снова показывал «Приобретение товаров» (48101). Исправление теперь ищет узел по секции (J_AF).\n',
                     'en': '# Journal filter\n\nC25 had fixed the filter on the journal node with the OBJ_ID of the first M23 install. After rollback and '
                           'reinstall the node has another OBJ_ID and the journal again showed «Purchase of goods» (48101). The fix now finds the node by section (J_AF).\n'}},
            cfg['packages_dir'], None)
        return
    if a == ['export', 'C31']:
        import ddl as DD
        old = DD.Dict(tgt).get('AFIX_BASE', 'PACKAGE BODY')
        new = old.replace("     ,ptablefilter => pfiltadd\n", "     ,ptablefilter => pfiltadd\n     ,pNrCM        => get_env('afix$nrcm')\n", 1)
        new = new.replace("     ,psc         => v_filtadd\n", "     ,psc         => v_filtadd\n     ,pNrCM       => get_env('afix$nrcm')\n", 1)
        if new.count("get_env('afix$nrcm')") != 2:
            sys.exit('textul AFIX_BASE.getafxsld nu are forma așteptată')
        par = ("DECLARE v NUMBER;\nBEGIN\n  SELECT MAX(obj_id) INTO v FROM a$adm WHERE section = 'AFIX' AND obj_type = 6 AND date_final IS NULL;\n"
               "  UPDATE a$adp SET svalue = 'ABC3' WHERE obj_id = v AND name = 'FILTSLD_FF';\n"
               "  MERGE INTO a$adp p USING (SELECT v obj_id, 'NRCM' key FROM dual) s ON (p.obj_id = s.obj_id AND p.key = s.key)\n"
               "  WHEN MATCHED THEN UPDATE SET svalue = '1'\n"
               "  WHEN NOT MATCHED THEN INSERT (obj_id, key, name, gr, vtype, svalue, hint) VALUES (v, 'NRCM', 'NRCM', 'Common', 'S', '1', "
               "'Planul de conturi (DTNRCM) pe care se calculeaza soldurile mijloacelor fixe; gol = toate');\nEND;")
        unpar = ("DECLARE v NUMBER;\nBEGIN\n  SELECT MAX(obj_id) INTO v FROM a$adm WHERE section = 'AFIX' AND obj_type = 6;\n"
                 "  UPDATE a$adp SET svalue = 'ABCDE3' WHERE obj_id = v AND name = 'FILTSLD_FF';\n  UPDATE a$adp SET svalue = NULL WHERE obj_id = v AND key = 'NRCM';\nEND;")
        core.export_package(tgt, {
            'id': 'CLIENT-2026.11-C31', 'kind': 'corectie', 'status': 'lege', 'effective': '2026-11-18',
            'title': {'ro': 'Mijloacele fixe: soldurile modulului AFIX numai pe planul de conturi 1 (parametrul NRCM) și fără împărțire pe secții',
                      'ru': 'Основные средства: остатки модуля AFIX только по плану счетов 1 (параметр NRCM) и без разбивки по отделам',
                      'en': 'Fixed assets: AFIX balances only on chart of accounts 1 (parameter NRCM) and without the split by department'},
            'legal': {'ro': 'Constatare la conversie (18.11.2026)', 'ru': 'Замечание при конвертации (18.11.2026)', 'en': 'Conversion finding (18.11.2026)'},
            'sql': [{'name': '01_afix_base_nrcm', 'title': 'AFIX_BASE.getafxsld: pNrCM', 'text': new, 'undo_text': old},
                    {'name': '02_parametri', 'title': 'NRCM = 1, FILTSLD_FF = ABC3', 'text': par, 'undo_text': unpar}],
            'note': {'ro': '# Două planuri de conturi\n\nCLIENT ține în jurnal două planuri (DTNRCM 1 — financiar, 2 — copia de gestiune). Modulul AFIX '
                           'aduna soldurile mijloacelor fixe pe ambele. Procedura AFIX_BASE.getafxsld primește parametrul '
                           'nou NRCM din nodul «AFIX» (1 la CLIENT; gol = toate, ca în MODEL). Filtrul soldului valorii devine ABC3: câteva obiecte au '
                           'în jurnal soldul împărțit pe secții, iar secția de uzură se ia din fișă (DTDEP_UZ).\n',
                     'ru': '# Два плана счетов\n\nCLIENT ведёт в журнале два плана (DTNRCM 1 — финансовый, 2 — управленческая копия). Модуль AFIX '
                           'складывал остатки основных средств по обоим. Процедура AFIX_BASE.getafxsld получает новый параметр '
                           'NRCM из узла «AFIX» (1 у CLIENT; пусто = все, как в MODEL). Фильтр остатка стоимости становится ABC3: у нескольких объектов '
                           'остаток в журнале разбит по отделам, а отдел износа берётся из карточки (DTDEP_UZ).\n',
                     'en': '# Two charts of accounts\n\nCLIENT keeps two ledgers in the journal (DTNRCM 1 — financial, 2 — management copy). The AFIX module '
                           'summed fixed-asset balances over both. Procedure AFIX_BASE.getafxsld takes the new NRCM parameter '
                           'from the «AFIX» node (1 for CLIENT; empty = all, as in MODEL). The cost balance filter becomes ABC3: a few assets have their '
                           'journal balance split by department, and the depreciation department comes from the card (DTDEP_UZ).\n'}},
            cfg['packages_dir'], None)
        return
    if a == ['export', 'C30']:
        import json
        import ddl as DD
        sd, td = DD.Dict(src), DD.Dict(tgt)
        man = json.load(open(cfg['packages_dir'] + r'\CLIENT-2026.11-M23\manifest.json', encoding='utf-8'))
        do, undo = [], []
        for it in man['items']:
            if it.get('otype') != 'TABLE':
                continue
            a_, b_ = sd.defaults(it['name']), td.defaults(it['name'])
            have = {r[0] for r in td.columns(it['name'])}
            for col, v in sorted(a_.items()):
                if col in have and b_.get(col) != v:
                    do.append("  EXECUTE IMMEDIATE 'ALTER TABLE %s MODIFY (\"%s\" DEFAULT %s)';" % (it['name'], col, v.replace("'", "''")))
                    undo.append("  EXECUTE IMMEDIATE 'ALTER TABLE %s MODIFY (\"%s\" DEFAULT %s)';" % (it['name'], col, (b_.get(col) or 'NULL').replace("'", "''")))
        print('valori implicite de pus:', len(do))
        core.export_package(tgt, {
            'id': 'CLIENT-2026.11-C30', 'kind': 'corectie', 'status': 'lege', 'effective': '2026-11-18',
            'title': {'ro': 'Mijloacele fixe: valorile implicite ale coloanelor din tabelele AFIX (ca în MODEL)',
                      'ru': 'Основные средства: значения по умолчанию колонок таблиц AFIX (как в MODEL)',
                      'en': 'Fixed assets: column default values of the AFIX tables (as in MODEL)'},
            'legal': {'ro': 'Constatare la conversie (18.11.2026)', 'ru': 'Замечание при конвертации (18.11.2026)', 'en': 'Conversion finding (18.11.2026)'},
            'sql': [{'name': '01_default', 'title': 'DEFAULT pe coloane', 'text': 'BEGIN\n' + '\n'.join(do) + '\nEND;',
                     'undo_text': 'BEGIN\n' + '\n'.join(undo) + '\nEND;'}],
            'note': {'ro': '# Valorile implicite\n\nTabelele noi aduse de M23 au fost create fără DEFAULT pe coloane, iar triggerul TR_TMDB_AFIX_CHECK '
                           'ia valorile coloanelor obligatorii tocmai din DEFAULT; fișa nu se putea crea. Instrumentul una_upd creează de acum tabelele cu DEFAULT.\n',
                     'ru': '# Значения по умолчанию\n\nНовые таблицы из M23 были созданы без DEFAULT на колонках, а триггер TR_TMDB_AFIX_CHECK берёт значения '
                           'обязательных колонок именно из DEFAULT; карточка не создавалась. Инструмент una_upd теперь создаёт таблицы с DEFAULT.\n',
                     'en': '# Default values\n\nThe new tables brought by M23 were created without column DEFAULTs, while trigger TR_TMDB_AFIX_CHECK takes the '
                           'values of mandatory columns from DEFAULT; a card could not be created. The una_upd tool now creates tables with DEFAULT.\n'}},
            cfg['packages_dir'], None)
        return
    if a != ['export', 'F28']:
        sys.exit(__doc__)
    upd = []
    for gr, name, vt, old, new, why in par:
        if new == old:
            continue
        if vt == 'I':
            upd.append("  UPDATE a$adp SET ivalue = %s, svalue = NULL WHERE obj_id = v AND name = %s;" % ('NULL' if new is None else int(new), q(name)))
        else:
            upd.append("  UPDATE a$adp SET svalue = %s WHERE obj_id = v AND name = %s;" % (q(new), q(name)))
    sql = ("DECLARE v NUMBER;\nBEGIN\n  SELECT MAX(obj_id) INTO v FROM a$adm WHERE section = 'AFIX' AND obj_type = 6 AND date_final IS NULL;\n"
           "  IF v IS NULL THEN raise_application_error(-20001, 'nodul AFIX lipseste'); END IF;\n" + '\n'.join(upd) + "\nEND;")
    core.export_package(src, {
        'id': 'CLIENT-2026.11-F28', 'kind': 'functional', 'status': 'lege', 'effective': '2026-11-18',
        'title': {'ro': 'Mijloacele fixe: parametrii modulului AFIX pe conturile CLIENT și catalogul mijloacelor fixe',
                  'ru': 'Основные средства: параметры модуля AFIX на счетах CLIENT и каталог основных средств',
                  'en': 'Fixed assets: AFIX module parameters on CLIENT accounts and the fixed-asset catalogue'},
        'legal': {'ro': 'HG 338/2003 (Catalogul mijloacelor fixe și activelor nemateriale); hotărârea proprietarului din 18.11.2026',
                  'ru': 'ПП 338/2003 (Каталог основных средств и нематериальных активов); решение владельца от 18.11.2026',
                  'en': 'Government Decision 338/2003 (catalogue of fixed and intangible assets); owner decision of 18.11.2026'},
        'roots': [{'key': '1211', 'parent_section': 'SYSTEM SETTINGS'}],
        'rows': [{'table': 'TMS_AFIX_CATALOG_2003', 'key': ['IND'], 'mode': 'insert_missing'},
                 {'table': 'TMS_AFIX_CATALOG_2020', 'key': ['IND'], 'mode': 'insert_missing'}],
        'sql': [{'name': '01_valori_client', 'title': 'valorile parametrilor pentru CLIENT', 'text': sql}],
        'note': {'ro': '# Parametrii AFIX pentru CLIENT\n\nModulul AFIX își citește setările din nodul «AFIX» (90 de parametri), încărcat la conectare. '
                       'Nodul vine din MODEL, apoi valorile se pun pe planul de conturi CLIENT: corporale 123 / 124, nemateriale 111 / 113, '
                       'tipurile de uzură după TMS_SYSS F/11 al CLIENT, analitica implicită a cheltuielilor de uzură 3176 (ca în modulul vechi). '
                       'Conturile care nu există în planul CLIENT se golesc, codurile de analitică ale altui client se pun 0 — «de completat». '
                       'Catalogul mijloacelor fixe (HG 338/2003) este un parametru public și se copiază întreg.\n',
                 'ru': '# Параметры AFIX для CLIENT\n\nМодуль AFIX читает настройки из узла «AFIX» (90 параметров), который загружается при входе. '
                       'Узел берётся из MODEL, затем значения ставятся на план счетов CLIENT: материальные 123 / 124, нематериальные 111 / 113, '
                       'типы износа по TMS_SYSS F/11 CLIENT, аналитика затрат на износ по умолчанию 3176 (как в старом модуле). Счета, которых нет '
                       'в плане CLIENT, очищаются, коды аналитики другого клиента ставятся 0 — «заполнить». Каталог основных средств (ПП 338/2003) — '
                       'общедоступный параметр и копируется целиком.\n',
                 'en': '# AFIX parameters for CLIENT\n\nThe AFIX module reads its settings from the «AFIX» node (90 parameters), loaded at login. '
                       'The node comes from MODEL, then values are set on the CLIENT chart of accounts: tangible 123 / 124, intangible 111 / 113, '
                       'depreciation types per CLIENT TMS_SYSS F/11, default depreciation expense analytic 3176 (as in the old module). Accounts absent '
                       'from the CLIENT chart are cleared, another client\'s analytic codes are set to 0 — «to fill in». The fixed-asset catalogue '
                       '(GD 338/2003) is a public parameter and is copied whole.\n'}},
        cfg['packages_dir'], tgt)


if __name__ == '__main__':
    main(sys.argv[1:])
