"""Textele obiectelor DB dintr-o configurație (sursa sau ținta), ca instrucțiuni CREATE fără numele proprietarului.

Dicționarul se alege din profil («dict»): own — USER_*; all — ALL_* (corpurile pachetelor și triggerele nu se văd);
ssh — DBA_* prin una_archive.remote.query (SSH, SYSDBA, numai SELECT verificat de check_readonly).
"""
import os as _kos, sys as _ksys  # noqa: E401
_ksys.path.insert(0, _kos.path.dirname(_kos.path.abspath(__file__)))
import kitcfg  # noqa: E402,F401
import re
import sys

ROOT = kitcfg.P('project_root')
CODE = ('PACKAGE', 'PACKAGE BODY', 'PROCEDURE', 'FUNCTION', 'TYPE', 'TYPE BODY', 'TRIGGER')
ORDER = ('SEQUENCE', 'TABLE', 'TYPE', 'VIEW', 'FUNCTION', 'PROCEDURE', 'PACKAGE', 'TYPE BODY', 'PACKAGE BODY', 'TRIGGER')


def _ssh_query(sql):
    if ROOT not in sys.path:
        sys.path.insert(0, ROOT)
    from una_archive import config as C, remote as R
    return R.query(C.load(), sql, timeout=600)


class Dict:
    def __init__(self, env):
        self.env, self.mode = env, env.prof.get('dict', 'own')
        self.o = env.owner
        if env.own:
            self.mode = 'own'

    # ---------------------------------------------------------------- listă / existență
    def objects(self, names=None):
        """{(NUME, TIP): STATUS} pentru obiectele proprietarului (fără INDEX / LOB)."""
        c = self.env.cur()
        types = "('TABLE','VIEW','PACKAGE','PACKAGE BODY','PROCEDURE','FUNCTION','SEQUENCE','TYPE','TYPE BODY','TRIGGER','SYNONYM','MATERIALIZED VIEW')"
        if self.mode == 'own':
            c.execute("select object_name, object_type, status from user_objects where object_type in %s" % types)
            out = {(n, t): s for n, t, s in c}
        else:
            c.execute("select object_name, object_type, status from all_objects where owner = :o and object_type in %s" % types, o=self.o)
            out = {(n, t): s for n, t, s in c}
            if self.mode == 'ssh':           # corpurile și triggerele nu se văd prin ALL_*
                for line in _ssh_query("select '#'||object_name||'|'||object_type||'|'||status from dba_objects where owner = '%s' "
                                       "and object_type in ('PACKAGE BODY','TYPE BODY','TRIGGER')" % self.o):
                    if line.startswith('#'):
                        n, t, s = line[1:].split('|')
                        out[(n, t)] = s
        if names:
            names = {n.upper() for n in names}
            out = {k: v for k, v in out.items() if k[0] in names}
        return out

    def deps(self, names):
        """{NUME: set(NUME referit)} în schema proprietarului."""
        if not names:
            return {}
        c = self.env.cur()
        out = {}
        lst = sorted({n.upper() for n in names})
        for i in range(0, len(lst), 500):
            part = lst[i:i + 500]
            binds = ','.join(':%d' % (k + 1) for k in range(len(part)))
            if self.mode == 'own':
                c.execute("select name, referenced_name from user_dependencies where referenced_owner = user and name in (%s)" % binds, part)
            else:
                c.execute("select name, referenced_name from all_dependencies where owner = '%s' and referenced_owner = '%s' and name in (%s)"
                          % (self.o, self.o, binds), part)
            for n, r in c:
                out.setdefault(n, set()).add(r)
        return out

    def triggers_of(self, tables):
        if not tables:
            return []
        lst = "','".join(sorted({t.upper() for t in tables}))
        if self.mode == 'own':
            c = self.env.cur()
            c.execute("select trigger_name from user_triggers where table_name in ('%s')" % lst)
            return [r[0] for r in c]
        if self.mode == 'ssh':
            return [l[1:] for l in _ssh_query("select '#'||trigger_name from dba_triggers where owner = '%s' and table_name in ('%s')"
                                               % (self.o, lst)) if l.startswith('#')]
        return []

    def trigger_status(self, names):
        """{TRIGGER: True dacă este ENABLED} pentru triggerele proprietarului."""
        if not names:
            return {}
        lst = "','".join(sorted({n.upper() for n in names}))
        if self.mode == 'own':
            c = self.env.cur()
            c.execute("select trigger_name, status from user_triggers where trigger_name in ('%s')" % lst)
            return {n: s == 'ENABLED' for n, s in c}
        if self.mode == 'ssh':
            out = {}
            for l in _ssh_query("select '#'||trigger_name||'|'||status from dba_triggers where owner = '%s' and trigger_name in ('%s')" % (self.o, lst)):
                if l.startswith('#'):
                    n, s = l[1:].split('|')
                    out[n] = s == 'ENABLED'
            return out
        return {}

    # ---------------------------------------------------------------- texte
    def _strip_owner(self, txt):
        return re.sub(r'(?i)"?\b%s\b"?\s*\.\s*' % re.escape(self.o), '', txt)

    def source(self, name, typ):
        if self.mode == 'own':
            c = self.env.cur()
            c.execute("select text from user_source where name = :n and type = :t order by line", n=name, t=typ)
            lines = [r[0] for r in c]
        elif self.mode == 'all' or typ in ('PACKAGE', 'PROCEDURE', 'FUNCTION', 'TYPE'):
            c = self.env.cur()
            c.execute("select text from all_source where owner = :o and name = :n and type = :t order by line", o=self.o, n=name, t=typ)
            lines = [r[0] for r in c]
            if not lines and self.mode == 'ssh':
                lines = self._ssh_source(name, typ)
        else:
            lines = self._ssh_source(name, typ)
        if not lines:
            return None
        txt = ''.join(l if l.endswith('\n') else l + '\n' for l in lines)
        return 'CREATE OR REPLACE ' + self._strip_owner(txt).rstrip() + '\n'

    def _ssh_source(self, name, typ):
        out = []
        for line in _ssh_query("select '#'||replace(replace(text, chr(10)), chr(13)) from dba_source where owner = '%s' and name = '%s' "
                               "and type = '%s' order by line" % (self.o, name, typ)):
            if line.startswith('#'):
                out.append(line[1:] + '\n')
        return out

    def view(self, name):
        c = self.env.cur()
        if self.mode == 'own':
            c.execute("select text from user_views where view_name = :n", n=name)
            r = c.fetchone()
            c.execute("select column_name from user_tab_columns where table_name = :n order by column_id", n=name)
        else:
            c.execute("select text from all_views where owner = :o and view_name = :n", o=self.o, n=name)
            r = c.fetchone()
            c.execute("select column_name from all_tab_columns where owner = :o and table_name = :n order by column_id", o=self.o, n=name)
        cols = [x[0] for x in c]
        if not r:
            return None
        head = 'CREATE OR REPLACE FORCE VIEW %s' % name
        if cols:
            head += ' (%s)' % ', '.join('"%s"' % x for x in cols)
        return head + ' AS\n' + self._strip_owner(r[0].strip()) + '\n'

    def columns(self, name):
        c = self.env.cur()
        q = ("select column_name, data_type, data_length, data_precision, data_scale, nullable, char_used from %s "
             "where %s table_name = :n order by column_id")
        if self.mode == 'own':
            c.execute(q % ('user_tab_columns', ''), n=name)
        else:
            c.execute(q % ('all_tab_columns', "owner = '%s' and" % self.o), n=name)
        return [list(r) for r in c]

    @staticmethod
    def coltype(r):
        _, dt, ln, pr, sc, _, cu = r
        if dt in ('VARCHAR2', 'NVARCHAR2', 'CHAR', 'NCHAR', 'RAW'):
            return '%s(%d%s)' % (dt, ln, ' CHAR' if cu == 'C' and dt in ('VARCHAR2', 'CHAR') else '')
        if dt == 'NUMBER':
            if pr is None:
                return 'NUMBER' if sc is None else 'NUMBER(38,%d)' % sc if sc else 'INTEGER'
            return 'NUMBER(%d,%d)' % (pr, sc or 0)
        return dt

    def table(self, name):
        cols = self.columns(name)
        if not cols:
            return None
        dflt = self.defaults(name)                # fără DEFAULT triggerele care citesc data_default (de ex. TR_TMDB_AFIX_CHECK) nu au ce pune
        body = ',\n  '.join('"%s" %s%s%s' % (r[0], self.coltype(r), ' DEFAULT %s' % dflt[r[0]] if r[0] in dflt else '', '' if r[5] == 'Y' else ' NOT NULL')
                            for r in cols)
        return 'CREATE TABLE %s (\n  %s\n)\n' % (name, body)

    def defaults(self, name):
        """{COLOANĂ: textul valorii implicite} pentru tabelul dat."""
        c = self.env.cur()
        if self.mode == 'own':
            c.execute("select column_name, data_default from user_tab_columns where table_name = :n and data_default is not null", n=name)
        else:
            c.execute("select column_name, data_default from all_tab_columns where owner = :o and table_name = :n and data_default is not null", o=self.o, n=name)
        return {k: v.strip() for k, v in c if v and v.strip().upper() != 'NULL'}

    def sequence(self, name):
        c = self.env.cur()
        try:
            if self.mode == 'own':
                c.execute("select last_number, increment_by from user_sequences where sequence_name = :n", n=name)
            else:
                c.execute("select last_number, increment_by from all_sequences where sequence_owner = :o and sequence_name = :n", o=self.o, n=name)
            r = c.fetchone()
        except Exception:  # noqa: BLE001
            r = None
        start, inc = (r if r else (1, 1))
        return 'CREATE SEQUENCE %s START WITH %d INCREMENT BY %d NOCACHE\n' % (name, start, inc)

    def get(self, name, typ):
        """CREATE-ul obiectului sau None."""
        name, typ = name.upper(), typ.upper()
        if typ in CODE:
            return self.source(name, typ)
        if typ == 'VIEW':
            return self.view(name)
        if typ == 'TABLE':
            return self.table(name)
        if typ == 'SEQUENCE':
            return self.sequence(name)
        return None


def norm(txt):
    """Textul pentru comparare: fără spații la capete de rând și fără rânduri goale."""
    if txt is None:
        return None
    out = '\n'.join(re.sub(r'[ \t]+', ' ', l).strip() for l in txt.replace('\r', '').splitlines() if l.strip()).strip().upper()
    out = out.replace('"', '')                    # «TRIGGER "X"» și «TRIGGER X» sunt același obiect
    out = re.sub(r'\n/\s*$', '', out)            # terminatorul SQL*Plus pe rând propriu (nu sfârșitul unui comentariu «*/»)
    return re.sub(r'[\s;]+$', '', out)
