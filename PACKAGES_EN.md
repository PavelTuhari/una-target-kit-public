# Packages in application order (CLIENT@test, version 2026.12.07.4)

[Română](PACKAGES_RO.md) · [Русский](PACKAGES_RU.md) · [English](PACKAGES_EN.md) · UNA help: https://xwiki.una.md/bin/view/UNA/Uniacc4_HelpGeneral

Order = the `UNA_UPD_REG` registry of the test copy. The final state of each code is shown; failed attempts and rollbacks are in the registry.

| No. | Code | What it does | Kind | State on CLIENT@test | Depends on | On another base |
|---|---|---|---|---|---|---|
| 1 | `CLIENT-2026.11-B00` | CLIENT@test copy from the 12.11.2026 nightly archive (base) | istoric | ISTORIC |  | S |
| 2 | `CLIENT-2026.11-M01` | Payroll module from MODEL: configuration (903 nodes) | functional | ISTORIC | B00 | S |
| 3 | `CLIENT-2026.11-M02` | Payroll module: 346 DB objects and 54 new columns | functional | ISTORIC | M01 | S |
| 4 | `CLIENT-2026.11-M03` | Existing code brought to the MODEL version (18 packages, 29 views, 42 triggers) | functional | ISTORIC | M02 | S |
| 5 | `CLIENT-2026.11-L04` | Tax parameters 2020–2026, 2026 calendar, social 24 % / health 9 % from 01.01.2026 | legislativ | ISTORIC | M03 | S |
| 6 | `CLIENT-2026.11-C05` | CLIENT codes in the actions of documents 335, 307, 303 | corectie | ISTORIC | L04 | S |
| 7 | `CLIENT-2026.11-C06` | 361 production foreign keys (doubled sums in document 308) | corectie | ISTORIC | M02 | S |
| 8 | `CLIENT-2026.11-D07` | Accounting documentation in the configuration (A$LOB type 20) | functional | ISTORIC | B00 | S |
| 9 | `CLIENT-2026.11-L08` | VAT forms (VAT return, TVAFACT / TVALIVR annexes) on CLIENT codes | legislativ | ISTORIC | M03 | S |
| 10 | `CLIENT-2026.11-L09` | SNC financial statements: balance sheet (F1), F2, F3, F4, annex 7 and row settings | legislativ | APLICAT | B00 | A |
| 11 | `CLIENT-2026.11-F10` | IPC21: annual parameters form (2024 edition) | functional | APLICAT | M01 | G |
| 12 | `CLIENT-2026.11-L11` | Production calendar 2027 (holidays, day and hour norms) | legislativ | APLICAT | M02 | G |
| 13 | `CLIENT-2026.11-L12` | National minimum wage 2025–2026 and base salary check | legislativ | APLICAT | M02 | G |
| 14 | `CLIENT-2026.11-C14` | Calendar: holiday eve (−1 hour) only on a working day; 2026–2027 norms recalculated | corectie | APLICAT | L11 | G |
| 15 | `CLIENT-2027.01-P13` | Fiscal policy 2027 (draft): personal exemption 40,000 lei a year | legislativ | PROIECT | L04 | P |
| 16 | `CLIENT-2026.11-D15` | Accountant guide: accounting policy and module guide (documentation in the configuration) | functional | APLICAT | D07 | H |
| 17 | `CLIENT-2026.11-D16` | Accountant guide — final accounting policy (decisions made, ledger 1) | functional | APLICAT | D15 | H |
| 18 | `CLIENT-2026.11-D17` | Universal report: 11 «GHID …» schemas to check each module | functional | APLICAT | B00 | A |
| 19 | `CLIENT-2026.11-D18` | «GHID …» schemas: field and column selection in the structure editor (RSE) | corectie | APLICAT | D17 | A |
| 20 | `CLIENT-2026.11-D19` | Saved schema documentation in the configurator: schema lists, screenshots, Excel and PDF examples | functional | APLICAT | D18 | H |
| 21 | `CLIENT-2026.11-D20` | Accountant guide: chapter 16 «Control with the universal report» and schema examples in the modules | functional | APLICAT | D16, D19 | H |
| 22 | `CLIENT-2026.11-U21` | Consultant users c1, c2, c3, c4 (administrators group) | functional | APLICAT | B00 | T |
| 23 | `CLIENT-2026.11-U22` | Test copy: working periods opened for all users (01.01.2000–31.12.2099) | functional | APLICAT | B00 | T |
| 24 | `CLIENT-2026.11-M23` | Fixed assets: the AFIX module from MODEL (documents, reports, settings, tax depreciation) | functional | APLICAT | M03 | G |
| 25 | `CLIENT-2026.11-C24` | Fixed assets: fixes after M23 (PKG_AFX body, BG_UTIL, BG_UZURA_NULA) | corectie | APLICAT | M23 | G |
| 26 | `CLIENT-2026.11-C25` | Journal «01. Active fixe»: filter on CLIENT codes (without type 48101) | corectie | APLICAT | M23 | A |
| 27 | `CLIENT-2026.11-C26` | Fixed assets: the old document group stays the working one; the new AFIX documents wait for data conversion | corectie | ANULAT | M23 | X |
| 28 | `CLIENT-2026.11-R27` | Fixed assets: DB objects restored to the CLIENT production state (after the M23 rollback) | corectie | APLICAT | M23 (anulat) | X |
| 29 | `CLIENT-2026.11-F28` | Fixed assets: AFIX module parameters on CLIENT accounts and the fixed-asset catalogue | functional | APLICAT | M23, C24 | A |
| 30 | `CLIENT-2026.11-C29` | Fixed assets: column TMS_UNIVERS.GR2 widened to 30 characters (attribute set of the AFIX card) | corectie | APLICAT | M23 | G |
| 31 | `CLIENT-2026.11-C30` | Fixed assets: column default values of the AFIX tables (as in MODEL) | corectie | EROARE | M23 | X |
| 32 | `CLIENT-2026.11-C31` | Fixed assets: AFIX balances only on chart of accounts 1 (parameter NRCM) and without the split by department | corectie | APLICAT | M23 | A |
| 33 | `CLIENT-2026.11-C32` | Journal «01. Active fixe»: filter on CLIENT codes (without type 48101), on the reinstalled node | corectie | APLICAT | C25 | A |
| 34 | `CLIENT-2026.11-F33` | Fixed assets: old documents on codes 61xx, the old forms and the «old_OS» journal for history | functional | APLICAT | M23, F28 | A |
| 35 | `CLIENT-2026.11-F34` | Strict-accountability forms: tracking of forms and number ranges (fiscal invoices, delivery notes) | functional | APLICAT | M03 | G |
| 36 | `CLIENT-2026.11-C35` | Strict-accountability forms: numbering triggers of the TF_STRICTPAPERS tables (ID from sequence ID_PAPER) | corectie | APLICAT | F34 | G |
| 37 | `CLIENT-2026.11-F36` | Strict-accountability forms: next number from the operator's range in the sales document (action «Numar din diapazon») | functional | APLICAT | F34, C35 | A |
| 38 | `CLIENT-2026.11-F37` | Strict-accountability forms: the module accounts in the chart (off-balance 9511, 9512 and 2610) — draft | functional | PROIECT | F34 | P |
| 39 | `CLIENT-2026.11-C38` | TMS_PDC: removal of the 8 empty columns added by mistake during the F37 attempt (chart-of-accounts structure as before) | corectie | APLICAT | F37 (încercarea eșuată) | X |
| 40 | `CLIENT-2026.11-C39` | Strict-accountability forms: adaptation to CLIENT (one-digit sets in write-off, CLIENT sales types in the report) | corectie | APLICAT | F34, F36 | A |
| 41 | `CLIENT-2026.11-C40` | Strict-accountability forms: numbering trigger of the detail rows (TMDB_ST201DE), needed by the write-off | corectie | APLICAT | F34 | G |
| 42 | `CLIENT-2026.11-C41` | Strict-accountability forms: fix of the write-off (37) «FC» action text — field missing in GROUP BY | corectie | APLICAT | C39, C40 | G |
| 43 | `CLIENT-2026.11-F42` | Official NBM exchange rates: loading from the «Exchange rates» form and the daily job (package VALUTALOADER) | functional | APLICAT |  | A |
| 44 | `CLIENT-2026.12-F43` | Shop sales from UNARetail Offline: receipts with duplicate barcodes, no empty documents, receipt date and number, card payments | functional | APLICAT | M03 | A |
| 45 | `CLIENT-2026.12-C44` | UN$FUNCTS: CLIENT accounts for cost of sales and sales revenue (fix of the MODEL transfer) | fix | APLICAT | M03, F43 | A |

**Legend of the «On another base» column:**

- **S** — scripts (history, not a package) — repeat with `Client/scripts`
- **G** — general — plan, then apply
- **A** — adapt — the target's codes / accounts, not CLIENT ones
- **H** — CLIENT-specific — redo for the client
- **T** — test copy only
- **P** — draft law — test copy only, status «proiect»
- **X** — do not apply (rolled back / error / restore)

UNA help: https://xwiki.una.md/bin/view/UNA/Uniacc4_HelpGeneral
