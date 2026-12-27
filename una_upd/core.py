"""Nucleul instrumentului de actualizări UNA: pachete, plan, aplicare, anulare, registru, versiune, git.

Pachetul (ca o livrare de actualizare 1C, dar în fișiere text care se pot ține în git) este un folder:
    manifest.json   — codul, denumirea ro/ru/en, temeiul legal, tipul, statutul normei, data intrării în vigoare,
                      sursa, lista elementelor, sumele SHA-256 ale fișierelor
    cfg/<id>.json   — subarbori de configurație: A$ADM + A$ADP (+ A$ADS / A$ADV lipsă), machetele A$LOB în lob/
    ddl/<TIP>_<NUME>.sql — obiecte DB (CREATE fără proprietar)
    data/<TABEL>.json   — rânduri de date cu cheia lor
    sql/*.sql       — scripturi proprii (cu perechea *_undo.sql), pentru ce s-a creat «prin analogie»
    NOTE_RO.md / NOTE_RU.md / NOTE_EN.md — ce aduce actualizarea
Registrul stă în schema țintă: UNA_UPD_REG (actualizările și versiunile), UNA_UPD_OBJ (ce s-a făcut), UNA_UPD_BAK
(copiile de rezervă), UNA_UPD_MAP (OBJ_ID sursă -> OBJ_ID țintă). Nimic nu se șterge: anularea dezactivează nodurile
noi, readuce textele și valorile vechi; obiectele și rândurile noi rămân și se raportează.
"""
import base64
import datetime as dt
import hashlib
import json
import os
import re
import shutil
import subprocess

import ddl as D
from i18n import T, pick

ADM_COLS = ('OBJ_ID', 'SYS_ID', 'OBJ_TYPE', 'OBJ_SUBTYPE', 'LINK_ID', 'PARENT_ID', 'TEMPLATE_ID', 'NAME0', 'NAME1', 'NAME2',
            'SECTION', 'NRORD', 'DATE_BEGIN', 'DATE_FINAL')
ADP_COLS = ('NAME', 'HINT', 'GR', 'VTYPE', 'VALUE0', 'VALUE1', 'VALUE2', 'SVALUE', 'IVALUE', 'BVALUE', 'DVALUE', 'LVALUE',
            'ATTR', 'FVALUE')
TYPES = {1: 'DOC', 2: 'JRN', 3: 'REP', 4: 'FORM'}
IDENT = re.compile(r'[A-Za-z_][A-Za-z0-9_$#]{2,29}')


def log_default(msg):
    print(msg, flush=True)


# ====================================================================== JSON
def enc(v):
    if isinstance(v, dt.datetime):
        return {'$d': v.isoformat(sep=' ')}
    if isinstance(v, (bytes, bytearray)):
        return {'$b': base64.b64encode(bytes(v)).decode()}
    if hasattr(v, 'read'):
        return enc(v.read())
    return v


def dec(v):
    if isinstance(v, dict):
        if '$d' in v:
            return dt.datetime.fromisoformat(v['$d'])
        if '$b' in v:
            return base64.b64decode(v['$b'])
    return v


def sha_file(path):
    h = hashlib.sha256()
    with open(path, 'rb') as fh:
        for b in iter(lambda: fh.read(1 << 20), b''):
            h.update(b)
    return h.hexdigest()


def safe(name):
    return re.sub(r'[^A-Za-z0-9_.$#-]+', '_', str(name))[:80]


# ====================================================================== registrul
REG_DDL = [
    ('UNA_UPD_REG', "create table UNA_UPD_REG (nr number primary key, upd_id varchar2(60) not null, version varchar2(30), "
                    "title_ro varchar2(400), title_ru varchar2(400), title_en varchar2(400), kind varchar2(20), status varchar2(20), "
                    "legal varchar2(1000), effective date, source varchar2(120), pkg_sha varchar2(64), applied_at date, "
                    "applied_by varchar2(60), rolled_back_at date, git_commit varchar2(60), note varchar2(4000))"),
    ('UNA_UPD_OBJ', "create table UNA_UPD_OBJ (nr number, reg_nr number, kind varchar2(20), name varchar2(200), "
                    "src_key varchar2(200), dst_key varchar2(200), action varchar2(20), info varchar2(4000), bak_nr number)"),
    ('UNA_UPD_BAK', "create table UNA_UPD_BAK (nr number primary key, reg_nr number, kind varchar2(20), name varchar2(200), "
                    "otype varchar2(30), old_text clob, ts date default sysdate)"),
    ('UNA_UPD_MAP', "create table UNA_UPD_MAP (src varchar2(120) not null, src_id number not null, dst_id number not null, "
                    "reg_nr number, active char(1) default 'Y', ts date default sysdate, constraint una_upd_map_pk primary key (src, src_id))"),
]


def ensure_registry(env, log=log_default):
    c = env.cur()
    made = False
    for name, sql in REG_DDL:
        c.execute("select count(*) from user_tables where table_name = :n", n=name)
        if c.fetchone()[0] == 0:
            c.execute(sql)
            made = True
    c.execute("select count(*) from user_sequences where sequence_name = 'UNA_UPD_SQ'")
    if c.fetchone()[0] == 0:
        c.execute("create sequence UNA_UPD_SQ nocache")
    if made:
        log(T('m_reg_new', env.label))


def history(env):
    c = env.cur()
    c.execute("select nr, upd_id, version, title_ro, title_ru, title_en, kind, status, legal, effective, source, pkg_sha, "
              "applied_at, applied_by, rolled_back_at, git_commit, note from UNA_UPD_REG order by nr")
    cols = [d[0].lower() for d in c.description]
    rows = [dict(zip(cols, r)) for r in c]
    titles = manifest_titles(env.cfg.get('packages_dir', '')) if getattr(env, 'cfg', None) else {}
    for r in rows:                    # titlurile cu diacritice din manifeste (în bază româna e fără diacritice)
        t = titles.get(r['upd_id'])
        if t:
            for lg in ('ro', 'ru', 'en'):
                if t.get(lg):
                    r['title_' + lg] = t[lg]
    return rows


def current_version(env):
    rows = [r for r in history(env) if r['version']]
    return rows[-1]['version'] if rows else '-'


def next_version(env, day=None):
    day = day or dt.date.today()
    base = day.strftime('%Y.%m.%d')
    c = env.cur()
    c.execute("select count(*) from UNA_UPD_REG where version like :v", v=base + '.%')
    return '%s.%d' % (base, c.fetchone()[0] + 1)


def _seq(c):
    c.execute("select UNA_UPD_SQ.nextval from dual")
    return c.fetchone()[0]


def register(env, upd_id, title, kind, status, legal='', effective=None, source='', sha='', note='', applied_at=None,
             version=None):
    """Rând nou în registru; întoarce (nr, versiunea)."""
    c = env.cur()
    nr = _seq(c)
    version = version or next_version(env, (applied_at or dt.datetime.now()).date())
    c.execute("insert into UNA_UPD_REG (nr, upd_id, version, title_ro, title_ru, title_en, kind, status, legal, effective, source, "
              "pkg_sha, applied_at, applied_by, note) values (:1, :2, :3, :4, :5, :6, :7, :8, :9, :10, :11, :12, :13, :14, :15)",
              [nr, upd_id, version, pick_lang(title, 'ro'), pick_lang(title, 'ru'), pick_lang(title, 'en'), kind, status,
               pick_lang(legal, 'ro')[:1000], effective, source, sha,
               applied_at or dt.datetime.now(), os.environ.get('USERNAME', '?'), plain(note)[:4000]])
    env.con.commit()
    return nr, version


