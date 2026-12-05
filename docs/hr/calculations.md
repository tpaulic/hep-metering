# Kako rade izračuni

[English](../calculations.md) | **Hrvatski**

Svi novčani iznosi su **procjene** iz očitanja brojila i objavljenih cijena.
Mjerodavan je uvijek račun koji izda HEP. Koliko je model točan za vaš ugovor,
pokazuje [senzor provjere računa](entities.md#status-obračuna-dijagnostika).

## Izvori podataka

| Izvor | Što se čita | Koliko često |
| --- | --- | --- |
| mjerenje.hep.hr | Četvrtsatna očitanja preuzete i predane energije za tekući i prethodni mjesec | Svaki sat |
| mjerenje.hep.hr | Mjesečni zbrojevi za zadnjih 12 mjeseci (za prognozu) | Jednom; prošli mjeseci ostaju u memoriji do ponovnog pokretanja Home Assistanta |
| mojracun.hep.hr (HEPI) | Stanje, računi, višak energije, uplate | Svaki sat |
| mojracun.hep.hr (HEPI) | Tarifni model, obračunati kWh po mjesecu, očitanja brojila | Jednom dnevno |
| mojracun.hep.hr (HEP Elektra) | Stanje, računi, uplate, tarifni model | Svaki sat |
| mojracun.hep.hr (HEP Elektra) | Mjesečno preuzeti i predani kWh po tarifi | Jednom dnevno |
| Javni cjenik HEP Elektre | Cijene energije i mrežarine (mrežarina, OIE i PDV i za HEPI) | Jednom dnevno |
| Javni HEPI cjenik (hepi.hep.hr) | HEPI cijene energije i mjesečna naknada za opskrbu | Jednom dnevno |

## Podjela na VT / NT

Očitanja se po dobu dana dodjeljuju višoj (VT) ili nižoj (NT) tarifi:

| Razdoblje | VT | NT |
| --- | --- | --- |
| Ljetno računanje vremena (zadnja nedjelja u ožujku – zadnja nedjelja u listopadu) | 08:00 – 22:00 | 22:00 – 08:00 |
| Zimsko računanje vremena (ostatak godine) | 07:00 – 21:00 | 21:00 – 07:00 |

Ljetno računanje vremena prati točne datume pomicanja sata (vremenska zona
Europe/Zagreb). Nedjelje i blagdani se ne računaju posebno.

HEP svako 15-minutno očitanje označava **krajem** intervala: očitanje u
07:00 je energija od 06:45 do 07:00 (NT po zimskom vremenu), a očitanje u
00:00 pripada prethodnom danu. Tarifa i dan određuju se po početku
intervala.

## Tarife

Tarifa ovisi o korisničkom portalu:

| Portal | Korištena tarifa | Cijene | Izvor | Cijene na dan |
| --- | --- | --- | --- | --- |
| HEPI | Vaš tarifni model s portala: HEPI Bijeli ili Plavi | Energija i naknada za opskrbu: javni HEPI cjenik (CSV), dohvaća se jednom dnevno | [HEPI cjenik](https://hepi.hep.hr/sto-je-hepi/hepi-cjenik-74/74) (javno, bez prijave) | Dan zadnjeg uspješnog dohvata |
| Nije postavljen | HEPI Bijeli | kao gore | kao gore | kao gore |
| HEPI, cjenik nedostupan | kao gore | Ugrađena kopija tog cjenika | kao gore | 2026-12-03 |
| HEP Elektra | Vaš tarifni model: Plavi, Bijeli ili Crveni | Javni cjenik HEP Elektre, dohvaća se jednom dnevno | [`obracun/cjenik`](https://mojracun.hep.hr/elektra/v1/api/obracun/cjenik) (javno, bez prijave) | Dan zadnjeg uspješnog dohvata |
| HEP Elektra, cjenik nedostupan | kao gore | Ugrađena kopija tog cjenika | kao gore | 2026-11-30 |

Korištena tarifa, njezin izvor i datum prikazani su u atributima
`tariff_name`, `tariff_source` i `tariff_prices_as_of` senzora
`sensor.hep_account_balance` i `sensor.hep_financial_debug`.

Mrežne naknade (distribucija, prijenos, mjerna usluga) regulira HERA i iste su
za sve opskrbljivače. Službeni izvor je
[HEP ODS](https://www.hep.hr/ods/kupci/kucanstvo/tarifne-stavke-cijene/160),
koji ih objavljuje samo kao sliku i PDF, pa integracija iste vrijednosti čita
iz javnog cjenika HEP Elektre, i za HEPI i za HEP Elektru, zajedno s naknadom
za OIE i PDV-om. Ugrađena kopija odgovara tarifnim stavkama HEP ODS-a koje
vrijede od 1. siječnja 2026. (NN 150/2025).

Model računa:

- **Opskrba:** cijena energije × naplaćena preuzeta energija + naknada za
  obnovljive izvore (OIE) + solidarna naknada − popust na solidarnu naknadu
  (HEPI) + mjesečna naknada za opskrbu.
- **Mrežarina:** cijena distribucije i prijenosa × naplaćena preuzeta energija
  + mjesečna naknada za mjernu uslugu.
- **PDV:** 13 % od opskrbe + mrežarine.
- **Višak energije:** predani višak × cijena viška.
  - HEPI i HEP Elektra: 80 % cijene energije u istoj tarifi (čl. 51. st. 7.
    Zakona o obnovljivim izvorima energije, NN 138/21, 83/23), npr. HEPI
    Bijeli VT 0,8 × 0,097189 = 0,077751 EUR/kWh.
  - HEP Elektra zaokružuje višak na cijele kWh.

Ne modelira se: naknada za snagu kod tarifnog modela *Crveni*, promjene
cijena tijekom godine (za cijelu prognozu koriste se današnje cijene) ni
pravila samoopskrbe koja vrijede od 1. siječnja 2026. (NN 78/25: nema
netiranja, višak se vrednuje kao kSO × prosječna cijena energije). Ona vrijede
samo za kućanstva koja su zahtjev HEP ODS-u predala nakon 31. prosinca 2025.;
ranija zadržavaju netiranje deset godina od datuma trajnog pogona.

## Samoopskrbno netiranje

U samoopskrbi se predana energija najprije prebija s preuzetom u istom
mjesecu:

- **Dvotarifni modeli (HEPI Bijeli, Elektra Bijeli i Crveni):** netiranje po
  tarifi – predano u VT protiv preuzetog u VT, predano u NT protiv preuzetog u
  NT.
  - preuzeto > predano u tarifi → razlika se naplaćuje;
  - predano > preuzeto u tarifi → razlika se priznaje kao višak.
- **Jednotarifni model (Elektra Plavi):** netiranje cijelog mjeseca – ukupno
  predano protiv ukupno preuzetog, po jedinstvenoj (VT) cijeni.

## Tekući mjesec i predviđeno stanje

**Procijenjeni rezultat mjeseca** = vrijednost viška − procijenjeni račun za
dosadašnja očitanja ovog mjeseca.

**Predviđeno stanje računa** = trenutno stanje + rezultat prethodnog mjeseca
ako ga HEP još nije obračunao + procijenjeni rezultat mjeseca.

Prethodni mjesec smatra se obračunatim kad se na korisničkom portalu pojavi
račun za to razdoblje (vidi `sensor.hep_billing_status`). Do tada je njegov
procijenjeni rezultat još dio projekcije, pa predviđeno stanje ne skače na
promjeni mjeseca. HEPI račun datira prvim danom obračunskog mjeseca (račun
za 10/2026: 1.10.2026, dospijeće 25.11.2026); HEP Elektra ga datira rokom
plaćanja u idućem mjesecu, koji integracija pomiče mjesec unatrag.

## Prognoza preplate

Kućanstva sa solarnim panelima ljeti obično skupe preplatu, a zimi je
potroše. Prognoza odgovara na pitanje: *hoće li preplata potrajati dok
proizvodnja opet ne sustigne potrošnju?*

1. Kreće se od trenutnog stanja, dodaje se neobračunat prethodni mjesec i
   tekući mjesec preračunat na cijeli mjesec (dosadašnja potrošnja × broj
   dana u mjesecu / broj dana koje pokrivaju očitanja; dan koji HEP još nije
   u cijelosti objavio broji se kao dio dana).
2. Za svaki od idućih 12 mjeseci uzima se **isti mjesec prošle godine** s
   portala za mjerenje i računa njegov rezultat s trenutnom tarifom
   (uključujući netiranje po tarifi).
3. Svakom mjesecu nakon tekućeg dodaje se planirana mjesečna uplata (ako je
   postavljena u opcijama).
4. Prognoza staje na prvom mjesecu bez povijesti, npr. kod mjernog mjesta
   mlađeg od godinu dana. HEP za takve mjesece vraća HTTP 400.

Iz stanja po mjesecima:

- **Proljeće** je mjesec nakon najnižeg stanja – prvi mjesec u kojem stanje
  opet raste. Određuje se samo iz rezultata potrošnje i proizvodnje, pa ga
  planirana uplata nikad ne pomiče.
- **Prognozirano stanje u proljeće** je najniže stanje prije proljeća.
- **Preplata dostatna** je uključena kad je to najniže stanje ≥ 0.
- **Trajanje preplate** (runway) je broj mjeseci od kraja ovog mjeseca dok
  stanje ne padne ispod nule (interpolirano unutar mjeseca). Ako nikad ne
  padne ispod nule, to je broj mjeseci koje prognoza pokriva (12, ili manje uz
  `partial_history`) – preplata traje barem toliko.
- **Potrebna mjesečna uplata** je najmanja uplata od idućeg mjeseca s kojom
  stanje ostaje ≥ 0 svaki mjesec do proljeća. Ne uzima u obzir planiranu
  uplatu, pa se s njom može izravno usporediti.
- **Potrebna jednokratna uplata** je najmanja jednokratna uplata s kojom
  stanje ostaje ≥ 0 do proljeća, povrh planirane mjesečne uplate. Jednaka je
  dubini najnižeg stanja prije proljeća, pa je treba uplatiti prije nego
  stanje padne ispod nule (`depletion_date`).

Atribut `months` sadrži cijelu prognozu za grafove i tablice.

### Ograničenja

- Pretpostavlja da će potrošnja i proizvodnja ove godine biti kao prošle.
  Novi uređaji, dizalica topline, električni automobil ili veća solarna
  elektrana smanjuju točnost dok se ne skupi godina novih podataka.
- Za cijelu godinu koristi današnje cijene.
- Potrebna je godina povijesti; s manje od toga senzori su *nepoznati*, a
  `status` je `insufficient_history`.

## Provjera računa

Kad HEP obračuna prethodni mjesec, `sensor.hep_billing_validation` uspoređuje
procjenu modela za taj mjesec sa stvarnim računom:

- HEPI: uspoređuju se ukupni račun, višak energije i neto rezultat.
- HEP Elektra: Elektra svaki račun prikazuje kao jedan neto iznos, pa se
  uspoređuje samo neto rezultat.

Stanje je `Validated` kad je svaka razlika ≤ 0,10 €, `Minor difference` kad je
≤ 1,00 €, inače `Difference detected`. Male razlike su normalne: HEP zaokružuje
svaku stavku prije PDV-a, a model ne.
