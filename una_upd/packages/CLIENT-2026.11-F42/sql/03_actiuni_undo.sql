BEGIN
  UPDATE a$adp SET bvalue = '0' WHERE key = 'VISIBLE' AND obj_id IN (SELECT obj_id FROM a$adm WHERE section IN ('0:1:FORM_8000_REGCURS_NBM', '0:2:FORM_8000_REGCURS_NBM'));
  UPDATE a$adm SET date_final = TRUNC(SYSDATE) - 1 WHERE section IN ('0:1:FORM_8000_REGCURS_NBM', '0:2:FORM_8000_REGCURS_NBM');
  UPDATE a$adp SET bvalue = '1' WHERE key = 'VISIBLE' AND obj_id IN (SELECT obj_id FROM a$adm WHERE section = '0:0:FORM_8000_REGCURS_NBM');
END;