CREATE OR REPLACE PACKAGE BODY UN$FUNCTS AS

PROCEDURE DecodeDate(dC DATE , Yr OUT INTEGER, Mnth OUT INTEGER, DAY OUT INTEGER)
IS
BEGIN
Yr:=TO_CHAR(dC,'YYYY');
Mnth:=TO_CHAR(dC,'MM');
DAY:=TO_CHAR(dC,'DD');
END;

FUNCTION  TDateTime(Yr INTEGER,Mnth INTEGER, D INTEGER) RETURN DATE
IS
dd VARCHAR(100);
BEGIN
dd:=D||'.'||Mnth||'.'||Yr;
RETURN TO_DATE(dd,'DD.MM.YYYY');
END TDateTime;

FUNCTION GetCasaNumPerDay ( vDATA DATE ) RETURN NUMBER IS
TmpVar NUMBER;
PRAGMA AUTONOMOUS_TRANSACTION;
BEGIN

SELECT ID INTO TmpVar FROM WBOOKCASSATTLS WHERE DATA=vdata;
RETURN TmpVar;
   EXCEPTION
     WHEN NO_DATA_FOUND THEN
       SELECT COUNT(*) INTO TmpVar FROM VMDB_CMR
           WHERE DATA=vDATA AND
                     (CT BETWEEN 2410 AND 2419 OR dT BETWEEN 2410 AND 2419);
           IF TmpVar=0 THEN RAISE_APPLICATION_ERROR(-20000,'Nu aveti rotatii pe casa pe '||vDATA); END IF;

      SELECT COUNT(*)INTO tmpvar FROM WBOOKCASSATTLS WHERE DATA=vDATA;
           IF TmpVar=0 THEN RAISE_APPLICATION_ERROR(-20000,'Introduceti data '||vDATA||' in registrul de casa'); END IF;

      SELECT MAX(ID)+1 INTO TmpVar FROM WBOOKCASSATTLS;

--           SELECT ID_WBOOKCASSATTLS.NEXTVAL INTO TmpVar FROM DUAL;
           INSERT INTO WBOOKCASSATTLS   (ID,DATA,USERID)
                             SELECT TmpVar,vDATA,USERID           FROM TPARAMS;
           COMMIT;
           RETURN TmpVar;
END GetCasaNumPerDay;

FUNCTION TVA ( inSC_Product NUMBER,inSC_Client NUMBER:=0,inVinzNrdoc NUMBER:=0 ) RETURN NUMBER
IS
   TVA_SC  NUMBER;
   vTVA_DEP VARCHAR2(1);
   iDocsID NUMBER(10);
BEGIN
--IF NVL(Un$functs.get_const('PARAMS','isVATPayer',sys_context('envun4','UN$DATADOC'),0),1)=0 THEN RETURN 0;END IF;
IF NVL(Un$functs.get_const('PARAMS','isVATPayer',to_date(substr(sys_context('envun4','UN$DATADOC'),1,10),'dd.mm.yyyy'),0),1)=0 THEN RETURN 0;END IF;
  IF inVinzNrdoc<>0 OR Un$docpipes.currentDocumetID <> 0 THEN
  BEGIN
        IF inVinzNrdoc<>0 THEN iDocsID:=inVinzNrdoc; ELSE iDocsID:=Un$docpipes.currentDocumetID; END IF;
        SELECT NVL(VATFREE,0) INTO TVA_SC FROM TMDB01M_VINZ WHERE COD=iDocsID;
--        raise_application_error(-20000,'sfdsfd='||TVA_SC);
        IF TVA_SC=1  THEN RETURN 0;    END IF;
        IF TVA_SC=-1 THEN RETURN null; END IF;
        EXCEPTION WHEN NO_DATA_FOUND THEN NULL;
        END;
  END IF;
  TVA_SC:=NULL;
  IF NVL(inSC_Client,0)!=0 THEN
     SELECT codtva INTO vTVA_DEP FROM VMS_UNIVERS WHERE cod=inSC_Client;
         IF vTVA_DEP='0' THEN RETURN 0;
                 ELSIF vTVA_DEP='N' THEN RETURN NULL;
         END IF;
  END IF;
IF NVL(inSC_Product,0)=0 THEN RETURN 0.2; END IF;
BEGIN
 SELECT DECODE(codtva,'0',0,'N',NULL,'B',0.08,'C',0.05,'D',0.06,0.2) INTO TVA_SC FROM VMS_UNIVERS WHERE cod=inSC_Product;
 EXCEPTION WHEN NO_DATA_FOUND THEN TVA_SC :=0.2;
 END;
