# -*- coding: utf-8 -*-
"""Încărcarea automată a vânzărilor magazinelor (UNARetail Offline → MOBI_UPLOADS → «Выручка касс» 1210): corecțiile pentru <MAGAZIN>.

Cauzele găsite (07.12.2026, producția CLIENT, numai citire):
  1. codul de bare comun pentru două articole (75 de coduri, de ex. 00484) → ORA-01427 în PKG_UAMOBIOFFLINE.fill_tmp_from_xml, bonul cade întreg;
  2. la eroare documentul gol și fișierul atașat rămân (1 522 de documente goale în noiembrie), bonul retrimis face de fiecare dată unul nou;
  3. forma de plată (paymentType) nu ajunge în înregistrări: tot bonul Dt 2417 Ct 2215; cardul se trecea de mână Dt 2451 Ct 2417.x (până la 30.09);
  4. data documentului = data încărcării, numărul fiscal al bonului nu se scrie în document.
Corecțiile (pachetul CLIENT-2026.12-F43, întâi pe CLIENT@test):
  1. articolul se alege univoc: întâi cel nearhivat, apoi codul cel mai mic; codurile duble se scriu în jurnalul procesului (avertisment);
  2. punct de salvare la începutul încărcării, la eroare ROLLBACK până la el: nu rămân documente goale, eroarea rămâne în MOBI_UPLOADS;
  3. data documentului = data bonului (docDateTime), NRMANUAL = numărul fiscal (fiscalDocNumber);
  4. gfc_casa: pentru bonurile plătite cu cardul — înregistrarea 21: Dt 2451 Ct 2417.<subcontul magazinului> (registrul 1), ca practica manuală.

    python upd_store.py export F43        # din sursele actuale ale CLIENT@test; anularea readuce textele vechi
    python upd_store.py dup                # codurile de bare duble (producție, numai citire)
"""
import os as _kos, sys as _ksys  # noqa: E401
_ksys.path.insert(0, _kos.path.dirname(_kos.path.abspath(__file__)))
import kitcfg  # noqa: E402,F401
import sys

sys.path.append(kitcfg.P('project_root', r'Client\scripts'))
sys.path.insert(0, kitcfg.P('project_root', r'una_upd'))      # întâi una_upd: în Client\scripts există alt ddl.py
sys.stdout.reconfigure(encoding='utf-8', errors='replace')

