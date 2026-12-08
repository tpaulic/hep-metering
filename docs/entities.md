# Entities

**English** | [Hrvatski](hr/entities.md)

Every metering point is one device, **HEP Metering - &lt;address&gt;**. The
entity IDs below are what Home Assistant creates for the first metering point;
a second one gets a `_2` suffix, and so on. Entity names are shown after the
device name (e.g. *HEP Metering - &lt;address&gt; Import this month*) and are
translated into the Home Assistant language (English or Croatian).

Terms used below:

- **Import** – energy taken from the grid (*preuzeta energija*).
- **Export** – energy delivered to the grid (*predana energija*).
- **VT / NT** – high / low tariff (*viša / niža tarifa*).
- **Net** – import minus export. Negative means you exported more than you
  imported.
- **Month result** – estimated surplus credit minus estimated bill. Positive
  means the month adds to your credit.
- **Balance** – positive is credit (prepayment, *preplata*), negative is debt.

Entities marked **diagnostic** are listed under *Diagnostic* on the device page
and are hidden from auto-generated dashboards.

## Energy – last complete day

The most recent day for which the metering portal has (nearly) all 96
quarter-hour readings, normally yesterday.

| Entity | Unit | Description |
| --- | --- | --- |
| `sensor.hep_last_complete_day` | date | Date of the last complete day. Its attributes hold a full snapshot of all energy values (see below). |
| `sensor.hep_import_last_complete_day` | kWh | Import on that day |
| `sensor.hep_import_last_complete_day_vt` | kWh | Import, VT |
| `sensor.hep_import_last_complete_day_nt` | kWh | Import, NT |
| `sensor.hep_export_last_complete_day` | kWh | Export on that day |
| `sensor.hep_export_last_complete_day_vt` | kWh | Export, VT |
| `sensor.hep_export_last_complete_day_nt` | kWh | Export, NT |
| `sensor.hep_net_last_complete_day` | kWh | Import − export |

Attributes of `sensor.hep_last_complete_day`: `date`, `import_kwh`,
`export_kwh`, `net_kwh`, VT/NT values for the day and the month
(`import_vt_kwh`, …, `export_month_nt_kwh`), `import_month_kwh`,
`export_month_kwh`, `net_month_kwh`, `import_monthly_average`,
`export_monthly_average`, record counts (`import_records`,
`export_records`, `*_month_records`, `*_month_nonzero_records`),
`complete_day` and `last_update`. Handy for a single template card.

## Energy – current month

Sums of all readings in the current calendar month so far. They reset on the
first of the month.

| Entity | Unit | Description |
| --- | --- | --- |
| `sensor.hep_import_this_month` | kWh | Import this month |
| `sensor.hep_import_month_vt` | kWh | Import this month, VT |
| `sensor.hep_import_month_nt` | kWh | Import this month, NT |
| `sensor.hep_export_this_month` | kWh | Export this month |
| `sensor.hep_export_month_vt` | kWh | Export this month, VT |
| `sensor.hep_export_month_nt` | kWh | Export this month, NT |
| `sensor.hep_net_this_month` | kWh | Import − export this month |
| `sensor.hep_import_monthly_average` | kWh | Average daily import this month |
| `sensor.hep_export_monthly_average` | kWh | Average daily export this month |

## Account (requires a customer portal login)

| Entity | Unit | Description |
| --- | --- | --- |
| `sensor.hep_account_balance` | € | Current balance on mojracun.hep.hr. Positive = credit. |
| `sensor.hep_last_bill_amount` | € | Amount of the last bill. On HEP Elektra this is the net amount (bill minus surplus). |
| `sensor.hep_last_surplus_credit` | € | Last credit for surplus energy (HEPI) |
| `sensor.hep_last_payment_amount` | € | Last payment |

Attributes of `sensor.hep_account_balance`: `account_provider` (`hepi` /
`elektra`), `tariff_model` (Elektra), `tariff_name` (tariff used in the
calculations), `tariff_source` and `tariff_prices_as_of` (where its prices
come from and their date), `label`, `is_credit`, `customer_id`, last bill / surplus /
payment amount and date, `last_bill_due`, `last_bill_status`,
`account_last_update` and `recent_transactions` (Elektra).

## Bill estimate for the current month

Calculated from this month's readings with your tariff – see
[How the calculations work](calculations.md). Available with or without a
customer portal login.

| Entity | Unit | Description |
| --- | --- | --- |
| `sensor.hep_estimated_import_cost_this_month` | € | Estimated bill total (same as *bill total*; kept for older dashboards) |
| `sensor.hep_estimated_bill_total_this_month` | € | Estimated bill: supply + network + VAT |
| `sensor.hep_estimated_supply_total_this_month` | € | Energy, renewable and solidarity fees, supply fee |
| `sensor.hep_estimated_network_total_this_month` | € | Distribution, transmission and metering fee |
| `sensor.hep_estimated_vat_this_month` | € | VAT (13 %) |
| `sensor.hep_estimated_fixed_fees_this_month` | € | Monthly fixed fees (supply + metering), before VAT |
| `sensor.hep_estimated_export_credit_this_month` | € | Estimated credit for surplus energy |
| `sensor.hep_estimated_month_result` | € | Export credit − bill. Positive adds to your credit. |
| `sensor.hep_projected_account_balance` | € | Balance + unbilled previous month + this month's result. Unknown while the account balance is unknown |

### Diagnostic breakdown