_PLAIN = str.maketrans({'ș': 's', 'ş': 's', 'Ș': 'S', 'Ş': 'S', 'ț': 't', 'ţ': 't', 'Ț': 'T', 'Ţ': 'T', 'ă': 'a', 'Ă': 'A',
                        'â': 'a', 'Â': 'A', 'î': 'i', 'Î': 'I', '−': '-', '«': '"', '»': '"'})


def plain(s):
    """Româna fără diacritice pentru coloanele VARCHAR2 ale bazelor CP1251 (regula proiectului: nomenclatorul fără diacritice)."""
    return (s or '').translate(_PLAIN)


def pick_lang(d, lg):
    if isinstance(d, dict):
        v = d.get(lg) or d.get('ro') or ''
    else:
        v = d or ''
    return (plain(v) if lg != 'ru' else v.replace('−', '-'))[:400]


def manifest_titles(folder):
    """{cod: titlul {ro, ru, en}} din pachetele de pe disc — pentru afișare cu diacritice (în bază româna e fără)."""
    out = {}
    for p in list_packages(folder):
        out[p.id] = p.m.get('title', {})
    return out


def _obj(c, reg_nr, kind, name, src_key='', dst_key='', action='', info='', bak_nr=None):
    c.execute("insert into UNA_UPD_OBJ (nr, reg_nr, kind, name, src_key, dst_key, action, info, bak_nr) "
              "values (UNA_UPD_SQ.nextval, :1, :2, :3, :4, :5, :6, :7, :8)",
              [reg_nr, kind, str(name)[:200], str(src_key)[:200], str(dst_key)[:200], action, str(info)[:4000], bak_nr])


def _bak(c, reg_nr, kind, name, otype, text):
    import oracledb
    nr = _seq(c)
    cb = c.connection.cursor()                  # textul vechi poate fi lung: CLOB
    cb.setinputsizes(None, None, None, None, None, oracledb.DB_TYPE_CLOB)
    cb.execute("insert into UNA_UPD_BAK (nr, reg_nr, kind, name, otype, old_text) values (:1, :2, :3, :4, :5, :6)",
               [nr, reg_nr, kind, str(name)[:200], otype, text])
    return nr


def applied(env, upd_id):
    """Rândul activ din registru pentru actualizare (aplicată și neanulată) sau None."""
    for r in reversed(history(env)):
        if r['upd_id'] == upd_id:
            return r if r['status'] in ('APLICAT', 'PROIECT', 'ISTORIC') and not r['rolled_back_at'] else None
    return None


# ====================================================================== configurația sursei
def load_adm(env):
    c = env.cur()
    c.execute('select %s, modified from %s' % (', '.join(ADM_COLS), env.t('A$ADM')))
    rows = {}
    for r in c:
        d = dict(zip(ADM_COLS + ('MODIFIED',), r))
        rows[d['OBJ_ID']] = d
    kids = {}
    for i, r in rows.items():
        kids.setdefault(r['PARENT_ID'], []).append(i)
    return rows, kids


def subtree(kids, root):
    out, stack = [], [root]
    while stack:
        i = stack.pop()
        out.append(i)
        stack.extend(sorted(kids.get(i, []), reverse=True))
    return out


def path(rows, i, n=8):
    out = []
    while i in rows and len(out) < n:
        out.append((rows[i]['NAME0'] or rows[i]['SECTION'] or '?').strip())
        i = rows[i]['PARENT_ID']
    return ' / '.join(reversed(out))


def resolve_root(rows, key):
    key = str(key).strip()
    if key.isdigit() and int(key) in rows:
        return int(key)
    for i, r in rows.items():
        if r['SECTION'] == key:
            return i
    raise RuntimeError(T('m_root_missing', key))


def export_cfg(env, root, rows, kids):
    """Subarborele unui nod: dicționar JSON + lista LOB-urilor (nume fișier, octeți)."""
    ids = subtree(kids, root)
    idset = set(ids)
    c = env.cur()
    props, lobs = {}, []
    for k in range(0, len(ids), 500):
        part = ids[k:k + 500]
        binds = ','.join(':%d' % (j + 1) for j in range(len(part)))
        c.execute('select obj_id, %s from %s where obj_id in (%s)' % (', '.join(ADP_COLS), env.t('A$ADP'), binds), part)
        for r in c:
            props.setdefault(r[0], []).append({k2: enc(v) for k2, v in zip(ADP_COLS, r[1:])})
        c.execute('select obj_id, lob_type, lob_name, lob_value, time_stamp from %s where user_id = 0 and obj_id in (%s)'
                  % (env.t('A$LOB'), binds), part)
        for oid, lt, ln, lv, ts in c:
            data = lv.read() if lv is not None else b''
            fn = 'lob/%d_%d_%s.bin' % (oid, lt, hashlib.sha1((ln or '').encode('utf-8')).hexdigest()[:8])
            lobs.append((oid, {'LOB_TYPE': lt, 'LOB_NAME': ln, 'TIME_STAMP': enc(ts), 'file': fn}, data))
    nodes = []
    for i in ids:
        r = rows[i]
        n = {k: enc(r[k]) for k in ADM_COLS}
        for ref in ('LINK_ID', 'TEMPLATE_ID', 'PARENT_ID'):
            if r[ref] and r[ref] not in idset and r[ref] in rows:
                n[ref + '_SECTION'] = rows[r[ref]]['SECTION']
        n['props'] = props.get(i, [])
        n['lobs'] = [x[1] for x in lobs if x[0] == i]
        nodes.append(n)
    types = sorted({(r['OBJ_TYPE'], r['OBJ_SUBTYPE']) for r in (rows[i] for i in ids)})
    ads, adv = [], []
    for t, st in types:
        c.execute('select obj_type, obj_subtype, name, gr, vtype from %s where obj_type = :1 and obj_subtype = :2' % env.t('A$ADS'), [t, st])
        ads += [list(x) for x in c]
        c.execute('select obj_type, obj_subtype, key, value, text0, text1, text2 from %s where obj_type = :1 and obj_subtype = :2'
                  % env.t('A$ADV'), [t, st])
        adv += [list(x) for x in c]
    return {'root': root, 'section': rows[root]['SECTION'], 'name': rows[root]['NAME0'], 'path': path(rows, root),
            'nodes': nodes, 'ads': ads, 'adv': adv}, [(x[1]['file'], x[2]) for x in lobs]


def refs_of(cfg, lob_bytes, objs):
    """Obiectele DB ale sursei pomenite în proprietăți și în machete (regula AGENTS: se caută și în A$LOB)."""
    names = {n for n, _ in objs}
    words = set()
    for n in cfg['nodes']:
        for p in n['props']:
            for k in ('SVALUE', 'LVALUE', 'VALUE0', 'VALUE1', 'VALUE2'):
                v = p.get(k)
                if isinstance(v, str):
                    words.update(w.upper() for w in IDENT.findall(v))
    for _, b in lob_bytes:
        words.update(w.upper() for w in IDENT.findall(b.decode('latin-1')))
    return sorted(words & names)


