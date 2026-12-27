"""Cursurile oficiale BNM în CLIENT (copia de test): pachetul VALUTALOADER, acțiunile formei «Cursuri valutare» și lucrarea zilnică.

De ce nu mergea: acțiunea încorporată «Получить курсы Нацбанка» (A$ADM 3, fără SQL) nu face nimic și nu dă eroare; pachetul VALUTALOADER,
prin care MODEL încarcă cursurile, în CLIENT nu exista; cursurile se scriau de mână, numai în zilele folosite.
Față de MODEL: seturile CLIENT 0, 1, 3; codul valutei din VMS_SYSS (RUR, nu RUB); cursul se împarte la Nominal; se adaugă numai
cursurile care lipsesc — un curs scris de mână nu se schimbă și nu se șterge (triggerul YTPZ_TXCURS_USERS lasă asta numai administratorilor).

    python upd_curs.py export F42
    python upd_curs.py backfill 2026-01-01 2026-11-24     # zilele fără curs, seturile 0, 1, 3
    python upd_curs.py check 2026-01-01                   # comparația cu MODEL@prod (numai citire)
"""
import os as _kos, sys as _ksys  # noqa: E401
_ksys.path.insert(0, _kos.path.dirname(_kos.path.abspath(__file__)))
import kitcfg  # noqa: E402,F401
import datetime
import sys

sys.path.append(kitcfg.P('project_root', r'Client\scripts'))
sys.path.insert(0, kitcfg.P('project_root', r'una_upd'))      # întâi una_upd: în Client\scripts există alt ddl.py
sys.stdout.reconfigure(encoding='utf-8', errors='replace')

SPEC = """CREATE OR REPLACE PACKAGE valutaloader IS
-- Cursurile oficiale BNM (TXCURS). Se adauga numai cursurile care lipsesc; cele existente nu se schimba.
  -- XML-ul oficial BNM
  FUNCTION getdataformnet(url VARCHAR2) RETURN CLOB;
  -- o zi, un set
  PROCEDURE load(vdata DATE := TRUNC(SYSDATE), nrset NUMBER := 0);
  -- o perioada, un set
  PROCEDURE loading_period(d1 DATE, d2 DATE, nrset NUMBER := 0);
  -- o zi, toate seturile CLIENT (0, 1, 3), dintr-o singura cerere
  PROCEDURE load_official(vdata DATE);
  -- o perioada, toate seturile CLIENT
  PROCEDURE load_official_period(d1 DATE, d2 DATE);
  -- lucrarea zilnica: ziua de azi dupa ora Chisinaului
  PROCEDURE load_daily;
END valutaloader;"""

