# PLAYBOOK — cum se actualizează orice bază-țintă UNA cu toate actualizările

[Română](PLAYBOOK_RO.md) · [Русский](PLAYBOOK_RU.md) · [English](PLAYBOOK_EN.md) · Ajutorul UNA: https://xwiki.una.md/bin/view/UNA/Uniacc4_HelpGeneral

Instrucțiune pas cu pas pentru un agent IA (și pentru om). Modelul — proiectul CLIENT (noiembrie–decembrie 2026): schema de
lucru a clientului a fost copiată pe serverul de test, pe copie s-au adus module din configurația-model MODEL (salarii,
mijloace fixe, formulare cu regim special, cursurile BNM, vânzările magazinelor), toate schimbările — pachete `una_upd` cu
registru, versiune și git.

Nume convenționale: **PROD** — baza de lucru a clientului, **TEST** — serverul de test, **CLIENT** — schema clientului,
**MODEL** — schema din care se iau modulele (la CLIENT — MODEL).

## 0. Înainte de început

1. Se citesc regulile proiectului (în proiectul UNA — `AGENTS.md`): limba (româna întâi, plus rusa și engleza), siguranța,
   discul, testarea în clientul UNA v6, pachetele `una_upd`.
2. Se completează `kit_config.json` (din `kit_config.example.json`), `una_upd/profiles.json` (din `profiles.example.json`),
   `una_archive.json` (din `una_archive.example.json`). Parolele — **numai** în fișierul proprietarului (`pwfile`), rânduri
   «cheie: parola»; se citesc la conectare, nu se afișează, nu se copiază, nu se schimbă.
3. Se verifică spațiul liber (`Get-PSDrive -PSProvider FileSystem`); se lucrează pe discul cu cel mai mult loc, nu pe discul sistem.
4. Python 3.10+, `oracledb` (modul thick, client Oracle pe 64 de biți), `openpyxl`; pentru acte — `pdf2docx`, `reportlab` la nevoie.
5. Se scrie **numai** în TEST. PROD și MODEL — numai citire (profilurile `role: source` deschid tranzacția READ ONLY).

## 1. Copia schemei de lucru pe serverul de test

Instrumente: `una_archive/` (SSH la serverul bazei ca SYSDBA, Data Pump), `Client/scripts/build_client_dev.py`, `post_dev.py`,
`views_from_prod.py`, `fk_cmp.py`, `rows_cmp.sh`.

1. Se ia **arhiva de noapte** a schemei (Data Pump în 7z) din directorul copiilor de rezervă ale serverului; PROD nu se exportă din
   nou fără hotărârea proprietarului.
2. `build_client_dev.py extract` — dump-ul în `DATA_PUMP_DIR` al bazei de test; `import` — impdp ca SYSDBA, job separat (tabela
   master în SYS), fără view-uri; `status` — urmărirea jobului.
3. `views_from_prod.py` — view-urile din textele PROD; `post_dev.py triggers / grants / compile / verify` — triggerele (cele pe
   view-uri nu vin cu `EXCLUDE=VIEW`), granturile, recompilarea, comparația numărului de obiecte pe tip și stare.
4. `fk_cmp.py` / `fk_cmp.py apply` — constrângerile lipsă (PK / UK / FK / CHECK) din `DBMS_METADATA` al producției.
5. Verificarea rândurilor: numărul de rânduri al fiecărui tabel = jurnalul exportului (`rows_cmp.sh`). Obiecte invalide — nu mai
   multe decât pe PROD.
6. Ce **lipsește** intenționat în copie: db link-urile de producție (frontul restaurantului / caselor), directoarele de I/O ale
   producției, joburile, ACL-urile de rețea spre exterior. Dacă ceva nu merge fără ele — hotărăște proprietarul.
7. Trecerea în registru ca «istoric»: `upd_seed.py` (codul `…-B00`).

