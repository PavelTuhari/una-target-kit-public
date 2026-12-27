"""Profilurile conexiunilor (profiles.json, fără parole) și conectarea la Oracle.

Un profil = o configurație UNA: schema-proprietar a tabelelor A$ADM / A$ADP / A$LOB (owner), contul cu care se intră
(user), aliasul TNS (dsn), rolul (source = numai citire, target = aici se aplică), dicționarul pentru textele obiectelor
(dict: own — contul este proprietarul; all — ALL_*; ssh — DBA_* prin SSH ca SYSDBA, numai SELECT, vezi una_archive),
depozitul git al configurației (git) și dacă se face push (git_push).
Parola se citește în momentul conectării din fișierul proprietarului (pwfile, rândul «pwkey: parola») sau, dacă profilul are
pwenv, din variabila de mediu cu acest nume (setată la rulare); nu se afișează și nu se scrie în fișiere.
"""
import json
import os

HERE = os.path.dirname(os.path.abspath(__file__))
PROFILES = os.path.join(HERE, 'profiles.json')
_inited = [False]


def load():
    with open(PROFILES, encoding='utf-8') as fh:
        return json.load(fh)


def _pw(prof):
    # parola din variabila de mediu (pwenv) — data de proprietar la rulare, nu se scrie in niciun fisier
    if prof.get('pwenv'):
        v = os.environ.get(prof['pwenv'])
        if not v:
            raise RuntimeError('variabila de mediu %s (parola profilului) nu este setata' % prof['pwenv'])
        return v
    with open(prof['pwfile'], encoding='utf-8-sig') as fh:
        for line in fh:
            if ':' in line and line.split(':', 1)[0].strip().lower() == prof['pwkey'].lower():
                return line.split(':', 1)[1].strip()
    raise RuntimeError('%s: nu există rândul «%s:»' % (os.path.basename(prof['pwfile']), prof['pwkey']))


class Env:
    """Conexiunea la o configurație: con, cursor, proprietarul tabelelor, numele bazei, rolul."""

    def __init__(self, name, cfg=None):
        import oracledb
        cfg = cfg or load()
        prof = cfg['profiles'][name]
        self.name, self.prof, self.cfg = name, prof, cfg
        if not _inited[0]:
            os.environ['TNS_ADMIN'] = prof.get('tns') or cfg.get('tns', '')
            os.environ.setdefault('NLS_LANG', 'AMERICAN_AMERICA.AL32UTF8')
            # registrul Oracle poate avea alt TNS_ADMIN: profilul cu «tns» propriu îl dă clientului direct
            extra = {'config_dir': prof['tns']} if prof.get('tns') else {}
            oracledb.init_oracle_client(lib_dir=os.path.join(cfg['oracle_home'], 'bin'), **extra)
            _inited[0] = True
        self.con = oracledb.connect(user=prof['user'], password=_pw(prof), dsn=prof['dsn'])
        self.owner = prof['owner'].upper()
        self.role = prof.get('role', 'source')
        cur = self.con.cursor()
        cur.execute("select upper(sys_context('userenv','db_name')), user from dual")
        self.db, self.login = cur.fetchone()
        if self.role != 'target':
            cur.execute('set transaction read only')       # sursa: numai citire
        elif (self.db in [x.upper() for x in cfg.get('protected_dbs', [])]
              and str(prof.get('allow_protected', '')).upper() != self.db):
            # baza protejată se poate scrie numai printr-un profil care o numește explicit în «allow_protected»
            # (hotărârea proprietarului pentru acel profil, de ex. 07.12.2026 — cursurile BNM în CLIENT producție)
            self.con.close()
            from i18n import T
            raise RuntimeError(T('m_protected', self.db))
        self.own = self.login.upper() == self.owner

    def cur(self):
        return self.con.cursor()

    def t(self, table):
        """Numele tabelului calificat cu proprietarul (dacă nu este contul curent)."""
        return table if self.own else '%s.%s' % (self.owner, table)

    @property
    def label(self):
        return '%s@%s' % (self.owner, self.db.lower())
