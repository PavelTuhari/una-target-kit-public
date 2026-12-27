# PLAYBOOK — how to bring any UNA target database up to date with all updates

[Română](PLAYBOOK_RO.md) · [Русский](PLAYBOOK_RU.md) · [English](PLAYBOOK_EN.md) · UNA help: https://xwiki.una.md/bin/view/UNA/Uniacc4_HelpGeneral

Step-by-step instructions for an AI agent (and a human). The model is the CLIENT project (November–December 2026): the client's
working schema was copied to the test server, modules from the model configuration MODEL were brought onto the copy
(payroll, fixed assets, strict-form blanks, NBM exchange rates, store sales), and every change is a `una_upd` package with a
registry, a version and git.

Names used below: **PROD** — the client's working database, **TEST** — the test server, **CLIENT** — the client's schema,
**MODEL** — the schema the modules come from (for CLIENT — MODEL).

## 0. Before you start

1. Read the project rules (in the UNA project — `AGENTS.md`): language (Romanian first, plus Russian and English), safety,
   disk, testing in the UNA v6 client, `una_upd` packages.
2. Fill in `kit_config.json` (from `kit_config.example.json`), `una_upd/profiles.json` (from `profiles.example.json`),
   `una_archive.json` (from `una_archive.example.json`). Passwords live **only** in the owner's file (`pwfile`), lines
   "key: password"; they are read when connecting, never printed, copied or changed.
3. Check free space (`Get-PSDrive -PSProvider FileSystem`) and work on the drive with the most room, not the system drive.
4. Python 3.10+, `oracledb` (thick mode, 64-bit Oracle client), `openpyxl`; for the acts — `pdf2docx`, `reportlab` as needed.
5. Write **only** to TEST. PROD and MODEL are read only (`role: source` profiles open a READ ONLY transaction).

## 1. Copy of the working schema on the test server

Tools: `una_archive/` (SSH to the database server as SYSDBA, Data Pump), `Client/scripts/build_client_dev.py`, `post_dev.py`,
`views_from_prod.py`, `fk_cmp.py`, `rows_cmp.sh`.

1. Take the schema's **nightly archive** (Data Pump in 7z) from the server's backup directory; do not export PROD again without
   the owner's decision.
2. `build_client_dev.py extract` — the dump into the test database's `DATA_PUMP_DIR`; `import` — impdp as SYSDBA, as a separate
   job (master table in SYS), without views; `status` — follow the job.
3. `views_from_prod.py` — views from the PROD texts; `post_dev.py triggers / grants / compile / verify` — triggers (those on views
   do not come with `EXCLUDE=VIEW`), grants, recompilation, object counts by type and status compared.
4. `fk_cmp.py` / `fk_cmp.py apply` — the missing constraints (PK / UK / FK / CHECK) from production's `DBMS_METADATA`.
5. Row check: every table's row count = the export log (`rows_cmp.sh`). No more invalid objects than on PROD.
6. What the copy **lacks** on purpose: production db links (restaurant / POS front), production I/O directories, jobs, outbound
   network ACLs. If something does not work without them — the owner decides.
7. Record it in the registry as "history": `upd_seed.py` (code `…-B00`).

**impdp 11.2 pitfalls:**
- views with `chr(0)` in their text crash the import (`LPX-00216`) — create views from the PROD text, not from the dump;
- an `EXCLUDE=<path>` absent from the dump aborts the job (`ORA-39168`) — exclude only paths that exist;
- triggers on views are not created when views are excluded — bring them with `post_dev.py triggers`;
- the copy lacked 361 foreign keys (including cascade deletes) → document 308 **doubled the amounts** when re-run; after
  `fk_cmp.py apply` it is correct. Always compare constraints with PROD;
- master tables of stopped jobs stay in SYS — the agent does not drop them, it lists them in the report.

## 2. `una_upd` profiles: source, target, protected databases

`una_upd/profiles.json` (template — `profiles.example.json`):