# ---- PKG_UAMOBIOFFLINE (corpul): înlocuiri exacte, fiecare trebuie să apară o singură dată ----
R_MOBI = [
    # 1. articolul după codul de bare — univoc
    ("""  update tmp_load_mobi m set code = (select distinct cod from vms_univ_mpt b where trim(b.STRIH1_CODPRODUCER) = trim(m.barcode))
  where nvl(code,0) = 0;""",
     """  -- F43: codul de bare poate fi comun pentru doua articole; se alege univoc: intai cel nearhivat, apoi codul cel mai mic
  update tmp_load_mobi m set code = (select min(b.cod) keep (dense_rank first order by decode(nvl(trim(b.isarhiv), '0'), '0', 0, 1), b.cod)
                                       from vms_univ_mpt b where trim(b.STRIH1_CODPRODUCER) = trim(m.barcode))
  where nvl(code,0) = 0;
  for d in (select trim(m.barcode) barcode, count(distinct b.cod) n from tmp_load_mobi m, vms_univ_mpt b
            where trim(b.STRIH1_CODPRODUCER) = trim(m.barcode) group by trim(m.barcode) having count(distinct b.cod) > 1) loop
    un$process_log.log(log_prc_id, 'F43: codul de bare ' || d.barcode || ' are ' || d.n || ' articole, s-a ales unul', 'W');
  end loop;"""),
    # 3a. data bonului: functie noua inaintea get_nrdoc_vanz
    ("""function get_nrdoc_vanz(p_loadid int, p_type varchar2, p_sysfid int, p_nrset int := 3) return int is
  v_nrdoc int;""",
     """-- F43: data bonului (docDateTime, primul rand) din fisierul XML; null daca lipseste
function get_docdate_xml(p_blob blob) return date is
  v_clob clob;
  v_col varchar2(10);
  v_val varchar2(40);
begin
  v_clob := BLOB2CLOB(p_blob);
  v_col := regexp_substr(v_clob, '<(C[0-9]+)>docDateTime</C[0-9]+>', 1, 1, 'i', 1);
  if v_col is null then
    return null;
  end if;
  v_val := regexp_substr(v_clob, '<rows>.*?<' || v_col || '>([^<]+)</' || v_col || '>', 1, 1, 'n', 1);
  v_val := substr(trim(v_val), 1, 10);
  -- fisierele au doua formate: DD.MM.YYYY si YYYY-MM-DD
  if regexp_like(v_val, '^[0-9]{4}-') then
    return to_date(v_val, 'YYYY-MM-DD');
  end if;
  return to_date(v_val, 'DD.MM.YYYY');
exception when others then
  return null;
end;

function get_nrdoc_vanz(p_loadid int, p_type varchar2, p_sysfid int, p_nrset int := 3) return int is
  v_nrdoc int;"""),
    # 3b. documentul se face pe data bonului
    ("""  v_nrdoc_xml := get_nrdoc_xml(v_blob);
  if v_nrdoc_xml is not null then
    v_nrdoc := v_nrdoc_xml;
  end if;""",
     """  v_nrdoc_xml := get_nrdoc_xml(v_blob);
  if v_nrdoc_xml is not null then
    v_nrdoc := v_nrdoc_xml;
  end if;
  -- F43: data documentului = data bonului (nu data incarcarii)
  v_date := nvl(get_docdate_xml(v_blob), v_date);"""),
    # 3c. numarul fiscal al bonului in NRMANUAL
    ("""  DISCOUNT,  PAYMENTTYPE,  DOCDATETIME,  PAYID, fiscaldocnumber, fiscalstatus, fiscalts FROM TMP_LOAD_MOBI;

  return v_nrdoc;""",
     """  DISCOUNT,  PAYMENTTYPE,  DOCDATETIME,  PAYID, fiscaldocnumber, fiscalstatus, fiscalts FROM TMP_LOAD_MOBI;

  -- F43: numarul fiscal al bonului in documentul UNA (pentru cautare si comparatia cu raportul Z)
  update tmdb_docs set nrmanual = (select substr(max(trim(fiscaldocnumber)), 1, 25) from tmp_load_mobi)
  where cod = v_nrdoc and nrmanual is null;

  return v_nrdoc;"""),
    # 2a. punctul de salvare
    ("""  if dbms_lob.getlength(v_blob) > 0 then
    -- transforma in clob""",
     """  -- F43: la eroare se revine aici, ca sa nu ramana document gol
  savepoint f43_act_scan;

  if dbms_lob.getlength(v_blob) > 0 then
    -- transforma in clob"""),
    # 2b. ROLLBACK la eroare
    ("""exception when others then
  un$process_log.log_exception(log_prc_id);

  v_err_code := sqlcode;
  v_err_text := ' sqlerrm = '||sqlerrm||chr(10)
      ||' erbacktrace = '||dbms_utility.format_error_backtrace;
""",
     """exception when others then
  un$process_log.log_exception(log_prc_id);

  v_err_code := sqlcode;
  v_err_text := ' sqlerrm = '||sqlerrm||chr(10)
      ||' erbacktrace = '||dbms_utility.format_error_backtrace;

  -- F43: documentul inceput, fisierul atasat si randurile se anuleaza
  begin
    rollback to savepoint f43_act_scan;
  exception when others then null;
  end;
  pkg_docs_util.clear_doc_context;
"""),
]

# ---- YIMC_DOCS_VINZ: conturile în antet (AGENTS.md §8), gfc_casa fără conturi scrise în cod + plata cu cardul ----
R_VINZ_SPEC = [
    ("""PROCEDURE ins_casa (vNrdoc NUMBER, p_secondary number := 0);""",
     """-- F43: Conturi (AGENTS.md §8). Valorile implicite ale bazei CLIENT; se redefinesc fara recompilare prin constanta datata
-- TMS_CONST, tip 'CONT_VINZ', ID = numele de mai jos (UN$FUNCTS.GET_CONST / SET_CONST), de ex. ID 'CARD' = 2421 de la o data.
cCont_Decontari CONSTANT NUMBER := 2215; -- 'DECONTARI': decontarile cu cumparatorii (Dt la venit si TVA, Ct la incasarea in casa)
cCont_Venit     CONSTANT NUMBER := 6115; -- 'VENIT':     venitul din vanzari (Ct)
cCont_TVA       CONSTANT NUMBER := 5342; -- 'TVA':       TVA de plata (Ct)
cCont_Casa      CONSTANT NUMBER := 2417; -- 'CASA':      casa magazinului (Dt la incasare; subcontul = GR1S al magazinului)
cCont_Card      CONSTANT NUMBER := 2451; -- 'CARD':      plata cu cardul, transferuri pe drum (Dt; Ct casa magazinului)
cAn_Dep_Casa    CONSTANT NUMBER := 1242; -- 'DEP_CASA':  subdiviziunea (analitica) pe contul de decontari
-- contul pentru ID la data documentului: constanta TMS_CONST daca exista, altfel valoarea implicita din antet
FUNCTION cont(p_id VARCHAR2, p_def NUMBER, p_data DATE := NULL) RETURN NUMBER;

PROCEDURE ins_casa (vNrdoc NUMBER, p_secondary number := 0);"""),
]

