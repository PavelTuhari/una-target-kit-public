# -*- coding: utf-8 -*-
r"""Pachetele una_upd CLIENT-2026.12-F66 si CLIENT2-2026.12-F06: verificarea arhivei la pornirea clientului se opreste pe testdb
(decizia proprietarului, 16.12.2026: «На testdb проверка архива не нужна»).

Clientul UNA (TdmvM1::CheckForBackup) compara UN4PUBLIC.UN4DPLOG cu parametrul GENERAL / WARNBACKUPDAYS si, daca arhiva schemei lipseste sau
e mai veche, arata la pornire «RISC MARE DE PIERDEREA DATELOR». In CLIENT si CLIENT2 parametrul statea numai in sectiunea PRICE (7), de unde
clientul nu il citeste. Pachetul il pune in GENERAL = 0 (fara verificare), ca in celelalte scheme de pe testdb. Jurnalul arhivelor
UN4DPLOG nu se atinge: e comun pentru tot serverul. Numai copiile de test; productia (proddb) pastreaza verificarea.

    python upd_f66.py export CLIENT | CLIENT2
"""
import os as _kos, sys as _ksys  # noqa: E401
_ksys.path.insert(0, _kos.path.dirname(_kos.path.abspath(__file__)))
import kitcfg  # noqa: E402,F401
import sys

sys.path.append(kitcfg.P('project_root', r'Client\scripts'))
sys.path.insert(0, kitcfg.P('project_root', r'una_upd'))
sys.stdout.reconfigure(encoding='utf-8', errors='replace')

TINTE = {'CLIENT': ('CLIENT@test', 'CLIENT-2026.12-F66'), 'CLIENT2': ('CLIENT2@testdb', 'CLIENT2-2026.12-F06')}

SQL = """DECLARE
  v_obj INT;
BEGIN
  -- numai copia de test: pe alta baza pachetul se opreste
  IF LOWER(SYS_CONTEXT('USERENV', 'DB_NAME')) <> 'testdb' THEN
    raise_application_error(-20966, 'Pachetul este numai pentru testdb');
  END IF;
  -- verificarea arhivei la pornirea clientului: %(zile)s zile (0 = fara verificare)
  SELECT obj_id INTO v_obj FROM a$adm WHERE obj_type = 6 AND section = 'GENERAL';
  UPDATE a$adp SET vtype = 'I', svalue = NULL, ivalue = %(zile)s WHERE obj_id = v_obj AND key = 'WARNBACKUPDAYS';
  IF SQL%%ROWCOUNT = 0 THEN
    INSERT INTO a$adp (obj_id, key, name, gr, vtype, ivalue) VALUES (v_obj, 'WARNBACKUPDAYS', 'WarnBackupDays', 'Общая', 'I', %(zile)s);
  END IF;
  UPDATE a$adm SET modified = SYSDATE WHERE obj_id = v_obj;
END;"""

NOTE = {
    'ro': '# Verificarea arhivei la pornire — oprită pe testdb\n\nParametrul GENERAL / WARNBACKUPDAYS = 0: clientul UNA nu mai arată la pornire '
          'avertizarea «RISC MARE DE PIERDEREA DATELOR». Înainte parametrul era numai în secțiunea PRICE (7), de unde clientul nu îl citește.\n\n'
          'Numai copia de test testdb. Jurnalul arhivelor UN4DPLOG și arhivarea nu se schimbă; în producție verificarea rămâne.\n\n'
          'Anularea pune 7 zile. După aplicare se reîncarcă memoria cache de pornire a clientului v6.\n',
    'ru': '# Проверка архива при запуске — отключена на testdb\n\nПараметр GENERAL / WARNBACKUPDAYS = 0: клиент UNA больше не показывает при запуске '
          'предупреждение «RISC MARE DE PIERDEREA DATELOR». Раньше параметр стоял только в секции PRICE (7), откуда клиент его не читает.\n\n'
          'Только тестовая копия testdb. Журнал архивов UN4DPLOG и сама архивация не меняются; в рабочей базе проверка остаётся.\n\n'
          'Откат ставит 7 дней. После применения обновляется кэш запуска клиента v6.\n',
    'en': '# Start-up archive check — switched off on testdb\n\nParameter GENERAL / WARNBACKUPDAYS = 0: the UNA client no longer shows the '
          '«RISC MARE DE PIERDEREA DATELOR» warning at start-up. Before, it was set only in section PRICE (7), where the client does not read it.\n\n'
          'Test copy testdb only. The archive log UN4DPLOG and archiving itself are unchanged; production keeps the check.\n\n'
          'Rollback sets 7 days. After applying, the v6 client start-up cache must be reloaded.\n'}


def main(cheie):
    import conn
    import core
    profil, cod = TINTE[cheie]
    cfg = conn.load()
    core.export_package(conn.Env(profil, cfg), {
        'id': cod, 'kind': 'functional', 'status': 'lege', 'effective': '2026-12-16', 'requires': [],
        'title': {'ro': 'Verificarea arhivei la pornirea clientului oprita pe testdb (WARNBACKUPDAYS = 0)',
                  'ru': 'Проверка архива при запуске клиента отключена на testdb (WARNBACKUPDAYS = 0)',
                  'en': 'Client start-up archive check switched off on testdb (WARNBACKUPDAYS = 0)'},
        'legal': {'ro': 'Decizia proprietarului, 16.12.2026', 'ru': 'Решение владельца, 16.12.2026', 'en': 'Owner decision, 16.12.2026'},
        'sql': [{'name': '01_warnbackupdays', 'title': 'GENERAL / WARNBACKUPDAYS = 0', 'text': SQL % {'zile': 0}, 'undo_text': SQL % {'zile': 7}}],
        'note': NOTE}, cfg['packages_dir'], None)
    print('gata', cod)


if __name__ == '__main__':
    if len(sys.argv) != 3 or sys.argv[1] != 'export' or sys.argv[2] not in TINTE:
        sys.exit(__doc__)
    main(sys.argv[2])
