CREATE OR REPLACE PACKAGE BODY valutaloader IS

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

END valutaloader;