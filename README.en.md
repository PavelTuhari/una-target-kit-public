# una-target-kit-public — bringing any UNA target database up to date with all updates

[Română](README.md) · [Русский](README.ru.md) · [English](README.en.md) · UNA help: https://xwiki.una.md/bin/view/UNA/Uniacc4_HelpGeneral

The method and the tools, without any client's data: copy of the working schema on the test server, modules moved from a
model configuration, `una_upd` packages with registry, version and git, tests in the UNA v6 client. Made from a real project
(November–December 2026); the client's name, IDNO, databases and servers are replaced by `<CLIENT>`, `<IDNO>`, `CLIENT@test`,
`CLIENT@prod`, `MODEL@prod`, `testdb`, `proddb`.

**Start with [`PLAYBOOK_EN.md`](PLAYBOOK_EN.md)** (or `PLAYBOOK.html#en`, RO / RU / EN switcher).

| Path | What it is |
|---|---|
| `PLAYBOOK_RO/RU/EN.md`, `PLAYBOOK.html` | the steps: copy, profiles, package order, adaptation, v6 testing, registry and git, rollback; "Lessons and traps" |
| `PACKAGES_RO/RU/EN.md`, `PACKAGES.html` | package order of the model project, dependencies, what to do on another base |
| `una_upd/` | the package tool (`upd.py`, `core.py`, `conn.py`, `ddl.py`, `gui.py`, `report.py`, `i18n.py`) |
| `una_upd/packages/CLIENT-*` | four sample packages: 2027 calendar (L11), NBM rates (F42), account fix in a shared package (C44), a journal filter (C45) |
| `una_archive/` | Data Pump archives over SSH (schema copy to the test server) |
| `Client/scripts/` | the method's scripts: copy, module transfer, adaptation, v6 testing, reports (scripts without their output) |
| `import_1c/tools/`, `manual_una/tools/`, `Client/work/` | helper modules (`xl_copy.py`, `rep_book.py`, `ui.py`, `kill_blocker.py`) |
| `*.example.json` | local configuration templates (paths, TNS aliases) — no passwords |
| `tools/` | `kitcfg.py`, `make_html.py`, `check_secrets.py`, `check_all.py` |

The sample packages are for reading and as a template; the codes and accounts in them belong to the model project — on another
base they are redone on its own codes (PLAYBOOK, step 4). Everything is tried on a test copy first.

```
copy kit_config.example.json kit_config.json
copy una_upd\profiles.example.json una_upd\profiles.json
copy una_archive.example.json una_archive.json
pip install oracledb openpyxl
cd una_upd
python upd.py profiles
python upd.py plan packages\CLIENT-2026.11-L11 CLIENT@test
```

**Does not contain:** passwords, IP addresses, host names, personal data, the client's turnovers or amounts, screenshots, acts,
the generated accounting policy, the real update registry, the client's real packages.

UNA help: https://xwiki.una.md/bin/view/UNA/Uniacc4_HelpGeneral