RETURN TVA_SC;
END TVA;

FUNCTION ACCIZ ( inSC_Product NUMBER,inSC_Client NUMBER:=0,inVinzNrdoc NUMBER:=0, inPriceID NUMBER:=2001, inGroupID NUMBER:=0 ) RETURN NUMBER
IS
   ACCIZ_SC  NUMBER;
   vACCIZ_DEP VARCHAR2(1);
   iDocsID NUMBER(10);
   pDataDoc DATE;
   rezAcciz NUMBER;
BEGIN
  -- proverka na osvobojdenia ot acciza
  IF inVinzNrdoc<>0 OR Un$docpipes.currentDocumetID <> 0 THEN
    BEGIN
        IF inVinzNrdoc<>0 THEN iDocsID:=inVinzNrdoc; ELSE iDocsID:=Un$docpipes.currentDocumetID; END IF;
        SELECT NVL(VATFREE,0) INTO ACCIZ_SC FROM TMDB01M_VINZ WHERE COD=iDocsID;
--        raise_application_error(-20000,'sfdsfd='||TVA_SC);
        IF ACCIZ_SC=1 THEN RETURN 0;   END IF;
        EXCEPTION WHEN NO_DATA_FOUND THEN NULL;
        END;
  END IF;
  ACCIZ_SC:=NULL;
  IF NVL(inSC_Client,0)!=0 THEN
    BEGIN
     SELECT codtva INTO vACCIZ_DEP FROM VMS_UNIVERS WHERE cod=inSC_Client;
         IF vACCIZ_DEP='0' OR vACCIZ_DEP='N' THEN
           RETURN 0;
         END IF;
        EXCEPTION WHEN NO_DATA_FOUND THEN NULL;
        END;
  END IF;
  -- rascet acciza
  BEGIN
    SELECT datamanual INTO  pDataDoc FROM VMDB_DOCS WHERE cod=inVinzNrdoc;
    EXCEPTION WHEN NO_DATA_FOUND THEN pDataDoc:='31.12.3000';
  END;
  BEGIN
    SELECT DECODE(inGroupID,0,PRODP4,1)  ,PRODSCH INTO rezAcciz,ACCIZ_SC FROM VMS_MPT WHERE cod=inSC_Product;
  EXCEPTION WHEN NO_DATA_FOUND THEN RETURN 0;
  END;
  rezAcciz:=rezAcciz*Pkg_Prices.GET_SC_PRICE( pDataDoc, inPriceID, inGroupID , ACCIZ_SC );
  RETURN rezAcciz;
END ACCIZ;

FUNCTION GETCONT_VINZ7 ( inCont NUMBER ) RETURN NUMBER
IS
rezCont NUMBER(5);
BEGIN

IF Un$userparams.iniparam_MODMATER_mode67=1 THEN
BEGIN
EXECUTE IMMEDIATE '
 SELECT number1 FROM (
 SELECT number1 FROM VMS_SYSS WHERE tip=''M'' AND cod=10 AND pret=4 AND UM='||inCont||'
 UNION ALL
 SELECT number1 FROM VMS_SYSS WHERE tip=''M'' AND cod=10 AND pret=3 AND UM=SUBSTR('||inCont||',1,3)
 UNION ALL
 SELECT number1 FROM VMS_SYSS WHERE tip=''M'' AND cod=10 AND UM=SUBSTR('||inCont||',1,3)
 ) WHERE ROWNUM=1' into rezCont;
 IF NVL(rezCont,0)=0 THEN NULL; ELSE RETURN rezCont;END IF;
 EXCEPTION WHEN NO_DATA_FOUND THEN NULL;
END;
END IF;

 IF inCont>=2110 AND incont<=2139 AND incont <> 2132 THEN
   RETURN 7141; -- C44: contul CLIENT (MODEL: 7118)
 ELSIF inCont=2165 THEN
   RETURN 7141;
 ELSIF inCont=2132 THEN
   RETURN 2141;
 ELSIF incont>=1211 AND incont<=1219 THEN
   RETURN 7211;
 ELSIF incont>=2160 AND incont<=2169 THEN
   RETURN 7111;
 ELSIF incont>=2170 AND incont<=2179 THEN
   RETURN Un$userparams.iniparam_MODMATER_ContTVR71; -- C44: parametrul CLIENT (MODEL: 7118)
  ELSE RETURN NULL;
 END IF;

END GETCONT_VINZ7;

FUNCTION GETCONT_VINZ6 ( inCont NUMBER ) RETURN NUMBER
IS
rezCont NUMBER(5);
BEGIN

