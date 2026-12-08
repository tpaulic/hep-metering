# Entiteti

[English](../entities.md) | **Hrvatski**

Svako mjerno mjesto je jedan uređaj, **HEP Metering - &lt;adresa&gt;**. ID-jevi
entiteta ispod su oni koje Home Assistant stvori za prvo mjerno mjesto; drugo
dobiva nastavak `_2` i tako dalje. Nazivi entiteta prikazuju se iza naziva
uređaja (npr. *HEP Metering - &lt;adresa&gt; Preuzeto ovaj mjesec*) i
prevedeni su na jezik Home Assistanta (hrvatski ili engleski).

Pojmovi:

- **Import** – energija preuzeta iz mreže.
- **Export** – energija predana u mrežu.
- **VT / NT** – viša / niža tarifa.
- **Net** – preuzeto minus predano. Negativno znači da ste predali više nego
  preuzeli.
- **Rezultat mjeseca** – procijenjena vrijednost viška energije minus
  procijenjeni račun. Pozitivno znači da mjesec povećava preplatu.
- **Stanje** – pozitivno je preplata, negativno dug.

Entiteti označeni kao **dijagnostički** prikazani su pod *Dijagnostika* na
stranici uređaja i ne pojavljuju se na automatski generiranim dashboardima.

## Energija – zadnji potpuni dan

Zadnji dan za koji portal za mjerenje ima (gotovo) svih 96 četvrtsatnih
očitanja, obično jučer.

| Entitet | Jedinica | Opis |
| --- | --- | --- |
| `sensor.hep_last_complete_day` | datum | Datum zadnjeg potpunog dana. Atributi sadrže sve vrijednosti energije (vidi niže). |
| `sensor.hep_import_last_complete_day` | kWh | Preuzeto tog dana |
| `sensor.hep_import_last_complete_day_vt` | kWh | Preuzeto, VT |
| `sensor.hep_import_last_complete_day_nt` | kWh | Preuzeto, NT |
| `sensor.hep_export_last_complete_day` | kWh | Predano tog dana |
| `sensor.hep_export_last_complete_day_vt` | kWh | Predano, VT |
| `sensor.hep_export_last_complete_day_nt` | kWh | Predano, NT |
| `sensor.hep_net_last_complete_day` | kWh | Preuzeto − predano |

Atributi senzora `sensor.hep_last_complete_day`: `date`, `import_kwh`,
`export_kwh`, `net_kwh`, VT/NT vrijednosti za dan i mjesec
(`import_vt_kwh`, …, `export_month_nt_kwh`), `import_month_kwh`,
`export_month_kwh`, `net_month_kwh`, `import_monthly_average`,
`export_monthly_average`, broj očitanja (`import_records`,
`export_records`, `*_month_records`, `*_month_nonzero_records`),
`complete_day` i `last_update`. Praktično za jednu karticu s predloškom.

## Energija – tekući mjesec

Zbroj svih očitanja od početka tekućeg mjeseca. Vraćaju se na nulu prvog u
mjesecu.

| Entitet | Jedinica | Opis |
| --- | --- | --- |
| `sensor.hep_import_this_month` | kWh | Preuzeto ovaj mjesec |
| `sensor.hep_import_month_vt` | kWh | Preuzeto ovaj mjesec, VT |
| `sensor.hep_import_month_nt` | kWh | Preuzeto ovaj mjesec, NT |
| `sensor.hep_export_this_month` | kWh | Predano ovaj mjesec |
| `sensor.hep_export_month_vt` | kWh | Predano ovaj mjesec, VT |
| `sensor.hep_export_month_nt` | kWh | Predano ovaj mjesec, NT |
| `sensor.hep_net_this_month` | kWh | Preuzeto − predano ovaj mjesec |
| `sensor.hep_import_monthly_average` | kWh | Prosječno dnevno preuzimanje ovaj mjesec |
| `sensor.hep_export_monthly_average` | kWh | Prosječna dnevna predaja ovaj mjesec |

## Račun (potrebna prijava na korisnički portal)

| Entitet | Jedinica | Opis |
| --- | --- | --- |
| `sensor.hep_account_balance` | € | Trenutno stanje na mojracun.hep.hr. Pozitivno = preplata. |
| `sensor.hep_last_bill_amount` | € | Iznos zadnjeg računa. Kod HEP Elektre to je neto iznos (račun minus višak). |
| `sensor.hep_last_surplus_credit` | € | Zadnji iznos za višak energije (HEPI) |
| `sensor.hep_last_payment_amount` | € | Zadnja uplata |

