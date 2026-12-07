DECLARE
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
END;