**Capcanele impdp 11.2:**
- view-urile cu `chr(0)` în text opresc importul (`LPX-00216`) — view-urile se creează din textul PROD, nu din dump;
- un `EXCLUDE=<cale>` care nu există în dump oprește jobul (`ORA-39168`) — se exclud numai căile existente;
- triggerele pe view-uri nu se creează când view-urile sunt excluse — se aduc cu `post_dev.py triggers`;
- în copie lipseau 361 de chei externe (și ștergeri în cascadă) → documentul 308 **dubla sumele** la repetare; după
  `fk_cmp.py apply` — corect. Constrângerile se compară totdeauna cu PROD;
- tabelele master ale joburilor oprite rămân în SYS — nu se șterg de agent, se trec în raport.

## 2. Profilurile `una_upd`: sursa, ținta, bazele protejate

`una_upd/profiles.json` (modelul — `profiles.example.json`):

| Câmp | Sens |
|---|---|
| `role` | `source` — numai citire (READ ONLY), `target` — aici se aplică pachetele |
| `owner` | schema-proprietar a tabelelor `A$ADM` / `A$ADP` / `A$LOB` |
| `dict` | de unde textele obiectelor: `own` (contul = proprietarul), `all` (ALL_*), `ssh` (DBA_* prin SSH ca SYSDBA, numai SELECT) |
| `pwfile` / `pwkey` | fișierul proprietarului și cheia rândului cu parola |
| `git` / `git_push` | depozitul git al configurației-țintă; push numai cu `git_push` și remote |
| `protected_dbs` (la rădăcină) | bazele pe care scrierea este interzisă (serverul de producție) |
| `allow_protected` | excepția pentru **un singur** profil: numele bazei protejate în care acel profil poate scrie |

- Profilul cu PROD ca țintă (`…@prod-target` cu `allow_protected`) se face **numai** cu hotărârea explicită a proprietarului pentru
  un pachet anume (la CLIENT: F42 cursurile BNM, 07.12.2026), cu depozit git local separat, fără push.
- `upd.py profiles` — lista; proba conexiunii — `upd.py registry <profil>` (numai citire, în afară de crearea tabelelor
  registrului la prima rulare pe țintă).

## 3. Ordinea aplicării pachetelor

Lista completă — [`PACKAGES_RO.md`](PACKAGES_RO.md) (ordinea registrului `UNA_UPD_REG` al copiei CLIENT, dependențe, categoria pentru altă bază).

1. **Istoricul (scripturi, nu pachete):** B00 copia → M01 configurația modulului de salarii (`mod_install.py plan / apply`) →
   M02 obiectele DB (`db_port.py plan / export / import / columns / compile`) → M03 codul existent la versiunea modelului
   (`upd_src.py baseline / fetch / apply`) → L04 parametrii fiscali → C05 codurile clientului în acțiuni (`cfg_adapt.py`,
   `cfg_adapt2.py`) → C06 cheile externe (`fk_cmp.py apply`) → D07 documentația → L08 formele TVA. Apoi `upd_seed.py` le trece
   în registru ca `ISTORIC` și completează `UNA_UPD_MAP` (OBJ_ID model → țintă), ca actualizările următoare să înlocuiască nodurile, nu să le dubleze.
2. **Pachetele** (pentru fiecare):
   ```
   python upd.py plan packages\<cod> <țintă>          # ce se schimbă; se citește integral
   python upd.py apply packages\<cod> <țintă> --git [--push]
   ```
   Ordinea: L09 → F10 → L11 → L12 → C14 → (P13 — numai test, «proiect») → D15–D20 (documentația, proprie clientului) →
   U21, U22 (numai copia de test) → M23 → C24 → C25 → F28 → C29 → C31 → C32 → F33 → F34 → C35 → F36 → (F37 — proiect) →
   C39 → C40 → C41 → F42 → F43 → C44 → C45 →
   salarii: C47 → F48 → F46 → C49 → C50 → C51 → C52 → C53 → L58 → L61 →
   IPC21: C54 → C55 → C56 → C57 → C59 → F60 →
   cost și vânzări: F62 → F64 → F65 → F67 → F68; numai copia de test: F66.