Atributi senzora `sensor.hep_account_balance`: `account_provider` (`hepi` /
`elektra`), `tariff_model` (Elektra), `tariff_name` (tarifa korištena u
izračunu), `tariff_source` i `tariff_prices_as_of` (izvor cijena i njihov
datum), `label`, `is_credit`, `customer_id`, iznos i datum zadnjeg računa /
viška / uplate, `last_bill_due`, `last_bill_status`, `account_last_update` i
`recent_transactions` (Elektra).

## Procjena računa za tekući mjesec

Računa se iz očitanja ovog mjeseca i vaše tarife – vidi
[Kako rade izračuni](calculations.md). Dostupno sa i bez prijave na korisnički
portal.

| Entitet | Jedinica | Opis |
| --- | --- | --- |
| `sensor.hep_estimated_import_cost_this_month` | € | Procijenjeni ukupni račun (isto što i *bill total*; zadržano zbog starijih dashboarda) |
| `sensor.hep_estimated_bill_total_this_month` | € | Procijenjeni račun: opskrba + mrežarina + PDV |
| `sensor.hep_estimated_supply_total_this_month` | € | Energija, naknada za OIE i solidarna naknada, naknada za opskrbu |
| `sensor.hep_estimated_network_total_this_month` | € | Distribucija, prijenos i mjerna usluga |
| `sensor.hep_estimated_vat_this_month` | € | PDV (13 %) |
| `sensor.hep_estimated_fixed_fees_this_month` | € | Mjesečne fiksne naknade (opskrba + mjerna usluga), bez PDV-a |
| `sensor.hep_estimated_export_credit_this_month` | € | Procijenjena vrijednost viška energije |
| `sensor.hep_estimated_month_result` | € | Višak − račun. Pozitivno povećava preplatu. |
| `sensor.hep_projected_account_balance` | € | Stanje + neobračunat prethodni mjesec + rezultat ovog mjeseca. Nepoznato dok stanje računa nije poznato |

### Dijagnostička raščlamba