IF Un$userparams.iniparam_MODMATER_mode67=1 THEN
BEGIN
EXECUTE IMMEDIATE '
 SELECT number2 FROM (
 SELECT number2 FROM VMS_SYSS WHERE tip=''M'' AND cod=10 AND pret=4 AND UM='||inCont||'
 UNION ALL
 SELECT number2 FROM VMS_SYSS WHERE tip=''M'' AND cod=10 AND pret=3 AND UM=SUBSTR('||inCont||',1,3)
 UNION ALL
 SELECT number2 FROM VMS_SYSS WHERE tip=''M'' AND cod=10 AND UM=SUBSTR('||inCont||',1,3)
 ) WHERE ROWNUM=1' into rezCont;
--msg(rezCont);
IF NVL(rezCont,0)=0 THEN NULL; ELSE RETURN rezCont;END IF;
 EXCEPTION WHEN NO_DATA_FOUND THEN NULL;
END;
END IF;

 IF inCont>=2110 AND incont<=2139 THEN
   RETURN 6121; -- C44: contul CLIENT (MODEL: 6115)
 ELSIF incont>=2160 AND incont<=2169 THEN
   RETURN 6111;
 ELSIF incont>=1211 AND incont<=1219 THEN
   RETURN 6211;
 ELSIF incont>=2170 AND incont<=2179 THEN
   RETURN Un$userparams.iniparam_MODMATER_ContTVR61;
  ELSE RETURN NULL;
 END IF;


END GETCONT_VINZ6;

FUNCTION GETCONT_221   ( inSC_Product NUMBER,inSC_Client NUMBER ) RETURN NUMBER
IS
   vTVA_DEP VARCHAR2(1);
BEGIN
   IF NVL(inSC_Client,0)!=0 THEN
     BEGIN
          SELECT codtva INTO vTVA_DEP FROM VMS_UNIVERS WHERE cod=inSC_Client;
     EXCEPTION     WHEN NO_DATA_FOUND THEN
            RAISE_APPLICATION_ERROR(-20000,'Client not exist in tms_univers cod='||inSC_Client);
     END;
         IF vTVA_DEP='0' THEN
           RETURN 2212;
           END IF;
           IF vTVA_DEP='B' THEN
           RETURN 2213;
         END IF;
   END IF;
RETURN 2211;
END;


PROCEDURE Check_Cmn202cants01(vnrdoc  NUMBER ,vdatadoc DATE,vconts999 VARCHAR2:='9991') --RETURN NUMBER
IS
tmpVar VMDB_CMN202D.CLCCTSCT%TYPE;
txtError VARCHAR2(4000);
vNrdocMaster VMDB_DOCS.cod%TYPE;
vNrdocMasterErr VMDB_DOCS.cod%TYPE;
CURSOR  c1(ccnrdoc NUMBER,pData DATE) IS SELECT D.CLCCTSCT FROM VMDB_CMN202D D,VMDB_CMN202M M
         WHERE D.nrdoc=ccnrdoc AND M.nrdoc=ccnrdoc
           AND Un$sold.CALC_SOLD(pData,vconts999,' ',D.CTSC,' ',' ',M.DTNRDOC,' ',' ',' ',1)<D.cant;
iswaserr BOOLEAN;

BEGIN

SELECT dtnrdoc INTO vNrdocMaster FROM VMDB_CMN202M M WHERE M.nrdoc=vnrdoc;
vNrdocMasterErr:=NULL;

/*select nrdoc into vNrdocMasterErr from vmdb_cmn202M M, vmdb_docs DC
where DC.datamanual>=vdatadoc and DC.cod=M.nrdoc
and M.nrdoc!=vnrdoc and M.dtnrdoc=vNrdocMaster and rownum=1 and DC.Cod>;

if vNrdocMasterErr is not null then
    --un$gfc.setDoc_Incorrect (vnrdoc,-2);
        rollback;
        RAISE_APPLICATION_ERROR(-20000,'Operatia neadmisibila! Aveti document '||to_char(vNrdocMasterErr));
end if;
*/
   txtError:='Aveti sold commandat mai mare '||CHR(13);
   iswaserr:=FALSE;
   OPEN c1 (vnrdoc   ,vdatadoc);
 LOOP
   FETCH c1 INTO tmpVar;
   EXIT WHEN C1%NOTFOUND;
   txtError:=txtError||tmpVar||CHR(13);
   iswaserr:=TRUE;
 END LOOP;

 IF    iswaserr=TRUE THEN
    RAISE_APPLICATION_ERROR(-20000,txtError);
 END IF;

-- RETURN  0;
END Check_Cmn202cants01;