3. Nu se aplică: C26 și F63 (anulate), C30 (eroare, înlocuit de C31), R27 (numai restaurarea după anularea M23), C38 (corecția încercării
   eșuate F37 — numai dacă aceeași eroare se repetă).
4. Pachete noi pentru altă țintă: `upd.py scan <model> <țintă> <data>` (ce e nou în model după `A$ADM.MODIFIED`),
   `upd.py export <model> spec.json --target <țintă>`; codul `<CLIENT>-<AAAA.LL>-<tip><nr>` (L legislativ, F funcțional,
   C corecție, P proiect de lege), denumirea și nota RO / RU / EN, temeiul legal, statutul normei, data intrării în vigoare.

## 4. Adaptarea codurilor și conturilor străine

**Setările de calcul ale altui client nu se copiază.** Modulul se configurează pe codurile și conturile bazei-țintă; din model
se iau numai parametrii publici (impozit, scutiri, calendar).

- După transfer se caută în SQL-urile acțiunilor, în view-uri și pachete codurile modelului: tipuri de calcul, articole, conturi
  (`cfg_adapt.py`, `cfg_adapt2.py`, `tva_adapt.py`, `tva_adapt_pkg.py`, `dyn_refs.py` — obiectele pomenite numai în SQL dinamic).
- Dicționarele cu datele modelului (`TMS_SYSS` studii, instituții etc.) nu se copiază.
- Înainte de a copia `A$ADM` / `A$ADP` / `A$LOB` se caută obiectele DB pomenite și **în machete** (`A$LOB`), nu numai în
  proprietăți: un view lipsă oprește clientul la deschiderea documentului.
- Când un modul înlocuiește altul cu aceleași SYSFID — documentele vechi trec pe SYSFID + 1000, formele vechi pe DB ID + 1000,
  jurnal separat «old_…» (exemplu — F33).
- Pachetele comune (`UN$FUNCTS`, `GFC_UTIL`, `UN$SOLD`, `ABM_UTIL`) — vezi «Lecții», exemplul C44.

## 5. Memoria cache a clientului și proba în UNA v6, cu acte

1. Clientul — UNA v6 din distribuție (`latest.txt`), dezarhivat pe discul de lucru, Instant Client din kit, `TNS_ADMIN` din configurație.
2. **Înainte de fiecare probă** se redenumește cache-ul de pornire `%LOCALAPPDATA%\UNIA\cache\<baza>_<schema>_…` — altfel nodurile
   noi nu se văd («Section is not available to this user»).
3. Utilizatorul — de serviciu (`Automat`) cu parolă de test **numai în copie** (`A$UTIL.SET_PASSWD`), parola într-un `*.psw` al sarcinii.
4. Conducerea clientului: `Client/scripts/una6.py start | cmd | stop` (canalul de comenzi `startup.ini` `CmdEnabled=1`, fișiere
   `in\*.cmd` în UTF-8: `jrnl:`, `form:`, `report:`, `set:`, `post:`, `savedoc`, `closeall`); `drv.py`, `dlg.py` — meniuri și ferestre modale.
5. Probele: fiecare tip de document se deschide (`doc_try_all.py`); lanțul lunii pe salariați de test (`chain.py`, `act_run.py` —
   acțiunile documentelor cum sunt în configurație); rapoartele — cel puțin 5 scheme salvate, salvare .xlsx (`rep_build_all2.py`),
   cartea rapoartelor (`rep_book.py`, foi întregi cu formatarea — `import_1c/tools/xl_copy.py`); rapoartele cu macro Excel — în
   Python (`xlrep.py`); raportul universal — `univ_py.py` (planul de conturi 1).
