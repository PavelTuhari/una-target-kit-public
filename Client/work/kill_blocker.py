"""Închide sesiunile altor utilizatori care țin blocări TM pe TMS_UNIVERS în CLIENT@test (hotărârea proprietarului din 18.11.2026:
«чужих кто мешает сразу килл»). Tranzacția nesalvată a sesiunii se anulează. Nu atinge sesiunile python ale agentului."""
import os as _kos, sys as _ksys  # noqa: E401
_ksys.path.insert(0, _kos.path.dirname(_kos.path.abspath(__file__)))
import kitcfg  # noqa: E402,F401
import sys
sys.path.insert(0, kitcfg.P('project_root', r'Client\scripts'))
import chain
import hdb
sys.stdout.reconfigure(encoding='utf-8', errors='replace')
con = hdb.dev()
c = con.cursor()
c.execute("select distinct s.sid, s.serial#, s.module, round(l.ctime / 60) from v$lock l join v$session s on s.sid = l.sid "
          "where l.type = 'TM' and l.id1 = (select object_id from user_objects where object_name = 'TMS_UNIVERS' and object_type = 'TABLE') "
          "and s.username = user and s.program not like 'python%'")
rows = c.fetchall()
print('blocante:', rows)
for sid, ser, mod, mins in rows:
    for cmd in ("alter system kill session '%d,%d' immediate", "alter system disconnect session '%d,%d' immediate"):
        try:
            c.execute(cmd % (sid, ser))
            print('închisă sesiunea', sid, mod, '(tranzacție deschisă de', mins, 'min)')
            chain.log(c, 'kill_blocker', 'sesiunea %s «%s» închisă: ținea de %s min blocare pe TMS_UNIVERS (hotărârea proprietarului 18.11.2026)' % (sid, mod, mins))
            con.commit()
            break
        except Exception as e:  # noqa: BLE001
            print('  ', cmd.split()[2], '->', str(e).splitlines()[0][:150])
