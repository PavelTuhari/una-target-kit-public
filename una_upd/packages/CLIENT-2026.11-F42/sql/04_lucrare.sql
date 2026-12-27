DECLARE
  n INTEGER;
BEGIN
  SELECT COUNT(*) INTO n FROM user_scheduler_jobs WHERE job_name = 'VALUTALOADER_DAILY';
  IF n = 0 THEN
    dbms_scheduler.create_job(job_name => 'VALUTALOADER_DAILY', job_type => 'STORED_PROCEDURE', job_action => 'CLIENT.VALUTALOADER.LOAD_DAILY',
      start_date => SYSTIMESTAMP AT TIME ZONE 'Europe/Chisinau', repeat_interval => 'FREQ=DAILY;BYHOUR=0,7;BYMINUTE=10;BYSECOND=0',
      enabled => FALSE, comments => 'Cursurile BNM ale zilei (seturile 0, 1, 3)');
  END IF;
  dbms_scheduler.enable('VALUTALOADER_DAILY');
END;