# una-target-kit-public — actualizarea oricărei baze-țintă UNA cu toate actualizările

[Română](README.md) · [Русский](README.ru.md) · [English](README.en.md) · Ajutorul UNA: https://xwiki.una.md/bin/view/UNA/Uniacc4_HelpGeneral

Metoda și instrumentele, fără datele niciunui client: copia schemei de lucru pe serverul de test, transferul modulelor dintr-o
configurație-model, pachetele `una_upd` cu registru, versiune și git, probele în clientul UNA v6. Făcut după un proiect real
(noiembrie–decembrie 2026); numele clientului, IDNO-ul, bazele și serverele sunt înlocuite cu `<CLIENT>`, `<IDNO>`,
`CLIENT@test`, `CLIENT@prod`, `MODEL@prod`, `testdb`, `proddb`.

**Începeți cu [`PLAYBOOK_RO.md`](PLAYBOOK_RO.md)** (sau `PLAYBOOK.html`, comutator RO / RU / EN).

| Cale | Ce este |
|---|---|
| `PLAYBOOK_RO/RU/EN.md`, `PLAYBOOK.html` | pașii: copia, profilurile, ordinea pachetelor, adaptarea, proba în v6, registrul și git, anularea; «Lecții și capcane» |
| `PACKAGES_RO/RU/EN.md`, `PACKAGES.html` | ordinea pachetelor proiectului-model, dependențele, ce se face pe altă bază |
| `una_upd/` | instrumentul pachetelor (`upd.py`, `core.py`, `conn.py`, `ddl.py`, `gui.py`, `report.py`, `i18n.py`) |
| `una_upd/packages/CLIENT-*` | patru exemple de pachete: calendarul 2027 (L11), cursurile BNM (F42), corecția conturilor din pachetul comun (C44), filtrul unui jurnal (C45) |
| `una_archive/` | arhivele Data Pump prin SSH (copia schemei pe serverul de test) |
| `Client/scripts/` | scripturile metodei: copia, transferul modulelor, adaptarea, proba în v6, rapoarte (scripturile, fără rezultatele lor) |
| `import_1c/tools/`, `manual_una/tools/`, `Client/work/` | modulele ajutătoare (`xl_copy.py`, `rep_book.py`, `ui.py`, `kill_blocker.py`) |
| `*.example.json` | modelele configurației locale (căi, aliasuri TNS) — fără parole |
| `tools/` | `kitcfg.py`, `make_html.py`, `check_secrets.py`, `check_all.py` |

Exemplele de pachete sunt pentru citire și ca model; codurile și conturile din ele sunt ale proiectului-model — pe altă bază
se refac pe codurile ei (PLAYBOOK, pasul 4). Totul se probează întâi pe o copie de test.

```
copy kit_config.example.json kit_config.json
copy una_upd\profiles.example.json una_upd\profiles.json
copy una_archive.example.json una_archive.json
pip install oracledb openpyxl
cd una_upd
python upd.py profiles
python upd.py plan packages\CLIENT-2026.11-L11 CLIENT@test
```

**Nu conține:** parole, adrese IP, nume de gazdă, date personale, rulaje sau sume ale clientului, capturi de ecran, acte,
politica contabilă generată, registrul real al actualizărilor, pachetele reale ale clientului.

Ajutorul UNA: https://xwiki.una.md/bin/view/UNA/Uniacc4_HelpGeneral
