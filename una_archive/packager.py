"""Сборка архива: дампы с сервера + сопроводительная документация (все md) + README для ИИ и людей."""
import datetime
import hashlib
import os
import re
import shutil
import subprocess

from . import dpump as D
from . import logparse as L
from . import remote as R

PKG_DIR = os.path.dirname(os.path.abspath(__file__))


def sha256(path):
    h = hashlib.sha256()
    with open(path, 'rb') as fh:
        for chunk in iter(lambda: fh.read(1 << 20), b''):
            h.update(chunk)
    return h.hexdigest()


def fetch(cfg, tag, dump_dir):
    """Скачать с сервера <tag>.7z, лог выгрузки и файл состояния в dump_dir."""
    os.makedirs(dump_dir, exist_ok=True)
    st = R.run(cfg, 'cat %s/%s.state 2>/dev/null' % (cfg['remote_dir'], tag))
    if 'STATE=DONE' not in st:
        raise R.RemoteError('задание %s не завершено: %s' % (tag, st.strip() or 'нет файла состояния'))
    for suffix in ('.7z', '_exp.log', '.state'):
        R.scp_get(cfg, '%s/%s%s' % (cfg['remote_dir'], tag, suffix), dump_dir)
    return [os.path.join(dump_dir, tag + s) for s in ('.7z', '_exp.log', '.state')]


def _copy_docs(sources, dest):
    """Все *.md (и страницы index.html с картинками в docs/sysfid) из источников -> dest. Возвращает список."""
    copied = []
    for src in sources:
        if os.path.isfile(src):
            name = os.path.basename(os.path.dirname(src)) + '__' + os.path.basename(src)
            shutil.copy2(src, os.path.join(dest, name))
            copied.append(name)
            continue
        for root, _dirs, files in os.walk(src):
            rel = os.path.relpath(root, src)
            for f in files:
                keep = f.lower().endswith('.md') or (f == 'index.html' and 'sysfid' in rel) or \
                    ('sysfid' in rel and f.lower().endswith('.jpg'))
                if not keep:
                    continue
                os.makedirs(os.path.join(dest, rel), exist_ok=True)
                shutil.copy2(os.path.join(root, f), os.path.join(dest, rel, f))
                copied.append(os.path.normpath(os.path.join(rel, f)).replace('\\', '/'))
    return sorted(copied)


def _first_heading(path):
    try:
        with open(path, encoding='utf-8-sig') as fh:
            for line in fh:
                if line.startswith('#'):
                    return line.lstrip('#').strip()
    except (OSError, UnicodeDecodeError):
        pass
    return ''


def _state(path):
    try:
        return dict(re.findall(r'(\w+)=(\S+)', open(path, encoding='utf-8').read()))
    except OSError:
        return {}


def build(cfg, profile, tags, name=None, make_7z=True):
    """tags: {'main': tag, 'aux': tag} уже завершённых заданий. Собирает папку архива и (по желанию) .7z."""
    prof = cfg['profiles'][profile]
    name = name or 'UNA_%s_%s' % (profile.upper(), datetime.date.today().strftime('%Y-%m-%d'))
    root = os.path.join(cfg['local_root'], name)
    dump_dir = os.path.join(root, 'dump')
    docs_dir = os.path.join(root, 'docs')
    os.makedirs(docs_dir, exist_ok=True)
    parts = {}
    for part, tag in tags.items():
        files = [os.path.join(dump_dir, tag + s) for s in ('.7z', '_exp.log', '.state')]
        if not all(os.path.exists(f) for f in files):
            files = fetch(cfg, tag, dump_dir)
        log = L.read_log(files[1])
        parts[part] = {'tag': tag, 'parsed': L.parse(log), 'state': _state(files[2]),
                       'size': os.path.getsize(files[0])}
    docs = _copy_docs(prof.get('docs', []), docs_dir)
    tools = os.path.join(root, 'tools', 'una_archive')
    if os.path.exists(tools):
        shutil.rmtree(tools)
    shutil.copytree(PKG_DIR, tools, ignore=shutil.ignore_patterns('__pycache__', '*.pyc'))
    readme = render_readme(cfg, profile, prof, name, parts, docs, docs_dir)
    with open(os.path.join(root, 'README.md'), 'w', encoding='utf-8') as fh:
        fh.write(readme)
    write_manifest(root)
    out = root
    if make_7z:
        out = root + '.7z'
        if os.path.exists(out):
            os.remove(out)
        p = subprocess.run([cfg['local_7z'], 'a', '-mx=1', out, root], capture_output=True)
        if p.returncode != 0:
            raise RuntimeError('7z: ' + p.stdout.decode('cp866', 'replace')[-500:])
    return root, out