| Entity | Unit | Description |
| --- | --- | --- |
| `sensor.hep_financial_breakdown` | € | Bill total; attributes hold every line of the estimate, the monthly supply fee (`supply_fee`) included |
| `sensor.hep_bill_preview` | € | Estimated bill total of the previous month; attributes `previous` and `current` lay out each month's bill line by line (price, kWh, amount) as HEP prints it, with the balance after that bill (`balance_after`: today's balance less the previous month while HEP has not billed it, then less the current month) and last payment. Not written to the history database. Used by the [bill preview dashboard](dashboards.md#bill-preview). |
| `sensor.hep_estimated_supply_energy_cost_this_month` | € | Energy supply cost |
| `sensor.hep_estimated_distribution_cost_this_month` | € | Distribution |
| `sensor.hep_estimated_transmission_cost_this_month` | € | Transmission |
| `sensor.hep_estimated_metering_fee_this_month` | € | Metering fee |
| `sensor.hep_estimated_renewable_fee_this_month` | € | Renewable energy fee (OIE) |
| `sensor.hep_estimated_solidarity_fee_this_month` | € | Solidarity fee |
| `sensor.hep_estimated_solidarity_discount_this_month` | € | Solidarity fee discount |
| `sensor.hep_billed_import_total_this_month` | kWh | Import that is billed after self-supply netting |
| `sensor.hep_surplus_export_total_this_month` | kWh | Export that is credited as surplus after netting |

## Prepayment forecast (requires a customer portal login)

See [Prepayment forecast](calculations.md#prepayment-forecast).

| Entity | Unit | Description |
| --- | --- | --- |
| `sensor.hep_forecast_balance_at_spring` | € | Lowest expected balance, reached just before production again exceeds consumption |
| `sensor.hep_prepayment_runway` | months | Months from the end of this month until the balance drops below zero. When it does not, the number of months the forecast covers (at least that long) |
| `binary_sensor.hep_prepayment_sufficient` | on/off | On when the balance stays at or above zero until spring |
| `sensor.hep_required_monthly_payment` | € | Smallest monthly payment from next month on that keeps the balance at or above zero until spring (0 if none is needed) |
| `sensor.hep_required_one_time_payment` | € | Smallest single payment, on top of any planned monthly payment, that keeps the balance at or above zero until spring. Pay it before `depletion_date`. 0 if none is needed. |

All five share these attributes:

| Attribute | Description |
| --- | --- |
| `status` | `ok` (full 12-month forecast), `partial_history` (shorter than 12 months, but long enough to reach spring or a depletion), `insufficient_history` (too little last-year data; values are unknown) or `no_account_data` (no customer portal login; values are unknown) |
| `current_balance` | Balance from the portal |
| `balance_end_of_month` | Expected balance at the end of this month |
| `current_month_result` | Expected result of this month, extrapolated to the full month |
| `lowest_balance`, `lowest_balance_period` | Lowest forecast balance and its month |
| `spring_period`, `balance_at_spring` | First month of recovery and the balance before it |
| `prepayment_sufficient`, `shortfall` | Whether the prepayment lasts and by how much it is short |
| `runway_months`, `depletes_within_horizon`, `depletion_date` | When the balance would drop below zero |
| `planned_monthly_payment`, `required_monthly_payment`, `required_one_time_payment` | Configured monthly payment, required monthly payment and required one-time payment |
| `horizon_months`, `history_months_used` | Forecast length and the number of last-year months found |
| `months` | Month-by-month list: `period`, `source`, `import_kwh`, `export_kwh`, `month_result`, `payment`, `balance`. Not written to the history database (it is recalculated every hour) |

## Billing status (diagnostic)

| Entity | Description |
| --- | --- |
| `sensor.hep_billing_status` | `Received (YYYY-MM)` when HEP has billed the previous month, `Waiting (YYYY-MM)` while it has not. Until then the previous month's estimated result is included in the projected balance. |
| `sensor.hep_billing_validation` | Compares the model's estimate for the previous month with the real HEP bill: `Waiting`, `Validated` (≤ 0.10 €), `Minor difference` (≤ 1.00 €) or `Difference detected`. Attributes list the actual, estimated and difference values; while it waits, the actual and difference values are empty, since the latest bill is for an earlier month, and `last_bill_amount` holds that bill. HEPI lists the surplus credit separately: it is taken for the compared month (`actual_export_credit_period`), and a billed month without a surplus credit row had none (0), whatever an earlier month's credit was. With a customer portal login, `kwh_check` compares kWh with HEP's own monthly figures, so a difference can be traced to kWh or to prices: `register` – import per tariff as HEP measured it (HEP Elektra: also export) against the sum of the 15-minute readings, for the latest month with both, tolerance 1 kWh; `billed` (HEPI) – billed kWh after self-supply netting against the model, latest billed month, tolerance 2 kWh; `status` `match` or `difference`. |

## Technical (diagnostic)

| Entity | Description |
| --- | --- |
| `sensor.hep_data_date` | Date of the latest metering data |
| `sensor.hep_last_update` | Time of the last successful refresh |
| `binary_sensor.hep_account_portal` | Connectivity: on when the last request to the customer portal (HEPI or HEP Elektra) succeeded. Only created for entries with a portal login. Attributes: `provider`, `error`, `last_checked`, `last_success`, `account_last_update`. While the portal is down, metering sensors keep updating and account sensors keep their last values. |
| `sensor.hep_financial_debug` | Projected balance, with the formula and all inputs as attributes |
| `sensor.hep_debug` | Time of the last update; attributes contain **all** raw values the integration holds, including customer ID and supply address. They are not written to the history database. Useful for troubleshooting – do not share it unredacted. |