BODY = """CREATE OR REPLACE PACKAGE BODY valutaloader IS

  FUNCTION getdataformnet(url VARCHAR2) RETURN CLOB IS
    req  utl_http.req;
    resp utl_http.resp;
    buf  VARCHAR2(32767);
    clb  CLOB;
    deschis BOOLEAN := FALSE;
  BEGIN
    utl_http.set_transfer_timeout(30);
    req := utl_http.begin_request(url);
    utl_http.set_header(req, 'User-Agent', 'UNA');
    resp := utl_http.get_response(req);
    deschis := TRUE;
    IF resp.status_code <> 200 THEN
      raise_application_error(-20951, 'BNM: raspuns HTTP ' || resp.status_code);
    END IF;
    dbms_lob.createtemporary(clb, TRUE);
    BEGIN
      LOOP
        utl_http.read_text(resp, buf, 8000);
        dbms_lob.writeappend(clb, LENGTH(buf), buf);
      END LOOP;
    EXCEPTION WHEN utl_http.end_of_body THEN NULL;
    END;
    utl_http.end_response(resp);
    RETURN clb;
  EXCEPTION WHEN OTHERS THEN
    IF deschis THEN
      BEGIN utl_http.end_response(resp); EXCEPTION WHEN OTHERS THEN NULL; END;
    END IF;
    RAISE;
  END getdataformnet;

  FUNCTION fetch_xml(vdata DATE) RETURN XMLTYPE IS
    x XMLTYPE;
  BEGIN
    x := XMLTYPE(getdataformnet('http://www.bnm.md/ro/official_exchange_rates?get_xml=1' || CHR(38) || 'date=' || TO_CHAR(vdata, 'dd.mm.yyyy')));
    IF x.existsnode('/ValCurs/Valute') = 0 THEN
      raise_application_error(-20952, 'BNM: nu sunt cursuri pentru ' || TO_CHAR(vdata, 'dd.mm.yyyy'));
    END IF;
    -- raspunsul pentru alta zi nu se pune pe data ceruta
    IF x.extract('/ValCurs/@Date').getstringval <> TO_CHAR(vdata, 'dd.mm.yyyy') THEN
      raise_application_error(-20953, 'BNM: raspuns pentru ' || x.extract('/ValCurs/@Date').getstringval || ', cerut ' || TO_CHAR(vdata, 'dd.mm.yyyy'));
    END IF;
    RETURN x;
  END fetch_xml;

  PROCEDURE store(x XMLTYPE, vdata DATE, pset NUMBER) IS
    n INTEGER := 0;
  BEGIN
    FOR r IN (SELECT s.um, TO_NUMBER(v.val, '9999999990D999999', q'[NLS_NUMERIC_CHARACTERS='. ']') / NVL(NULLIF(v.nominal, 0), 1) curs
                FROM XMLTABLE('/ValCurs/Valute' PASSING x
                       COLUMNS numcode NUMBER PATH 'NumCode', nominal NUMBER PATH 'Nominal', val VARCHAR2(30) PATH 'Value') v
                JOIN vms_syss s ON s.tip = 'S' AND s.cod = 3 AND s.cod1 = v.numcode AND s.cod1 > 0)
    LOOP
      n := n + 1;
      BEGIN
        INSERT INTO txcurs (butype, nrset, data, valuta, curs)
        SELECT ' ', pset, vdata, r.um, r.curs FROM dual
         WHERE NOT EXISTS (SELECT 1 FROM txcurs t WHERE t.butype = ' ' AND t.nrset = pset AND t.data = vdata AND t.valuta = r.um);
      EXCEPTION WHEN dup_val_on_index THEN NULL;
      END;
    END LOOP;
    IF n = 0 THEN
      raise_application_error(-20954, 'BNM: nici o valuta din clasificator nu a fost gasita pentru ' || TO_CHAR(vdata, 'dd.mm.yyyy'));
    END IF;
  END store;

  PROCEDURE load(vdata DATE := TRUNC(SYSDATE), nrset NUMBER := 0) IS
    d DATE := TRUNC(vdata);
  BEGIN
    store(fetch_xml(d), d, NVL(nrset, 0));
  END load;

  PROCEDURE loading_period(d1 DATE, d2 DATE, nrset NUMBER := 0) IS
  BEGIN
    FOR i IN 0 .. TRUNC(d2) - TRUNC(d1) LOOP
      load(TRUNC(d1) + i, nrset);
    END LOOP;
  END loading_period;

  PROCEDURE load_official(vdata DATE) IS
    d DATE := TRUNC(vdata);
    x XMLTYPE := fetch_xml(d);
  BEGIN
    store(x, d, 0);
    store(x, d, 1);
    store(x, d, 3);
  END load_official;

  PROCEDURE load_official_period(d1 DATE, d2 DATE) IS
  BEGIN
    IF d1 IS NULL OR d2 IS NULL OR TRUNC(d2) < TRUNC(d1) THEN
      raise_application_error(-20955, 'Perioada nu este corecta');
    END IF;
    FOR i IN 0 .. TRUNC(d2) - TRUNC(d1) LOOP
      load_official(TRUNC(d1) + i);
    END LOOP;
  END load_official_period;

  PROCEDURE load_daily IS
  BEGIN
    load_official(TRUNC(CAST(SYSTIMESTAMP AT TIME ZONE 'Europe/Chisinau' AS DATE)));
    COMMIT;
  END load_daily;

END valutaloader;"""

