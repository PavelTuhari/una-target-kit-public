# una_upd — actualizările configurațiilor UNA

[Русский](README.ru.md) · [English](README.en.md) · Ajutor UNA: https://xwiki.una.md/bin/view/UNA/Uniacc4_HelpGeneral

Instrumentul ia actualizări din orice configurație UNA (sursa, numai citire) și le aplică în altă schemă (ținta), cu
registrul actualizărilor, versiunea configurației și, opțional, commit în depozitul git al configurației. Seamănă cu
livrările de actualizare din 1C, dar pachetul este un folder de fișiere text, care se ține în git.

## Pornire

```
python gui.py                      # fereastra: lista «Limba» Română / Русский / English, alegerea se păstrează
python upd.py profiles             # aceleași operații din linia de comandă; mesajele după UNA_LANG (ro / ru / en)
python upd.py scan <sursa> <tinta> 2025-06-01
python upd.py export <sursa> spec.json --target <tinta>
python upd.py plan packages\<cod> <tinta>
python upd.py apply packages\<cod> <tinta> --git [--push]
python upd.py rollback <cod> <tinta> --git --pkg packages\<cod>
python upd.py registry <tinta> --html reports\registru.html
```

## Fișiere

| Fișier | Ce face |
|---|---|
| `profiles.json` | configurațiile: contul, aliasul TNS, schema-proprietar, rolul (`source` — numai citire, `target`), dicționarul (`own` / `all` / `ssh`), depozitul `git`; **fără parole** (se citesc din fișierul proprietarului la conectare) |
| `conn.py` | conectarea; sursa — tranzacție READ ONLY; ținta pe o bază din `protected_dbs` (de ex. PRODDB) se refuză |
| `ddl.py` | textele obiectelor DB fără proprietar (USER_* / ALL_* / DBA_* prin SSH numai cu SELECT) |
| `core.py` | pachete, plan, aplicare, anulare, registru, versiune, git, căutarea noutăților |
| `gui.py` | fereastra (tkinter): registrul, pachetele, ce e nou în sursă, pachet nou, jurnal |
| `report.py` | registrul ca pagină HTML RO / RU / EN |
| `i18n.py` | textele în trei limbi |
| `packages\` | pachetele (versiunile precedente ale unui pachet — în `packages\_old`, nu se șterg) |
| `repos\<țintă>` | depozitul git al configurației țintă: `packages\`, `REGISTRY.json`, `CHANGELOG_RO/RU/EN.md`, `VERSION`, tag `v<versiune>` |

## Pachetul

`manifest.json` (cod, denumire ro / ru / en, temei legal, tip `legislativ` / `functional` / `corectie`, statutul normei
`lege` / `proiect`, data intrării în vigoare, sursa, elementele, SHA-256 ale fișierelor), `cfg\` (subarbori A$ADM + A$ADP,
machetele A$LOB în `cfg\lob\`, A$ADS / A$ADV lipsă), `ddl\`, `data\` (rânduri cu cheie: `merge`, `insert_missing`,
`group_missing`), `sql\` (scripturi proprii cu `*_undo.sql`), `NOTE_RO.md`, `NOTE_RU.md`, `NOTE_EN.md`.

## Registrul (în schema țintă)

`UNA_UPD_REG` — actualizările, versiunea (`AAAA.LL.ZZ.N`), starea (`APLICAT`, `PROIECT`, `ANULAT`, `ISTORIC`, `EROARE`), commit-ul git;
`UNA_UPD_OBJ` — ce s-a făcut; `UNA_UPD_BAK` — copiile de rezervă (texte vechi, rânduri vechi, nodurile înlocuite);
`UNA_UPD_MAP` — OBJ_ID sursă → OBJ_ID țintă (o actualizare repetată din aceeași sursă înlocuiește nodurile, nu le dublează).

## Reguli

- Sursa se citește numai. Nimic nu se șterge: nodurile înlocuite se dezactivează (`DATE_FINAL`), textele vechi rămân în
  `UNA_UPD_BAK`; anularea readuce textele și valorile vechi, iar obiectele și rândurile noi rămân și se raportează.
- În coloanele VARCHAR2 ale bazelor CP1251 româna se scrie fără diacritice; fereastra și HTML-ul iau titlul din manifest.
- După aplicarea configurației, clientul UNA v6 trebuie să-și reîncarce memoria cache de pornire
  (`%LOCALAPPDATA%\UNIA\cache\<bază>_<schemă>_…`) — altfel nu vede nodurile noi («Section is not available to this user»).
- `push` se face numai când profilul are `git_push` și depozitul are un remote (GitHub); fără ele — numai commit local.

Depozitul GitHub al configurației CLIENT@test: https://github.com/<OWNER>/una-config-client-test (privat, push după fiecare aplicare; `upd.py gitsync <țintă>` trimite registrul curent).

Prima folosire: CLIENT@test, 14.11.2026 — vezi articolul `docs\articol.html` și `..\Client\scripts\upd_build.py`.