FUNCTION  CheckMBPUzur   ( inDt NUMBER,inCt NUMBER,inPret NUMBER,inPretGRANITA NUMBER:=50,  vdataX date:=NULL) RETURN NUMBER  -- 0 (ne to) 1 (da, pret<50) 2 (da, pret>=50)
IS
vlim number;
BEGIN
-- to_date(substr(sys_context('envun4','un$datadoc'),1,10),'dd.mm.yyyy')
-- vlim:=  un$functs.get_const('MBP','LIMIT', nvl(vdataX,to_date(sys_context('envun4','un$datadoc'),'dd.mm.yyyy'))) ; 
 vlim:=  un$functs.get_const('MBP','LIMIT', nvl(vdataX,to_date(substr(sys_context('envun4','un$datadoc'),1,10),'dd.mm.yyyy'))) ; 
 
IF inDt=2131 AND inCt=2132 THEN
 IF inpret<vlim --inPretGRANITA
  THEN
       RETURN 1;
  ELSE RETURN 2;
 END IF;
END IF;
RETURN 0;

END;

FUNCTION  CheckMBPUzurMAGR   ( inDt NUMBER,inCt NUMBER,inPret NUMBER) RETURN NUMBER  -- 0 (ne to) 1 (da, pret<50) 2 (da, pret>=50)
IS
BEGIN
IF inDt=2131 AND inCt=2132 THEN
 IF inpret<0 THEN
       RETURN 1;
  ELSE RETURN 2;
 END IF;
END IF;
RETURN 0;

END;

FUNCTION  First_Day   ( inDD DATE) RETURN DATE IS
BEGIN
RETURN '01.'||TO_CHAR(inDD,'MM')||TO_CHAR(inDD,'.YYYY');
END;


FUNCTION  GetFirstDayOfQuarter(datastart DATE) RETURN DATE
IS
tempmonths INTEGER;
BEGIN
SELECT TO_NUMBER(TO_CHAR(datastart,'MM')) INTO tempmonths FROM dual;
 IF tempmonths BETWEEN 2 AND 3 THEN   tempmonths := 1;
 ELSIF tempmonths BETWEEN 5 AND 6 THEN tempmonths := 4;
 ELSIF tempmonths BETWEEN 8 AND 9 THEN tempmonths := 7;
 ELSIF tempmonths BETWEEN 11 AND 12 THEN tempmonths := 10;
END IF;

RETURN
  TO_DATE('01.'||tempmonths||'.'||TO_CHAR(datastart,'YYYY'),'DD.MM.YYYY');
END GetFirstDayOfQuarter;

FUNCTION  GetFirstDayOfMonth(datastart DATE) RETURN DATE
IS
BEGIN
RETURN  TO_DATE('01.'||TO_CHAR(datastart,'MM')||'.'||TO_CHAR(datastart,'YYYY'),'DD.MM.YYYY');
END GetFirstDayOfMonth;

FUNCTION  GetFirstDayOfYear(datastart DATE) RETURN DATE
IS
BEGIN
RETURN TO_DATE('01.01.'||TO_CHAR(datastart,'YYYY'),'DD.MM.YYYY');
END GetFirstDayOfYear;

--Function  MaconGetPeriodID(datastart date) return number;

PROCEDURE CheckOnlyOneMonth(dB DATE , dE DATE )
IS
BEGIN
 IF TO_CHAR(dB,'MM')<>TO_CHAR(dE,'MM') OR TO_CHAR(dB,'YYYY')<>TO_CHAR(dE,'YYYY') THEN
   RAISE_APPLICATION_ERROR(-20997,'Perioada este mai mare de 1 luna!!!');
 END IF;
END ;


PROCEDURE GET_BASE_ID_UM ( vid_um NUMBER, k1out OUT NUMBER,id_um_base OUT NUMBER)
IS
BEGIN
BEGIN
SELECT k,CLCBASEID_UM
INTO K1out ,id_um_base
FROM VMS_UM a
WHERE id_um=vid_um;
 EXCEPTION WHEN NO_DATA_FOUND THEN
  k1out:=NULL;
  id_um_base:=NULL;
  --RAISE_APPLICATION_ERROR(-20000,'Единица измерения не найдена в справочнике!');
END;

END;

FUNCTION GET_SCOTHER_UM (inSC_Product NUMBER, inOtherID_M NUMBER,inCANT_X NUMBER :=0 ) RETURN NUMBER
IS
 rez NUMBER; vCodUm NUMBER(10);
 vK1 NUMBER; vCodbase1 NUMBER;
 vK2 NUMBER; vCodbase2 NUMBER;
