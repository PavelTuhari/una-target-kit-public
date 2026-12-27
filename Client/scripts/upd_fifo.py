# -*- coding: utf-8 -*-
r"""Pachetul una_upd CLIENT-2026.12-F62: actiunea «Перерасчет FIFO 2171» (A$ADM 20, grupul «Перерасчеты») devine functionala in CLIENT.

Principiul UNA (proprietarul, 09.12.2026; https://xwiki.una.md/bin/view/UNA/Instructiune_FIFO): productia 216 — cost mediu ponderat,
comertul 217 — FIFO pe partide. Actiunea 20 venita de la alt client chema YBON_DOCSVINZU.Control_NRSET si YLIN_PERESCET.Close830X,
care nu exista in CLIENT (ORA-06550) — nu a fost folosita niciodata. Textul nou, in pasii platformei existente in CLIENT:
  1. verificarile clientului (filtrul de 2 registre, perioada <= o luna);
  2. Un$lifo_Strsc.gfc(beg, end, 0, '2171')       — FIFO pe partide pe 2171 (iesirile primesc partida si pretul ei);
  3. inchiderea prelucrarii 8301 pe document (1217: produsul Dt 2171 Ct 8301 = materia Dt 8301 Ct 2171 a documentului;
     Un$rep811 pe 8301 aducea produsele la 0 — proba pe copie, septembrie);
  4. Un$lifo_Strsc.gfc(...) din nou                 — produsele rezultate din 8301 au acum costul, FIFO le transmite vanzarilor.

    python upd_fifo.py export F62
Apoi: python upd.py plan packages\CLIENT-2026.12-F62 <profil> ; python upd.py apply ... --git
"""
import os as _kos, sys as _ksys  # noqa: E401
_ksys.path.insert(0, _kos.path.dirname(_kos.path.abspath(__file__)))
import kitcfg  # noqa: E402,F401
import sys

sys.path.append(kitcfg.P('project_root', r'Client\scripts'))
sys.path.insert(0, kitcfg.P('project_root', r'una_upd'))
sys.stdout.reconfigure(encoding='utf-8', errors='replace')

OBJ = 20
NEW = """DECLARE
-- CLIENT-2026.12-F62: FIFO pe partide pentru 2171 (principiul UNA: 216 - cost mediu, 217 - FIFO)
vDATAAVG_BEG DATE:=&_db;
vDATAAVG_END DATE:=&_de;
NEHVAT_NA_SPISANIE EXCEPTION;
PRAGMA EXCEPTION_INIT(NEHVAT_NA_SPISANIE,-20101);
vFiltr number;
BEGIN
select count(*) into vFiltr from xnrset;
if vFiltr<>2 then
raise_application_error(-20002,'Выберите правильный фильтр!!!');
end if;
IF TO_CHAR(vDATAAVG_BEG,Un$userparams.iniparam_MODCOST_StepForPeriod)<>TO_CHAR(vDATAAVG_END,Un$userparams.iniparam_MODCOST_StepForPeriod)
OR TO_CHAR(vDATAAVG_BEG,'YYYY')<>TO_CHAR(vDATAAVG_END,'YYYY') THEN
RAISE_APPLICATION_ERROR(-20997,'Perioada este mai mare de 1 luna!!!'||Un$userparams.iniparam_MODCOST_StepForPeriod);
END IF;
BEGIN Un$lifo_Strsc.gfc(vDATAAVG_BEG, vDATAAVG_END, 0, '2171');
EXCEPTION WHEN NEHVAT_NA_SPISANIE THEN NULL; END;
-- inchiderea prelucrarii 8301 pe fiecare document (1217): produsul Dt 2171 Ct 8301 = materia Dt 8301 Ct 2171 a documentului,
-- impartita dupa ponderea veche a randurilor (sau dupa cantitate); diferenta de rotunjire pe randul cel mai mare
FOR d IN (SELECT nrdoc, dtnrcm, SUM(suma) vin FROM vmdb_cmi WHERE data BETWEEN vDATAAVG_BEG AND vDATAAVG_END
          AND dt = 8301 AND ct = 2171 AND dtnrcm IN (1,3) GROUP BY nrdoc, dtnrcm) LOOP
  DECLARE vold NUMBER; vq NUMBER; vsum NUMBER; vmax NUMBER;
  BEGIN
    SELECT SUM(NVL(suma,0)), SUM(NVL(cant,0)) INTO vold, vq FROM vmdb_cmi
     WHERE nrdoc = d.nrdoc AND dt = 2171 AND ct = 8301 AND dtnrcm = d.dtnrcm;
    IF NVL(vold,0) <> 0 OR NVL(vq,0) <> 0 THEN
      UPDATE vmdb_cmi SET suma = ROUND(d.vin * CASE WHEN NVL(vold,0) <> 0 THEN NVL(suma,0)/vold ELSE NVL(cant,0)/vq END, 2)
       WHERE nrdoc = d.nrdoc AND dt = 2171 AND ct = 8301 AND dtnrcm = d.dtnrcm;
      SELECT SUM(suma), MAX(cod) KEEP (DENSE_RANK LAST ORDER BY ABS(NVL(suma,0))) INTO vsum, vmax FROM vmdb_cmi
       WHERE nrdoc = d.nrdoc AND dt = 2171 AND ct = 8301 AND dtnrcm = d.dtnrcm;
      IF ROUND(d.vin - vsum, 2) <> 0 THEN
        UPDATE vmdb_cmi SET suma = suma + ROUND(d.vin - vsum, 2) WHERE nrdoc = d.nrdoc AND cod = vmax AND dt = 2171 AND ct = 8301 AND dtnrcm = d.dtnrcm;
      END IF;
    END IF;
  END;
END LOOP;
BEGIN Un$lifo_Strsc.gfc(vDATAAVG_BEG, vDATAAVG_END, 0, '2171');
EXCEPTION WHEN NEHVAT_NA_SPISANIE THEN NULL; END;
END;
"""