| Entitet | Jedinica | Opis |
| --- | --- | --- |
| `sensor.hep_financial_breakdown` | € | Ukupni račun; atributi sadrže svaku stavku procjene, uključujući mjesečnu opskrbnu naknadu (`supply_fee`) |
| `sensor.hep_bill_preview` | € | Procijenjeni ukupni račun prethodnog mjeseca; atributi `previous` i `current` slažu račun svakog mjeseca stavku po stavku (cijena, kWh, iznos) kako ga HEP ispisuje, sa stanjem nakon tog računa (`balance_after`: današnje stanje umanjeno za prethodni mjesec dok ga HEP nije obračunao, zatim za tekući mjesec) i zadnjom uplatom. Ne zapisuje se u bazu povijesti. Koristi ga [dashboard s pregledom računa](dashboards.md#pregled-računa). |
| `sensor.hep_estimated_supply_energy_cost_this_month` | € | Trošak energije |
| `sensor.hep_estimated_distribution_cost_this_month` | € | Distribucija |
| `sensor.hep_estimated_transmission_cost_this_month` | € | Prijenos |
| `sensor.hep_estimated_metering_fee_this_month` | € | Mjerna usluga |
| `sensor.hep_estimated_renewable_fee_this_month` | € | Naknada za obnovljive izvore (OIE) |
| `sensor.hep_estimated_solidarity_fee_this_month` | € | Solidarna naknada |
| `sensor.hep_estimated_solidarity_discount_this_month` | € | Popust na solidarnu naknadu |
| `sensor.hep_billed_import_total_this_month` | kWh | Preuzeta energija koja se naplaćuje nakon samoopskrbnog netiranja |
| `sensor.hep_surplus_export_total_this_month` | kWh | Predana energija koja se nakon netiranja priznaje kao višak |

## Prognoza preplate (potrebna prijava na korisnički portal)

Vidi [Prognoza preplate](calculations.md#prognoza-preplate).

| Entitet | Jedinica | Opis |
| --- | --- | --- |
| `sensor.hep_forecast_balance_at_spring` | € | Najniže očekivano stanje, neposredno prije nego proizvodnja opet nadmaši potrošnju |
| `sensor.hep_prepayment_runway` | mjeseci | Broj mjeseci od kraja ovog mjeseca dok stanje ne padne ispod nule. Ako ne padne, broj mjeseci koje prognoza pokriva (preplata traje barem toliko) |
| `binary_sensor.hep_prepayment_sufficient` | uklj./isklj. | Uključen kad stanje ostaje na nuli ili iznad do proljeća |
| `sensor.hep_required_monthly_payment` | € | Najmanja mjesečna uplata od idućeg mjeseca s kojom stanje ostaje na nuli ili iznad do proljeća (0 ako nije potrebna) |
| `sensor.hep_required_one_time_payment` | € | Najmanja jednokratna uplata, povrh planirane mjesečne uplate, s kojom stanje ostaje na nuli ili iznad do proljeća. Uplatite je prije `depletion_date`. 0 ako nije potrebna. |

Svih pet ima iste atribute:

| Atribut | Opis |
| --- | --- |
| `status` | `ok` (puna prognoza od 12 mjeseci), `partial_history` (kraća od 12 mjeseci, ali dovoljna da dođe do proljeća ili pada ispod nule), `insufficient_history` (premalo prošlogodišnjih podataka; vrijednosti su nepoznate) ili `no_account_data` (nema prijave na korisnički portal; vrijednosti su nepoznate) |
| `current_balance` | Stanje s portala |
| `balance_end_of_month` | Očekivano stanje na kraju ovog mjeseca |
| `current_month_result` | Očekivani rezultat ovog mjeseca, preračunat na cijeli mjesec |
| `lowest_balance`, `lowest_balance_period` | Najniže prognozirano stanje i mjesec u kojem je |
| `spring_period`, `balance_at_spring` | Prvi mjesec oporavka i stanje prije njega |
| `prepayment_sufficient`, `shortfall` | Traje li preplata i koliko nedostaje |
| `runway_months`, `depletes_within_horizon`, `depletion_date` | Kada bi stanje palo ispod nule |
| `planned_monthly_payment`, `required_monthly_payment`, `required_one_time_payment` | Postavljena mjesečna uplata, potrebna mjesečna i potrebna jednokratna uplata |
| `horizon_months`, `history_months_used` | Duljina prognoze i broj pronađenih prošlogodišnjih mjeseci |
| `months` | Popis po mjesecima: `period`, `source`, `import_kwh`, `export_kwh`, `month_result`, `payment`, `balance`. Ne zapisuje se u bazu povijesti (preračunava se svaki sat) |

## Status obračuna (dijagnostika)

| Entitet | Opis |
| --- | --- |
| `sensor.hep_billing_status` | `Received (GGGG-MM)` kad je HEP obračunao prethodni mjesec, `Waiting (GGGG-MM)` dok nije. Do tada je procijenjeni rezultat prethodnog mjeseca uključen u predviđeno stanje. |
| `sensor.hep_billing_validation` | Uspoređuje procjenu modela za prethodni mjesec sa stvarnim HEP računom: `Waiting`, `Validated` (≤ 0,10 €), `Minor difference` (≤ 1,00 €) ili `Difference detected`. Atributi sadrže stvarne i procijenjene vrijednosti te razlike; dok čeka, stvarne vrijednosti i razlike su prazne jer je zadnji račun za raniji mjesec, a `last_bill_amount` sadrži taj račun. HEPI otkup viškova knjiži zasebno: uzima se otkup za uspoređivani mjesec (`actual_export_credit_period`), a obračunati mjesec bez retka otkupa nije imao otkup (0), bez obzira na otkup ranijeg mjeseca. S prijavom na korisnički portal `kwh_check` uspoređuje kWh s HEP-ovim mjesečnim podacima, pa se vidi dolazi li razlika od kWh ili od cijena: `register` – preuzeto po tarifi kako ga je HEP izmjerio (HEP Elektra: i predano) prema zbroju četvrtsatnih očitanja, za zadnji mjesec za koji postoje oba, tolerancija 1 kWh; `billed` (HEPI) – obračunati kWh nakon netiranja prema modelu, zadnji obračunati mjesec, tolerancija 2 kWh; `status` `match` ili `difference`. |

## Tehnički (dijagnostika)

| Entitet | Opis |
| --- | --- |
| `sensor.hep_data_date` | Datum zadnjih podataka s brojila |
| `sensor.hep_last_update` | Vrijeme zadnjeg uspješnog osvježavanja |
| `binary_sensor.hep_account_portal` | Povezanost: uključen kad je zadnji zahtjev prema portalu za račune (HEPI ili HEP Elektra) uspio. Postoji samo za unose s podešenom prijavom na portal. Atributi: `provider`, `error`, `last_checked`, `last_success`, `account_last_update`. Dok portal ne radi, senzori potrošnje se i dalje osvježavaju, a senzori računa zadržavaju zadnje vrijednosti. |
| `sensor.hep_financial_debug` | Predviđeno stanje, s formulom i svim ulaznim vrijednostima kao atributima |
| `sensor.hep_debug` | Vrijeme zadnjeg osvježavanja; atributi sadrže **sve** sirove podatke integracije, uključujući ID kupca i adresu. Ne zapisuju se u bazu povijesti. Korisno za otklanjanje problema – ne dijelite ga bez uklanjanja osobnih podataka. |
