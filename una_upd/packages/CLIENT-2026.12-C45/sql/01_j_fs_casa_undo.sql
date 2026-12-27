DECLARE
  o NUMBER;
BEGIN
  SELECT obj_id INTO o FROM a$adm WHERE section = 'J_FS_CASA' AND obj_type = 2 AND date_final IS NULL;
  UPDATE a$adp SET svalue = NULL WHERE obj_id = o AND key = 'DOCTYPESFILTER';
  UPDATE a$adp SET svalue = NULL WHERE obj_id = o AND key = 'SQLFILTER';
  UPDATE a$adm SET modified = SYSDATE WHERE obj_id = o;
END;