GFC_CASA_NEW = """FUNCTION cont(p_id VARCHAR2, p_def NUMBER, p_data DATE := NULL) RETURN NUMBER IS
  v VARCHAR2(100);
BEGIN
  v := Un$functs.get_const('CONT_VINZ', p_id, p_data, 0);
  RETURN NVL(TO_NUMBER(TRIM(v)), p_def);
EXCEPTION WHEN VALUE_ERROR OR INVALID_NUMBER THEN
  RETURN p_def;
END cont;
------------------------------------------------------------
-- F43: conturile vin din antet / TMS_CONST (AGENTS.md §8); functiile 1, 2, 3, 20 (registrul 1), 10, 30, 20 (registrul 2)
-- ca inainte; nou — functia 21: bonul platit cu cardul (UNARetail Offline, paymentType = Card).
PROCEDURE gfc_casa(vNrdoc NUMBER, p_gen_u boolean := true) IS
vNrset INT;
vNrCM_F INTEGER:=1;
vNrCM_U INTEGER:=2;
vSysfid number;
vData DATE := Abm_Util.data_by_nrdoc(vNrdoc);
kDec  VARCHAR2(10) := TO_CHAR(cont('DECONTARI', NVL(vCont_casa, cCont_Decontari), vData));
kVen  VARCHAR2(10) := TO_CHAR(cont('VENIT', cCont_Venit, vData));
kTVA  VARCHAR2(10) := TO_CHAR(cont('TVA', cCont_TVA, vData));
kCasa VARCHAR2(10) := TO_CHAR(cont('CASA', cCont_Casa, vData));
kCard VARCHAR2(10) := TO_CHAR(cont('CARD', cCont_Card, vData));
kDep  VARCHAR2(10) := TO_CHAR(cont('DEP_CASA', cAn_Dep_Casa, vData));
BEGIN
SELECT nrset INTO vNrset FROM TMDB_DOCS WHERE cod=vNrdoc;
SELECT sysfid INTO vSysfid FROM TMDB_DOCS WHERE cod=vNrdoc;
IF vNrset IN (1,3) THEN
  -- venitul
  Gfc_Util.gfc201 (vNrdoc, 1, vCod=>'d.rrowid'
  ,vDt=>kDec ,vDtsc=>'' ,vDtdep=>kDep ,vDtSC1=>'nvl(d.ctdep,m.dtsc)'
  ,vCt=>kVen ,vCt1=>'Un$functs.tva_cont1(d.ctsc)' ,vCtsc=>'d.ctsc' ,vCtDep=>'d.ctstrsc' ,vCtStrsc=>''
  ,vCtNrdoc=>'' ,vCtData=>'' ,vDtData=>'' ,vCant=>'d.cant' ,vSuma=>'nvl(d.suma,0)-nvl(d.sumavalct,0)' ,vWhere=>' '
  ,vDtNrCM=>vNrCM_F ,vCtNrCM=>vNrCM_F);
  -- TVA
  Gfc_Util.gfc201 (vNrdoc, 2, vCodfcdebaza=>'d.rrowid'
  ,vDt=>kDec ,vDtsc=>'' ,vDtdep=>kDep ,vDtSC1=>'nvl(d.ctdep,m.dtsc)'
  ,vCt=>kTVA ,vCt1=>'Un$functs.tva_cont1(d.ctsc)' ,vCtsc=>'' ,vCtDep=>'' ,vCtStrsc=>''
  ,vCtNrdoc=>'' ,vCtData=>'' ,vDtData=>'' ,vCant=>'' ,vSuma=>'nvl(d.sumavalct,0)' ,vWhere_before=>' ' ,vWhere=>''
  ,vDtNrCM=>vNrCM_F ,vCtNrCM=>vNrCM_F ,vTVACont1Recognition=>false);
  -- costul (contul de cost: Un$functs.GETCONT_VINZ7, redefinibil prin VMS_SYSS / parametrul MATER.ContTVR71)
  Gfc_Util.gfc201 (vNrdoc, 3
  ,vDt=>'Un$functs.GETCONT_VINZ7(d.ct)' ,vDt1=>'Un$functs.tva_cont1(d.ctsc)' ,vDtSC=>'d.ctsc' ,vDtdep=>'nvl(d.ctstrsc,m.dtsc)' ,vDtSC1=>''
  ,vCt=>'d.ct' ,vCtsc=>'d.ctsc' ,vCtDep=>'nvl(d.ctstrsc,m.dtsc)' ,vCtStrsc=>''
  ,vCtNrdoc=>'' ,vCtData=>'' ,vDtData=>'' ,vCant=>'d.cant' ,vSuma=>'nvl(d.suma,0)-nvl(d.sumavalct,0)' ,vWhere=>' '
  ,vDtNrCM=>vNrCM_F ,vCtNrCM=>vNrCM_F);
  -- incasarea in casa magazinului
  Gfc_Util.gfc201 (vNrdoc, 20
  ,vDt=>kCasa ,vDt1=>'(select gr1s from vms_univers u where u.cod = nvl(d.ctdep,m.dtsc))' ,vDtSC=>'' ,vDtdep=>'nvl(d.ctdep,m.dtsc)' ,vDtSC1=>''
  ,vCt=>kDec ,vCtsc=>'' ,vCtDep=>kDep ,vCtsc1=>'nvl(d.ctdep,m.dtsc)' ,vCtStrSC=>''
  ,vCant=>'d.cant' ,vSuma=>'d.suma' ,vWhere=>' '
  ,vDtNrCM=>vNrCM_F ,vCtNrCM=>vNrCM_F);
  -- F43: bonul platit cu cardul: banii trec din casa magazinului in transferuri pe drum (ca inregistrarile manuale de pana la 30.09.2026)
  Gfc_Util.gfc201 (vNrdoc, 21
  ,vDt=>kCard ,vDt1=>'0' ,vDtSC=>'' ,vDtdep=>'' ,vDtSC1=>''
  ,vCt=>kCasa ,vCt1=>'(select gr1s from vms_univers u where u.cod = nvl(d.ctdep,m.dtsc))' ,vCtsc=>'' ,vCtDep=>'nvl(d.ctdep,m.dtsc)' ,vCtsc1=>'' ,vCtStrSC=>''
  ,vCant=>'' ,vSuma=>'d.suma'
  ,vWhere=>' and exists (select 1 from tmp_uamobi_history h where h.code = d.nrdoc and h.paymenttype = ''Card'')'
  ,vDtNrCM=>vNrCM_F ,vCtNrCM=>vNrCM_F);
END IF;

IF vNrset IN (2,3) THEN
  Gfc_Util.gfc201 (vNrdoc, 10
  ,vDt=>kDec ,vDtsc=>'' ,vDtdep=>kDep ,vDtSC1=>'nvl(d.ctdep,m.dtsc)'
  ,vCt=>kVen ,vCtsc=>'d.ctsc' ,vCtDep=>'d.ctstrsc' ,vCtStrSC=>''
  ,vCant=>'d.cant' ,vSuma=>'nvl(d.suma,0)' ,vWhere=>'' ,vWhere_before=>' '
  ,vDtNrCM=>vNrCM_U ,vCtNrCM=>vNrCM_U);
  -- costul
  Gfc_Util.gfc201 (vNrdoc, 30
  ,vDt=>'Un$functs.GETCONT_VINZ7(d.ct)' ,vDtSC=>'d.ctsc' ,vDtdep=>'d.ctstrsc' ,vDtSC1=>''
  ,vCt=>'d.ct' ,vCtsc=>'d.ctsc' ,vCtDep=>'d.ctstrsc' ,vCtStrSC=>''
  ,vCant=>'d.cant' ,vSuma=>'nvl(d.suma,0)' ,vWhere=>' '
  ,vDtNrCM=>vNrCM_U ,vCtNrCM=>vNrCM_U);
  Gfc_Util.gfc201 (vNrdoc, 20
  ,vDt=>kCasa ,vDt1=>'(select gr1s from vms_univers u where u.cod = nvl(d.ctdep,m.dtsc))' ,vDtSC=>'' ,vDtdep=>'m.dtsc' ,vDtSC1=>'nvl(d.ctdep,m.dtsc)'
  ,vCt=>kDec ,vCtsc=>'' ,vCtDep=>kDep ,vCtsc1=>'nvl(d.ctdep,m.dtsc)' ,vCtStrSC=>''
  ,vCant=>'d.cant' ,vSuma=>'d.suma' ,vWhere=>' '
  ,vDtNrCM=>vNrCM_U ,vCtNrCM=>vNrCM_U);
END IF;
END gfc_casa;"""