# ====================================================================== pachetul
class Package:
    def __init__(self, folder):
        self.dir = folder
        with open(os.path.join(folder, 'manifest.json'), encoding='utf-8') as fh:
            self.m = json.load(fh)

    @property
    def id(self):
        return self.m['id']

    def read(self, rel):
        with open(os.path.join(self.dir, rel), encoding='utf-8') as fh:
            return fh.read()

    def json(self, rel):
        return json.loads(self.read(rel))

    def check(self):
        bad = [rel for rel, h in self.m.get('files', {}).items()
               if not os.path.exists(os.path.join(self.dir, rel)) or sha_file(os.path.join(self.dir, rel)) != h]
        if bad:
            raise RuntimeError(T('m_sha', ', '.join(bad[:5])))
        return self.sha()

    def sha(self):
        h = hashlib.sha256()
        for rel in sorted(self.m.get('files', {})):
            h.update(('%s:%s\n' % (rel, self.m['files'][rel])).encode())
        return h.hexdigest()

    def note(self, lg):
        fn = os.path.join(self.dir, 'NOTE_%s.md' % lg.upper())
        if os.path.exists(fn):
            with open(fn, encoding='utf-8') as fh:
                return fh.read()
        return ''


def finish_manifest(folder, m):
    files = {}
    for base, _, fns in os.walk(folder):
        for fn in fns:
            rel = os.path.relpath(os.path.join(base, fn), folder).replace('\\', '/')
            if rel != 'manifest.json':
                files[rel] = sha_file(os.path.join(base, fn))
    m['files'] = dict(sorted(files.items()))
    with open(os.path.join(folder, 'manifest.json'), 'w', encoding='utf-8') as fh:
        json.dump(m, fh, ensure_ascii=False, indent=1)
    return Package(folder)


def list_packages(folder):
    out = []
    if not os.path.isdir(folder):
        return out
    for d in sorted(os.listdir(folder)):
        if not d.startswith(('_', '.')) and os.path.exists(os.path.join(folder, d, 'manifest.json')):
            try:
                out.append(Package(os.path.join(folder, d)))
            except Exception:  # noqa: BLE001
                pass
    return out


def export_package(src, spec, out_root, target=None, log=log_default):
    """Pachet nou din sursă. spec: id, title{}, legal{}, kind, status, effective, roots[{key, parent_section?, replace?}],
    ddl[{name, type?, mode?}], rows[{table, key[], where, mode?}], sql[{file, undo?, text?, undo_text?}], note{ro,ru,en}.
    Cu target: se adaugă obiectele DB pomenite care lipsesc în țintă și dependențele lor (mod create_if_missing)."""
    folder = os.path.join(out_root, safe(spec['id']))
    if os.path.exists(folder):                 # versiunea precedentă a pachetului nu se șterge
        os.makedirs(os.path.join(out_root, '_old'), exist_ok=True)
        shutil.move(folder, os.path.join(out_root, '_old', safe(spec['id']) + '_' + dt.datetime.now().strftime('%Y%m%d%H%M%S')))
    os.makedirs(folder)
    sd = D.Dict(src)
    objs = sd.objects()
    m = {'id': spec['id'], 'title': spec.get('title', {}), 'legal': spec.get('legal', {}), 'kind': spec.get('kind', 'functional'),
         'status': spec.get('status', 'lege'), 'effective': spec.get('effective'), 'requires': spec.get('requires', []),
         'source': {'profile': src.name, 'label': '%s@%s' % (src.owner, src.db), 'exported': dt.datetime.now().isoformat(sep=' ', timespec='seconds')},
         'items': []}
    n_nodes = n_rows = 0
    refs = set()
    if spec.get('roots'):
        rows, kids = load_adm(src)
        for r in spec['roots']:
            rid = resolve_root(rows, r['key'])
            cfg, lobb = export_cfg(src, rid, rows, kids)
            rel = 'cfg/%d.json' % rid
            os.makedirs(os.path.join(folder, 'cfg', 'lob'), exist_ok=True)
            for fn, b in lobb:
                with open(os.path.join(folder, 'cfg', fn), 'wb') as fh:
                    fh.write(b)
            with open(os.path.join(folder, rel), 'w', encoding='utf-8') as fh:
                json.dump(cfg, fh, ensure_ascii=False, indent=0)
            rf = refs_of(cfg, lobb, objs)
            refs.update(rf)
            item = {'type': 'cfg', 'file': rel, 'root': rid, 'section': cfg['section'], 'name': cfg['name'], 'path': cfg['path'],
                    'nodes': len(cfg['nodes']), 'replace': bool(r.get('replace')), 'refs': rf}
            if r.get('parent_section'):
                item['parent_section'] = r['parent_section']
            m['items'].append(item)
            n_nodes += len(cfg['nodes'])
    want = []
    for x in spec.get('rows', []):             # structura tabelelor de date (coloane lipsă / mai înguste în țintă)
        if x.get('data') is None and (x['table'].upper(), 'TABLE') in objs:
            want.append((x['table'].upper(), 'TABLE', 'align'))
    for x in spec.get('ddl', []):
        name = x['name'].upper()
        types = [x['type'].upper()] if x.get('type') else [t for (n, t) in objs if n == name]
        for t in types:
            want.append((name, t, x.get('mode', 'replace')))
    if target is not None and refs:
        tobj = D.Dict(target).objects()
        tnames = {n for n, _ in tobj}
        need, stack = set(), [n for n in refs if n not in tnames]
        dep = sd.deps({n for n, _ in objs})
        while stack:
            n = stack.pop()
            if n in need or n in tnames:
                continue
            need.add(n)
            stack.extend(r for r in dep.get(n, ()) if r not in tnames)
        trg = sd.triggers_of([n for n in need if (n, 'TABLE') in objs])
        for n in sorted(need | set(trg)):
            for (on, t) in objs:
                if on == n and not any(w[0] == n and w[1] == t for w in want):
                    want.append((n, t, 'create_if_missing'))
    want.sort(key=lambda w: (D.ORDER.index(w[1]) if w[1] in D.ORDER else 99, w[0]))
    os.makedirs(os.path.join(folder, 'ddl'), exist_ok=True)
    trg_on = sd.trigger_status([w[0] for w in want if w[1] == 'TRIGGER'])      # starea triggerelor în sursă
    # rândurile cu listă explicită de coloane («cols») aliniază numai acele coloane ale tabelului, nu toată structura sursei
    only = {x['table'].upper(): {k.upper() for k in x['cols']} for x in spec.get('rows', []) if x.get('cols') and x.get('data') is None}
    for name, t, mode in want:
        txt = sd.get(name, t)
        if txt is None:
            log('  ? %s %s' % (t, name))
            continue
        if t == 'TABLE' and mode == 'align' and name in only:
            keep = [ln for ln in txt.splitlines() if not re.match(r'\s*"([^"]+)"\s', ln) or re.match(r'\s*"([^"]+)"\s', ln).group(1) in only[name]]
            txt = re.sub(r',\s*\n\)', '\n)', '\n'.join(keep) + '\n')
        rel = 'ddl/%s_%s.sql' % (t.replace(' ', '_'), safe(name))
        with open(os.path.join(folder, rel), 'w', encoding='utf-8', newline='\n') as fh:
            fh.write(txt)
        item = {'type': 'ddl', 'name': name, 'otype': t, 'mode': mode, 'file': rel}
        if t == 'TRIGGER' and name in trg_on:
            item['enabled'] = trg_on[name]
        m['items'].append(item)
    for x in spec.get('rows', []):
        if x.get('data') is not None:          # rânduri create aici («prin analogie»), nu luate din sursă
            cols = [k.upper() for k in x['cols']]
            data = [[enc(v) for v in r] for r in x['data']]
        else:
            c = src.cur()
            c.execute('select * from %s%s' % (src.t(x['table'].upper()), (' where ' + x['where']) if x.get('where') else ''))
            cols = [d[0] for d in c.description]
            data = [[enc(v) for v in r] for r in c]
        rel = 'data/%s.json' % safe(x['table'].upper())
        os.makedirs(os.path.join(folder, 'data'), exist_ok=True)
        with open(os.path.join(folder, rel), 'w', encoding='utf-8') as fh:
            json.dump({'table': x['table'].upper(), 'key': [k.upper() for k in x['key']], 'mode': x.get('mode', 'merge'),
                       'cols': cols, 'rows': data}, fh,
                      ensure_ascii=False, indent=0)
        m['items'].append({'type': 'rows', 'table': x['table'].upper(), 'key': [k.upper() for k in x['key']], 'file': rel,
                           'mode': x.get('mode', 'merge'), 'count': len(data)})
        n_rows += len(data)
    for x in spec.get('sql', []):
        os.makedirs(os.path.join(folder, 'sql'), exist_ok=True)
        base = safe(x['name'])
        rel, urel = 'sql/%s.sql' % base, None
        with open(os.path.join(folder, rel), 'w', encoding='utf-8', newline='\n') as fh:
            fh.write(x['text'])
        if x.get('undo_text'):
            urel = 'sql/%s_undo.sql' % base
            with open(os.path.join(folder, urel), 'w', encoding='utf-8', newline='\n') as fh:
                fh.write(x['undo_text'])
        m['items'].append({'type': 'sql', 'name': x['name'], 'file': rel, 'undo': urel, 'title': x.get('title', '')})
    m['refs'] = sorted(refs)
    for lg in ('ro', 'ru', 'en'):
        txt = (spec.get('note') or {}).get(lg)
        if txt:
            with open(os.path.join(folder, 'NOTE_%s.md' % lg.upper()), 'w', encoding='utf-8', newline='\n') as fh:
                fh.write(txt)
    pkg = finish_manifest(folder, m)
    log(T('m_exported', spec['id'], folder, n_nodes, len(want), n_rows))
    return pkg