CFG = """DECLARE
  v_f NUMBER;
  PROCEDURE prop(o NUMBER, k VARCHAR2, n VARCHAR2, t VARCHAR2, sv VARCHAR2 DEFAULT NULL, iv NUMBER DEFAULT NULL, bv VARCHAR2 DEFAULT NULL,
                 v0 VARCHAR2 DEFAULT NULL, v1 VARCHAR2 DEFAULT NULL, v2 VARCHAR2 DEFAULT NULL) IS
  BEGIN
    UPDATE a$adp SET vtype = t, svalue = sv, ivalue = iv, bvalue = bv, value0 = v0, value1 = v1, value2 = v2 WHERE obj_id = o AND key = k;
    IF SQL%ROWCOUNT = 0 THEN
      INSERT INTO a$adp (obj_id, key, name, gr, vtype, svalue, ivalue, bvalue, value0, value1, value2) VALUES (o, k, n, 'Общая', t, sv, iv, bv, v0, v1, v2);
    END IF;
  END;
  PROCEDURE act(p_id NUMBER, p_sec VARCHAR2, p_ro VARCHAR2, p_ru VARCHAR2, p_sql VARCHAR2) IS
    o NUMBER;
  BEGIN
    SELECT MAX(obj_id) INTO o FROM a$adm WHERE parent_id = v_f AND section = p_sec;
    IF o IS NULL THEN
      SELECT a$adm$sq.nextval INTO o FROM dual;
      INSERT INTO a$adm (obj_id, obj_type, obj_subtype, parent_id, name0, name1, name2, section, nrord)
      VALUES (o, 4, 2, v_f, p_ro, p_ro, p_ru, p_sec, o);
    ELSE
      UPDATE a$adm SET date_final = NULL WHERE obj_id = o;
    END IF;
    prop(o, 'ID', 'ID', 'I', iv => p_id);
    prop(o, 'CAPTION', 'Caption', 'C', v0 => p_ro, v1 => p_ro, v2 => p_ru);
    prop(o, 'VISIBLE', 'Visible', 'B', bv => '1');
    prop(o, 'REFRESHNEED', 'RefreshNeed', 'B', bv => '1');
    prop(o, 'ACTIONTYPE', 'ActionType', 'S', sv => '1');
    prop(o, 'STANDARD', 'Standard', 'B', bv => '0');
    prop(o, 'SQL1', 'SQL1', 'M', sv => p_sql);
  END;
BEGIN
  SELECT obj_id INTO v_f FROM a$adm WHERE section = 'CURS' AND obj_type = 4 AND obj_subtype = 0 AND date_final IS NULL;
  act(2, '0:1:FORM_8000_REGCURS_NBM', 'Incarca cursurile BNM la data', 'Загрузить курсы НБМ на дату',
      'begin' || CHR(10) || ' valutaloader.load_official(:source);' || CHR(10) || 'end;' || CHR(10) ||
      '/*' || CHR(10) || '.text.source=Indicati data' || CHR(10) || '.type.source=DATEX' || CHR(10) || '*/' || CHR(10));
  act(3, '0:2:FORM_8000_REGCURS_NBM', 'Incarca cursurile BNM pe perioada', 'Загрузить курсы НБМ за период',
      'begin' || CHR(10) || ' valutaloader.load_official_period(:source,:source1);' || CHR(10) || 'end;' || CHR(10) ||
      '/*' || CHR(10) || '.text.source=Indicati prima data' || CHR(10) || '.type.source=DATEX' || CHR(10) ||
      '.text.source1=Indicati a doua data' || CHR(10) || '.type.source1=DATEX' || CHR(10) || '*/' || CHR(10));
  -- actiunea incorporata (fara SQL) nu face nimic: se ascunde
  UPDATE a$adp SET bvalue = '0' WHERE key = 'VISIBLE' AND obj_id IN (SELECT obj_id FROM a$adm WHERE parent_id = v_f AND section = '0:0:FORM_8000_REGCURS_NBM');
END;"""

CFG_UNDO = """BEGIN
  UPDATE a$adp SET bvalue = '0' WHERE key = 'VISIBLE' AND obj_id IN (SELECT obj_id FROM a$adm WHERE section IN ('0:1:FORM_8000_REGCURS_NBM', '0:2:FORM_8000_REGCURS_NBM'));
  UPDATE a$adm SET date_final = TRUNC(SYSDATE) - 1 WHERE section IN ('0:1:FORM_8000_REGCURS_NBM', '0:2:FORM_8000_REGCURS_NBM');
  UPDATE a$adp SET bvalue = '1' WHERE key = 'VISIBLE' AND obj_id IN (SELECT obj_id FROM a$adm WHERE section = '0:0:FORM_8000_REGCURS_NBM');
END;"""

JOB = """DECLARE
  n INTEGER;
BEGIN
  SELECT COUNT(*) INTO n FROM user_scheduler_jobs WHERE job_name = 'VALUTALOADER_DAILY';
  IF n = 0 THEN
    dbms_scheduler.create_job(job_name => 'VALUTALOADER_DAILY', job_type => 'STORED_PROCEDURE', job_action => 'CLIENT.VALUTALOADER.LOAD_DAILY',
      start_date => SYSTIMESTAMP AT TIME ZONE 'Europe/Chisinau', repeat_interval => 'FREQ=DAILY;BYHOUR=0,7;BYMINUTE=10;BYSECOND=0',
      enabled => FALSE, comments => 'Cursurile BNM ale zilei (seturile 0, 1, 3)');
  END IF;
  dbms_scheduler.enable('VALUTALOADER_DAILY');
END;"""
JOB_UNDO = """BEGIN
  dbms_scheduler.disable('VALUTALOADER_DAILY', TRUE);
END;"""