# după schimbarea specificației YIMC_DOCS_VINZ corpurile dependente devin INVALID — se recompilează (și la aplicare, și la anulare)
RECOMPILE = """BEGIN
  EXECUTE IMMEDIATE 'ALTER PACKAGE yimc_docs_vinz COMPILE BODY';
  EXECUTE IMMEDIATE 'ALTER PACKAGE pkg_uamobioffline COMPILE BODY';
END;
"""


def patch_gfc_casa(text):
    """Înlocuiește procedura gfc_casa întreagă (de la antet până la END gfc_casa;) cu GFC_CASA_NEW."""
    a = text.find('PROCEDURE gfc_casa(vNrdoc NUMBER, p_gen_u boolean := true) IS')
    b = text.find('END gfc_casa;')
    if a < 0 or b < 0 or text.count('END gfc_casa;') != 1:
        sys.exit('YIMC_DOCS_VINZ: procedura gfc_casa nu s-a găsit univoc')
    return text[:a] + GFC_CASA_NEW + text[b + len('END gfc_casa;'):]


R_VINZ_OLD = [
    ("""    ,vDtNrCM=>vNrCM_F
    ,vCtNrCM=>vNrCM_F
  --  ,vGroupBy=>'nvl(d.ctdep,m.dtsc)'
    );
 end if; """,
     """    ,vDtNrCM=>vNrCM_F
    ,vCtNrCM=>vNrCM_F
  --  ,vGroupBy=>'nvl(d.ctdep,m.dtsc)'
    );
    -- F43: bonul platit cu cardul (UNARetail Offline, paymentType = Card): banii trec din casa magazinului in transferuri pe drum
    Gfc_Util.gfc201 (vNrdoc, 21
    ,vDt=>'2451'
    ,vDt1=>'0'
    ,vDtSC=>''
    ,vDtdep=>''
    ,vDtSC1=>''
    ,vCt=>'2417'
    ,vCt1=>'(select gr1s from vms_univers u where u.cod = nvl(d.ctdep,m.dtsc))'
    ,vCtsc=>''
    ,vCtDep=>'nvl(d.ctdep,m.dtsc)'
    ,vCtsc1=>''
    ,vCtStrSC=>''
    ,vCant=>''
    ,vSuma=>'d.suma'
    ,vWhere=>' and exists (select 1 from tmp_uamobi_history h where h.code = d.nrdoc and h.paymenttype = ''Card'')'
    ,vDtNrCM=>vNrCM_F
    ,vCtNrCM=>vNrCM_F
    );
 end if; """),
]


