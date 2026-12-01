<p align="center">
  <img src="docs/images/banner.png" alt="HEP Metering & Account – neslužbena Home Assistant integracija za kupce HEP-a">
</p>

# HEP Metering & Account (Unofficial)

[English](README.md) | **Hrvatski**

Home Assistant integracija za kupce HEP-a: podaci s pametnog brojila s
**mjerenje.hep.hr** i stanje računa s **mojracun.hep.hr** (HEPI i HEP Elektra).

> [!NOTE]
> **Neslužbeno.** Neovisan projekt zajednice, nije povezan s HEP d.d., HEP ODS-om, HEP
> Elektrom ni HEPI-jem. Svi izračuni su procjene; mjerodavan je račun HEP-a.

## Što integracija radi

**Mjerenje (mjerenje.hep.hr) – uvijek dostupno**

- Automatsko pronalaženje obračunskih mjernih mjesta (OMM) i odabir s popisa
- Više mjernih mjesta, svako kao zaseban uređaj
- Preuzeta (uvoz) i predana (izvoz) energija za zadnji potpuni dan i tekući mjesec
- Podjela na višu (VT) i nižu (NT) tarifu, neto energija, mjesečni prosjeci
- Automatsko prepoznavanje verzije HEP API-ja

**Račun (mojracun.hep.hr) – neobavezno**

- Podržani portali **HEPI** (`/hepi`, tržišna opskrba) i **HEP Elektra**
  (`/elektra`, univerzalna usluga – Kućanstvo Plavi / Bijeli / Crveni)
- Stanje računa (preplata / dug), zadnji račun, zadnji višak energije, zadnja uplata
- Je li prethodni mjesec već obračunat
- Za HEP Elektru: tarifni model iz ugovora i cijene iz javnog cjenika

**Financijske procjene**

- Procjena računa za tekući mjesec (opskrba, mrežarina, naknade, PDV)
- Procjena vrijednosti viška energije i rezultat mjeseca
- Predviđeno stanje računa, uključujući još neobračunat prethodni mjesec
- Usporedba modela sa stvarnim računom

**Prognoza preplate**

- Stanje računa mjesec po mjesec za idućih 12 mjeseci, prema istim mjesecima
  prošle godine
- Najniže stanje prije „proljeća” (kad proizvodnja opet nadmaši potrošnju)
- Hoće li preplata potrajati do proljeća, koliko mjeseci traje i koliku bi
  mjesečnu ili jednokratnu uplatu trebalo napraviti
- Neobavezna planirana mjesečna uplata (npr. trajni nalog)

## Instalacija

Potrebno: Home Assistant **2025.1** ili noviji, račun na mjerenje.hep.hr s
pametnim brojilom.

**HACS:** HACS → ⋮ → **Custom repositories** →
`https://github.com/tpaulic/hep-metering`, tip **Integration** → potraži
**HEP Metering & Account (Unofficial)** → **Download** → ponovno pokreni Home Assistant.

**Ručno:** kopiraj `custom_components/hep_metering` u
`<config>/custom_components/hep_metering` i ponovno pokreni Home Assistant.

Detaljno: [Instalacija](docs/hr/installation.md).

## Postavljanje

1. **Postavke → Uređaji i usluge → Dodaj integraciju → HEP Metering & Account (Unofficial)**
2. Unesi korisničko ime i lozinku za mjerenje.hep.hr.
3. Neobavezno: odaberi portal (`hepi` ili `elektra`) i unesi prijavu za
   mojracun.hep.hr. Portal je onaj koji ti šalje račune za struju.
4. Odaberi mjerno mjesto (OMM).

Nakon postavljanja, pod **Konfiguriraj** možeš:

- promijeniti prijavu za mjerenje.hep.hr (npr. nakon promjene lozinke),
- dodati, promijeniti ili ukloniti prijavu za mojracun.hep.hr,
- upisati planiranu mjesečnu uplatu za prognozu preplate,
- (napredno) zadati vlastiti URL HEP API-ja.