def export():
    import conn
    import core
    cfg = conn.load()
    tgt = conn.Env('CLIENT@test', cfg)
    core.export_package(tgt, {
        'id': 'CLIENT-2026.11-F42', 'kind': 'functional', 'status': 'lege', 'effective': '2026-11-24',
        'title': {'ro': 'Cursurile oficiale BNM: încărcarea din forma «Cursuri valutare» și lucrarea zilnică (pachetul VALUTALOADER)',
                  'ru': 'Официальные курсы НБМ: загрузка из формы «Валютные курсы» и ежедневное задание (пакет VALUTALOADER)',
                  'en': 'Official NBM exchange rates: loading from the «Exchange rates» form and the daily job (package VALUTALOADER)'},
        'legal': {'ro': 'Hotărârea proprietarului din 24.11.2026', 'ru': 'Решение владельца от 24.11.2026', 'en': 'Owner decision of 24.11.2026'},
        'sql': [{'name': '01_valutaloader_spec', 'title': 'pachetul VALUTALOADER (specificația)', 'text': SPEC},
                {'name': '02_valutaloader_body', 'title': 'pachetul VALUTALOADER (corpul)', 'text': BODY},
                {'name': '03_actiuni', 'title': 'acțiunile formei CURS; acțiunea veche se ascunde', 'text': CFG, 'undo_text': CFG_UNDO},
                {'name': '04_lucrare', 'title': 'lucrarea zilnică VALUTALOADER_DAILY', 'text': JOB, 'undo_text': JOB_UNDO}],
        'note': {'ro': '# Cursurile BNM\n\nÎn forma «Cursuri valutare» acțiunea veche «Получить курсы Нацбанка» nu făcea nimic. Se adaugă «Incarca cursurile BNM la data» și '
                       '«Incarca cursurile BNM pe perioada» (seturile 0, 1, 3) și lucrarea zilnică la 00:10 și 07:10. Se adaugă numai cursurile care lipsesc; '
                       'un curs scris de mână nu se schimbă. Model: MODEL.VALUTALOADER.\n',
                 'ru': '# Курсы НБМ\n\nВ форме «Валютные курсы» старое действие «Получить курсы Нацбанка» ничего не делало. Добавлены «Загрузить курсы НБМ на дату» и '
                       '«Загрузить курсы НБМ за период» (наборы 0, 1, 3) и ежедневное задание в 00:10 и 07:10. Добавляются только недостающие курсы; '
                       'введённый вручную курс не меняется. Образец: MODEL.VALUTALOADER.\n',
                 'en': '# NBM rates\n\nIn the «Exchange rates» form the old action «Получить курсы Нацбанка» did nothing. Added: loading for a date and for a period '
                       '(sets 0, 1, 3) and a daily job at 00:10 and 07:10. Only missing rates are added; a manually entered rate is not changed. '
                       'Model: MODEL.VALUTALOADER.\n'}},
        cfg['packages_dir'], None)


def backfill(d1, d2):
    import hdb
    con = hdb.dev()
    c = con.cursor()
    d, end, ok, bad = datetime.date.fromisoformat(d1), datetime.date.fromisoformat(d2), 0, []
    while d <= end:
        x = datetime.datetime(d.year, d.month, d.day)
        c.execute("select count(*) from txcurs where butype = ' ' and data = :d and nrset in (0, 1, 3) and valuta in ('USD', 'EUR', 'RUR', 'UAH')", d=x)
        if c.fetchone()[0] < 12:
            try:
                c.callproc('valutaloader.load_official', [x])
                con.commit()
                ok += 1
            except Exception as e:
                con.rollback()
                bad.append((str(d), str(e).split('\n')[0]))
        d += datetime.timedelta(1)
    print('zile încărcate: %d; eșuate: %d' % (ok, len(bad)))
    for b in bad[:10]:
        print('  ', b)


def check(d1):
    import hdb
    q = "select nrset, to_char(data, 'YYYY-MM-DD'), decode(valuta, 'RUB', 'RUR', valuta), curs from %s where butype = ' ' and data >= to_date(:d, 'YYYY-MM-DD') and nrset in (%s)"
    p, v = hdb.prod().cursor(), hdb.dev().cursor()
    p.execute(q % ('model.txcurs', '2'), d=d1)
    hel = {(r[1], r[2]): r[3] for r in p.fetchall()}
    v.execute(q % ('txcurs', '0, 1, 3'), d=d1)
    n, dif, nohel, per = 0, [], [], {}
    for s, d, val, curs in v.fetchall():
        per[(s, val)] = per.get((s, val), 0) + 1
        if (d, val) not in hel:
            nohel.append((s, d, val, curs))
        else:
            n += 1
            if abs(curs - hel[(d, val)]) > 0.00005:
                dif.append((s, d, val, curs, hel[(d, val)]))
    print('rânduri pe (set, valută):', sorted(per.items()))
    print('comparate cu MODEL: %d, diferențe: %d; fără pereche în MODEL: %d (zile: %s)' % (n, len(dif), len(nohel), sorted({x[1] for x in nohel})))
    for x in dif[:20]:
        print('  ', x)


if __name__ == '__main__':
    a = sys.argv[1:]
    if a == ['export', 'F42']:
        export()
    elif a[:1] == ['backfill'] and len(a) == 3:
        backfill(a[1], a[2])
    elif a[:1] == ['check'] and len(a) == 2:
        check(a[1])
    else:
        sys.exit(__doc__)