# ---- UN$FUNCTS (corpul, C44): conturile CLIENT în locul celor din MODEL ----
# La mutarea modulului de salarii (13.11.2026) UN$FUNCTS a venit din MODEL cu conturi scrise în cod după planul MODEL:
# costul vânzării 7118 (în CLIENT: 7141 pentru 211x–213x, parametrul MODMATER_ContTVR71 = 7112 pentru 217x) și venitul 6115 (în CLIENT 6121).
# Cu 7118 vânzările din magazine nu se mai înregistrează (contul nu există în planul CLIENT). Restul schimbărilor MODEL rămân.
R_FUNCTS = [
    (""" IF inCont>=2110 AND incont<=2139 AND incont <> 2132 THEN
   RETURN 7118; --7141;""",
     """ IF inCont>=2110 AND incont<=2139 AND incont <> 2132 THEN
   RETURN 7141; -- C44: contul CLIENT (MODEL: 7118)"""),
    (""" ELSIF incont>=2170 AND incont<=2179 THEN
   RETURN 7118; --Un$userparams.iniparam_MODMATER_ContTVR71;""",
     """ ELSIF incont>=2170 AND incont<=2179 THEN
   RETURN Un$userparams.iniparam_MODMATER_ContTVR71; -- C44: parametrul CLIENT (MODEL: 7118)"""),
    (""" IF inCont>=2110 AND incont<=2139 THEN
   RETURN 6115;--6121;""",
     """ IF inCont>=2110 AND incont<=2139 THEN
   RETURN 6121; -- C44: contul CLIENT (MODEL: 6115)"""),
]