6. Un raport gol nu este o probă: datele de exemplu se fac în luna următoare a anului curent, fără a dubla datele de test existente.
7. Actele RO / RU / EN (examinare, testare cu capturi, instrucțiune, exemple de calcul): generatorii se scriu pentru fiecare client (nu sunt în complectul public: conțineau datele clientului). Fără date personale reale; legătura spre ajutorul UNA în antet și la sfârșit.

## 6. Registrul, git commit / tag / push

- `apply` scrie în schema-țintă: `UNA_UPD_REG` (versiunea `AAAA.LL.ZZ.N`, starea `APLICAT` / `PROIECT` / `ANULAT` / `ISTORIC` /
  `EROARE`), `UNA_UPD_OBJ`, `UNA_UPD_BAK` (copiile de rezervă), `UNA_UPD_MAP`.
- Cu `--git` — commit și tag `v<versiune>` în `una_upd/repos/<țintă>` (`packages/`, `REGISTRY.json`, `CHANGELOG_RO/RU/EN.md`, `VERSION`).
- `--push` / `git_push` — în depozitul GitHub privat al configurației (`gh repo create <proprietar>/una-config-<țintă> --private`).
- `upd.py gitsync <țintă>` — trimite registrul curent; `upd.py registry <țintă> --html reports\registru.html` — pagina RO / RU / EN.

## 7. Anularea

```
python upd.py rollback <cod> <țintă> --git --pkg packages\<cod>
```

- Nu se șterge nimic: nodurile înlocuite se dezactivează (`DATE_FINAL`), textele și valorile vechi revin din `UNA_UPD_BAK`,
  obiectele și rândurile noi rămân și apar în raport. În registru — rândul `<cod>:anulare`.
- După anularea unui modul, obiectele DB aduse de el la versiunea modelului se readuc printr-un pachet de restaurare din PROD (exemplu R27).
- O aplicare eșuată (`EROARE`) — se află cauza, se corectează pachetul (versiunea veche — în `packages\_old`), se aplică din nou;
  efectele secundare se scot cu un pachet de corecție separat (exemplu C38).

## Lecții și capcane

1. **Pachetele comune ale modelului aduc conturi străine scrise în cod.** `UN$FUNCTS`, `GFC_UTIL`, `UN$SOLD`, `ABM_UTIL` au venit
   din MODEL odată cu salariile (M03), iar în `UN$FUNCTS` erau scrise conturile MODEL (7118, 6115). Vânzările magazinelor
   nu se mai înregistrau pe copie. Corecția — pachetul C44: 7118 → 7141, contul costului — din parametrul `MODMATER_ContTVR71`
   (7112), 6115 → 6121. Regula: după transferul oricărui pachet comun — `src_diff.py` / `obj_cmp.py` față de PROD și căutarea
   conturilor de 4 cifre în text.
2. **Sesiunea se inițializează ca a clientului sau ca ORDS.** Codul chemat în afara clientului, fără utilizator UNA, cade cu
   `ORA-28112` (politica VPD) sau «Redactarea documentului este interzisa» (triggerul perioadei `TRIG_BFALL_TMDB_DOCS2`). Trebuie:
   `un$userparams.registeruser(<login>, <parola>)` + `un$userparams.loadglobalworkperiod` (cum face încărcătorul vânzărilor F43),
   sau ca în `chain.session()`: `envun4.envsetvalue('param_userid' …)`, `Pk_Utils.LoadParameters`, `Sl_Ini.LoadParameters`,
   `UN$NRDOC` / `UN$SYSFID` / `UN$DATADOC`. Pentru corecții în masă — `envun4.envsetvalue('dont_fire_trigger','1')`. Pe copia de
   test perioadele de lucru sunt deschise tuturor (U22).
3. **`Client/scripts/ddl.py` acoperă modulul cu același nume `una_upd/ddl.py`** și la import execută `sys.argv[1]` ca SQL.
   În scripturile care importă `una_upd`, calea `una_upd` se pune **prima** în `sys.path`.
