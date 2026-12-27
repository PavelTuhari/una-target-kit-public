# -*- coding: utf-8 -*-
r"""Pachetul una_upd CLIENT-2026.12-F65: «Выручка касс» — plata cu cardul nu mai trece prin casa magazinului (cererea contabilului, 11.12.2026).

Inainte (F43): tot bonul Dt 2417.<magazin> Ct 2215 (functia 20), apoi pentru card Dt 2451 Ct 2417.<magazin> (functia 21).
Acum:   bonul platit numerar (si MultiPay)   Dt 2417.<magazin> Ct 2215   (functia 20, registrele 1 si 2);
        bonul platit cu cardul               Dt 2451 Ct 2215             (functia 21, registrele 1 si 2), casa 2417 nu se atinge.
Incasarea bancii dupa extras (Dt 2421 Ct 2451) — documentele bancii, nu incarcatorul. Analitica pe 2215: subdiviziunea DEP_CASA si magazinul
(CTSC1), deci rulajul Ct 2215 pe magazine arata cat a intrat in 2417 (numerar) si cat in 2451 (card).

    python upd_f65.py export F65
"""
import os as _kos, sys as _ksys  # noqa: E401
_ksys.path.insert(0, _kos.path.dirname(_kos.path.abspath(__file__)))
import kitcfg  # noqa: E402,F401
import sys

sys.path.append(kitcfg.P('project_root', r'Client\scripts'))
sys.path.insert(0, kitcfg.P('project_root', r'una_upd'))
sys.stdout.reconfigure(encoding='utf-8', errors='replace')
import upd_store as U  # noqa: E402

CARD = "exists (select 1 from tmp_uamobi_history h where h.code = d.nrdoc and h.paymenttype = ''Card'')"

R = [("""  -- incasarea in casa magazinului
  Gfc_Util.gfc201 (vNrdoc, 20
  ,vDt=>kCasa ,vDt1=>'(select gr1s from vms_univers u where u.cod = nvl(d.ctdep,m.dtsc))' ,vDtSC=>'' ,vDtdep=>'nvl(d.ctdep,m.dtsc)' ,vDtSC1=>''
  ,vCt=>kDec ,vCtsc=>'' ,vCtDep=>kDep ,vCtsc1=>'nvl(d.ctdep,m.dtsc)' ,vCtStrSC=>''
  ,vCant=>'d.cant' ,vSuma=>'d.suma' ,vWhere=>' '
  ,vDtNrCM=>vNrCM_F ,vCtNrCM=>vNrCM_F);
  -- F43: bonul platit cu cardul: banii trec din casa magazinului in transferuri pe drum (ca inregistrarile manuale de pana la 30.09.2026)
  Gfc_Util.gfc201 (vNrdoc, 21
  ,vDt=>kCard ,vDt1=>'0' ,vDtSC=>'' ,vDtdep=>'' ,vDtSC1=>''
  ,vCt=>kCasa ,vCt1=>'(select gr1s from vms_univers u where u.cod = nvl(d.ctdep,m.dtsc))' ,vCtsc=>'' ,vCtDep=>'nvl(d.ctdep,m.dtsc)' ,vCtsc1=>'' ,vCtStrSC=>''
  ,vCant=>'' ,vSuma=>'d.suma'
  ,vWhere=>' and exists (select 1 from tmp_uamobi_history h where h.code = d.nrdoc and h.paymenttype = ''Card'')'
  ,vDtNrCM=>vNrCM_F ,vCtNrCM=>vNrCM_F);
""", """  -- F65: bonul platit numerar (si MultiPay): incasarea in casa magazinului Dt 2417.<magazin> Ct 2215
  Gfc_Util.gfc201 (vNrdoc, 20
  ,vDt=>kCasa ,vDt1=>'(select gr1s from vms_univers u where u.cod = nvl(d.ctdep,m.dtsc))' ,vDtSC=>'' ,vDtdep=>'nvl(d.ctdep,m.dtsc)' ,vDtSC1=>''
  ,vCt=>kDec ,vCtsc=>'' ,vCtDep=>kDep ,vCtsc1=>'nvl(d.ctdep,m.dtsc)' ,vCtStrSC=>''
  ,vCant=>'d.cant' ,vSuma=>'d.suma' ,vWhere=>' and not %(card)s'
  ,vDtNrCM=>vNrCM_F ,vCtNrCM=>vNrCM_F);
  -- F65: bonul platit cu cardul: direct in transferuri pe drum Dt 2451 Ct 2215, casa 2417 nu se atinge (cererea contabilului 11.12.2026)
  Gfc_Util.gfc201 (vNrdoc, 21
  ,vDt=>kCard ,vDt1=>'0' ,vDtSC=>'' ,vDtdep=>'' ,vDtSC1=>''
  ,vCt=>kDec ,vCtsc=>'' ,vCtDep=>kDep ,vCtsc1=>'nvl(d.ctdep,m.dtsc)' ,vCtStrSC=>''
  ,vCant=>'d.cant' ,vSuma=>'d.suma' ,vWhere=>' and %(card)s'
  ,vDtNrCM=>vNrCM_F ,vCtNrCM=>vNrCM_F);
""" % {'card': CARD}),
     ("""  Gfc_Util.gfc201 (vNrdoc, 20
  ,vDt=>kCasa ,vDt1=>'(select gr1s from vms_univers u where u.cod = nvl(d.ctdep,m.dtsc))' ,vDtSC=>'' ,vDtdep=>'m.dtsc' ,vDtSC1=>'nvl(d.ctdep,m.dtsc)'
  ,vCt=>kDec ,vCtsc=>'' ,vCtDep=>kDep ,vCtsc1=>'nvl(d.ctdep,m.dtsc)' ,vCtStrSC=>''
  ,vCant=>'d.cant' ,vSuma=>'d.suma' ,vWhere=>' '
  ,vDtNrCM=>vNrCM_U ,vCtNrCM=>vNrCM_U);
""", """  -- F65: registrul de gestiune la fel: numerar Dt 2417 Ct 2215, card Dt 2451 Ct 2215
  Gfc_Util.gfc201 (vNrdoc, 20
  ,vDt=>kCasa ,vDt1=>'(select gr1s from vms_univers u where u.cod = nvl(d.ctdep,m.dtsc))' ,vDtSC=>'' ,vDtdep=>'m.dtsc' ,vDtSC1=>'nvl(d.ctdep,m.dtsc)'
  ,vCt=>kDec ,vCtsc=>'' ,vCtDep=>kDep ,vCtsc1=>'nvl(d.ctdep,m.dtsc)' ,vCtStrSC=>''
  ,vCant=>'d.cant' ,vSuma=>'d.suma' ,vWhere=>' and not %(card)s'
  ,vDtNrCM=>vNrCM_U ,vCtNrCM=>vNrCM_U);
  Gfc_Util.gfc201 (vNrdoc, 21
  ,vDt=>kCard ,vDt1=>'0' ,vDtSC=>'' ,vDtdep=>'' ,vDtSC1=>''
  ,vCt=>kDec ,vCtsc=>'' ,vCtDep=>kDep ,vCtsc1=>'nvl(d.ctdep,m.dtsc)' ,vCtStrSC=>''
  ,vCant=>'d.cant' ,vSuma=>'d.suma' ,vWhere=>' and %(card)s'
  ,vDtNrCM=>vNrCM_U ,vCtNrCM=>vNrCM_U);
""" % {'card': CARD})]


