CREATE OR REPLACE PACKAGE valutaloader IS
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
END valutaloader;