def export_c45():
    """Jurnalul «04.Касса» (J_FS_CASA): filtrul tipurilor de documente din producție (schimbat acolo la 07.12.2026, cu «Выручка касс» 1210)."""
    import conn
    import core
    import hdb
    cfg = conn.load()
    tgt = conn.Env('CLIENT@test', cfg)
    p = hdb.prod().cursor()
    p.execute("select key, svalue from a$adp where obj_id = (select obj_id from a$adm where section = 'J_FS_CASA' and obj_type = 2 and date_final is null) "
              "and key in ('DOCTYPESFILTER', 'SQLFILTER')")
    new = dict(p.fetchall())
    c = tgt.cur()
    c.execute("select key, svalue from a$adp where obj_id = (select obj_id from a$adm where section = 'J_FS_CASA' and obj_type = 2 and date_final is null) "
              "and key in ('DOCTYPESFILTER', 'SQLFILTER')")
    old = dict(c.fetchall())

    def lit(v):
        return 'NULL' if v is None else "'" + v.replace("'", "''") + "'"

    def sql(vals):
        return ("DECLARE\n  o NUMBER;\nBEGIN\n  SELECT obj_id INTO o FROM a$adm WHERE section = 'J_FS_CASA' AND obj_type = 2 AND date_final IS NULL;\n"
                + ''.join("  UPDATE a$adp SET svalue = %s WHERE obj_id = o AND key = '%s';\n" % (lit(vals.get(k)), k) for k in ('DOCTYPESFILTER', 'SQLFILTER'))
                + "  UPDATE a$adm SET modified = SYSDATE WHERE obj_id = o;\nEND;\n")
    core.export_package(tgt, {
        'id': 'CLIENT-2026.12-C45', 'kind': 'fix', 'status': 'lege', 'effective': '2026-12-07',
        'title': {'ro': 'Jurnalul «04.Касса»: filtrul tipurilor de documente ca în producție (cu «Выручка касс» 1210)',
                  'ru': 'Журнал «04.Касса»: фильтр типов документов как в рабочей базе (с «Выручка касс» 1210)',
                  'en': 'Journal «04.Касса»: document type filter as in production (with «Выручка касс» 1210)'},
        'legal': {'ro': 'Sincronizare cu producția, 07.12.2026', 'ru': 'Синхронизация с рабочей базой, 07.12.2026', 'en': 'Sync with production, 07.12.2026'},
        'sql': [{'name': '01_j_fs_casa', 'title': 'J_FS_CASA: DOCTYPESFILTER, SQLFILTER', 'text': sql(new), 'undo_text': sql(old)}],
        'note': {'ro': '# Jurnalul «04.Касса»\n\nÎn producție filtrul a fost schimbat la 07.12.2026 (documentele «Выручка касс» 1210 se văd în jurnalul casei). '
                       'Pe copie filtrul era gol, iar documentele 1210 nu se vedeau în niciun jurnal.\n',
                 'ru': '# Журнал «04.Касса»\n\nВ рабочей базе фильтр изменён 07.12.2026 (документы «Выручка касс» 1210 видны в журнале кассы). '
                       'На копии фильтр был пуст, и документы 1210 не было видно ни в одном журнале.\n',
                 'en': '# Journal «04.Касса»\n\nIn production the filter was changed on 07.12.2026 (documents «Выручка касс» 1210 are shown in the cash journal). '
                       'On the copy the filter was empty and documents 1210 were not shown in any journal.\n'}},
        cfg['packages_dir'], None)


