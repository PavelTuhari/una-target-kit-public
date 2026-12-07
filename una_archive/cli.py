"""Консольный интерфейс una_archive."""
import argparse
import json
import os
import sys
import time

from . import config as C
from . import dpump as D
from . import logparse as L
from . import packager as P
from . import remote as R


def _print_table(rows, cols):
    w = {c: max(len(c), *(len(str(r.get(c, ''))) for r in rows)) if rows else len(c) for c in cols}
    print('  '.join(c.ljust(w[c]) for c in cols))
    print('  '.join('-' * w[c] for c in cols))
    for r in rows:
        print('  '.join(str(r.get(c, '')).ljust(w[c]) for c in cols))


def main(argv=None):
    sys.stdout.reconfigure(encoding='utf-8', errors='replace')
    ap = argparse.ArgumentParser(prog='python -m una_archive',
                                 description='Архивы схем UNA: задания Data Pump на сервере, логи, сборка архива с документацией.')
    ap.add_argument('--config', help='файл настроек (по умолчанию una_archive.json рядом с пакетом)')
    sub = ap.add_subparsers(dest='cmd')
    sub.add_parser('gui', help='окно управления')
    sub.add_parser('config', help='показать настройки и профили')
    sp = sub.add_parser('jobs', help='задания Data Pump на сервере')
    sp.add_argument('--ours', action='store_true', help='только свои (UNAARCH_*, TC01_*)')
    sp = sub.add_parser('export', help='запустить выгрузку фоном на сервере')
    sp.add_argument('profile')
    sp.add_argument('--part', choices=('main', 'aux', 'both'), default='both')
    sp = sub.add_parser('status', help='ход задания')
    sp.add_argument('tag')
    sp.add_argument('--wait', action='store_true', help='ждать завершения (опрос раз в 30 с)')
    sp = sub.add_parser('log', help='лог задания на сервере (разбор)')
    sp.add_argument('tag')
    sp.add_argument('--raw', action='store_true', help='весь лог как есть')
    sp.add_argument('--tail', type=int, help='последние N строк')
    sp = sub.add_parser('show-log', help='разбор локального лога expdp/impdp')
    sp.add_argument('file')
    sp.add_argument('--tables', action='store_true', help='все таблицы со строками')
    sub.add_parser('remote-files', help='файлы архивации на сервере')
    sp = sub.add_parser('stop', help='остановить СВОЁ задание')
    sp.add_argument('tag')
    sp = sub.add_parser('pack', help='скачать завершённые выгрузки и собрать архив с документацией')
    sp.add_argument('profile')
    sp.add_argument('--main', required=True, help='тег выгрузки основных схем')
    sp.add_argument('--aux', help='тег выгрузки вспомогательных схем')
    sp.add_argument('--name', help='имя архива')
    sp.add_argument('--no-7z', action='store_true')
    sub.add_parser('list', help='локальные архивы')
    sp = sub.add_parser('verify', help='проверить архив (SHA-256, 7z t)')
    sp.add_argument('path')
    sp = sub.add_parser('deps', help='от каких схем зависят схемы профиля (только чтение)')
    sp.add_argument('profile')
    a = ap.parse_args(argv)
    cfg = C.load(a.config)

    if a.cmd in (None, 'gui'):
        if a.cmd is None and sys.stdin and sys.stdin.isatty():
            ap.print_help()
            return 0
        from . import gui
        return gui.run(cfg)
    try:
        if a.cmd == 'config':
            print(json.dumps({k: v for k, v in cfg.items() if k != 'ssh_host'}, ensure_ascii=False, indent=2))
            print('ssh_host: %s' % ('задан' if cfg.get('ssh_host') else 'НЕ ЗАДАН'))
        elif a.cmd == 'jobs':
            _print_table(D.jobs(cfg, a.ours), ['owner', 'job', 'operation', 'mode', 'state', 'degree'])
        elif a.cmd == 'export':
            parts = ['main', 'aux'] if a.part == 'both' else [a.part]
            for p in parts:
                if p == 'aux' and not cfg['profiles'][a.profile].get('aux'):
                    continue
                print('%s: запущено задание %s' % (p, D.start_export(cfg, a.profile, p)))
        elif a.cmd == 'status':
            while True:
                pr = D.progress(cfg, a.tag)
                print(pr['state'] or '(нет файлов)')
                for l in pr['longops']:
                    print('  ход: ' + l)
                if not a.wait or 'STATE=DONE' in pr['state']:
                    break
                time.sleep(30)
        elif a.cmd == 'log':
            text = D.fetch_log(cfg, a.tag, a.tail)
            print(text if (a.raw or a.tail) else L.summary_text(L.parse(text)))
        elif a.cmd == 'show-log':
            p = L.parse(L.read_log(a.file))
            print(L.summary_text(p))
            if a.tables:
                _print_table([dict(t, rows=t['rows']) for t in sorted(p['tables'], key=lambda t: (t['owner'], -t['rows']))],
                             ['owner', 'table', 'rows', 'size'])
        elif a.cmd == 'remote-files':
            print('\n'.join(D.list_remote(cfg)))
        elif a.cmd == 'stop':
            print(D.stop(cfg, a.tag.upper()))
        elif a.cmd == 'pack':
            tags = {'main': a.main.upper()}
            if a.aux:
                tags['aux'] = a.aux.upper()
            root, out = P.build(cfg, a.profile, tags, a.name, not a.no_7z)
            print('архив: %s\nпапка: %s' % (out, root))
            ok, msgs = P.verify(root, cfg)
            print('\n'.join(msgs))
        elif a.cmd == 'list':
            rows = [dict(r, size=L.human(r['size'])) for r in P.list_local(cfg)]
            _print_table(rows, ['name', 'kind', 'size', 'mtime', 'title'])
        elif a.cmd == 'verify':
            ok, msgs = P.verify(a.path, cfg)
            print('\n'.join(msgs))
            return 0 if ok else 1
        elif a.cmd == 'deps':
            prof = cfg['profiles'][a.profile]
            owners = "','".join(C.check_schemas(cfg, prof['schemas']))
            rows = R.query(cfg, "select owner||'|'||referenced_owner||'|'||referenced_type||'|'||count(*) from dba_dependencies "
                                "where owner in ('%s') and referenced_owner not in ('%s','SYS','PUBLIC') "
                                "group by owner, referenced_owner, referenced_type order by 1" % (owners, owners))
            print('\n'.join(rows) or '(нет)')
    except (R.RemoteError, ValueError, KeyError, OSError) as e:
        print('ОШИБКА: %s' % e, file=sys.stderr)
        return 2
    return 0
