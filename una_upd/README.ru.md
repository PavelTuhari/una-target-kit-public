# una_upd — обновления конфигураций UNA

[Română](README.md) · [English](README.en.md) · Справка UNA: https://xwiki.una.md/bin/view/UNA/Uniacc4_HelpGeneral

Инструмент берёт обновления из любой конфигурации UNA (источник, только чтение) и применяет их к другой схеме (приёмник):
ведёт реестр обновлений и версию конфигурации и, по желанию, делает коммит в git-репозиторий конфигурации. Похоже на
поставки обновлений 1С, но пакет — это папка текстовых файлов, которую удобно хранить в git.

## Запуск

```
python gui.py                      # окно: список «Язык» Română / Русский / English, выбор сохраняется
python upd.py profiles             # те же операции из командной строки; сообщения по UNA_LANG (ro / ru / en)
python upd.py scan <источник> <приёмник> 2025-06-01
python upd.py export <источник> spec.json --target <приёмник>
python upd.py plan packages\<код> <приёмник>
python upd.py apply packages\<код> <приёмник> --git [--push]
python upd.py rollback <код> <приёмник> --git --pkg packages\<код>
python upd.py registry <приёмник> --html reports\registru.html
```

## Файлы

| Файл | Что делает |
|---|---|
| `profiles.json` | конфигурации: учётная запись, алиас TNS, схема-владелец, роль (`source` — только чтение, `target`), словарь (`own` / `all` / `ssh`), репозиторий `git`; **без паролей** (читаются из файла владельца при подключении) |
| `conn.py` | подключение; источник — транзакция READ ONLY; приёмник на базе из `protected_dbs` (например, PRODDB) запрещён |
| `ddl.py` | тексты объектов БД без владельца (USER_* / ALL_* / DBA_* через SSH, только SELECT) |
| `core.py` | пакеты, план, применение, откат, реестр, версия, git, поиск нового |
| `gui.py` | окно (tkinter): реестр, пакеты, что нового в источнике, новый пакет, журнал |
| `report.py` | реестр как HTML-страница RO / RU / EN |
| `i18n.py` | тексты на трёх языках |
| `packages\` | пакеты (прежние версии пакета — в `packages\_old`, не удаляются) |
| `repos\<приёмник>` | git конфигурации: `packages\`, `REGISTRY.json`, `CHANGELOG_RO/RU/EN.md`, `VERSION`, тег `v<версия>` |

## Пакет

`manifest.json` (код, название ro / ru / en, правовое основание, тип `legislativ` / `functional` / `corectie`, статус нормы
`lege` / `proiect`, дата вступления в силу, источник, элементы, SHA-256 файлов), `cfg\` (поддеревья A$ADM + A$ADP, макеты A$LOB
в `cfg\lob\`, недостающие A$ADS / A$ADV), `ddl\`, `data\` (строки с ключом: `merge`, `insert_missing`, `group_missing`),
`sql\` (свои скрипты с `*_undo.sql`), `NOTE_RO.md`, `NOTE_RU.md`, `NOTE_EN.md`.

## Реестр (в схеме приёмника)

`UNA_UPD_REG` — обновления, версия (`ГГГГ.ММ.ДД.N`), состояние (`APLICAT`, `PROIECT`, `ANULAT`, `ISTORIC`, `EROARE`), коммит git;
`UNA_UPD_OBJ` — что сделано; `UNA_UPD_BAK` — резервные копии (старые тексты, старые строки, заменённые узлы);
`UNA_UPD_MAP` — OBJ_ID источника → OBJ_ID приёмника (повторное обновление из того же источника заменяет узлы, а не дублирует).

## Правила

- Источник только читается. Ничего не удаляется: заменённые узлы отключаются (`DATE_FINAL`), старые тексты лежат в
  `UNA_UPD_BAK`; откат возвращает старые тексты и значения, а новые объекты и строки остаются и попадают в отчёт.
- В колонках VARCHAR2 баз CP1251 румынский пишется без диакритики; окно и HTML берут название из манифеста.
- После изменения конфигурации клиент UNA v6 должен перечитать стартовый кэш (`%LOCALAPPDATA%\UNIA\cache\<база>_<схема>_…`),
  иначе он не видит новых узлов («Section is not available to this user»).
- `push` выполняется, только если в профиле `git_push` и у репозитория есть remote (GitHub); иначе — только локальный коммит.

GitHub-репозиторий конфигурации CLIENT@test: https://github.com/<OWNER>/una-config-client-test (приватный, push после каждого применения; `upd.py gitsync <приёмник>` отправляет текущий реестр).

Первое применение: CLIENT@test, 14.11.2026 — статья `docs\articol.html#ru` и `..\Client\scripts\upd_build.py`.