# ====================================================================== planul
def _tsec(env):
    c = env.cur()
    c.execute("select obj_id, section, parent_id, date_final from A$ADM")
    rows = c.fetchall()
    return {r[1]: r for r in rows}, {r[0]: r for r in rows}


def _map(env, src_label):
    c = env.cur()
    c.execute("select src_id, dst_id from UNA_UPD_MAP where src = :s and active = 'Y'", s=src_label)
    return dict(c.fetchall())


def _active(r):
    return r is not None and (r[3] is None or r[3] > dt.datetime.now())


def _parent(it, root, amap, bysec):
    """Părintele în țintă al rădăcinii copiate: părintele sursei deja adus (UNA_UPD_MAP), secțiunea cerută în manifest
    sau secțiunea părintelui din sursă; altfel None (nodul ajunge la rădăcina arborelui tipului său)."""
    if root.get('PARENT_ID') in amap:
        return amap[root['PARENT_ID']]
    for psec in (it.get('parent_section'), root.get('PARENT_ID_SECTION')):
        if psec and _active(bysec.get(psec)):
            return bysec[psec][0]
    return None


def plan(pkg, env, log=log_default):
    """Ce ar face pachetul în țintă (numai citire). Întoarce lista de rânduri text."""
    ensure_registry(env, log)
    out = [T('p_head', pkg.id, env.label)]
    a = applied(env, pkg.id)
    out.append(T('p_applied', ('%s %s' % (a['status'], a['version'])) if a else '-'))
    src_label = pkg.m['source']['label']
    amap = _map(env, src_label)
    bysec, byid = _tsec(env)
    td = D.Dict(env)
    tobj = td.objects()
    for it in pkg.m['items']:
        if it['type'] == 'cfg':
            dst = amap.get(it['root'])
            old = byid.get(dst) if dst else None
            if not _active(old) and it.get('replace') and _active(bysec.get(it['section'])):
                old = bysec.get(it['section'])
            if _active(old):
                out.append(T('p_cfg_repl', it['name'] or it['section'], it['nodes']))
            elif _active(bysec.get(it['section'])):
                out.append(T('p_cfg_coll', it['section']))
            else:
                root = pkg.json(it['file'])['nodes'][0]
                par = _parent(it, root, amap, bysec)
                pname = '-'
                if par:
                    c = env.cur()
                    c.execute("select name0 || ' [' || section || ']' from A$ADM where obj_id = :i", i=par)
                    pname = c.fetchone()[0]
                out.append(T('p_cfg_new', it['name'] or it['section'], it['nodes'], pname))
        elif it['type'] == 'ddl':
            exists = (it['name'], it['otype']) in tobj
            if not exists:
                st = T('p_new')
            elif it['otype'] == 'TABLE':
                ch = _table_changes(env.cur(), it['name'], pkg.read(it['file']))
                st = ', '.join('%s %s' % (a, b) for a, b, _ in ch) if ch else T('p_keep')
            elif it['mode'] == 'create_if_missing':
                st = T('p_keep')
            else:
                st = T('p_same') if D.norm(td.get(it['name'], it['otype'])) == D.norm(pkg.read(it['file'])) else T('p_diff')
            out.append(T('p_ddl', it['otype'], it['name'], st))
        elif it['type'] == 'rows':
            n, ch, same = _rows_diff(env, pkg.json(it['file']))
            out.append(T('p_rows', it['table'], n, ch, same))
        elif it['type'] == 'sql':
            out.append(T('p_sql', it['name']))
    miss = [n for n in pkg.m.get('refs', []) if not any(k[0] == n for k in tobj)
            and not any(i['type'] == 'ddl' and i['name'] == n for i in pkg.m['items'])]
    if miss:
        out.append(T('p_refs', ', '.join(miss)))
    for line in out:
        log(line)
    return out


def _key_where(key):
    return ' and '.join('%s = :%s' % (k, k) for k in key)


def _groups(data):
    """Mod group_missing: cheia = coloanele grupului; {valorile grupului: nr. rânduri}."""
    idx = [data['cols'].index(k) for k in data['key']]
    out = {}
    for r in data['rows']:
        g = tuple(dec(r[i]) for i in idx)
        out[g] = out.get(g, 0) + 1
    return out


def _rows_diff(env, data):
    c = env.cur()
    new = ch = same = 0
    cols, key = data['cols'], data['key']
    c.execute('select column_name from user_tab_columns where table_name = :t', t=data['table'])
    tcols = {r[0] for r in c}
    use = [x for x in cols if x in tcols]
    if data.get('mode') == 'group_missing':
        for g, n in _groups(data).items():
            c.execute('select count(*) from %s where %s' % (data['table'], _key_where(key)), dict(zip(key, g)))
            if c.fetchone()[0]:
                same += n
            else:
                new += n
        return new, ch, same
    for r in data['rows']:
        row = dict(zip(cols, [dec(v) for v in r]))
        c.execute('select %s from %s where %s' % (', '.join(use), data['table'], _key_where(key)), {k: row[k] for k in key})
        old = c.fetchone()
        if old is None:
            new += 1
        elif [enc(v) for v in old] == [enc(row[x]) for x in use]:
            same += 1
        else:
            ch += 1
    return new, ch, same


# ====================================================================== aplicarea
def _exec_text(c, txt):
    txt = txt.strip()
    if txt.endswith('\n/'):                     # numai terminatorul SQL*Plus pe rând propriu (nu sfârșitul unui comentariu «*/»)
        txt = txt[:-1].rstrip()
    if not re.match(r'(?is)^\s*(create\s+or\s+replace\s+(package|procedure|function|type|trigger))|begin|declare', txt):
        txt = txt.rstrip(';')
    c.execute(txt)