| Field | Meaning |
|---|---|
| `role` | `source` — read only (READ ONLY), `target` — packages are applied here |
| `owner` | the schema owning `A$ADM` / `A$ADP` / `A$LOB` |
| `dict` | where object texts come from: `own` (login = owner), `all` (ALL_*), `ssh` (DBA_* over SSH as SYSDBA, SELECT only) |
| `pwfile` / `pwkey` | the owner's file and the key of the password line |
| `git` / `git_push` | the target configuration's git repository; push only with `git_push` and a remote |
| `protected_dbs` (top level) | databases where writing is forbidden (the production server) |
| `allow_protected` | the exception for **one** profile: the protected database name this profile may write to |

- A profile with PROD as target (`…@prod-target` with `allow_protected`) is made **only** on the owner's explicit decision for a
  specific package (CLIENT: F42 NBM rates, 07.12.2026), with its own local git repository and no push.
- `upd.py profiles` — list; connection check — `upd.py registry <profile>` (read only, except that the registry tables are
  created on the first run against a target).

## 3. Order of applying the packages

Full list — [`PACKAGES_EN.md`](PACKAGES_EN.md) (order of the CLIENT copy's `UNA_UPD_REG` registry, dependencies, category for another base).

1. **History (scripts, not packages):** B00 copy → M01 payroll module configuration (`mod_install.py plan / apply`) →
   M02 DB objects (`db_port.py plan / export / import / columns / compile`) → M03 existing code raised to the model's version
   (`upd_src.py baseline / fetch / apply`) → L04 tax parameters → C05 the client's codes in actions (`cfg_adapt.py`,
   `cfg_adapt2.py`) → C06 foreign keys (`fk_cmp.py apply`) → D07 documentation → L08 VAT forms. Then `upd_seed.py` records them
   as `ISTORIC` and fills `UNA_UPD_MAP` (model OBJ_ID → target), so later updates replace nodes instead of duplicating them.
2. **Packages** (for each):
   ```
   python upd.py plan packages\<code> <target>          # what will change; read it all
   python upd.py apply packages\<code> <target> --git [--push]
   ```
   Order: L09 → F10 → L11 → L12 → C14 → (P13 — test only, «proiect») → D15–D20 (documentation, the client's own) →
   U21, U22 (test copy only) → M23 → C24 → C25 → F28 → C29 → C31 → C32 → F33 → F34 → C35 → F36 → (F37 — draft) →
   C39 → C40 → C41 → F42 → F43 → C44 → C45 →
   payroll: C47 → F48 → F46 → C49 → C50 → C51 → C52 → C53 → L58 → L61 →
   IPC21: C54 → C55 → C56 → C57 → C59 → F60 →
   cost and sales: F62 → F64 → F65 → F67 → F68; test copy only: F66.
3. Do not apply: C26 and F63 (rolled back), C30 (error, replaced by C31), R27 (only a restore after rolling back M23), C38 (fix of the failed
   F37 attempt — only if the same error happens again).
4. New packages for another target: `upd.py scan <model> <target> <date>` (what is new in the model by `A$ADM.MODIFIED`),
   `upd.py export <model> spec.json --target <target>`; code `<CLIENT>-<YYYY.MM>-<kind><no>` (L legislative, F functional,
   C correction, P draft law), title and note RO / RU / EN, legal basis, status of the norm, effective date.

## 4. Adapting another client's codes and accounts

**Never copy another client's calculation settings.** The module is configured on the target base's codes and accounts; only
public parameters (tax, exemptions, calendar) come from the model.

- After the transfer, search the action SQL, views and packages for the model's codes: calculation types, items, accounts
  (`cfg_adapt.py`, `cfg_adapt2.py`, `tva_adapt.py`, `tva_adapt_pkg.py`, `dyn_refs.py` — objects referenced only in dynamic SQL).
- Do not copy dictionaries holding the model's data (`TMS_SYSS` education, institutions, etc.).
- Before copying `A$ADM` / `A$ADP` / `A$LOB`, look for the referenced DB objects **in the layouts** (`A$LOB`) too, not only in the
  properties: a missing view stops the client when the document opens.
- When one module replaces another with the same SYSFIDs — old documents go to SYSFID + 1000, old forms to DB ID + 1000, with a
  separate "old_…" journal (example — F33).
- Shared packages (`UN$FUNCTS`, `GFC_UTIL`, `UN$SOLD`, `ABM_UTIL`) — see "Lessons", example C44.

## 5. Client cache and testing in UNA v6, with acts

1. The client — UNA v6 from the distribution (`latest.txt`), unpacked on the work drive, Instant Client from the kit, `TNS_ADMIN` from the config.
2. **Before every test** rename the startup cache `%LOCALAPPDATA%\UNIA\cache\<db>_<schema>_…` — otherwise new nodes are invisible
   ("Section is not available to this user").
3. User — a service user (`Automat`) with a test password **only in the copy** (`A$UTIL.SET_PASSWD`), password in the task's `*.psw`.
4. Driving the client: `Client/scripts/una6.py start | cmd | stop` (command channel `startup.ini` `CmdEnabled=1`, files `in\*.cmd`
   in UTF-8: `jrnl:`, `form:`, `report:`, `set:`, `post:`, `savedoc`, `closeall`); `drv.py`, `dlg.py` — menus and modal dialogs.
5. Checks: every document type opens (`doc_try_all.py`); the month's chain on test employees (`chain.py`, `act_run.py` — document
   actions exactly as configured); reports — at least 5 saved schemas, saved as .xlsx (`rep_build_all2.py`), report book
   (`rep_book.py`, whole sheets with formatting — `import_1c/tools/xl_copy.py`); Excel-macro reports — in Python (`xlrep.py`);
   the universal report — `univ_py.py` (chart of accounts 1).