BEGIN

BEGIN
SELECT DECODE(inCANT_X,0,CANT_ID_UM,CANT1_ID_UM) INTO vCodUm
 FROM TMS_MPT a WHERE cod=inSC_Product;
 EXCEPTION WHEN NO_DATA_FOUND THEN RETURN 1;
END;

IF inOtherID_M=vCodUm THEN RETURN 1; END IF;

GET_BASE_ID_UM(vCodUm,vK1,vCodbase1);
GET_BASE_ID_UM(inOtherID_M,vK2,vCodbase2);

IF NVL(vK2,0)=0 THEN RETURN NULL; END IF;

IF vCodbase1=vCodbase2 THEN
     RETURN vK1/vK2;
ELSE

BEGIN
SELECT DECODE(inCANT_X,0,CANT_K,CANT1_K)
INTO rez
FROM TMS_UMLINKS
WHERE COD=inSC_Product AND ID_UM=vCodbase2 ;
 EXCEPTION WHEN NO_DATA_FOUND THEN RETURN NULL;
END;
END IF;

RETURN rez*vK1/vK2;

END ;

FUNCTION TVA_CONT1 ( inSC_Product NUMBER,inSC_Client NUMBER:=0,inVinzNrdoc NUMBER:=0 ) RETURN NUMBER
IS
vTmp NUMBER;
BEGIN
vTmp:=TVA(inSC_Product,inSC_Client,inVinzNrdoc);
IF vTmp IS NULL THEN RETURN 92;
ELSIF vTmp=0 THEN RETURN 91;
ELSIF vTmp=.2 THEN RETURN 20;
ELSIF vTmp=.08 THEN RETURN 8;
ELSIF vTmp=.05 THEN RETURN 5;
ELSIF vTmp=.06 THEN RETURN 6;
ELSE RETURN 0;
END IF;
END;

PROCEDURE set_const
 (vTip VARCHAR2,vID VARCHAR2,vValue VARCHAR2,vDatastart DATE:=NULL,vDenumirea VARCHAR2:=NULL,vForce boolean:=false)
AS
BEGIN
 INSERT INTO TMS_CONST(tip,ID,VALUE,Datastart,denumirea)
 VALUES (vTip,vID,vValue,NVL(vDatastart,TO_DATE('01.01.1900')),vDenumirea);
 EXCEPTION WHEN DUP_VAL_ON_INDEX THEN
  if vForce then
   update TMS_CONST set VALUE=vValue,denumirea=vDenumirea
   where tip=vTip and ID=vID and Datastart=NVL(vDatastart,TO_DATE('01.01.1900'));
  end if;
END set_const;

FUNCTION get_const (vTip VARCHAR2,vID VARCHAR2,vActData DATE:=NULL,vWarnNDF INT:=1,vValue varchar2:='', vDenumirea varchar2:='') RETURN VARCHAR2
IS
 vData DATE;
BEGIN
IF vActData IS NULL THEN
 --vData:=NVL(TO_DATE(sys_context('envun4','UN$DATACURENT')),TRUNC(SYSDATE));
 vData:=to_date(NVL(TO_DATE(sys_context('envun4','UN$DATACURENT')),TRUNC(SYSDATE)),'dd.mm.yyyy');
ELSE
 vData:=vActData;
END IF;

FOR c IN (SELECT * FROM TMS_CONST WHERE tip=vTip AND ID=vID
  AND datastart<=vData ORDER BY datastart DESC)
LOOP
 RETURN c.VALUE;
END LOOP;

FOR c1 IN (SELECT * FROM TMS_CONST WHERE tip='HIERARCHY' AND ID=vTip
  AND datastart<=vData ORDER BY datastart DESC)
LOOP
 begin
 RETURN get_const(c1.VALUE,vID,vData,1);
  exception when others then null;
 end;
END LOOP;

IF vErrorWarn THEN
 IF vWarnNDF=1 THEN
  msg('Константа Tip='||vTip||', ID='||vID||' на дату '||vData||' не определена');
 ELSIF vWarnNDF=2 THEN
  if vValue is null then
   msg('Константа Tip='||vTip||', ID='||vID||' на дату '||vData||' не определена. Также не указано значение по умолчанию');
  else
   set_const(vTip,vID,vValue,'01.01.1900',vDenumirea);
   commit;
   msg('Константа Tip='||vTip||', ID='||vID||' на дату '||vData||' не определена. Будет инициализирована значением по умолчанию: '||vValue);
  END IF;
 END IF;
END IF;

RETURN NULL;

END get_const;

END Un$functs;