def split_sql(txt):
    """Instrucțiunile unui script: separate de un rând care conține numai «/»."""
    parts, cur = [], []
    for line in txt.replace('\r', '').split('\n'):
        if line.strip() == '/':
            if ''.join(cur).strip():
                parts.append('\n'.join(cur))
            cur = []
        else:
            cur.append(line)
    if ''.join(cur).strip():
        parts.append('\n'.join(cur))
    return parts


def apply(pkg, env, opts=None, log=log_default):
    """Aplică pachetul în țintă. opts: force (re-aplicare), git (commit), push. Întoarce versiunea nouă."""
    opts = opts or {}
    if env.role != 'target':
        raise RuntimeError(T('m_protected', env.db))
    ensure_registry(env, log)
    sha = pkg.check()
    a = applied(env, pkg.id)
    if a and not opts.get('force'):
        raise RuntimeError(T('m_already', pkg.id, a['version']))
    m = pkg.m
    status = 'PROIECT' if m.get('status') == 'proiect' else 'APLICAT'
    eff = dt.datetime.fromisoformat(m['effective']) if m.get('effective') else None
    nr, version = register(env, pkg.id, m.get('title', {}), m.get('kind', ''), 'IN_CURS', m.get('legal', {}), eff,
                           m['source']['label'], sha, note='')
    c = env.cur()
    notes, touched = [], []
    try:
        try:
            c.execute("begin envun4.envsetvalue('a$util','import'); end;")
        except Exception:  # noqa: BLE001
            pass
        td = D.Dict(env)
        tobj = td.objects()
        for it in [i for i in m['items'] if i['type'] == 'ddl']:
            _apply_ddl(pkg, env, c, nr, it, td, tobj, touched, log)
        for it in [i for i in m['items'] if i['type'] == 'rows']:
            _apply_rows(pkg, env, c, nr, it, log)
        for it in [i for i in m['items'] if i['type'] == 'cfg']:
            _apply_cfg(pkg, env, c, nr, it, log, notes)
        for it in [i for i in m['items'] if i['type'] == 'sql']:
            for st in split_sql(pkg.read(it['file'])):
                _exec_text(c, st)
            _obj(c, nr, 'SQL', it['name'], it['file'], it.get('undo') or '', 'RUN')
            log('  sql %s' % it['name'])
        env.con.commit()
        bad = compile_touched(env, touched)
        if bad:
            notes.append(T('m_invalid', ', '.join(bad)))
            log(T('m_invalid', ', '.join(bad)))
        c.execute("update UNA_UPD_REG set status = :s, note = :n where nr = :r", s=status, n=plain('; '.join(notes))[:4000], r=nr)
        env.con.commit()
    except Exception as e:
        env.con.rollback()
        c.execute("update UNA_UPD_REG set status = 'EROARE', note = :n where nr = :r", n=str(e)[:4000], r=nr)
        env.con.commit()
        raise
    finally:
        try:
            c.execute("begin envun4.envsetvalue('a$util', null); end;")
        except Exception:  # noqa: BLE001
            pass
    log(T('m_applied', pkg.id, version))
    if opts.get('git'):
        git_sync(env, pkg, '%s %s: %s' % (version, pkg.id, (m.get('title') or {}).get('ro', '')), nr, push=opts.get('push'), log=log)
    return version


def _apply_ddl(pkg, env, c, nr, it, td, tobj, touched, log):
    name, t = it['name'], it['otype']
    txt = pkg.read(it['file'])
    exists = (name, t) in tobj
    if t == 'TABLE':
        if not exists:
            _exec_text(c, txt)
            _obj(c, nr, 'DDL', name, t, '', 'NEW')
            log('  + TABLE %s' % name)
        else:                                   # coloanele care lipsesc sau sunt mai înguste (nu se îngustează niciodată)
            c.execute('select column_name, data_type, data_length, char_length, char_used from user_tab_columns where table_name = :t', t=name)
            have = {r[0]: r for r in c}
            for line in txt.splitlines():
                mm = re.match(r'\s*"([^"]+)"\s+(.+?),?$', line)
                if not mm:
                    continue
                col, typ = mm.group(1), mm.group(2).replace(' NOT NULL', '')
                if col not in have:
                    c.execute('alter table %s add ("%s" %s)' % (name, col, typ))
                    _obj(c, nr, 'COLUMN', '%s.%s' % (name, col), t, '', 'NEW')
                    log('  + %s.%s %s' % (name, col, typ))
                    continue
                w = re.match(r'(VARCHAR2|CHAR|NVARCHAR2|RAW)\((\d+)( CHAR)?\)$', typ)
                h = have[col]
                cur_len = h[3] if h[4] == 'C' else h[2]
                if w and h[1] == w.group(1) and int(w.group(2)) > (cur_len or 0):
                    old = '%s(%d%s)' % (h[1], cur_len, ' CHAR' if h[4] == 'C' else '')
                    c.execute('alter table %s modify ("%s" %s)' % (name, col, typ))
                    _obj(c, nr, 'COLUMN', '%s.%s' % (name, col), t, old, 'WIDEN', '%s -> %s' % (old, typ))
                    log('  ~ %s.%s %s -> %s' % (name, col, old, typ))
        return
    if exists and it['mode'] == 'create_if_missing':
        return
    old = td.get(name, t) if exists else None
    if old is not None and D.norm(old) == D.norm(txt):
        return
    bak = _bak(c, nr, 'DDL', name, t, old) if old is not None else None
    was = None
    if t == 'TRIGGER':
        c.execute("select status from user_triggers where trigger_name = :n", n=name)
        r = c.fetchone()
        was = r[0] if r else None
    saved = view_triggers(env, name) if (t == 'VIEW' and old is not None) else []
    _exec_text(c, txt)
    restore_view_triggers(env, saved, log)
    if t == 'TRIGGER' and it.get('enabled') is not None:       # starea din sursă (un trigger «_OLD» dezactivat rămâne dezactivat)
        c.execute('alter trigger %s %s' % (name, 'enable' if it['enabled'] else 'disable'))
        now = 'ENABLED' if it['enabled'] else 'DISABLED'
        if was != now:
            _obj(c, nr, 'TRG_STATE', name, was or '', now, 'STATE')
            log('  ! TRIGGER %s: %s -> %s' % (name, was or '(nou)', now))
    touched.append((name, t))
    _obj(c, nr, 'DDL', name, t, '', 'REPLACE' if old is not None else 'NEW', bak_nr=bak)
    log('  %s %s %s' % ('~' if old is not None else '+', t, name))


def view_triggers(env, view):
    """Triggerele INSTEAD OF ale unui view: [(nume, text CREATE, activ)]. Oracle le șterge la CREATE OR REPLACE VIEW,
    de aceea se salvează înainte de înlocuirea view-ului și se recreează după."""
    c = env.cur()
    c.execute("select trigger_name, status from user_triggers where table_name = :v and base_object_type = 'VIEW'", v=view)
    td = D.Dict(env)
    return [(n, td.get(n, 'TRIGGER'), s == 'ENABLED') for n, s in c.fetchall()]


def restore_view_triggers(env, saved, log=log_default):
    c = env.cur()
    for n, txt, on in saved:
        c.execute("select count(*) from user_triggers where trigger_name = :n", n=n)
        if c.fetchone()[0] or not txt:
            continue
        _exec_text(c, txt)
        if not on:
            c.execute('alter trigger %s disable' % n)
        log('  = TRIGGER %s (al view-ului, recreat)' % n)