def export_c44():
    import conn
    import core
    cfg = conn.load()
    tgt = conn.Env('CLIENT@test', cfg)
    f = body(tgt.cur(), 'UN$FUNCTS')
    if 'C44' in f:
        sys.exit('UN$FUNCTS conține deja C44')
    core.export_package(tgt, {
        'id': 'CLIENT-2026.12-C44', 'kind': 'fix', 'status': 'lege', 'effective': '2026-12-07',
        'title': {'ro': 'UN$FUNCTS: conturile CLIENT pentru costul și venitul vânzărilor (corecția mutării din MODEL)',
                  'ru': 'UN$FUNCTS: счета CLIENT для себестоимости и выручки продаж (исправление переноса из MODEL)',
                  'en': 'UN$FUNCTS: CLIENT accounts for cost of sales and sales revenue (fix of the MODEL transfer)'},
        'legal': {'ro': 'Corecție tehnică, 07.12.2026', 'ru': 'Техническое исправление, 07.12.2026', 'en': 'Technical fix, 07.12.2026'},
        'sql': [{'name': '01_un_functs', 'title': 'UN$FUNCTS.GETCONT_VINZ7 / GETCONT_VINZ6: conturile CLIENT',
                 'text': ddl(patch(f, R_FUNCTS, 'UN$FUNCTS')), 'undo_text': ddl(f)}],
        'note': {'ro': '# UN$FUNCTS\n\nLa mutarea modulului de salarii pachetul comun UN$FUNCTS a venit din MODEL cu conturile MODEL scrise în cod '
                       '(7118, 6115). Se readuc conturile CLIENT: 7141, parametrul MODMATER_ContTVR71 (7112), 6121. Fără corecție vânzările din '
                       'magazine nu se înregistrau pe copia de test.\n',
                 'ru': '# UN$FUNCTS\n\nПри переносе модуля зарплаты общий пакет UN$FUNCTS пришёл из MODEL с зашитыми счетами MODEL '
                       '(7118, 6115). Возвращены счета CLIENT: 7141, параметр MODMATER_ContTVR71 (7112), 6121. Без исправления продажи магазинов '
                       'на тестовой копии не проводились.\n',
                 'en': '# UN$FUNCTS\n\nWhen the payroll module was moved, the common package UN$FUNCTS came from MODEL with MODEL accounts '
                       'hard-coded (7118, 6115). CLIENT accounts restored: 7141, parameter MODMATER_ContTVR71 (7112), 6121. Without the fix shop '
                       'sales could not be posted on the test copy.\n'}},
        cfg['packages_dir'], None)


def body(cur, name):
    cur.execute("select text from user_source where name = :n and type = 'PACKAGE BODY' order by line", n=name)
    return ''.join(r[0] for r in cur.fetchall())


def patch(text, repl, name):
    for old, new in repl:
        n = text.count(old)
        if n != 1:
            sys.exit('%s: textul de înlocuit apare de %d ori: %s' % (name, n, old[:70]))
        text = text.replace(old, new)
    return text


def ddl(text):
    return 'CREATE OR REPLACE ' + text.rstrip().rstrip('/') + '\n'