Ako HEP odbije spremljenu lozinku, Home Assistant pod **Uređaji i usluge**
zatraži ponovnu prijavu – samo upiši novu lozinku.

Podaci se osvježavaju svaki sat. HEP objavljuje očitanja s odmakom od oko
jednog dana.

Detaljno: [Postavljanje](docs/hr/configuration.md).

## Entiteti

Svako mjerno mjesto postaje jedan uređaj s entitetima ispod. Prikazani su ID-jevi
za prvo mjerno mjesto; drugo dobiva nastavak `_2`. Cijeli popis s atributima:
[Entiteti](docs/hr/entities.md).

### Mjerenje – uvijek

| Entitet | Značenje |
| --- | --- |
| `sensor.hep_last_complete_day` | Datum zadnjeg dana s potpunim očitanjima (obično jučer) |
| `sensor.hep_import_last_complete_day` (+ `_vt`, `_nt`) | Preuzeta energija tog dana, ukupno i po tarifi |
| `sensor.hep_export_last_complete_day` (+ `_vt`, `_nt`) | Predana energija tog dana, ukupno i po tarifi |
| `sensor.hep_net_last_complete_day` | Preuzeto − predano tog dana |
| `sensor.hep_import_this_month` | Preuzeta energija ovaj mjesec |
| `sensor.hep_import_month_vt`, `sensor.hep_import_month_nt` | Preuzeto ovaj mjesec u VT / NT |
| `sensor.hep_export_this_month` | Predana energija ovaj mjesec |
| `sensor.hep_export_month_vt`, `sensor.hep_export_month_nt` | Predano ovaj mjesec u VT / NT |
| `sensor.hep_net_this_month` | Preuzeto − predano ovaj mjesec |
| `sensor.hep_import_monthly_average`, `sensor.hep_export_monthly_average` | Prosječno dnevno preuzimanje / predaja ovaj mjesec |

### Procjena računa – uvijek

| Entitet | Značenje |
| --- | --- |
| `sensor.hep_estimated_bill_total_this_month` | Procijenjeni račun: opskrba + mrežarina + PDV |
| `sensor.hep_estimated_supply_total_this_month` | Energija, naknade i opskrba |
| `sensor.hep_estimated_network_total_this_month` | Distribucija, prijenos i mjerna usluga |
| `sensor.hep_estimated_vat_this_month` | PDV |
| `sensor.hep_estimated_fixed_fees_this_month` | Mjesečne fiksne naknade |
| `sensor.hep_estimated_import_cost_this_month` | Isto što i ukupni račun (zbog starijih dashboarda) |
| `sensor.hep_estimated_export_credit_this_month` | Procijenjena vrijednost viška energije |
| `sensor.hep_estimated_month_result` | Višak − račun; pozitivno povećava preplatu |
| `sensor.hep_projected_account_balance` | Stanje + neobračunat prethodni mjesec + rezultat ovog mjeseca |

### Račun – potrebna prijava na mojracun.hep.hr

| Entitet | Značenje |
| --- | --- |
| `sensor.hep_account_balance` | Trenutno stanje; pozitivno je preplata, negativno dug |
| `sensor.hep_last_bill_amount` | Zadnji račun (neto iznos kod HEP Elektre) |
| `sensor.hep_last_surplus_credit` | Zadnji iznos za višak energije |
| `sensor.hep_last_payment_amount` | Zadnja uplata |

### Prognoza preplate – potrebna prijava na mojracun.hep.hr

| Entitet | Značenje |
| --- | --- |
| `binary_sensor.hep_prepayment_sufficient` | Uključen kad preplata traje do proljeća |
| `sensor.hep_forecast_balance_at_spring` | Najniže očekivano stanje prije nego proizvodnja opet nadmaši potrošnju |
| `sensor.hep_prepayment_runway` | Broj mjeseci dok stanje ne padne ispod nule (ili duljina prognoze ako ne padne) |
| `sensor.hep_required_monthly_payment` | Najmanja mjesečna uplata da stanje ostane iznad nule do proljeća |
| `sensor.hep_required_one_time_payment` | Najmanja jednokratna uplata da stanje ostane iznad nule do proljeća |