6. An empty report is not a test: sample data go into the next month of the current year, without duplicating existing test data.
7. Acts RO / RU / EN (examination, testing with screenshots, instructions, calculation examples): generators are written per client (not in the public kit: they held the client's data). No real personal data; UNA help link in the header and at the end.

## 6. Registry, git commit / tag / push

- `apply` writes into the target schema: `UNA_UPD_REG` (version `YYYY.MM.DD.N`, status `APLICAT` / `PROIECT` / `ANULAT` /
  `ISTORIC` / `EROARE`), `UNA_UPD_OBJ`, `UNA_UPD_BAK` (backups), `UNA_UPD_MAP`.
- With `--git` — commit and tag `v<version>` in `una_upd/repos/<target>` (`packages/`, `REGISTRY.json`, `CHANGELOG_RO/RU/EN.md`, `VERSION`).
- `--push` / `git_push` — to the configuration's private GitHub repository (`gh repo create <owner>/una-config-<target> --private`).
- `upd.py gitsync <target>` — push the current registry; `upd.py registry <target> --html reports\registru.html` — RO / RU / EN page.

## 7. Rollback

```
python upd.py rollback <code> <target> --git --pkg packages\<code>
```

- Nothing is deleted: replaced nodes are disabled (`DATE_FINAL`), old texts and values come back from `UNA_UPD_BAK`, new objects
  and rows stay and are listed in the report. The registry gets a `<code>:anulare` row.
- After rolling back a module, the DB objects it raised to the model's version are restored from PROD by a separate restore package (example R27).
- A failed apply (`EROARE`) — find the cause, fix the package (the old version goes to `packages\_old`), apply again; side effects
  are removed by a separate correction package (example C38).

## Lessons and traps

1. **The model's shared packages bring another client's hard-coded accounts.** `UN$FUNCTS`, `GFC_UTIL`, `UN$SOLD`, `ABM_UTIL` came
   from MODEL together with payroll (M03), and `UN$FUNCTS` had MODEL accounts hard-coded (7118, 6115). Store sales stopped
   posting on the copy. Fix — package C44: 7118 → 7141, the cost account from parameter `MODMATER_ContTVR71` (7112), 6115 → 6121.
   Rule: after moving any shared package — `src_diff.py` / `obj_cmp.py` against PROD and a search for 4-digit accounts in the text.
2. **Initialise the session like the client or ORDS.** Code called outside the client without a UNA user fails with `ORA-28112`
   (VPD policy) or «Redactarea documentului este interzisa» (period trigger `TRIG_BFALL_TMDB_DOCS2`). You need
   `un$userparams.registeruser(<login>, <password>)` + `un$userparams.loadglobalworkperiod` (as the F43 sales loader does), or as in
   `chain.session()`: `envun4.envsetvalue('param_userid' …)`, `Pk_Utils.LoadParameters`, `Sl_Ini.LoadParameters`,
   `UN$NRDOC` / `UN$SYSFID` / `UN$DATADOC`. For bulk fixes — `envun4.envsetvalue('dont_fire_trigger','1')`. On the test copy the
   work periods are open to everyone (U22).
3. **`Client/scripts/ddl.py` shadows the `una_upd/ddl.py` module of the same name** and on import runs `sys.argv[1]` as SQL.
   In scripts that import `una_upd`, put the `una_upd` path **first** in `sys.path`.
4. **`upd_src.py fetch` once overwrote ~2,500 objects.** A name missing from the model exported the whole schema, and `apply`
   replaced ~2,500 objects in the copy. Restored with `undo_gutil.py` + `resync.py`, verified with `cmp_one.py`. The script now has
   guards (0 found — stop; over 400 statements — refuse), but **check the object count after `fetch` before any `apply`**.
5. **Two posting ledgers.** CLIENT `TMDB_CM` holds ledger 1 (financial: statements, taxes, 31.12 closing) and ledger 2 (management
   copy from cash / bank / sales). Without `DTNRCM = 1` / `CTNRCM = 1` amounts double.
   Every turnover query filters the ledger; so do modules (AFIX — C31).
6. **Client cache.** After any configuration change rename `%LOCALAPPDATA%\UNIA\cache\…`; otherwise "Section is not available (LAC)".
7. **Protected database.** `conn.py` refuses to write to a database in `protected_dbs` unless the profile names it in
   `allow_protected`. The exception profile — only on the owner's written decision, for one package, without push.
8. **Passwords.** Only from the owner's file, at connection time; in the client's `startup.ini` — only for the seconds of login.
   Temporary user passwords are random, with a forced change at first login (`Password` + `NeedChangePassword`, U21).
9. **CP1251.** In VARCHAR2 columns Romanian goes without diacritics (or ş, ţ with cedilla); titles with diacritics come from the manifests.
10. **Locks on the test copy.** Foreign sessions holding a lock (`v$lock` TM) may be killed only on the copy — logged and reported
    (`Client/work/kill_blocker.py`). Never on PROD.
11. **Document 308 and re-runs.** Some actions accumulate amounts when re-run — clear their rows / postings before repeating.
12. **NBM rates (F42).** Rate sets differ between bases (CLIENT 0, 1, 3; MODEL 2, 3); Oracle 11.2 — plain HTTP only
    (HTTPS → ORA-29273); in CLIENT a trigger forbids UPDATE / DELETE on `TXCURS` — the loader only inserts.
13. **The old universal report** (RAPORT UNIVERSAL, "BDE are not supported!") is not tested — disable it in the tree. The RG12
    universal report loads in the v6 client but does not render (template RG1328C.vts) — build it with `univ_py.py`.
14. **The till re-sends receipts.** The sales loader first looks for the existing document (payId, fiscal number, time — F64; number or
    interval, no seconds — F67) and does not post a receipt without a fiscal number (F68). A repeat must not double anything.
15. **Two INSTEAD OF triggers on one view** (the client's old one and the one brought by the module) write every row twice — after
    the transfer check `USER_TRIGGERS` on the module's views and disable the old one (C50).
16. **IPC21** needs all CNAS codes in R/205: an empty list gives invalid SQL (ORA-00936), and the table 1.1 view was missing (C54, C57, C59, F60).
17. **A second base of the same client** has its own registry, profile and package code (`CLIENT2-…`); do not mix packages.

UNA help: https://xwiki.una.md/bin/view/UNA/Uniacc4_HelpGeneral
