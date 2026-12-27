r"""Actualizări UNA din linia de comandă (aceleași operații ca fereastra gui.py). Mesajele — după UNA_LANG (ro / ru / en).

    python upd.py profiles
    python upd.py scan <sursa> <tinta> AAAA-LL-ZZ            # ce e nou în sursă față de țintă
    python upd.py export <sursa> <spec.json> [--target <tinta>]  # pachet nou (cu --target: și obiectele DB care lipsesc)
    python upd.py plan <folder_pachet> <tinta>
    python upd.py apply <folder_pachet> <tinta> [--git] [--push] [--force]
    python upd.py rollback <cod> <tinta> [--git] [--pkg <folder_pachet>]
    python upd.py registry <tinta> [--html fisier.html]
    python upd.py gitsync <tinta>                                # registrul în git (+ push dacă profilul are git_push)
Profilurile — profiles.json (fără parole).
"""
import datetime as dt
import json
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
sys.stdout.reconfigure(encoding='utf-8', errors='replace')
import conn  # noqa: E402
import core  # noqa: E402
import report  # noqa: E402
from i18n import T  # noqa: E402


def flag(a, name):
    if name in a:
        a.remove(name)
        return True
    return False


def opt(a, name):
    if name in a:
        i = a.index(name)
        v = a[i + 1]
        del a[i:i + 2]
        return v
    return None


def main(a):
    if not a:
        sys.exit(__doc__)
    cmd = a.pop(0)
    cfg = conn.load()
    if cmd == 'profiles':
        for k, p in cfg['profiles'].items():
            print('%-22s %-7s %s' % (k, p.get('role'), p.get('title', '')))
    elif cmd == 'scan':
        src, dst = conn.Env(a[0], cfg), conn.Env(a[1], cfg)
        since = dt.datetime.fromisoformat(a[2])
        rows = core.scan_new(src, dst, since)
        print(T('m_scan', a[2], len(rows)))
        for r in rows:
            print('%s\t%s\t%s\t%s\t%s\t%s' % (r['modified'].strftime('%Y-%m-%d'), r['type'], r['state'], r['id'], r['section'], r['path'][:150]))
    elif cmd == 'export':
        tgt = opt(a, '--target')
        src = conn.Env(a[0], cfg)
        with open(a[1], encoding='utf-8') as fh:
            spec = json.load(fh)
        core.export_package(src, spec, cfg['packages_dir'], conn.Env(tgt, cfg) if tgt else None)
    elif cmd == 'plan':
        core.plan(core.Package(a[0]), conn.Env(a[1], cfg))
    elif cmd == 'apply':
        o = {'git': flag(a, '--git'), 'push': flag(a, '--push'), 'force': flag(a, '--force')}
        core.apply(core.Package(a[0]), conn.Env(a[1], cfg), o)
    elif cmd == 'rollback':
        o = {'git': flag(a, '--git'), 'push': flag(a, '--push'), 'pkg_dir': opt(a, '--pkg')}
        core.rollback(conn.Env(a[1], cfg), a[0], o)
    elif cmd == 'gitsync':                     # registrul curent în git-ul configurației (+ push, dacă profilul are git_push)
        env = conn.Env(a[0], cfg)
        hist = core.history(env)
        core.git_sync(env, None, '%s sincronizarea registrului' % core.current_version(env), hist[-1]['nr'])
    elif cmd == 'registry':
        fn = opt(a, '--html')
        env = conn.Env(a[0], cfg)
        core.ensure_registry(env)
        hist = core.history(env)
        print(T('version', core.current_version(env)))
        for r in hist:
            print('%-14s %-28s %-9s %-16s %s' % (r['version'], r['upd_id'], r['status'], r['applied_at'].strftime('%Y-%m-%d %H:%M'),
                                                r['title_' + __import__('i18n').lang()] or r['title_ro']))
        if fn:
            os.makedirs(os.path.dirname(os.path.abspath(fn)), exist_ok=True)
            with open(fn, 'w', encoding='utf-8') as fh:
                fh.write(report.registry_html(env.label, hist, core.current_version(env)))
            print(T('m_report', fn))
    else:
        sys.exit(__doc__)


if __name__ == '__main__':
    main(sys.argv[1:])
