DECLARE
  o NUMBER;
BEGIN
  SELECT obj_id INTO o FROM a$adm WHERE section = 'J_FS_CASA' AND obj_type = 2 AND date_final IS NULL;
  UPDATE a$adp SET svalue = '(ID>=48200 and ID<=48211 ) or id=48119 or id=48120 or id=48121 or id=500017 or id=482050
or id=1210
' WHERE obj_id = o AND key = 'DOCTYPESFILTER';
  UPDATE a$adp SET svalue = '(sysfid BETWEEN 48200 AND 48210) or sysfid=48119 or sysfid=48211 or sysfid=48120 or sysfid=48121 or sysfid=500017 or sysfid=482050
  or sysfid=1210' WHERE obj_id = o AND key = 'SQLFILTER';
  UPDATE a$adm SET modified = SYSDATE WHERE obj_id = o;
END;
