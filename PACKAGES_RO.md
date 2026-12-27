# Pachetele în ordinea aplicării (CLIENT@test, versiunea 2026.12.25.1)

[Română](PACKAGES_RO.md) · [Русский](PACKAGES_RU.md) · [English](PACKAGES_EN.md) · Ajutorul UNA: https://xwiki.una.md/bin/view/UNA/Uniacc4_HelpGeneral

Ordinea = registrul `UNA_UPD_REG` al copiei de test. Se arată starea finală a fiecărui cod; încercările eșuate și anulările sunt în registru.

| Nr. | Cod | Ce face | Tip | Starea pe CLIENT@test | Depinde de | Pe altă bază |
|---|---|---|---|---|---|---|
| 1 | `CLIENT-2026.11-B00` | Copia CLIENT@test din arhiva nocturna 12.11.2026 (baza) | istoric | ISTORIC |  | S |
| 2 | `CLIENT-2026.11-M01` | Modulul de salarii din MODEL: configuratia (903 noduri) | functional | ISTORIC | B00 | S |
| 3 | `CLIENT-2026.11-M02` | Modulul de salarii: 346 obiecte DB si 54 coloane noi | functional | ISTORIC | M01 | S |
| 4 | `CLIENT-2026.11-M03` | Codul existent adus la versiunea MODEL (18 pachete, 29 view-uri, 42 triggere) | functional | ISTORIC | M02 | S |
| 5 | `CLIENT-2026.11-L04` | Parametrii fiscali 2020–2026, calendarul 2026, CAS 24 % / CNAM 9 % din 01.01.2026 | legislativ | ISTORIC | M03 | S |
| 6 | `CLIENT-2026.11-C05` | Codurile CLIENT in actiunile documentelor 335, 307, 303 | corectie | ISTORIC | L04 | S |
| 7 | `CLIENT-2026.11-C06` | 361 chei externe ale productiei (dublarea sumelor in documentul 308) | corectie | ISTORIC | M02 | S |
| 8 | `CLIENT-2026.11-D07` | Documentatia contabila in configuratie (A$LOB tip 20) | functional | ISTORIC | B00 | S |
| 9 | `CLIENT-2026.11-L08` | Formele TVA (declaratia TVA, anexele TVAFACT / TVALIVR) pe codurile CLIENT | legislativ | ISTORIC | M03 | S |
| 10 | `CLIENT-2026.11-L09` | Situații financiare SNC: Bilanț (F1), F2, F3, F4, Anexa 7 și setările rândurilor | legislativ | APLICAT | B00 | A |
| 11 | `CLIENT-2026.11-F10` | IPC21: forma parametrilor anuali (ediția 2024) | functional | APLICAT | M01 | G |
| 12 | `CLIENT-2026.11-L11` | Calendarul de producție 2027 (sărbători, norme de zile și ore) | legislativ | APLICAT | M02 | G |
| 13 | `CLIENT-2026.11-L12` | Salariul minim pe țară 2025–2026 și verificarea salariilor tarifare | legislativ | APLICAT | M02 | G |
| 14 | `CLIENT-2026.11-C14` | Calendar: ajunul sărbătorii (−1 oră) numai în zi lucrătoare; normele 2026–2027 recalculate | corectie | APLICAT | L11 | G |
| 15 | `CLIENT-2027.01-P13` | Politica fiscală 2027 (proiect): scutirea personală 40 000 lei pe an | legislativ | PROIECT | L04 | P |
| 16 | `CLIENT-2026.11-D15` | Ghidul contabilului: politica contabilă și instrucțiunea pe module (documentație în configurație) | functional | APLICAT | D07 | H |
| 17 | `CLIENT-2026.11-D16` | Ghidul contabilului — redacția finală a politicii contabile (decizii luate, planul 1 de conturi) | functional | APLICAT | D15 | H |
| 18 | `CLIENT-2026.11-D17` | Raportul universal: 11 scheme «GHID …» pentru verificarea fiecărui modul | functional | APLICAT | B00 | A |
| 19 | `CLIENT-2026.11-D18` | Schemele «GHID …»: selecția câmpurilor și a coloanelor în editorul structurii (RSE) | corectie | APLICAT | D17 | A |
| 20 | `CLIENT-2026.11-D19` | Documentația schemelor salvate în configurator: liste de scheme, capturi, exemple Excel și PDF | functional | APLICAT | D18 | H |
| 21 | `CLIENT-2026.11-D20` | Ghidul contabilului: capitolul 16 «Controlul prin raportul universal» și exemplele schemelor în module | functional | APLICAT | D16, D19 | H |
| 22 | `CLIENT-2026.11-U21` | Utilizatorii consultanților c1, c2, c3, c4 (grupul administratorilor) | functional | APLICAT | B00 | T |
| 23 | `CLIENT-2026.11-U22` | Copia de test: perioadele de lucru deschise pentru toți utilizatorii (01.01.2000–31.12.2099) | functional | APLICAT | B00 | T |
| 24 | `CLIENT-2026.11-M23` | Mijloacele fixe: modulul AFIX din MODEL (documente, rapoarte, setări, uzura în scopuri fiscale) | functional | APLICAT | M03 | G |
| 25 | `CLIENT-2026.11-C24` | Mijloacele fixe: corecții după M23 (corpul PKG_AFX, BG_UTIL, BG_UZURA_NULA) | corectie | APLICAT | M23 | G |
| 26 | `CLIENT-2026.11-C25` | Jurnalul «01. Active fixe»: filtrul pe codurile CLIENT (fără tipul 48101) | corectie | APLICAT | M23 | A |
| 27 | `CLIENT-2026.11-C26` | Mijloacele fixe: grupul vechi de documente rămâne cel de lucru; documentele AFIX noi — după conversia datelor | corectie | ANULAT | M23 | X |
| 28 | `CLIENT-2026.11-R27` | Mijloacele fixe: obiectele DB readuse la starea producției CLIENT (după anularea M23) | corectie | APLICAT | M23 (anulat) | X |
| 29 | `CLIENT-2026.11-F28` | Mijloacele fixe: parametrii modulului AFIX pe conturile CLIENT și catalogul mijloacelor fixe | functional | APLICAT | M23, C24 | A |
| 30 | `CLIENT-2026.11-C29` | Mijloacele fixe: coloana TMS_UNIVERS.GR2 lărgită la 30 de caractere (setul de atribute al fișei AFIX) | corectie | APLICAT | M23 | G |
| 31 | `CLIENT-2026.11-C30` | Mijloacele fixe: valorile implicite ale coloanelor din tabelele AFIX (ca în MODEL) | corectie | EROARE | M23 | X |
| 32 | `CLIENT-2026.11-C31` | Mijloacele fixe: soldurile modulului AFIX numai pe planul de conturi 1 (parametrul NRCM) și fără împărțire pe secții | corectie | APLICAT | M23 | A |
| 33 | `CLIENT-2026.11-C32` | Jurnalul «01. Active fixe»: filtrul pe codurile CLIENT (fără tipul 48101), pe nodul instalat din nou | corectie | APLICAT | C25 | A |
| 34 | `CLIENT-2026.11-F33` | Mijloacele fixe: documentele vechi pe codurile 61xx, formele vechi și jurnalul «old_OS» pentru istoric | functional | APLICAT | M23, F28 | A |
| 35 | `CLIENT-2026.11-F34` | Formulare cu regim special: evidența formularelor și a diapazoanelor de numere (facturi fiscale, avize) | functional | APLICAT | M03 | G |
| 36 | `CLIENT-2026.11-C35` | Formulare cu regim special: triggerele de numerotare ale tabelelor TF_STRICTPAPERS (ID din secvența ID_PAPER) | corectie | APLICAT | F34 | G |
| 37 | `CLIENT-2026.11-F36` | Formulare cu regim special: numărul următor din diapazonul operatorului în documentul de vânzare (acțiunea «Numar din diapazon») | functional | APLICAT | F34, C35 | A |
| 38 | `CLIENT-2026.11-F37` | Formulare cu regim special: conturile modulului în planul de conturi (9511, 9512 extrabilanțiere și 2610) — proiect | functional | PROIECT | F34 | P |
| 39 | `CLIENT-2026.11-C38` | TMS_PDC: scoaterea celor 8 coloane goale adăugate din greșeală la încercarea F37 (structura planului de conturi ca înainte) | corectie | APLICAT | F37 (încercarea eșuată) | X |
| 40 | `CLIENT-2026.11-C39` | Formulare cu regim special: adaptarea la CLIENT (seturile de o cifră în casare, tipurile de vânzare CLIENT în raport) | corectie | APLICAT | F34, F36 | A |
| 41 | `CLIENT-2026.11-C40` | Formulare cu regim special: triggerul de numerotare al rândurilor de detaliu (TMDB_ST201DE), necesar casării | corectie | APLICAT | F34 | G |
| 42 | `CLIENT-2026.11-C41` | Formulare cu regim special: corecția textului acțiunii «FC» a casării (37) — câmp lipsă în GROUP BY | corectie | APLICAT | C39, C40 | G |
| 43 | `CLIENT-2026.11-F42` | Cursurile oficiale BNM: încărcarea din forma «Cursuri valutare» și lucrarea zilnică (pachetul VALUTALOADER) | functional | APLICAT |  | A |
| 44 | `CLIENT-2026.12-F43` | Vânzările magazinelor din UNARetail Offline: bonurile cu cod de bare dublu, fără documente goale, data și numărul bonului, plata cu cardul | functional | APLICAT | M03 | A |
| 45 | `CLIENT-2026.12-C44` | UN$FUNCTS: conturile CLIENT pentru costul și venitul vânzărilor (corecția mutării din MODEL) | fix | APLICAT | M03, F43 | A |
| 46 | `CLIENT-2026.12-C45` | Jurnalul «04.Касса»: filtrul tipurilor de documente ca în producție (cu «Выручка касс» 1210) | fix | APLICAT | F43 | A |
| 47 | `CLIENT-2026.12-F46` | Salariul net: brutul din net cumulat dupa data platii, ca in 1C | functional | APLICAT | M03, C47 | A |
| 48 | `CLIENT-2026.12-C47` | Bazele impozitului pe venit, CNAM si CAS: codurile de calcul din «335» si majorarea brutului din net | fix | APLICAT | M03 | A |
| 49 | `CLIENT-2026.12-F48` | Regimul de lucru 5*6 (6 ore pe zi): R/18 cod 4 si calendarul 2026-2027 | functional | APLICAT | M03 | A |
| 50 | `CLIENT-2026.12-C49` | «07» CAS angajator: conturile din parametrii actiunii; Fabrica Dt 8112 -> CAS Dt 8113 cu analitica salariului | fix | APLICAT | M03 | A |
| 51 | `CLIENT-2026.12-C50` | «09» concediul medical: un singur trigger pe VMDB_SAL_BUL_MED; partea angajatorului pe contul de cheltuieli al salariatului | fix | APLICAT | M03 | A |
| 52 | `CLIENT-2026.12-C51` | «08-Directionarea la plata»: filtrul «luna calculului» + codurile (ORA-00920) | fix | APLICAT | M03 | G |
| 53 | `CLIENT-2026.12-C52` | Salariile: articolul de cheltuieli (DTSC) pe inregistrarile «335», «10», «09» si «07» | fix | APLICAT | M03, F46 | A |
| 54 | `CLIENT-2026.12-C53` | Salariile: centrul de cost (DTSC1) si subdiviziunea (DTDEP) ca in practica CLIENT; salariatul pe Ct 5311 / 5331 | fix | APLICAT | C52 | A |
| 55 | `CLIENT-2026.12-C54` | R/205: codurile CNAS ale tipurilor de absente (pentru IPC21, tabelul 2) | fix | APLICAT | M03 | A |
| 56 | `CLIENT-2026.12-C55` | SL_IPC21: conturile scrise in cod -> constante in antet, redefinite prin TMS_CONST IPC21 | fix | APLICAT | M03 | A |
| 57 | `CLIENT-2026.12-C56` | Planul de conturi: analitica 1 a conturilor 8112 / 8113 = articolul de cheltuieli (in loc de produs) | fix | APLICAT |  | A |
| 58 | `CLIENT-2026.12-C57` | R/205: tipurile de absente cu coduri CNAS cerute de IPC21 (155, 157, 158, 165, 100, 99, 156) si codul concediului anual | fix | APLICAT | C54 | A |
| 59 | `CLIENT-2027.01-L58` | Scutirile la impozitul pe venit din 2027: personala 40 020, majorata 46 680, persoana intretinuta 11 040 lei pe an | legislative | APLICAT | L04 | G |
| 60 | `CLIENT-2026.12-C59` | R/205: tipurile de absente cu codurile CNAS 3, 97, 15300, 16012 (folosite direct in SQL-ul IPC21 Tab.2) | fix | APLICAT | C57 | A |
| 61 | `CLIENT-2026.12-F60` | IPC21: view-ul tabelului 1.1 (YIPC21_TMDB_ST201M) — lipsea, actiunea «xml» se oprea | functional | APLICAT | M03 | G |
| 62 | `CLIENT-2027.01-L61` | Din 2027: indemnizatia de boala din contul angajatorului (primele 5 zile) intra in baza impozitului pe venit; CAS si CNAM — nu | legislative | APLICAT | C47 | A |
| 63 | `CLIENT-2026.12-F62` | Actiunea «Перерасчет FIFO 2171»: FIFO pe partide pentru marfurile 2171 (216 - cost mediu, 217 - FIFO) | functional | APLICAT |  | A |
| 64 | `CLIENT-2026.12-F63` | Productia proprie pe 2161 din 01.10.2026: marca GR2 P, vanzarile caselor pe 2161 / 6111 / 7111 | functional | ANULAT | F43 | X |
| 65 | `CLIENT-2026.12-F64` | Incarcarea vanzarilor: bonul retrimis de casa nu mai face document dublu | corectie | APLICAT | F43 | A |
| 66 | `CLIENT-2026.12-F65` | «Выручка касс»: cardul Dt 2451 Ct 2215 fara casa 2417, numerarul Dt 2417 Ct 2215 | functional | APLICAT | F43 | A |
| 67 | `CLIENT-2026.12-F66` | Verificarea arhivei la pornirea clientului oprita pe testdb (WARNBACKUPDAYS = 0) | functional | APLICAT |  | T |
| 68 | `CLIENT-2026.12-F67` | Incarcarea vanzarilor: bonurile incarcate din fisierul casei nu se dubleaza la retrimitere | corectie | APLICAT | F64 | A |
| 69 | `CLIENT-2026.12-F68` | Incarcarea vanzarilor: bonul fara numar fiscal nu se inregistreaza, ramane cu eroare | corectie | APLICAT | F67 | A |