def _table_changes(c, name, txt):
    """[(acțiune, coloană, tip)] pentru o tabelă existentă: + coloană lipsă, ~ coloană text mai îngustă în țintă."""
    c.execute('select column_name, data_type, data_length, char_length, char_used from user_tab_columns where table_name = :t', t=name)
    have = {r[0]: r for r in c}
    out = []
    for line in txt.splitlines():
        mm = re.match(r'\s*"([^"]+)"\s+(.+?),?$', line)
        if not mm:
            continue
        col, typ = mm.group(1), mm.group(2).replace(' NOT NULL', '')
        if col not in have:
            out.append(('+', col, typ))
            continue
        w = re.match(r'(VARCHAR2|CHAR|NVARCHAR2|RAW)\((\d+)( CHAR)?\)$', typ)
        h = have[col]
        if w and h[1] == w.group(1) and int(w.group(2)) > ((h[3] if h[4] == 'C' else h[2]) or 0):
            out.append(('~', col, typ))
    return out


def compile_touched(env, touched):
    c = env.cur()
    for _ in range(2):
        c.execute("select object_name, object_type from user_objects where status = 'INVALID'")
        inv = [r for r in c.fetchall() if (r[0], r[1]) in set(touched) or (r[0], r[1].replace(' BODY', '')) in set(touched)]
        for n, t in inv:
            try:
                if t == 'PACKAGE BODY':
                    c.execute('alter package %s compile body' % n)
                elif t == 'TYPE BODY':
                    c.execute('alter type %s compile body' % n)
                else:
                    c.execute('alter %s %s compile' % (t, n))
            except Exception:  # noqa: BLE001
                pass
    c.execute("select object_type || ' ' || object_name, object_name, object_type from user_objects where status = 'INVALID'")
    ts = set(touched)
    return [r[0] for r in c if (r[1], r[2]) in ts or (r[1], r[2].replace(' BODY', '')) in ts]


def _lob_sizes(data, use):
    """Tipurile de legare pentru coloanele cu valori lungi: octeți -> BLOB, text peste 4000 -> CLOB."""
    import oracledb
    out = {}
    for x in use:
        i = data['cols'].index(x)
        for r in data['rows']:
            v = dec(r[i])
            if isinstance(v, (bytes, bytearray)):
                out[x] = oracledb.DB_TYPE_BLOB
            elif isinstance(v, str) and len(v.encode('utf-8')) > 4000:
                out[x] = oracledb.DB_TYPE_CLOB
    return out


def _apply_rows(pkg, env, c, nr, it, log):
    data = pkg.json(it['file'])
    c = env.cur()                               # cursor propriu: tipurile de legare nu trec la alte instrucțiuni
    tab, key, cols = data['table'], data['key'], data['cols']
    c.execute('select column_name from user_tab_columns where table_name = :t', t=tab)
    tcols = {r[0] for r in c}
    use = [x for x in cols if x in tcols]
    ins = upd = 0
    lob = _lob_sizes(data, use)

    def ins_exec(vals):
        ci = env.cur()
        if lob:
            ci.setinputsizes(*[lob.get(x) for x in use])
        ci.execute('insert into %s (%s) values (%s)' % (tab, ', '.join(use), ', '.join(':%d' % (i + 1) for i in range(len(use)))), vals)
    if data.get('mode', it.get('mode')) == 'group_missing':      # grupurile care lipsesc se inserează întregi
        idx = [cols.index(k) for k in key]
        for g in _groups(data):
            kv = dict(zip(key, g))
            c.execute('select count(*) from %s where %s' % (tab, _key_where(key)), kv)
            if c.fetchone()[0]:
                continue
            rows = [r for r in data['rows'] if tuple(dec(r[i]) for i in idx) == g]
            for r in rows:
                row = dict(zip(cols, [dec(v) for v in r]))
                ins_exec([row[x] for x in use])
            _obj(c, nr, 'ROW', tab, json.dumps({k: enc(v) for k, v in kv.items()}, ensure_ascii=False), '', 'INSERT', '%d rânduri' % len(rows))
            ins += len(rows)
        log('  data %s: +%d (grupuri noi)' % (tab, ins))
        return
    for r in data['rows']:
        row = dict(zip(cols, [dec(v) for v in r]))
        kv = {k: row[k] for k in key}
        c.execute('select %s from %s where %s' % (', '.join(use), tab, _key_where(key)), kv)
        old = c.fetchone()
        kj = json.dumps({k: enc(v) for k, v in kv.items()}, ensure_ascii=False)
        if old is None:
            ins_exec([row[x] for x in use])
            _obj(c, nr, 'ROW', tab, kj, '', 'INSERT')
            ins += 1
        elif it.get('mode') != 'insert_missing' and [enc(v) for v in old] != [enc(row[x]) for x in use]:
            bak = _bak(c, nr, 'ROW', tab, 'ROW', json.dumps({'key': key, 'cols': use, 'row': [enc(v) for v in old]}, ensure_ascii=False))
            sets = [x for x in use if x not in key]
            cu = env.cur()
            if lob:
                cu.setinputsizes(**{x: lob[x] for x in sets if x in lob})
            cu.execute('update %s set %s where %s' % (tab, ', '.join('%s = :%s' % (x, x) for x in sets), _key_where(key)),
                       {x: row[x] for x in use})
            _obj(c, nr, 'ROW', tab, kj, '', 'UPDATE', bak_nr=bak)
            upd += 1
    log('  data %s: +%d, ~%d' % (tab, ins, upd))


