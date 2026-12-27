# una-target-kit-public — обновление любой целевой базы UNA всеми обновлениями

[Română](README.md) · [Русский](README.ru.md) · [English](README.en.md) · Справка UNA: https://xwiki.una.md/bin/view/UNA/Uniacc4_HelpGeneral

Метод и инструменты без данных какого-либо клиента: копия рабочей схемы на тестовый сервер, перенос модулей из
конфигурации-образца, пакеты `una_upd` с реестром, версией и git, проверка в клиенте UNA v6. Сделано по реальному проекту
(ноябрь–декабрь 2026); имя клиента, IDNO, базы и серверы заменены на `<CLIENT>`, `<IDNO>`, `CLIENT@test`, `CLIENT@prod`,
`MODEL@prod`, `testdb`, `proddb`.

**Начинать с [`PLAYBOOK_RU.md`](PLAYBOOK_RU.md)** (или `PLAYBOOK.html#ru`, переключатель RO / RU / EN).

| Путь | Что это |
|---|---|
| `PLAYBOOK_RO/RU/EN.md`, `PLAYBOOK.html` | шаги: копия, профили, порядок пакетов, адаптация, проверка в v6, реестр и git, откат; «Уроки и ловушки» |
| `PACKAGES_RO/RU/EN.md`, `PACKAGES.html` | порядок пакетов проекта-образца, зависимости, что делать на другой базе |
| `una_upd/` | инструмент пакетов (`upd.py`, `core.py`, `conn.py`, `ddl.py`, `gui.py`, `report.py`, `i18n.py`) |
| `una_upd/packages/CLIENT-*` | четыре примера пакетов: календарь 2027 (L11), курсы НБМ (F42), исправление счетов в общем пакете (C44), фильтр журнала (C45) |
| `una_archive/` | архивы Data Pump через SSH (копия схемы на тестовый сервер) |
| `Client/scripts/` | скрипты метода: копия, перенос модулей, адаптация, проверка в v6, отчёты (скрипты, без их результатов) |
| `import_1c/tools/`, `manual_una/tools/`, `Client/work/` | вспомогательные модули (`xl_copy.py`, `rep_book.py`, `ui.py`, `kill_blocker.py`) |
| `*.example.json` | образцы локальной конфигурации (пути, алиасы TNS) — без паролей |
| `tools/` | `kitcfg.py`, `make_html.py`, `check_secrets.py`, `check_all.py` |

Примеры пакетов — для чтения и как образец; коды и счета в них — проекта-образца, на другой базе они делаются заново на её
кодах (PLAYBOOK, шаг 4). Всё сначала проверяется на тестовой копии.

```
copy kit_config.example.json kit_config.json
copy una_upd\profiles.example.json una_upd\profiles.json
copy una_archive.example.json una_archive.json
pip install oracledb openpyxl
cd una_upd
python upd.py profiles
python upd.py plan packages\CLIENT-2026.11-L11 CLIENT@test
```

**Не содержит:** паролей, IP-адресов, имён хостов, персональных данных, оборотов и сумм клиента, скриншотов, актов,
сгенерированной учётной политики, реального реестра обновлений, реальных пакетов клиента.

Справка UNA: https://xwiki.una.md/bin/view/UNA/Uniacc4_HelpGeneral