def export_f65(tgt, cfg, core):
    c = tgt.cur()
    vinz = U.body(c, 'YIMC_DOCS_VINZ')
    if 'F65' in vinz:
        sys.exit('sursa contine deja F65')
    n = {'ro': '# Plata cu cardul fara casa\n\n- bon numerar (si MultiPay): Dt 2417.<magazin> Ct 2215;\n- bon cu cardul: Dt 2451 Ct 2215, casa 2417 nu se '
               'atinge;\n- extrasul bancii: Dt 2421 Ct 2451 (documentele bancii).\n\nRegistrele 1 si 2. Ct 2215 are magazinul in CTSC1: rulajul '
               'pe magazine arata numerarul (Dt 2417) si cardul (Dt 2451). Documentele deja inregistrate se refac prin gfc_casa (fara cele anulate).\n',
         'ru': '# Оплата картой мимо кассы\n\n- чек за наличные (и MultiPay): Дт 2417.<магазин> Кт 2215;\n- чек картой: Дт 2451 Кт 2215, касса 2417 '
               'не затрагивается;\n- выписка банка: Дт 2421 Кт 2451 (банковские документы).\n\nУчёты 1 и 2. У Кт 2215 магазин в CTSC1: оборот по '
               'магазинам показывает наличные (Дт 2417) и карту (Дт 2451). Уже проведённые документы перепроводятся gfc_casa (кроме аннулированных).\n',
         'en': '# Card payments bypass the till\n\n- cash receipt (and MultiPay): Dr 2417.<shop> Cr 2215;\n- card receipt: Dr 2451 Cr 2215, till 2417 '
               'not touched;\n- bank statement: Dr 2421 Cr 2451 (bank documents).\n\nLedgers 1 and 2. Cr 2215 carries the shop in CTSC1. Posted '
               'documents are re-posted with gfc_casa (annulled ones excluded).\n'}
    core.export_package(tgt, {
        'id': 'CLIENT-2026.12-F65', 'kind': 'functional', 'status': 'lege', 'effective': '2026-10-01', 'requires': ['CLIENT-2026.12-F43'],
        'title': {'ro': '«Выручка касс»: cardul Dt 2451 Ct 2215 fara casa 2417, numerarul Dt 2417 Ct 2215',
                  'ru': '«Выручка касс»: карта Дт 2451 Кт 2215 мимо кассы 2417, наличные Дт 2417 Кт 2215',
                  'en': '«Выручка касс»: card Dr 2451 Cr 2215 bypassing till 2417, cash Dr 2417 Cr 2215'},
        'legal': {'ro': 'Cererea contabilului, 11.12.2026', 'ru': 'Запрос бухгалтера, 11.12.2026', 'en': 'Accountant request, 11.12.2026'},
        'sql': [{'name': '01_yimc_docs_vinz', 'title': 'YIMC_DOCS_VINZ.gfc_casa: functiile 20 (numerar) si 21 (card) pe registrele 1 si 2',
                 'text': U.ddl(U.patch(vinz, R, 'YIMC_DOCS_VINZ')), 'undo_text': U.ddl(vinz)},
                {'name': '02_recompilare', 'title': 'recompilarea', 'text': U.RECOMPILE, 'undo_text': U.RECOMPILE}],
        'note': n}, cfg['packages_dir'], None)


if __name__ == '__main__':
    import conn
    import core
    if sys.argv[1:] != ['export', 'F65']:
        sys.exit(__doc__)
    cfg = conn.load()
    export_f65(conn.Env('CLIENT@test', cfg), cfg, core)
    print('gata F65')