def _apply_cfg(pkg, env, c, nr, it, log, notes):
    import oracledb
    cfg = pkg.json(it['file'])
    src_label = pkg.m['source']['label']
    amap = _map(env, src_label)
    bysec, byid = _tsec(env)
    nodes = cfg['nodes']
    root = nodes[0]
    stamp = dt.datetime.now().strftime('%y%m%d%H%M')
    # înlocuire: nodul copiat anterior din aceeași sursă (UNA_UPD_MAP) sau, la cerere, cel cu același SECTION
    dst_old = amap.get(root['OBJ_ID'])
    old = byid.get(dst_old) if dst_old else None
    if not _active(old) and it.get('replace') and _active(bysec.get(root['SECTION'])):
        old = bysec.get(root['SECTION'])
    parent = None
    if _active(old):
        c.execute("select obj_id, section, date_final from A$ADM start with obj_id = :r connect by prior obj_id = parent_id", r=old[0])
        olds = c.fetchall()
        bak = _bak(c, nr, 'CFG_OLD', old[1], 'A$ADM', json.dumps([[i, s, enc(d)] for i, s, d in olds], ensure_ascii=False))
        sfx = ':OLD' + stamp
        c.execute("update A$ADM set section = substr(section, 1, %d) || '%s' where obj_id in (select obj_id from A$ADM start with obj_id = :r "
                  "connect by prior obj_id = parent_id)" % (100 - len(sfx), sfx), r=old[0])
        c.execute("update A$ADM set date_final = trunc(sysdate) - 1 where obj_id = :r", r=old[0])
        _obj(c, nr, 'CFG_OLD', old[1], '', old[0], 'DEACTIVATE', '%d noduri' % len(olds), bak)
        parent = old[2]
        bysec, byid = _tsec(env)
        log('  - %s (OBJ_ID %d, %d noduri) dezactivat' % (old[1], old[0], len(olds)))
    else:
        parent = _parent(it, root, amap, bysec)
    new_map, renamed = {}, []
    for n in nodes:
        sec = n['SECTION']
        if sec in bysec:
            sec = (sec[:100 - 8] + ':U' + stamp[-6:])[:100]
            renamed.append(n['SECTION'])
        par = parent if n is root else new_map.get(n['PARENT_ID'])

        def ref(col):
            v = n[col]
            if v is None:
                return None
            if v in new_map:
                return new_map[v]
            if v in amap:
                return amap[v]
            s = n.get(col + '_SECTION')
            return bysec[s][0] if s and s in bysec else None
        nid = c.var(int)
        c.execute("insert into A$ADM (obj_id, sys_id, obj_type, obj_subtype, link_id, parent_id, template_id, name0, name1, name2, "
                  "section, nrord, date_begin, date_final) values (a$adm$sq.nextval, :1, :2, :3, :4, :5, :6, :7, :8, :9, :10, :11, :12, :13) "
                  "returning obj_id into :14",
                  [n['SYS_ID'], n['OBJ_TYPE'], n['OBJ_SUBTYPE'], ref('LINK_ID'), par, ref('TEMPLATE_ID'), n['NAME0'], n['NAME1'],
                   n['NAME2'], sec, n['NRORD'], dec(n['DATE_BEGIN']), dec(n['DATE_FINAL']), nid])
        new_map[n['OBJ_ID']] = nid.getvalue()[0]
        bysec[sec] = (new_map[n['OBJ_ID']], sec, par, None)
    ins = ('insert into A$ADP (obj_id, %s) values (:1, %s)' % (', '.join(ADP_COLS), ', '.join(':%d' % (i + 2) for i in range(len(ADP_COLS)))))
    ca = env.cur()
    ca.setinputsizes(None, *([None] * 11), oracledb.DB_TYPE_CLOB, None, oracledb.DB_TYPE_BLOB)
    batch = []
    for n in nodes:
        for p in n['props']:
            batch.append([new_map[n['OBJ_ID']]] + [dec(p.get(k)) for k in ADP_COLS])
    for i in range(0, len(batch), 200):
        ca.executemany(ins, batch[i:i + 200])
    nl = 0
    cl = env.cur()
    for n in nodes:
        for lb in n['lobs']:
            with open(os.path.join(pkg.dir, 'cfg', lb['file']), 'rb') as fh:
                data = fh.read()
            cl.setinputsizes(None, None, None, oracledb.DB_TYPE_BLOB, None)
            cl.execute("insert into A$LOB (obj_id, user_id, lob_type, lob_name, lob_value, time_stamp) values (:1, 0, :2, :3, :4, :5)",
                      [new_map[n['OBJ_ID']], lb['LOB_TYPE'], lb['LOB_NAME'], data, dec(lb['TIME_STAMP'])])
            nl += 1
    c.execute("select obj_type, obj_subtype, key from A$ADS")
    have = set(c.fetchall())
    for t, st, name, gr, vt in cfg.get('ads', []):
        if (t, st, (name or '').upper()) not in have:
            try:
                c.execute("insert into A$ADS (obj_type, obj_subtype, name, gr, vtype) values (:1, :2, :3, :4, :5)", [t, st, name, gr, vt])
            except Exception:  # noqa: BLE001
                pass
    c.execute("select obj_type, obj_subtype, key, value from A$ADV")
    havev = set(c.fetchall())
    for r in cfg.get('adv', []):
        if tuple(r[:4]) not in havev:
            c.execute("insert into A$ADV (obj_type, obj_subtype, key, value, text0, text1, text2) values (:1, :2, :3, :4, :5, :6, :7)", r)
    # corespondențele OBJ_ID sursă -> țintă (cele vechi se păstrează în copia de rezervă)
    c.execute("select src_id, dst_id, reg_nr, active from UNA_UPD_MAP where src = :s", s=src_label)
    prev = {r[0]: r for r in c}
    oldmap = [[k, prev[k][1], prev[k][2], prev[k][3]] for k in new_map if k in prev]
    bak = _bak(c, nr, 'MAP', src_label, 'UNA_UPD_MAP', json.dumps(oldmap)) if oldmap else None
    for s, d in new_map.items():
        if s in prev:
            c.execute("update UNA_UPD_MAP set dst_id = :d, reg_nr = :r, active = 'Y', ts = sysdate where src = :s and src_id = :i",
                      d=d, r=nr, s=src_label, i=s)
        else:
            c.execute("insert into UNA_UPD_MAP (src, src_id, dst_id, reg_nr) values (:1, :2, :3, :4)", [src_label, s, d, nr])
    _obj(c, nr, 'CFG_NEW', root['SECTION'], root['OBJ_ID'], new_map[root['OBJ_ID']], 'INSERT',
         '%d noduri, %d machete; sufix: %s' % (len(nodes), nl, ', '.join(renamed[:20])), bak)
    if renamed:
        notes.append('sufix: ' + ', '.join(renamed[:10]))
    log('  + %s: %d noduri, %d proprietăți, %d machete (OBJ_ID %d)' % (root['SECTION'], len(nodes), len(batch), nl, new_map[root['OBJ_ID']]))


# ====================================================================== anularea
def rollback(env, upd_id, opts=None, log=log_default):
    opts = opts or {}
    ensure_registry(env, log)
    a = applied(env, upd_id)
    if not a or a['status'] == 'ISTORIC':
        raise RuntimeError(T('m_not_applied', upd_id))
    nr = a['nr']
    c = env.cur()
    c.execute("select nr, kind, name, src_key, dst_key, action, bak_nr from UNA_UPD_OBJ where reg_nr = :r order by nr desc", r=nr)
    items = c.fetchall()
    kept_rows, kept_obj, trg_states = [], [], []
    stamp = dt.datetime.now().strftime('%y%m%d%H%M')

    def bak(n):
        c.execute("select old_text from UNA_UPD_BAK where nr = :n", n=n)
        r = c.fetchone()
        return r[0].read() if r and hasattr(r[0], 'read') else (r[0] if r else None)
    for onr, kind, name, sk, dk, action, bnr in items:
        if kind == 'SQL' and dk:
            pkg_dir = opts.get('pkg_dir')
            if pkg_dir and os.path.exists(os.path.join(pkg_dir, dk)):
                with open(os.path.join(pkg_dir, dk), encoding='utf-8') as fh:
                    for st in split_sql(fh.read()):
                        _exec_text(c, st)
                log('  undo %s' % name)
        elif kind == 'CFG_NEW':
            root = int(dk)
            sfx = ':X' + stamp
            c.execute("update A$ADM set section = substr(section, 1, %d) || '%s' where obj_id in (select obj_id from A$ADM start with obj_id = :r "
                      "connect by prior obj_id = parent_id)" % (100 - len(sfx), sfx), r=root)
            c.execute("update A$ADM set date_final = trunc(sysdate) - 1 where obj_id = :r", r=root)
            if bnr:
                for s, d, rn, act in json.loads(bak(bnr)):
                    c.execute("update UNA_UPD_MAP set dst_id = :d, reg_nr = :r, active = :a where src = :s and src_id = :i",
                              d=d, r=rn, a=act, s=a['source'], i=s)
            c.execute("update UNA_UPD_MAP set active = 'N' where reg_nr = :r", r=nr)
            log('  - %s (OBJ_ID %d) dezactivat' % (name, root))
        elif kind == 'CFG_OLD' and bnr:
            for i, s, d in json.loads(bak(bnr)):
                c.execute("update A$ADM set section = :s, date_final = :d where obj_id = :i", s=s, d=dec(d), i=i)
            log('  + %s readus' % name)
        elif kind == 'TRG_STATE':
            if sk in ('ENABLED', 'DISABLED'):         # după readucerea textelor (CREATE OR REPLACE activează triggerul)
                trg_states.append((name, sk))
        elif kind == 'DDL' and action == 'REPLACE' and bnr:
            saved = view_triggers(env, name) if sk == 'VIEW' else []
            _exec_text(c, bak(bnr))
            restore_view_triggers(env, saved, log)
            log('  ~ %s %s readus' % (sk, name))
        elif kind in ('DDL', 'COLUMN') and action in ('NEW', 'WIDEN'):
            kept_obj.append(name + (' (%s)' % action.lower() if action == 'WIDEN' else ''))
        elif kind == 'ROW' and action == 'UPDATE' and bnr:
            b = json.loads(bak(bnr))
            row = dict(zip(b['cols'], [dec(v) for v in b['row']]))
            sets = [x for x in b['cols'] if x not in b['key']]
            c.execute('update %s set %s where %s' % (name, ', '.join('%s = :%s' % (x, x) for x in sets), _key_where(b['key'])), row)
        elif kind == 'ROW' and action == 'INSERT':
            kept_rows.append('%s %s' % (name, sk))
    for name, st in trg_states:
        c.execute('alter trigger %s %s' % (name, 'enable' if st == 'ENABLED' else 'disable'))
    env.con.commit()
    notes = []
    if kept_rows:
        notes.append(T('m_kept_rows', '; '.join(kept_rows[:20])))
    if kept_obj:
        notes.append(T('m_kept_obj', ', '.join(kept_obj[:30])))
    for n in notes:
        log(n)
    c.execute("update UNA_UPD_REG set status = 'ANULAT', rolled_back_at = sysdate, note = substr(note || ' | ' || :n, 1, 4000) where nr = :r",
              n=plain('; '.join(notes)), r=nr)
    env.con.commit()
    rnr, version = register(env, upd_id + ':anulare', {'ro': 'Anularea ' + upd_id, 'ru': 'Откат ' + upd_id, 'en': 'Rollback of ' + upd_id},
                            'anulare', 'APLICAT', source=a['source'], note='; '.join(notes))
    log(T('m_rolled', upd_id, version))
    if opts.get('git'):
        git_sync(env, None, '%s anulare %s' % (version, upd_id), rnr, push=opts.get('push'), log=log)
    return version


