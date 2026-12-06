# Primjeri dashboarda

[English](../dashboards.md) | **Hrvatski**

Primjeri koriste ID-jeve entiteta prvog mjernog mjesta. Prilagodite ih ako su
vaši drugačiji (npr. `_2` za drugo mjerno mjesto).

## Kartica s pregledom

Sažeta kartica. Dodajte karticu
**Markdown** i zalijepite:

```yaml
type: markdown
content: |
  ## ⚡ HEP Metering & Account
  📅 Zadnji potpuni dan: {{ states('sensor.hep_last_complete_day') }}

  **⬇️ Preuzeto**
  Dan: {{ states('sensor.hep_import_last_complete_day') }} kWh ·
  Mjesec: {{ states('sensor.hep_import_this_month') }} kWh ·
  Prosjek: {{ states('sensor.hep_import_monthly_average') }} kWh

  **⬆️ Predano**
  Dan: {{ states('sensor.hep_export_last_complete_day') }} kWh ·
  Mjesec: {{ states('sensor.hep_export_this_month') }} kWh ·
  Prosjek: {{ states('sensor.hep_export_monthly_average') }} kWh

  **☀️ VT / 🌙 NT ovaj mjesec**
  VT: preuzeto {{ states('sensor.hep_import_month_vt') }} kWh,
  predano {{ states('sensor.hep_export_month_vt') }} kWh
  NT: preuzeto {{ states('sensor.hep_import_month_nt') }} kWh,
  predano {{ states('sensor.hep_export_month_nt') }} kWh

  **💰 Račun i projekcija**
  Stanje: {{ states('sensor.hep_account_balance') }} € ·
  Rezultat mjeseca: {{ states('sensor.hep_estimated_month_result') }} € ·
  Predviđeno: {{ states('sensor.hep_projected_account_balance') }} €
```

## Procjena računa

```yaml
type: entities
title: Procjena računa – ovaj mjesec
entities:
  - entity: sensor.hep_estimated_supply_total_this_month
    name: Opskrba
  - entity: sensor.hep_estimated_network_total_this_month
    name: Mrežarina
  - entity: sensor.hep_estimated_vat_this_month
    name: PDV
  - entity: sensor.hep_estimated_bill_total_this_month
    name: Ukupno
  - entity: sensor.hep_estimated_export_credit_this_month
    name: Višak energije
  - type: divider
  - entity: sensor.hep_estimated_month_result
    name: Rezultat mjeseca
  - entity: sensor.hep_projected_account_balance
    name: Predviđeno stanje
  - entity: sensor.hep_billing_status
    name: Prethodni mjesec
```

## Pregled računa

Dashboard koji procjenu prikazuje kao HEPI račun – stavke opskrbe i mreže s
cijenama i kWh, PDV, ukupni iznos, otkup viška, stanje i zadnju uplatu – za
prethodni mjesec i tekući mjesec do danas. Čita `sensor.hep_bill_preview` i
treba [button-card](https://github.com/custom-cards/button-card) iz HACS-a.

Napravite novi dashboard, otvorite ⋮ → **Uredi dashboard** → ⋮ → **Uređivač
neobrađene konfiguracije** i zalijepite
[examples/bill_dashboard.yaml](../examples/bill_dashboard.yaml). Za više
mjernih mjesta dodajte prikaz po mjestu i postavite njegov `bill_entity`
(`sensor.hep_bill_preview_2`, …).

To je procjena iz 15-minutnih očitanja, a ne HEP-ov račun: HEP obračunava
stanje brojila, pa se kWh mogu razlikovati za nekoliko desetinki.

## Prognoza preplate

```yaml
type: entities
title: Preplata do proljeća
entities:
  - entity: binary_sensor.hep_prepayment_sufficient
    name: Preplata dostatna
  - entity: sensor.hep_forecast_balance_at_spring
    name: Najniže stanje
  - entity: sensor.hep_prepayment_runway
    name: Trajanje preplate
  - entity: sensor.hep_required_monthly_payment
    name: Potrebna mjesečna uplata
  - entity: sensor.hep_required_one_time_payment
    name: Ili jednokratna uplata
```

### Tablica po mjesecima

```yaml
type: markdown
title: Prognoza stanja
content: |
  {% set months = state_attr('sensor.hep_forecast_balance_at_spring', 'months') or [] %}
  | Mjesec | Preuzeto | Predano | Rezultat | Stanje |
  |---|---:|---:|---:|---:|
  {% for m in months -%}
  | {{ m.period }} | {{ m.import_kwh }} kWh | {{ m.export_kwh }} kWh | {{ m.month_result }} € | {{ m.balance }} € |
  {% endfor %}
```

## Automatizacija: upozorenje kad preplata neće potrajati

```yaml
alias: HEP – preplata neće potrajati do proljeća
triggers:
  - trigger: state
    entity_id: binary_sensor.hep_prepayment_sufficient
    to: "off"
actions:
  - action: notify.notify
    data:
      title: HEP preplata
      message: >
        Prognozirano stanje prije proljeća pada na
        {{ states('sensor.hep_forecast_balance_at_spring') }} €.
        Uplaćujte oko {{ states('sensor.hep_required_monthly_payment') }} € mjesečno
        ili jednokratno {{ states('sensor.hep_required_one_time_payment') }} € prije
        {{ state_attr('sensor.hep_required_one_time_payment', 'depletion_date') }}
        da stanje ostane iznad nule.
```

## Energetski dashboard

`sensor.hep_import_this_month` i `sensor.hep_export_this_month` mogu se u
**Postavke → Nadzorne ploče → Energija** odabrati kao *potrošnja iz mreže* i
*povrat u mrežu*.

HEP objavljuje očitanja s odmakom (obično dan). Home Assistant energiju bilježi
u trenutku promjene senzora, a ne kad je potrošena, pa će podjela po satima i
danima na energetskom dashboardu biti pomaknuta. Mjesečni zbrojevi su točni.
Ako imate lokalno očitavanje brojila (npr. P1/HAN čitač ili integraciju
izmjenjivača), za energetski dashboard koristite njega, a ovu integraciju za
račun i prognozu.
