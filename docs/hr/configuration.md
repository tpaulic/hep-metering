# Postavljanje

[English](../configuration.md) | **Hrvatski**

Sve se postavlja u sučelju Home Assistanta; YAML nije potreban. Nazivi polja
navedeni su kako se prikazuju kad je Home Assistant na hrvatskom.

## Prije početka

Potrebno je:

| Prijava | Gdje | Za što |
| --- | --- | --- |
| **HEP mjerenje** | [mjerenje.hep.hr](https://mjerenje.hep.hr) | Obavezno. Očitanja brojila (preuzeta/predana energija, VT/NT). |
| **HEP korisnički portal** | [mojracun.hep.hr](https://mojracun.hep.hr) | Neobavezno. Stanje računa, računi, uplate, predviđeno stanje i prognoza preplate. |

To su dva odvojena računa s odvojenim prijavama. Ako još nemate račun na
mjerenje.hep.hr, registrirajte se na portalu s OIB-om i šifrom obračunskog
mjernog mjesta (OMM) s HEP-ova računa.

### Koji korisnički portal imam?

Na mojracun.hep.hr postoje dva različita portala. Odaberite onaj koji vam
šalje račune za struju:

- **`hepi`** – **HEP Opskrba / HEPI**, tržišna opskrba. Prijava na
  `mojracun.hep.hr/hepi`. Uobičajeni tarifni model: *HEPI Bijeli*.
- **`elektra`** – **HEP Elektra**, univerzalna usluga za kućanstva. Prijava na
  `mojracun.hep.hr/elektra`. Tarifni modeli: *Kućanstvo Plavi*, *Bijeli*,
  *Crveni*.

Ako niste sigurni, pogledajte zaglavlje zadnjeg računa ili se u pregledniku
pokušajte prijaviti na oba portala.

## 1. korak – prijava

**Postavke → Uređaji i usluge → Dodaj integraciju → HEP Metering & Account (Unofficial)**

| Polje | Opis |
| --- | --- |
| Korisničko ime za HEP mjerenje | Korisničko ime za mjerenje.hep.hr |
| Lozinka za HEP mjerenje | Lozinka za mjerenje.hep.hr |
| HEP korisnički portal | `hepi` ili `elektra` (vidi gore). Zanemaruje se ako polja za račun ostavite praznima. |
| Korisničko ime za HEP račun (neobavezno) | Korisničko ime za mojracun.hep.hr |
| Lozinka za HEP račun (neobavezno) | Lozinka za mojracun.hep.hr |

Nakon **Pošalji** integracija:

1. pronađe verziju HEP Metering API-ja koja radi (v1.2, zatim v1.1, zatim v1) i
   prijavi se;
2. pročita popis mjernih mjesta na vašem računu;
3. ako ste unijeli prijavu za korisnički portal, provjeri radi li.

Ako želite samo očitanja brojila, polja za račun ostavite praznima. Račun
možete dodati i kasnije (vidi [Opcije](#opcije)).

## 2. korak – mjerno mjesto (OMM)

Odaberite mjerno mjesto koje dodajete. Svako mjerno mjesto je zaseban unos i
zaseban uređaj naziva `HEP Metering - <adresa>`. Isto mjerno mjesto može se
dodati samo jednom.

### Više mjernih mjesta

Za svako dodatno mjerno mjesto ponovno pokrenite **Dodaj integraciju → HEP
Metering & Account** (s istim ili drugim HEP računom). Svaki unos ima vlastitu
prijavu, pa se unosi s različitim HEP računima ne miješaju.

ID-jevi entiteta nastaju iz naziva entiteta, pa prvo mjerno mjesto dobiva npr.
`sensor.hep_account_balance`, a drugo `sensor.hep_account_balance_2`. U
**Postavke → Entiteti** ID-jeve možete preimenovati, npr. u
`sensor.hep_kuca_account_balance`.

## Nakon postavljanja

Integracija stvara jedan uređaj s pedesetak entiteta. Podaci se osvježavaju
**svaki sat**. Imajte na umu:

- Portal za mjerenje objavljuje očitanja s odmakom, obično idući dan.
  „Zadnji potpuni dan” je zadnji dan s (gotovo) svih 96 četvrtsatnih
  očitanja – obično jučer.
- Vrijednosti „ovaj mjesec” zbroj su svih očitanja od početka tekućeg
  mjeseca.
- Bez prijave na korisnički portal financijski senzori se i dalje računaju (s
  tarifom *HEPI Bijeli*), ali se stanje računa uzima kao 0, a prognoza preplate
  ostaje *nepoznata*.

Dalje:

- [Entiteti](entities.md) – što koji senzor znači
- [Primjeri dashboarda](dashboards.md)

## Opcije

**Postavke → Uređaji i usluge → HEP Metering & Account (Unofficial) → Konfiguriraj**
otvara izbornik s četiri dijela. Spremanje bilo kojeg od njih ponovno učitava
unos.

### Prijava za HEP mjerenje

Promjena prijave za mjerenje.hep.hr, npr. nakon promjene lozinke.

| Polje | Opis |
| --- | --- |
| Korisničko ime | Korisničko ime za mjerenje.hep.hr |
| Lozinka | Nova lozinka. Ostavite praznom da zadržite spremljenu (za isto korisničko ime). |
| Lozinka za HEP korisnički portal | Prikazuje se samo ako je korisnički portal postavljen. Ostavite praznom da je zadržite. |

Prijava se provjerava prije spremanja, a mjerno mjesto ovog unosa mora biti na
tom računu – prijava drugog HEP računa se odbija.

### HEP korisnički portal

Dodavanje, promjena ili uklanjanje prijave za mojracun.hep.hr.

| Polje | Opis |
| --- | --- |
| Portal | `hepi`, `elektra` ili `none` za uklanjanje računa |
| Korisničko ime | Korisničko ime za portal |
| Lozinka | Ostavite praznom da zadržite spremljenu (za isti portal i korisničko ime) |

Prijava se provjerava prije spremanja.

### Prognoza preplate

| Polje | Opis |
| --- | --- |
| Planirana mjesečna uplata (€) | Iznos koji HEP-u uplaćujete svaki mjesec neovisno o računu, npr. trajni nalog. Dodaje se prognoziranom stanju od idućeg mjeseca. `0` = nema planiranih uplata. |

Kako to utječe na senzore prognoze, pogledajte u
[Prognoza preplate](calculations.md#prognoza-preplate).

### Napredne API postavke

Prikazuje prepoznatu verziju i URL HEP Metering API-ja. Ostavite **Vlastiti
osnovni URL HEP Metering API-ja** praznim za automatsko prepoznavanje – to je
ispravan izbor za gotovo sve.

Vlastiti URL postavite samo ako HEP promijeni API, a vi želite isprobati drugu
verziju prije nego što se integracija ažurira, npr.:

```text
https://mjerenje.hep.hr/mjerenja/v1.2/api
```

Prihvaćaju se samo HTTPS adrese na `mjerenje.hep.hr`, jer se na tu adresu šalje
vaša prijava za mjerenje.

Ako prepoznata adresa prestane raditi (HTTP 404/405), integracija sama ponovno
pokrene prepoznavanje. Vlastiti URL isključuje tu zamjenu.

## Promjena lozinke

Kad promijenite lozinku na HEP portalu, promijenite je i u Home Assistantu:

- **Prije nego HEP odbije staru:** **Konfiguriraj → Prijava za HEP mjerenje**
  za mjerenje.hep.hr ili **Konfiguriraj → HEP korisnički portal** za
  mojracun.hep.hr.
- **Nakon što HEP odbije spremljenu prijavu:** Home Assistant pod
  **Postavke → Uređaji i usluge** prikaže obavijest da je potrebna ponovna
  prijava. Otvorite je, upišite novu lozinku, a drugu ostavite praznom da je
  zadržite. Unos se ponovno učita s novom prijavom.

Entiteti, povijest i dashboardi ostaju netaknuti.

## Uklanjanje mjernog mjesta

**Postavke → Uređaji i usluge → HEP Metering & Account (Unofficial)** → ⋮ na unosu →
**Izbriši**.
