BEGIN
  dbms_scheduler.disable('VALUTALOADER_DAILY', TRUE);
END;