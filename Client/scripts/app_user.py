"""Parolă de test pentru un utilizator UNA NUMAI în copia CLIENT@test (producția nu se atinge).

A$UTIL.SET_PASSWD în sesiunea schemei + verificare A$UTIL.LOGIN. Parola se generează, se scrie în
..\\client_dev.psw ca «APP_<LOGIN> : …» și nu se afișează.     python app_user.py [--login Automat]
"""
import argparse
import os
import re
import secrets
import string
import sys

import hdb

PSW = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), 'client_dev.psw')


def read(key):
    if os.path.exists(PSW):
        for l in open(PSW, encoding='utf-8-sig'):
            m = re.match(r'^\s*([^#:][^:]*?)\s*:\s*(.*?)\s*$', l)
            if m and m.group(1).upper() == key.upper():
                return m.group(2)
    return None


def password(key):
    pw = read(key)
    if not pw:
        pw = 'Hz' + ''.join(secrets.choice(string.ascii_letters + string.digits) for _ in range(14)) + '7'
        with open(PSW, 'a', encoding='utf-8', newline='\n') as fh:
            fh.write('%s : %s\n' % (key.upper(), pw))
    return pw


if __name__ == '__main__':
    ap = argparse.ArgumentParser()
    ap.add_argument('--login', default='Automat')
    a = ap.parse_args()
    if not re.match(r'^[A-Za-z0-9_.]{1,30}$', a.login):
        sys.exit('login greșit')
    pw = password('APP_' + a.login)
    con = hdb.dev()
    c = con.cursor()
    c.execute("select a.obj_id from a$adm a where a.obj_type = 7 and a.obj_subtype = 0 and exists (select 1 from a$adp p "
              "where p.obj_id = a.obj_id and p.key = 'USERNAME' and upper(p.svalue) = upper(:l))", l=a.login)
    oid = c.fetchone()[0]
    c.execute("begin a$util.set_passwd(:o, :p); end;", o=oid, p=pw)
    c.execute("insert into H24_SETUP_LOG (ts, step, info) values (sysdate, 'app_user', :i)",
              i='parolă de test pentru utilizatorul UNA %s (obj_id %d), numai în copie; în client_dev.psw' % (a.login, oid))
    con.commit()
    print('SET_PASSWD OK obj_id %d' % oid)
    r = c.var(int)
    try:
        c.execute("begin :r := a$util.login(:l, :p); end;", r=r, l=a.login, p=pw)
        print('LOGIN OK -> %s' % r.getvalue())
    except Exception as e:  # noqa: BLE001
        print('LOGIN -> %s' % str(e).splitlines()[0])
    con.commit()
