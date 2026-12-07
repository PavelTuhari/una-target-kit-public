r"""Adaptarea configurației aduse din MODEL la codurile CLIENT (numai în copia CLIENT@test), cu jurnal.

Documentul «335 Calcul salariului» are în MODEL coduri proprii acelui client: tipurile de calcul (60, 95, 109 …), articolul de
cheltuieli 10 și regula de cont 7139 -> 7138. Aici ele se înlocuiesc cu codurile CLIENT sau se scot.

    python cfg_adapt.py            # aplică (idempotent)
"""
import re
import sys

import hdb

sys.stdout.reconfigure(encoding='utf-8', errors='replace')
# proprietățile acțiunii «Проводки» a documentului 335: cod MODEL -> cod CLIENT (T/SAL)
MAP335 = {'sc_zp_osn': 5106,        # Salariu de baza
          'sc_zp_prazdnik': 6465,   # Munca in zile de repaos, sarbatori
          'sc_zp_sverh': 6465, 'sc_zp_sverh2': 6465, 'sc_zp_noci': 6465,
          'sc_zp_transport': 15966,  # Transport
          'sc_zp_bonus': 5819,      # BONUS
          'sc_recalc_imp': 19564}   # Recalcul salariu
DROP = [r"^\s*UPDATE Yhel_vmdb_S_POVREMEN set dtsc0=10 .*$\n?", r"^\s*UPDATE Yhel_vmdb_S_POVREMEN set dt=7138 .*$\n?"]

con = hdb.dev()
c = con.cursor()


def log(info):
    c.execute("insert into H24_SETUP_LOG (ts, step, info) values (sysdate, 'cfg_adapt', :i)", i=info[:3900])


c.execute("select m.obj_id from a$adm m where m.section = 'D_354'")
node = c.fetchone()[0]
c.execute("select obj_id, name0 from a$adm where parent_id = :n and obj_subtype = 2", n=node)
for aid, name in c.fetchall():
    c.execute("select key, name, svalue, ivalue, lvalue from a$adp where obj_id = :o", o=aid)
    for key, pname, sv, iv, lv in c.fetchall():
        if pname in MAP335 or key in {k.upper() for k in MAP335}:
            new = MAP335[[k for k in MAP335 if k.upper() == key][0]]
            cur = iv if iv is not None else sv
            if str(cur) != str(new):
                c.execute("update a$adp set %s = :v where obj_id = :o and key = :k" % ('ivalue' if iv is not None else 'svalue'), v=new, o=aid, k=key)
                log('335 «%s»: %s %s -> %s' % (name, pname, cur, new))
                print('  %s: %s %s -> %s' % (name, pname, cur, new))
        if key.startswith('SQL') and (lv is not None or sv):
            col = 'lvalue' if lv is not None else 'svalue'          # textele scurte stau în SVALUE
            txt = (lv.read() if lv is not None else sv).replace('\r\n', '\n')
            out = txt
            for pat in DROP:
                out = re.sub(pat, '', out, flags=re.M | re.I)
            if out != txt:
                c.execute("update a$adp set %s = :v where obj_id = :o and key = :k" % col, v=out, o=aid, k=key)
                log('335 «%s» %s: scoase regulile MODEL dtsc0=10 și dt 7139->7138' % (name, key))
                print('  %s %s: scoase regulile dtsc0 / dt' % (name, key))
con.commit()
print('gata')