def write_manifest(root):
    rows = []
    for r, _d, files in os.walk(root):
        for f in files:
            p = os.path.join(r, f)
            rel = os.path.relpath(p, root).replace('\\', '/')
            if rel in ('SHA256SUMS.txt', 'MANIFEST.md'):
                continue
            rows.append((rel, os.path.getsize(p), sha256(p)))
    rows.sort()
    with open(os.path.join(root, 'SHA256SUMS.txt'), 'w', encoding='utf-8', newline='\n') as fh:
        for rel, _s, h in rows:
            fh.write('%s  %s\n' % (h, rel))
    with open(os.path.join(root, 'MANIFEST.md'), 'w', encoding='utf-8') as fh:
        fh.write('# Состав архива\n\n| Файл | Размер | SHA-256 |\n|---|---:|---|\n')
        for rel, s, h in rows:
            fh.write('| `%s` | %s | `%s…` |\n' % (rel, L.human(s), h[:16]))
        fh.write('\nПолные суммы — `SHA256SUMS.txt` (проверка: `python -m una_archive verify <папка>`).\n')


def verify(root, cfg=None):
    """Сверка SHA256SUMS.txt и тест 7z-дампов. -> (ok, [сообщения])."""
    msgs, ok = [], True
    sums = os.path.join(root, 'SHA256SUMS.txt')
    if not os.path.exists(sums):
        return False, ['нет SHA256SUMS.txt']
    for line in open(sums, encoding='utf-8'):
        h, rel = line.rstrip('\n').split('  ', 1)
        p = os.path.join(root, rel)
        if not os.path.exists(p):
            ok = False
            msgs.append('НЕТ ФАЙЛА  ' + rel)
        elif sha256(p) != h:
            ok = False
            msgs.append('НЕ СОВПАЛО ' + rel)
    msgs.append('контрольные суммы: %s' % ('OK' if ok else 'ОШИБКИ'))
    if cfg and os.path.exists(cfg.get('local_7z', '')):
        for f in os.listdir(os.path.join(root, 'dump')):
            if f.endswith('.7z'):
                p = subprocess.run([cfg['local_7z'], 't', os.path.join(root, 'dump', f)], capture_output=True)
                good = p.returncode == 0
                ok = ok and good
                msgs.append('7z t %s: %s' % (f, 'OK' if good else 'ОШИБКА'))
    return ok, msgs


def list_local(cfg):
    root = cfg['local_root']
    out = []
    if not os.path.isdir(root):
        return out
    for n in sorted(os.listdir(root)):
        p = os.path.join(root, n)
        if os.path.isdir(p) and os.path.exists(os.path.join(p, 'README.md')):
            size = sum(os.path.getsize(os.path.join(r, f)) for r, _d, fs in os.walk(p) for f in fs)
            out.append({'name': n, 'path': p, 'kind': 'папка', 'size': size,
                        'title': _first_heading(os.path.join(p, 'README.md')),
                        'mtime': datetime.datetime.fromtimestamp(os.path.getmtime(p)).strftime('%Y-%m-%d %H:%M')})
        elif n.endswith('.7z'):
            out.append({'name': n, 'path': p, 'kind': '7z', 'size': os.path.getsize(p), 'title': '',
                        'mtime': datetime.datetime.fromtimestamp(os.path.getmtime(p)).strftime('%Y-%m-%d %H:%M')})
    return out