4. **`upd_src.py fetch` a rescris odată ~2 500 de obiecte.** Un nume care nu există în model a exportat toată schema, iar `apply` a
   înlocuit ~2 500 de obiecte în copie. Restabilit cu `undo_gutil.py` + `resync.py`, verificat cu `cmp_one.py`. Acum scriptul are
   protecții (0 găsite — stop; peste 400 de instrucțiuni — refuz), dar **numărul obiectelor după `fetch` se verifică înainte de orice `apply`**.
5. **Două registre de înregistrări.** În `TMDB_CM` CLIENT — registrul 1 (financiar: rapoarte, impozite, închiderea la 31.12) și
   registrul 2 (copia de gestiune din casă / bancă / vânzări). Fără filtrul `DTNRCM = 1` / `CTNRCM = 1` sumele se dublează
  . Orice interogare a rulajelor — cu filtrul registrului; modulele (AFIX — C31) la fel.
6. **Memoria cache a clientului.** După orice schimbare a configurației se redenumește `%LOCALAPPDATA%\UNIA\cache\…`; altfel
   «Section is not available (LAC)».
7. **Baza protejată.** `conn.py` nu scrie într-o bază din `protected_dbs` dacă profilul nu o numește în `allow_protected`.
   Profilul-excepție — numai cu hotărârea scrisă a proprietarului, pentru un pachet, fără push.
8. **Parolele.** Numai din fișierul proprietarului, la conectare; în `startup.ini` al clientului — numai secundele intrării.
   Parola temporară a utilizatorilor — aleatorie, cu schimbare la prima intrare (`Password` + `NeedChangePassword`, U21).
9. **CP1251.** În coloanele VARCHAR2 româna fără diacritice (sau ş, ţ cu sedilă); titlurile cu diacritice se iau din manifeste.
10. **Blocările pe copia de test.** Sesiunile străine care țin o blocare (`v$lock` TM) se pot închide numai pe copie — cu jurnal și
    în raport (`Client/work/kill_blocker.py`). Pe PROD — niciodată.
11. **Documentul 308 și repetările.** Unele acțiuni adună sumele la repetare — înainte de repetare se curăță rândurile / înregistrările.
12. **Cursurile BNM (F42).** Seturile de cursuri diferă între baze (CLIENT 0, 1, 3; MODEL 2, 3); Oracle 11.2 — numai HTTP
    (HTTPS → ORA-29273); la CLIENT un trigger interzice UPDATE / DELETE în `TXCURS` — încărcătorul numai inserează.
13. **Raportul universal vechi** (RAPORT UNIVERSAL, «BDE are not supported!») nu se testează — se dezactivează în arbore.
    Raportul universal RG12 clientul v6 îl încarcă, dar nu-l desenează (șablonul RG1328C.vts) — se construiește cu `univ_py.py`.
14. **Casa retrimite bonurile.** Încărcătorul vânzărilor caută întâi documentul existent (payId, număr fiscal, oră — F64; număr sau
    interval, fără secunde — F67) și nu înregistrează bonul fără număr fiscal (F68). Repetarea nu trebuie să dubleze nimic.
15. **Două triggere INSTEAD OF pe același view** (cel vechi al clientului și cel adus de modul) scriu fiecare rând de două ori — după
    transfer se verifică `USER_TRIGGERS` pe view-urile modulului și se dezactivează cel vechi (C50).
16. **IPC21** cere toate codurile CNAS în R/205: o listă goală dă SQL nevalid (ORA-00936), iar view-ul tabelului 1.1 lipsea (C54, C57, C59, F60).
17. **A doua bază a aceluiași client** are registrul, profilul și codul ei de pachete (`CLIENT2-…`); pachetele nu se amestecă.

Ajutorul UNA: https://xwiki.una.md/bin/view/UNA/Uniacc4_HelpGeneral
