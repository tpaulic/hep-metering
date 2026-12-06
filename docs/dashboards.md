# Dashboard examples

**English** | [Hrvatski](hr/dashboards.md)

The examples use the entity IDs of the first metering point. Adjust them if
yours differ (for example `_2` for a second metering point).

## Overview card

A compact summary card. Add a
**Markdown** card and paste:

```yaml
type: markdown
content: |
  ## ⚡ HEP Metering & Account
  📅 Last complete day: {{ states('sensor.hep_last_complete_day') }}

  **⬇️ Import**
  Day: {{ states('sensor.hep_import_last_complete_day') }} kWh ·
  Month: {{ states('sensor.hep_import_this_month') }} kWh ·
  Avg: {{ states('sensor.hep_import_monthly_average') }} kWh

  **⬆️ Export**
  Day: {{ states('sensor.hep_export_last_complete_day') }} kWh ·
  Month: {{ states('sensor.hep_export_this_month') }} kWh ·
  Avg: {{ states('sensor.hep_export_monthly_average') }} kWh

  **☀️ VT / 🌙 NT this month**
  VT: import {{ states('sensor.hep_import_month_vt') }} kWh,
  export {{ states('sensor.hep_export_month_vt') }} kWh
  NT: import {{ states('sensor.hep_import_month_nt') }} kWh,
  export {{ states('sensor.hep_export_month_nt') }} kWh

  **💰 Account & projection**
  Balance: {{ states('sensor.hep_account_balance') }} € ·
  Month result: {{ states('sensor.hep_estimated_month_result') }} € ·
  Projected: {{ states('sensor.hep_projected_account_balance') }} €
```

## Bill estimate

```yaml
type: entities
title: Bill estimate – this month
entities:
  - entity: sensor.hep_estimated_supply_total_this_month
    name: Supply
  - entity: sensor.hep_estimated_network_total_this_month
    name: Network
  - entity: sensor.hep_estimated_vat_this_month
    name: VAT
  - entity: sensor.hep_estimated_bill_total_this_month
    name: Bill total
  - entity: sensor.hep_estimated_export_credit_this_month
    name: Surplus credit
  - type: divider
  - entity: sensor.hep_estimated_month_result
    name: Month result
  - entity: sensor.hep_projected_account_balance
    name: Projected balance
  - entity: sensor.hep_billing_status
    name: Previous month
```

## Bill preview

A dashboard that lays out the estimate like a HEPI bill – supply and network
lines with prices and kWh, VAT, the bill total, surplus buyback, balance and
last payment – for the previous month and the current month so far. It reads
`sensor.hep_bill_preview` and needs
[button-card](https://github.com/custom-cards/button-card) from HACS.

Create a new dashboard, open ⋮ → **Edit dashboard** → ⋮ → **Raw configuration
editor** and paste [examples/bill_dashboard.yaml](examples/bill_dashboard.yaml).
For more metering points, add a view per point and set its `bill_entity`
(`sensor.hep_bill_preview_2`, …).

It is an estimate from the 15-minute readings, not a HEP bill: HEP bills the
meter register, so kWh can differ by a few tenths.

## Prepayment forecast

```yaml
type: entities
title: Prepayment until spring
entities:
  - entity: binary_sensor.hep_prepayment_sufficient
    name: Prepayment lasts
  - entity: sensor.hep_forecast_balance_at_spring
    name: Lowest balance
  - entity: sensor.hep_prepayment_runway
    name: Runway
  - entity: sensor.hep_required_monthly_payment
    name: Required monthly payment
  - entity: sensor.hep_required_one_time_payment
    name: Or one-time payment
```

### Month-by-month table

```yaml
type: markdown
title: Balance forecast
content: |
  {% set months = state_attr('sensor.hep_forecast_balance_at_spring', 'months') or [] %}
  | Month | Import | Export | Result | Balance |
  |---|---:|---:|---:|---:|
  {% for m in months -%}
  | {{ m.period }} | {{ m.import_kwh }} kWh | {{ m.export_kwh }} kWh | {{ m.month_result }} € | {{ m.balance }} € |
  {% endfor %}
```

## Automation: warn when the prepayment will not last

```yaml
alias: HEP – prepayment will not last until spring
triggers:
  - trigger: state
    entity_id: binary_sensor.hep_prepayment_sufficient
    to: "off"
actions:
  - action: notify.notify
    data:
      title: HEP prepayment
      message: >
        The forecast balance drops to
        {{ states('sensor.hep_forecast_balance_at_spring') }} € before spring.
        Pay about {{ states('sensor.hep_required_monthly_payment') }} € per month,
        or {{ states('sensor.hep_required_one_time_payment') }} € once before
        {{ state_attr('sensor.hep_required_one_time_payment', 'depletion_date') }},
        to stay above zero.
```

## Energy dashboard

`sensor.hep_import_this_month` and `sensor.hep_export_this_month` can be
selected in **Settings → Dashboards → Energy** as *Grid consumption* and
*Return to grid*.

Be aware that HEP publishes meter data with a delay (usually a day). Home
Assistant records energy at the time the sensor changes, not when it was
consumed, so the hourly and daily split in the Energy dashboard will be
shifted. Monthly totals are correct. If you have a local meter reader (for
example a P1/HAN reader or an inverter integration), prefer it for the Energy
dashboard and use this integration for the bill and forecast.