# ====================================================================== ce e nou în sursă
def scan_new(src, env, since, types=(1, 2, 3, 4)):
    """Nodurile sursei modificate după data dată: LIPSESTE / MAI_NOU / LA_ZI față de țintă (după UNA_UPD_MAP sau SECTION)."""
    srows, _ = load_adm(src)
    trows, _ = load_adm(env)
    tsec = {r['SECTION']: r for r in trows.values()}
    try:
        amap = _map(env, '%s@%s' % (src.owner, src.db))
    except Exception:  # noqa: BLE001
        amap = {}
    out = []
    for i, r in srows.items():
        if r['OBJ_TYPE'] not in types or not r['MODIFIED'] or r['MODIFIED'] < since:
            continue
        if r['DATE_FINAL'] and r['DATE_FINAL'] < dt.datetime.now():
            continue
        t = trows.get(amap.get(i)) or tsec.get(r['SECTION'])
        if t is None:
            st = 'LIPSESTE'
        elif not t['MODIFIED'] or t['MODIFIED'] < r['MODIFIED']:
            st = 'MAI_NOU'
        else:
            st = 'LA_ZI'
        out.append({'id': i, 'section': r['SECTION'], 'type': TYPES.get(r['OBJ_TYPE'], r['OBJ_TYPE']), 'modified': r['MODIFIED'],
                    'state': st, 'path': path(srows, i)})
    out.sort(key=lambda x: x['modified'], reverse=True)
    return out


# ====================================================================== git
def _git(repo, *args):
    p = subprocess.run(['git', '-C', repo] + list(args), capture_output=True, text=True, encoding='utf-8', errors='replace')
    if p.returncode != 0:
        raise RuntimeError('git %s: %s' % (args[0], (p.stderr or p.stdout).strip()[-400:]))
    return p.stdout.strip()


def git_sync(env, pkg, message, reg_nr, push=False, log=log_default):
    """Depozitul git al configurației: pachetul în packages/, registrul în REGISTRY.json + CHANGELOG_*.md, VERSION; commit + tag."""
    repo = env.prof.get('git')
    if not repo:
        log(T('m_git_none'))
        return None
    if not os.path.isdir(os.path.join(repo, '.git')):
        os.makedirs(repo, exist_ok=True)
        _git(repo, 'init')
        _git(repo, 'config', 'user.name', 'UNA upd')
        _git(repo, 'config', 'user.email', 'una-upd@localhost')
        with open(os.path.join(repo, 'README.md'), 'w', encoding='utf-8') as fh:
            fh.write('# %s\n\nDepozitul actualizărilor configurației UNA %s (registrul, pachetele aplicate). '
                     'Se scrie de `una_upd`.\n' % (env.label, env.label))
    if pkg is not None:
        dst = os.path.join(repo, 'packages', safe(pkg.id))
        if os.path.exists(dst):
            shutil.rmtree(dst)
        shutil.copytree(pkg.dir, dst)
    hist = history(env)
    with open(os.path.join(repo, 'REGISTRY.json'), 'w', encoding='utf-8') as fh:
        json.dump([{k: (v.isoformat(sep=' ') if isinstance(v, dt.datetime) else v) for k, v in r.items()} for r in hist], fh,
                  ensure_ascii=False, indent=1)
    for lg in ('ro', 'ru', 'en'):
        with open(os.path.join(repo, 'CHANGELOG_%s.md' % lg.upper()), 'w', encoding='utf-8', newline='\n') as fh:
            fh.write(changelog_md(env.label, hist, lg))
    ver = current_version(env)
    with open(os.path.join(repo, 'VERSION'), 'w', encoding='utf-8') as fh:
        fh.write(ver + '\n')
    _git(repo, 'add', '-A')
    if not _git(repo, 'status', '--porcelain'):
        log(T('m_git', 'nimic de comis'))
        return None
    _git(repo, 'commit', '-q', '-m', message)
    _git(repo, 'tag', '-f', 'v' + ver)
    commit = _git(repo, 'rev-parse', '--short', 'HEAD')
    c = env.cur()
    c.execute("update UNA_UPD_REG set git_commit = :g where nr = :r", g=commit, r=reg_nr)
    env.con.commit()
    log(T('m_git', 'commit %s, tag v%s' % (commit, ver)))
    if push or env.prof.get('git_push'):
        remotes = _git(repo, 'remote')
        if remotes:
            _git(repo, 'push', remotes.split()[0], 'HEAD')
            _git(repo, 'push', '-f', remotes.split()[0], 'refs/tags/v' + ver)
            log(T('m_git', 'push ' + remotes.split()[0]))
    return commit


HEAD = {'ro': ('Versiunea', 'Cod', 'Denumirea', 'Tipul', 'Starea', 'Aplicat', 'Commit'),
        'ru': ('Версия', 'Код', 'Название', 'Тип', 'Состояние', 'Применено', 'Коммит'),
        'en': ('Version', 'Code', 'Title', 'Kind', 'Status', 'Applied', 'Commit')}
TITLE = {'ro': 'Registrul actualizărilor', 'ru': 'Реестр обновлений', 'en': 'Update registry'}


def changelog_md(label, hist, lg):
    h = HEAD[lg]
    out = ['# %s — %s' % (TITLE[lg], label), '', '| %s |' % ' | '.join(h), '|%s' % ('---|' * len(h))]
    for r in reversed(hist):
        out.append('| %s | %s | %s | %s | %s | %s | %s |' % (
            r['version'] or '', r['upd_id'], (r['title_' + lg] or r['title_ro'] or '').replace('|', '/'), r['kind'] or '',
            r['status'] or '', r['applied_at'].strftime('%Y-%m-%d %H:%M') if r['applied_at'] else '', r['git_commit'] or ''))
    return '\n'.join(out) + '\n'