## A doua bază (CLIENT2): pachetele ei, registru separat

| Cod | Ce face | Tip |
|---|---|---|
| `CLIENT2-2026.12-C01` | Declaratia TVA12: r.17 = soldul initial 5342, stornarea TVA din avansuri micsoreaza TVA pe livrari | corectie |
| `CLIENT2-2026.12-C02` | Generarea FC (incasari): stornarea TVA din avans pe 2261 pentru 2215, cu cota si clientul; conturile in antet | corectie |
| `CLIENT2-2026.12-C04` | TVA12 r.11: stornarea TVA din avansuri numai pe registrele contabile 1 si 3 (completarea C01) | corectie |
| `CLIENT2-2026.12-F06` | Verificarea arhivei la pornirea clientului oprita pe testdb (WARNBACKUPDAYS = 0) | functional |

**Legenda coloanei «Pe altă bază»:**

- **S** — scripturi (istoric, nu pachet) — se repetă cu `Client/scripts`
- **G** — general — plan, apoi aplicare
- **A** — adaptare — codurile / conturile țintei, nu cele CLIENT
- **H** — specific CLIENT — se refac pentru client
- **T** — numai pe copia de test
- **P** — proiect — numai pe copia de test, stare «proiect»
- **X** — nu se aplică (anulat / eroare / restaurare)

Ajutorul UNA: https://xwiki.una.md/bin/view/UNA/Uniacc4_HelpGeneral
