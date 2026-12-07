"""Настройки una_archive: профили схем, сервер, каталоги.

Файл настроек — una_archive.json рядом с пакетом (или путь в UNA_ARCHIVE_CONFIG). В git лежит только
una_archive.example.json: адрес сервера и путь к ключу SSH — локальные данные, в репозиторий не попадают.
"""
import os as _kos, sys as _ksys  # noqa: E401
_ksys.path.insert(0, _kos.path.dirname(_kos.path.abspath(__file__)))
import kitcfg  # noqa: E402,F401
import json
import os
import re

HERE = os.path.dirname(os.path.abspath(__file__))
DEFAULT_PATH = os.path.join(os.path.dirname(HERE), 'una_archive.json')

DEFAULTS = {
    # SSH к серверу базы (root по ключу; владелец разрешил действия DBA этим ключом)
    'ssh_host': '',                       # адрес сервера proddb — только в локальном файле
    'ssh_user': 'root',
    'ssh_key': os.path.join(os.path.expanduser('~'), '.ssh', 'tc_archive_rsa'),
    'ssh_exe': os.path.join(os.environ.get('SystemRoot', r'C:\Windows'), 'System32', 'OpenSSH', 'ssh.exe'),
    'scp_exe': os.path.join(os.environ.get('SystemRoot', r'C:\Windows'), 'System32', 'OpenSSH', 'scp.exe'),
    'oracle_os_user': 'oracle',
    'db_alias': 'proddb',                # имя базы в документации (не адрес)
    'ora_directory': 'DATA_PUMP_DIR',     # каталог Oracle для дампов
    'remote_dir': '/opt/db/oracle/admin/proddb/dpdump',
    'remote_7z': '7za',
    'local_root': kitcfg.P('project_root', r'archives'),
    'local_7z': r'C:\Program Files\7-Zip\7z.exe',
    'job_prefix': 'UNAARCH',              # свои задания Data Pump: остановка разрешена только для них и TC01_*
    # схемы, которые нельзя выгружать этим инструментом (боевой источник — только штатные архивы владельца)
    'forbidden_schemas': ['SRCPROD', 'POS_SRC', 'SRCWEB'],
    'profiles': {
        'training': {
            'title': 'Учебная пара TRAINING (бэк-офис) + POS_TRAINING (касса) на proddb',
            'schemas': ['TRAINING', 'POS_TRAINING'],
            # вспомогательные схемы окружения UNA, от которых зависят объекты пары (dba_dependencies,
            # публичные синонимы): общие для всех клиентов сервера, выгружаются только для справки/восстановления
            'aux': ['UN4PUBLIC', 'UN4WEB', 'UNIREST_PUBLIC'],
            # Архив — это БЭКАП: по умолчанию выгружается всё как есть (решение владельца 02.10.2026).
            # Очистка — только по явной настройке 'sanitize' (пример — README модуля: no_rows / where /
            # blank_columns / mask_package). Пусто = без очистки.
            'sanitize': {},
            # папки копируются целиком (все *.md), отдельные файлы — как docs/<папка>__<имя>
            'docs': [
                kitcfg.P('project_root', r'testcase-srcprod\testdata\README.md'),
            ],
        },
    },
}

SCHEMA_RE = re.compile(r'^[A-Z][A-Z0-9_$#]{0,29}$')


def load(path=None):
    path = path or os.environ.get('UNA_ARCHIVE_CONFIG') or DEFAULT_PATH
    cfg = json.loads(json.dumps(DEFAULTS))
    if os.path.exists(path):
        with open(path, encoding='utf-8-sig') as fh:
            user = json.load(fh)
        profiles = user.pop('profiles', None)
        cfg.update(user)
        if profiles:
            cfg['profiles'].update(profiles)
    cfg['_path'] = path
    return cfg


def save(cfg, path=None):
    path = path or cfg.get('_path') or DEFAULT_PATH
    data = {k: v for k, v in cfg.items() if not k.startswith('_')}
    with open(path, 'w', encoding='utf-8') as fh:
        json.dump(data, fh, ensure_ascii=False, indent=2)
    return path


def check_schemas(cfg, schemas):
    bad = [s for s in schemas if not SCHEMA_RE.match(s)]
    if bad:
        raise ValueError('недопустимое имя схемы: %s' % ', '.join(bad))
    forb = [s for s in schemas if s in cfg['forbidden_schemas']]
    if forb:
        raise ValueError('схемы источника запрещены для этого инструмента: %s' % ', '.join(forb))
    return schemas