### Dijagnostika

| Entitet | Značenje |
| --- | --- |
| `sensor.hep_billing_status` | Je li HEP već obračunao prethodni mjesec |
| `sensor.hep_billing_validation` | Koliko je procjena odstupala od zadnjeg stvarnog računa |
| `sensor.hep_financial_breakdown` i senzori pojedinih stavki | Sve stavke procjene računa (energija, distribucija, prijenos, naknade, obračunati i višak kWh) |
| `sensor.hep_data_date`, `sensor.hep_last_update` | Datum zadnjih podataka i vrijeme zadnjeg osvježavanja |
| `sensor.hep_financial_debug`, `sensor.hep_debug` | Ulazni podaci izračuna i sirovi podaci za otklanjanje grešaka |

## Dokumentacija

| Tema | |
| --- | --- |
| [Instalacija](docs/hr/installation.md) | HACS, ručna instalacija, ažuriranje, uklanjanje |
| [Postavljanje](docs/hr/configuration.md) | Postavljanje, odabir portala, više mjernih mjesta, opcije |
| [Entiteti](docs/hr/entities.md) | Svi senzori, jedinice i atributi |
| [Kako rade izračuni](docs/hr/calculations.md) | Tarife, samoopskrbno netiranje, projekcija, prognoza, ograničenja |
| [Primjeri dashboarda](docs/hr/dashboards.md) | Gotove kartice i napomene o energetskom dashboardu |
| [Otklanjanje problema](docs/hr/troubleshooting.md) | Česte greške, detaljno zapisivanje, prijava problema |

Dokumentacija je dostupna i [na engleskom](README.md#documentation).

## Privatnost

- Korisnička imena i lozinke spremaju se u Home Assistant i šalju samo na
  mjerenje.hep.hr i mojracun.hep.hr. Integracija ne šalje podatke nikamo drugdje.
- Sprema se samo ono što je potrebno: prijave, šifra mjernog mjesta i njegova
  adresa. OIB i ime se ne spremaju.
- **HEP Debug** i **HEP Account Balance** u atributima imaju ID kupca, adresu i
  transakcije. Ti se atributi ne zapisuju u povijest (bazu) Home Assistanta,
  ali se vide u sučelju. Prije dijeljenja logova ili snimki zaslona ukloni OMM,
  OIB, ime, adresu i ID kupca – vidi
  [Otklanjanje problema](docs/hr/troubleshooting.md#sigurno-dijeljenje-zapisa).
- Vlastiti URL API-ja za mjerenje prihvaća se samo na `https://mjerenje.hep.hr`,
  pa se prijava ne može poslati na drugi poslužitelj.

## Korištenje HEP portala

Integracija čita iste podatke koje vidiš kad se u pregledniku prijaviš na
mjerenje.hep.hr i mojracun.hep.hr, s tvojom prijavom, otprilike jednom na sat i
najviše četiri zahtjeva istovremeno. Ako HEP zatraži usporavanje (HTTP 429),
pauzira najmanje sat vremena. Ne koristi javni HEP API: HEP može u bilo kojem trenutku promijeniti portale,
pa integracija može prestati raditi dok se ne ažurira. Koristiš je na vlastitu
odgovornost i i dalje vrijede uvjeti korištenja HEP portala – npr. čuvaj
lozinku i ne daj je drugima.

„HEP”, „HEP Elektra”, „HEPI” i „HEP ODS” nazivi su i zaštitni znakovi HEP d.d. i
povezanih društava. Koriste se samo da bi se reklo s kojim uslugama
integracija radi; projekt ne koristi HEP-ove logotipe.

## Licenca

[MIT](LICENSE)