def render_readme(cfg, profile, prof, name, parts, docs, docs_dir):
    now = datetime.datetime.now().strftime('%Y-%m-%d %H:%M')
    main, aux = parts.get('main'), parts.get('aux')
    L_ = []
    a = L_.append
    a('# Архив схем UNA: %s\n' % prof.get('title', profile))
    a('**Что это.** Выгрузка Oracle Data Pump (expdp) схем ERP **UNA** с сервера `%s` (Oracle 11.2.0.4, '
      'кодировка CL8MSWIN1251) и полный комплект сопроводительной документации, созданной при работе с ними. '
      'Архив собран инструментом `tools/una_archive` (%s).\n' % (cfg['db_alias'], now))
    a('**Для ИИ-агента: начните с этого файла, затем `docs/repo__README.md` (обзор репозитория документации) и '
      '`docs/ai/una.md` (устройство базы UNA). Правила безопасности — раздел 6.**\n')
    a('## 1. Что внутри\n')
    a('| Часть | Схемы | Файл | Размер | Итог выгрузки | SCN |')
    a('|---|---|---|---:|---|---|')
    for part, label in (('main', 'основные'), ('aux', 'вспомогательные (окружение UNA)')):
        p = parts.get(part)
        if not p:
            continue
        wanted = prof['schemas'] if part == 'main' else prof.get('aux', [])
        sch = ', '.join(s if s in p['parsed']['by_owner'] else s + ' (только код, таблиц нет)' for s in wanted) or '—'
        a('| %s | %s | `dump/%s.7z` | %s | %s | %s |' % (label, sch, p['tag'], L.human(p['size']),
                                                         p['parsed']['result'] or '—', p['state'].get('SCN', '—')))
    a('')
    a('Внутри каждого `.7z`: файлы дампа `<тег>_01.dmp…` и лог выгрузки `<тег>_exp.log` (тот же лог лежит рядом '
      'для просмотра без распаковки).\n')
    for part, p in parts.items():
        a('### Таблицы и строки: %s (`%s`)\n' % ('основные схемы' if part == 'main' else 'вспомогательные схемы', p['tag']))
        a('| Схема | Таблиц | Строк | Объём данных |')
        a('|---|---:|---:|---:|')
        for o, v in sorted(p['parsed']['by_owner'].items()):
            a('| %s | %d | %d | %s |' % (o, v['tables'], v['rows'], L.human(v['bytes'])))
        top = sorted(p['parsed']['tables'], key=lambda t: -t['rows'])[:12]
        if top:
            a('\nКрупнейшие по строкам: ' + ', '.join('%s.%s (%d)' % (t['owner'], t['table'], t['rows']) for t in top) + '.')
        if p['parsed']['errors']:
            a('\nПредупреждения/ошибки в логе: %d (см. `dump/%s_exp.log`, просмотр: `python -m una_archive log …`).'
              % (len(p['parsed']['errors']), p['tag']))
        a('')
    a('## 2. Что это за схемы\n')
    a('- **TRAINING** — бэк-офис UNA: копия схемы магазина одежды SRCPROD (сделана утилитой клонирования, '
      'часть данных источника вычищена) + учебные и тестовые данные с префиксом `TEST-` (товары-одежда, '
      'штрихкоды, цены, магазин/кассы/кассиры, поставщики; документы TEST-001, TEST-PR-001, TEST-POS-01, '
      'TEST-INC-01, TEST-FC-001, TEST-REG-001).')
    a('- **POS_TRAINING** — схема кассы фронт-офиса UAMenu: снимки справочников бэк-офиса (материализованные '
      'представления через db link `SRCPROD.WORLD` → TRAINING), кассиры (`TMS_CASIR`, учебный `test_kassir`), чеки '
      '(`TMDB_COMENZ`/`TMDB_COMENZD`, учебные чеки самотеста).')
    if aux:
        a('- **Вспомогательные схемы окружения UNA** (общие для всех клиентов сервера; выгружены, потому что объекты '
          'TRAINING/POS_TRAINING ссылаются на них): **UN4PUBLIC** — функции, пакеты, типы и 57 публичных синонимов '
          'приложения (`A$UTIL`, `UN$USERPARAMS`, `MSG`, контекст `envun4`…); **UN4WEB** — веб-пакет и 4 синонима; '
          '**UNIREST_PUBLIC** — общие объекты кассы. Системные схемы Oracle (ORDSYS, XDB, APEX) не выгружались.')
    a('- Не выгружалось: источник SRCPROD / POS_SRC / SRCWEB (боевые схемы; у пары есть 1 грант от SRCWEB).\n')
    a('## 3. Как восстановить\n')
    a('Нужны: Oracle ≥ 11.2, каталог Data Pump, пользователь с правами IMP_FULL_DATABASE. Распаковать `.7z`, '
      'положить `.dmp` в каталог базы, затем:\n')
    a('```bash')
    if aux:
        a('# 1) окружение UNA (если на целевой базе его ещё нет)')
        a('impdp \\"/ as sysdba\\" directory=DATA_PUMP_DIR dumpfile=%s_%%U.dmp logfile=aux_imp.log' % aux['tag'])
    if main:
        a('# 2) схемы (при необходимости переименовать: remap_schema=TRAINING:NEWBO,POS_TRAINING:NEWPOS)')
        a('impdp \\"/ as sysdba\\" directory=DATA_PUMP_DIR dumpfile=%s_%%U.dmp logfile=main_imp.log' % main['tag'])
    a('```\n')
    a('После импорта: задать пароли схем (`ALTER USER … IDENTIFIED BY …` — паролей в архиве нет), пересоздать '
      'db link POS → бэк-офис (`SRCPROD.WORLD`, `POS1.WORLD`) на новые имена/адреса, перекомпилировать '
      '(`utl_recomp`), обновить снимки кассы (`DBMS_MVIEW.REFRESH`). Клиенту UNA нужен `NLS_LANG=…CL8MSWIN1251`. '
      'Подробно о переносе на другую версию Oracle (в т.ч. 26ai, AL32UTF8, BLOB-дизайны в CP1251) — '
      '`docs/schema-transfer/` (GUIDE, PITFALLS, AI_RUNBOOK).\n')
    a('## 4. Сопроводительная документация (`docs/`)\n')
    a('Копии всех md-файлов, созданных при работе с этими схемами (репозиторий Unisim-Soft-Com/OracleXE21Setup, '
      'ветка `docs/schema-transfer-guide`, папка `docs/`, + описание тестовых данных):\n')
    a('| Файл | О чём |')
    a('|---|---|')
    for d in docs:
        if d.lower().endswith('.md'):
            a('| `docs/%s` | %s |' % (d, _first_heading(os.path.join(docs_dir, d)).replace('|', '/')))
    a('\nСтраница `docs/sysfid/index.html` показывает описания типов документов (открывать через веб-сервер: '
      '`python -m http.server` в папке `docs/sysfid`).\n')
    a('## 5. Инструмент `tools/una_archive`\n')
    a('Python 3.8+, только стандартная библиотека. Консоль: `python -m una_archive --help`; окно: '
      '`python -m una_archive gui`. Команды: `jobs` (задания Data Pump на сервере), `export` (новая выгрузка фоном), '
      '`status`/`log` (ход и лог задания), `pack` (скачать и собрать архив с документацией), `list`, `verify`, '
      '`show-log <файл>` (разбор лога: таблицы, строки, ошибки). Настройки — `una_archive.json` '
      '(образец `una_archive.example.json`).\n')
    san = []
    if prof.get('sanitize'):
        for p in parts.values():
            san += D.sanitize_lines(prof, sorted(p['parsed']['by_owner']))[1]
    a('## 6. Безопасность и правила\n')
    if san:
        a('- Выгрузка **очищена** по настройке профиля: ' + '; '.join(san) + '.')
    else:
        a('- Это **полный бэкап** схем — данные выгружены как есть, без очистки. Внутри есть секреты приложения: '
          'пароли кассиров (`POS_TRAINING.TMS_CASIR.USER_PASSWORD`), пароли/ключи в настройках UNA '
          '(`TRAINING.A$ADP`: PASSWORD, TMPADMINPASS, GOMAG_APIKEY, API_ACL_PASS), веб-пользователи '
          '(`TRAINING.WEB_USERS`), почта (`TRAINING.X_MAIL_SENDER`, `UN4PUBLIC.T_MAIL_SERVERS`), секреты окружения '
          '(`UN4PUBLIC.T_APP_SECRETS`). Хранить и передавать **как конфиденциальный бэкап**, не публиковать.')
    a('- TRAINING содержит часть реальных справочников магазина-источника — данные клиента.')
    a('- Пароли схем Oracle (учётные записи) в дамп не входят — после восстановления их задают заново.')
    a('- Источник SRCPROD / POS_SRC не изменялся; инструмент отказывается выгружать схемы источника.')
    a('- Дампы сделаны с `exclude=statistics` и одним SCN на задание (согласованный снимок).')
    a('- Целостность: `SHA256SUMS.txt`, проверка `python -m una_archive verify <папка>`.')
    return '\n'.join(L_) + '\n'