def note(ro, ru, en):
    return {'ro': ro, 'ru': ru, 'en': en}


def q(s):
    return s.replace("'", "''")


def sql_set(text):
    # textul se scrie in coloana in care il tine configuratia (LVALUE daca e acolo, altfel SVALUE)
    parts = []
    t = text
    while t:
        parts.append(t[:3000])
        t = t[3000:]
    expr = ' || '.join("TO_CLOB('%s')" % q(p) for p in parts)
    return """DECLARE
  v CLOB := %s;
BEGIN
  UPDATE a$adp SET lvalue = v, svalue = NULL WHERE obj_id = %d AND key = 'SQLSCRIPT' AND lvalue IS NOT NULL;
  IF SQL%%ROWCOUNT = 0 THEN
    UPDATE a$adp SET svalue = v WHERE obj_id = %d AND key = 'SQLSCRIPT';
  END IF;
END;
""" % (expr, OBJ, OBJ)


def export_f62(tgt, cfg, core):
    c = tgt.cur()
    c.execute("select nvl(svalue, dbms_lob.substr(lvalue, 32000, 1)) from a$adp where obj_id = :o and key = 'SQLSCRIPT'", o=OBJ)
    old = c.fetchone()[0]
    if 'YLIN_PERESCET' not in old.upper():
        sys.exit('textul actiunii 20 nu mai este cel vechi — verificati (rollback F62 inainte de export)')
    core.export_package(tgt, {
        'id': 'CLIENT-2026.12-F62', 'kind': 'functional', 'status': 'lege', 'effective': '2026-10-01',
        'title': note('Actiunea «Перерасчет FIFO 2171»: FIFO pe partide pentru marfurile 2171 (216 - cost mediu, 217 - FIFO)',
                      'Действие «Перерасчет FIFO 2171»: FIFO по партиям для товаров 2171 (216 — средняя, 217 — FIFO)',
                      'Action «Перерасчет FIFO 2171»: FIFO by lots for goods 2171 (216 - average cost, 217 - FIFO)'),
        'legal': note('SNC «Stocuri»; principiile UNA «Principii FIFO. Costul efectiv»; decizia proprietarului 09.12.2026',
                      'НСБУ «Запасы»; принципы UNA «Principii FIFO. Costul efectiv»; решение владельца 09.12.2026',
                      'NAS «Inventories»; UNA «Principii FIFO. Costul efectiv»; owner decision 09.12.2026'),
        'sql': [{'name': '01_actiunea_20_fifo', 'title': 'A$ADP 20 SQLSCRIPT: FIFO 2171 + inchiderea 8301', 'text': sql_set(NEW),
                 'undo_text': sql_set(old)}],
        'note': note(
            '# FIFO 2171\n\nActiunea 20 «Перерасчет FIFO 2171» chema pachete care nu exista in CLIENT (YBON_DOCSVINZU, YLIN_PERESCET) si cadea cu '
            'ORA-06550. Textul nou: verificarile clientului (2 registre, o luna), `Un$lifo_Strsc.gfc` pe 2171 (FIFO pe partide), inchiderea '
            'prelucrarii 8301 pe fiecare document 1217 (produsul = materia consumata a documentului), FIFO din nou. Se ruleaza lunar, in ordinea lunilor, dupa ce productia si '
            'prelucrarea lunii sunt introduse si stocul nu este negativ.\n',
            '# FIFO 2171\n\nДействие 20 «Перерасчет FIFO 2171» вызывало пакеты, которых в CLIENT нет (YBON_DOCSVINZU, YLIN_PERESCET), и падало с '
            'ORA-06550. Новый текст: проверки клиента (2 учёта, один месяц), `Un$lifo_Strsc.gfc` по 2171 (FIFO по партиям), закрытие переработки '
            '8301 по каждому документу 1217 (продукция = списанное сырьё документа), FIFO ещё раз. Запускается ежемесячно, по порядку месяцев, после ввода производства и '
            'переработки месяца и при неотрицательных остатках.\n',
            '# FIFO 2171\n\nAction 20 «Перерасчет FIFO 2171» called packages absent in CLIENT (YBON_DOCSVINZU, YLIN_PERESCET) and failed with '
            'ORA-06550. New text: client checks (2 ledgers, one month), `Un$lifo_Strsc.gfc` on 2171 (FIFO by lots), closing of processing 8301 '
            'per 1217 document (product = the document\'s consumed raw material), FIFO again. Run monthly, in month order, after the month\'s production and processing are entered '
            'and stock is not negative.\n')},
        cfg['packages_dir'], None)


if __name__ == '__main__':
    import conn
    import core
    if len(sys.argv) < 3 or sys.argv[1] != 'export':
        sys.exit(__doc__)
    cfg = conn.load()
    tgt = conn.Env('CLIENT@test', cfg)
    {'F62': export_f62}[sys.argv[2]](tgt, cfg, core)
    print('gata', sys.argv[2])
