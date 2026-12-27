# una_upd — UNA configuration updates

[Română](README.md) · [Русский](README.ru.md) · UNA help: https://xwiki.una.md/bin/view/UNA/Uniacc4_HelpGeneral

The tool takes updates from any UNA configuration (source, read only) and applies them to another schema (target). It keeps
an update registry and the configuration version, and can optionally commit to the configuration's git repository. It is
similar to 1C update deliveries, but a package is a folder of text files that can be kept in git.

## Running

```
python gui.py                      # window: «Language» list Română / Русский / English, the choice is kept
python upd.py profiles             # the same operations from the command line; messages follow UNA_LANG (ro / ru / en)
python upd.py scan <source> <target> 2025-06-01
python upd.py export <source> spec.json --target <target>
python upd.py plan packages\<code> <target>
python upd.py apply packages\<code> <target> --git [--push]
python upd.py rollback <code> <target> --git --pkg packages\<code>
python upd.py registry <target> --html reports\registry.html
```

## Files

| File | What it does |
|---|---|
| `profiles.json` | configurations: account, TNS alias, owner schema, role (`source` — read only, `target`), dictionary (`own` / `all` / `ssh`), `git` repository; **no passwords** (read from the owner's file when connecting) |
| `conn.py` | connection; the source runs in a READ ONLY transaction; a target on a database listed in `protected_dbs` (e.g. PRODDB) is refused |
| `ddl.py` | DB object texts without the owner (USER_* / ALL_* / DBA_* over SSH, SELECT only) |
| `core.py` | packages, plan, apply, rollback, registry, version, git, finding what is new |
| `gui.py` | window (tkinter): registry, packages, what is new in the source, new package, log |
| `report.py` | the registry as an HTML page RO / RU / EN |
| `i18n.py` | texts in three languages |
| `packages\` | packages (earlier versions of a package go to `packages\_old`, nothing is deleted) |
| `repos\<target>` | the configuration git: `packages\`, `REGISTRY.json`, `CHANGELOG_RO/RU/EN.md`, `VERSION`, tag `v<version>` |

## The package

`manifest.json` (code, title ro / ru / en, legal basis, kind `legislativ` / `functional` / `corectie`, rule status `lege` /
`proiect`, effective date, source, items, SHA-256 of the files), `cfg\` (A$ADM + A$ADP subtrees, A$LOB templates in `cfg\lob\`,
missing A$ADS / A$ADV), `ddl\`, `data\` (keyed rows: `merge`, `insert_missing`, `group_missing`), `sql\` (own scripts with
`*_undo.sql`), `NOTE_RO.md`, `NOTE_RU.md`, `NOTE_EN.md`.

## The registry (in the target schema)

`UNA_UPD_REG` — updates, version (`YYYY.MM.DD.N`), status (`APLICAT`, `PROIECT`, `ANULAT`, `ISTORIC`, `EROARE`), git commit;
`UNA_UPD_OBJ` — what was done; `UNA_UPD_BAK` — backups (old texts, old rows, replaced nodes);
`UNA_UPD_MAP` — source OBJ_ID → target OBJ_ID (a repeated update from the same source replaces the nodes instead of duplicating them).

## Rules

- The source is only read. Nothing is deleted: replaced nodes are deactivated (`DATE_FINAL`), old texts stay in `UNA_UPD_BAK`;
  a rollback restores the old texts and values, while new objects and rows stay and are reported.
- In VARCHAR2 columns of CP1251 databases Romanian is written without diacritics; the window and the HTML take the title from the manifest.
- After a configuration change the UNA v6 client must reload its startup cache (`%LOCALAPPDATA%\UNIA\cache\<db>_<schema>_…`),
  otherwise it does not see the new nodes («Section is not available to this user»).
- `push` runs only when the profile has `git_push` and the repository has a remote (GitHub); otherwise it is a local commit only.

GitHub repository of the CLIENT@test configuration: https://github.com/<OWNER>/una-config-client-test (private, pushed after every apply; `upd.py gitsync <target>` sends the current registry).

First use: CLIENT@test, 14.11.2026 — see the article `docs\articol.html#en` and `..\Client\scripts\upd_build.py`.
