# Otklanjanje problema

[English](../troubleshooting.md) | **Hrvatski**

## Greške pri postavljanju

Poruke su navedene kako se prikazuju kad je Home Assistant na hrvatskom.

| Poruka | Uzrok i rješenje |
| --- | --- |
| *Prijava nije uspjela. Provjerite korisničko ime i lozinku.* | Pogrešna prijava za mjerenje.hep.hr. Provjerite je prijavom na [mjerenje.hep.hr](https://mjerenje.hep.hr) u pregledniku. |
| *Nije moguće spojiti se na HEP.* | Portal za mjerenje nije dostupan ili je vratio grešku. Provjerite radi li portal u pregledniku i pokušajte kasnije. |
| *Na ovom računu nema obračunskih mjernih mjesta (OMM).* | Račun nema mjerno mjesto s podacima pametnog brojila. Najprije dodajte mjerno mjesto na mjerenje.hep.hr. |
| *Prijava na HEP korisnički portal nije uspjela.* | Pogrešna prijava za mojracun.hep.hr ili odabran pogrešan portal. Pokušajte `hepi` umjesto `elektra` ili obrnuto – vidi [Koji korisnički portal imam?](configuration.md#koji-korisnički-portal-imam) |
| *Nije moguće spojiti se na HEP korisnički portal.* | mojracun.hep.hr nije dostupan. Pokušajte kasnije ili ostavite račun prazan i dodajte ga kasnije u opcijama. |
| *Ovaj OMM je već dodan.* | Za to mjerno mjesto već postoji unos. |
| *HEP trenutno ograničava broj zahtjeva. Pokušajte ponovno kasnije.* | HEP je odgovorio s HTTP 429 (previše zahtjeva). Pričekajte i pokušajte ponovno; vidi [HEP ograničava zahtjeve](#hep-ograničava-zahtjeve). |
| *Ovo mjerno mjesto (OMM) nije na tom računu za HEP mjerenje.* | Kod promjene prijave: novi račun ne sadrži mjerno mjesto ovog unosa. Koristite račun kojem mjerno mjesto pripada ili dodajte novi unos. |

## Senzori su nedostupni ili nepoznati

- **Svi senzori nedostupni:** zadnje osvježavanje nije uspjelo. U
  **Postavke → Sustav → Zapisnici** potražite poruke `hep_metering`. HEP
  portali su ponekad nedostupni zbog održavanja; integracija pokušava ponovno
  svaki sat.
- **Senzori računa i prognoze nepoznati:** prijava na korisnički portal nije
  postavljena – dodajte je u **Konfiguriraj → HEP korisnički portal**.
- **Senzori prognoze nepoznati uz `status: insufficient_history`:** za ovo
  mjerno mjesto još nema godinu dana povijesti. Prognoza postaje dostupna kako
  se povijest skuplja.
- **„Zadnji potpuni dan” je od prekjučer:** HEP još nije objavio jučerašnja
  očitanja. To je normalno rano u danu.
- **Prijava ne radi nakon promjene lozinke na HEP-u:** otvorite obavijest o
  potrebnoj ponovnoj prijavi u **Postavke → Uređaji i usluge** i upišite novu
  lozinku (vidi [Promjena lozinke](configuration.md#promjena-lozinke)). Ako
  je odbijena samo prijava na mojracun.hep.hr, senzori potrošnje se i dalje
  osvježavaju, senzori računa zadržavaju zadnje vrijednosti, a `binary_sensor.hep_account_portal`
  pokazuje `error: login_rejected`. Prijava na portal tada se
  ponovno pokušava jednom dnevno dok ne upišete novu lozinku, kako pogrešna
  lozinka ne bi zaključala račun.

## HTTP 400 „Mjerno mjesto ne sadrži podatke”

HEP to vraća za mjesece bez podataka, npr. prije ugradnje pametnog brojila.
Prognoza staje na takvom mjesecu; ništa ne treba poduzimati.

Ako se pojavljuje za tekući mjesec na svim unosima, provjerite koristite li
verziju 0.2.0 ili noviju, u kojoj svaki unos ima zasebnu prijavu.

## HEP ograničava zahtjeve

Ako HEP odgovori s HTTP 429 (previše zahtjeva) ili s 503 uz zaglavlje
`Retry-After`, integracija za taj unos prestaje slati zahtjeve:

- koliko HEP traži u `Retry-After`, ali najmanje sat vremena;
- bez `Retry-After` 1 sat, zatim 2, 4, … sata kod ponovljenih ograničenja,
  najviše 24 sata;
- pauza vrijedi i kad Home Assistant ponovno pokreće postavljanje.

Senzori zadržavaju zadnje vrijednosti do idućeg uspješnog osvježavanja, a u
zapisu piše *HEP is limiting requests … pausing requests*. Ništa ne treba
poduzimati; prvo uspješno osvježavanje ukida pauzu.

## HEP je promijenio API

Integracija automatski prepoznaje verziju API-ja za mjerenje i ponovno je
prepoznaje ako adresa nestane. Ako podaci i dalje ne stižu, pogledajte
[prijavljene probleme](https://github.com/tpaulic/hep-metering/issues) i
[Napredne API postavke](configuration.md#napredne-api-postavke).

## Procjena se razlikuje od računa

Nakon što stigne račun, pogledajte `sensor.hep_billing_validation`. Razlike od
nekoliko centi nastaju jer HEP zaokružuje svaku stavku računa. Veće razlike
obično znače drugi tarifni model ili promijenjene cijene – prijavite problem s
atributima senzora provjere (u njima nema osobnih podataka).

## Detaljno zapisivanje (debug)

Dodajte u `configuration.yaml` i ponovno pokrenite Home Assistant:

```yaml
logger:
  logs:
    custom_components.hep_metering: debug
```

Ili privremeno: **Postavke → Uređaji i usluge → HEP Metering & Account (Unofficial) → ⋮ →
Omogući zapisivanje za otklanjanje pogrešaka**, ponovite problem, zatim
isključite zapisivanje da se zapis preuzme.

## Sigurno dijeljenje zapisa

Prije objave zapisa, snimki zaslona ili atributa senzora u prijavi problema
uklonite:

- šifru mjernog mjesta (OMM) i OIB,
- ime, adresu i ID kupca,
- atribute senzora `sensor.hep_debug` i `sensor.hep_account_balance`
  (`customer_id`, `recent_transactions`).

Integracija nikad ne zapisuje lozinke, tokene ni sadržaj HEP-ovih odgovora. U
zapisanim adresama šifra mjernog mjesta i ID kupca zamijenjeni su s `***`.

## Prijava problema

Otvorite prijavu na
[github.com/tpaulic/hep-metering/issues](https://github.com/tpaulic/hep-metering/issues)
s verzijom Home Assistanta, verzijom integracije, portalom (`hepi` /
`elektra`), tarifnim modelom i zapisom bez osobnih podataka. Prijave možete
pisati i na hrvatskom.