def export():
    import conn
    import core
    cfg = conn.load()
    tgt = conn.Env('CLIENT@test', cfg)
    c = tgt.cur()
    mobi, vinz = body(c, 'PKG_UAMOBIOFFLINE'), body(c, 'YIMC_DOCS_VINZ')
    c.execute("select text from user_source where name = 'YIMC_DOCS_VINZ' and type = 'PACKAGE' order by line")
    vspec = ''.join(r[0] for r in c.fetchall())
    if 'F43' in mobi or 'F43' in vinz or 'F43' in vspec:
        sys.exit('sursele conțin deja F43')
    core.export_package(tgt, {
        'id': 'CLIENT-2026.12-F43', 'kind': 'functional', 'status': 'lege', 'effective': '2026-12-07',
        'title': {'ro': 'Vânzările magazinelor din UNARetail Offline: bonurile cu cod de bare dublu, fără documente goale, data și numărul bonului, plata cu cardul',
                  'ru': 'Продажи магазинов из UNARetail Offline: чеки с дублем штрихкода, без пустых документов, дата и номер чека, оплата картой',
                  'en': 'Shop sales from UNARetail Offline: receipts with duplicate barcodes, no empty documents, receipt date and number, card payments'},
        'legal': {'ro': 'Cererea clientului (<MAGAZIN>, raportul v2) și hotărârea proprietarului din 07.12.2026',
                  'ru': 'Обращение клиента (<MAGAZIN>, отчёт v2) и решение владельца от 07.12.2026',
                  'en': 'Client request (<MAGAZIN>, report v2) and owner decision of 07.12.2026'},
        'sql': [{'name': '01_pkg_uamobioffline', 'title': 'PKG_UAMOBIOFFLINE: articolul univoc, ROLLBACK la eroare, data și numărul bonului',
                 'text': ddl(patch(mobi, R_MOBI, 'PKG_UAMOBIOFFLINE')), 'undo_text': ddl(mobi)},
                {'name': '02_yimc_docs_vinz_spec', 'title': 'YIMC_DOCS_VINZ (specificația): blocul «Conturi» și funcția cont (TMS_CONST CONT_VINZ)',
                 'text': ddl(patch(vspec, R_VINZ_SPEC, 'YIMC_DOCS_VINZ spec')), 'undo_text': ddl(vspec)},
                {'name': '03_yimc_docs_vinz', 'title': 'YIMC_DOCS_VINZ.gfc_casa: conturile din antet / TMS_CONST, plata cu cardul Dt 2451 Ct 2417.x',
                 'text': ddl(patch_gfc_casa(vinz)), 'undo_text': ddl(vinz)},
                {'name': '04_recompilare', 'title': 'recompilarea corpurilor care depind de specificația YIMC_DOCS_VINZ',
                 'text': RECOMPILE, 'undo_text': RECOMPILE}],
        'note': {'ro': '# Vânzările din UNARetail Offline\n\n- codul de bare comun pentru două articole nu mai oprește bonul (se alege articolul nearhivat cu codul cel mai mic, '
                       'avertisment în jurnal);\n- la eroare nu mai rămâne document gol;\n- data documentului = data bonului, NRMANUAL = numărul fiscal;\n'
                       '- bonul plătit cu cardul: Dt 2451 Ct 2417.<magazin> (registrul 1). MultiPay rămâne numerar (fișierul nu are împărțirea).\n'
                       '- conturile gfc_casa sunt în antetul YIMC_DOCS_VINZ (DECONTARI 2215, VENIT 6115, TVA 5342, CASA 2417, CARD 2451, DEP_CASA 1242) și se redefinesc '
                       'prin TMS_CONST, tipul CONT_VINZ (AGENTS.md §8).\n',
                 'ru': '# Продажи из UNARetail Offline\n\n- общий штрихкод у двух товаров больше не роняет чек (берётся неархивный товар с меньшим кодом, '
                       'предупреждение в журнале);\n- при ошибке не остаётся пустой документ;\n- дата документа = дата чека, NRMANUAL = фискальный номер;\n'
                       '- чек, оплаченный картой: Дт 2451 Кт 2417.<магазин> (регистр 1). MultiPay остаётся наличными (в файле нет разбивки).\n'
                       '- счета gfc_casa вынесены в шапку YIMC_DOCS_VINZ (DECONTARI 2215, VENIT 6115, TVA 5342, CASA 2417, CARD 2451, DEP_CASA 1242) и '
                       'переопределяются через TMS_CONST, тип CONT_VINZ (AGENTS.md §8).\n',
                 'en': '# Sales from UNARetail Offline\n\n- a barcode shared by two articles no longer fails the receipt (the non-archived article with the lowest code is taken, '
                       'warning in the log);\n- no empty document is left on error;\n- document date = receipt date, NRMANUAL = fiscal number;\n'
                       '- card receipt: Dt 2451 Ct 2417.<shop> (ledger 1). MultiPay stays cash (the file has no split).\n'
                       '- gfc_casa accounts are in the YIMC_DOCS_VINZ header (DECONTARI 2215, VENIT 6115, TVA 5342, CASA 2417, CARD 2451, DEP_CASA 1242), '
                       'overridable via TMS_CONST type CONT_VINZ (AGENTS.md §8).\n'}},
        cfg['packages_dir'], None)


def dup():
    import hdb
    c = hdb.prod().cursor()
    c.execute("select trim(strih1_codproducer), count(distinct cod), listagg(cod || ' ' || denumirea, ' | ') within group (order by cod) "
              "from vms_univ_mpt where trim(strih1_codproducer) is not null group by trim(strih1_codproducer) having count(distinct cod) > 1 order by 1")
    rows = c.fetchall()
    print('coduri de bare duble:', len(rows))
    for r in rows:
        print('  ', r[0], r[1], r[2][:150])


if __name__ == '__main__':
    a = sys.argv[1:]
    if a == ['export', 'F43']:
        export()
    elif a == ['export', 'C45']:
        export_c45()
    elif a == ['export', 'C44']:
        export_c44()
    elif a == ['dup']:
        dup()
    else:
        sys.exit(__doc__)




