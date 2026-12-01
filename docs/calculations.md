# How the calculations work

**English** | [Hrvatski](hr/calculations.md)

All money values are **estimates** made from meter readings and published
prices. The bill issued by HEP is always authoritative. Use the
[billing validation sensor](entities.md#billing-status-diagnostic) to see how
close the model is for your contract.

## Data sources

| Source | What is read | How often |
| --- | --- | --- |
| mjerenje.hep.hr | 15-minute import and export readings of the current and previous month | Every hour |
| mjerenje.hep.hr | Monthly totals of the last 12 months (for the forecast) | Once; past months are cached in memory until Home Assistant restarts |
| mojracun.hep.hr (HEPI) | Balance, bills, surplus credits, payments | Every hour |
| mojracun.hep.hr (HEP Elektra) | Balance, bills, payments, tariff model | Every hour |
| HEP Elektra public price list | Energy and network prices | Once a day |

## VT / NT split

Readings are assigned to the high (VT) or low (NT) tariff by time of day:

| Period | VT | NT |
| --- | --- | --- |
| Summer time (April – September) | 08:00 – 22:00 | 22:00 – 08:00 |
| Winter time (October – March) | 07:00 – 21:00 | 21:00 – 07:00 |

This approximates HEP's schedule by calendar month rather than by the exact
DST switch dates, and does not treat Sundays or holidays differently.

## Tariffs

The tariff is chosen by the customer portal:

| Portal | Tariff used | Prices | Source | Prices as of |
| --- | --- | --- | --- | --- |
| None configured | HEPI Bijeli 2026 | Built in | HEPI household bill, tariff model HEPI Bijeli (E-K-N-BIJ1), billing period 06/2026 | 2026-06-30 |
| HEPI | HEPI Bijeli 2026 | Built in | as above | 2026-06-30 |
| HEP Elektra | Your tariff model: Plavi, Bijeli or Crveni | Elektra's public price list, fetched daily | [`obracun/cjenik`](https://mojracun.hep.hr/elektra/v1/api/obracun/cjenik) (public, no login) | Day of the last successful fetch |
| HEP Elektra, price list unreachable | as above | Built-in copy of that price list | as above | 2026-11-30 |

The tariff in use, its source and date are shown in the `tariff_name`,
`tariff_source` and `tariff_prices_as_of` attributes of
`sensor.hep_account_balance` and `sensor.hep_financial_debug`. The built-in
HEPI prices do not follow price changes automatically; they are updated with
new releases of the integration.

The bill model:

- **Supply:** energy price × billed import + renewable energy fee (OIE) +
  solidarity fee − solidarity discount (HEPI) + monthly supply fee.
- **Network:** distribution and transmission price × billed import + monthly
  metering fee.
- **VAT:** 13 % of supply + network.
- **Surplus credit:** surplus export × surplus price.
  - HEPI: the surplus price equals the energy price of the same tariff.
  - HEP Elektra: 80 % of the energy price, surplus rounded to whole kWh.

Not modelled: the power charge of the *Crveni* tariff model, and price
changes during the year (the current prices are used for the whole forecast).

## Self-supply netting

Under self-supply, exported energy is first offset against imported energy in
the same month:

- **Two-tariff models (HEPI Bijeli, Elektra Bijeli and Crveni):** netting per
  tariff – VT export against VT import, NT export against NT import.
  - import > export in a tariff → the difference is billed;
  - export > import in a tariff → the difference is credited as surplus.
- **Single-tariff model (Elektra Plavi):** netting of the whole month – total
  export against total import, priced at the single (VT) rate.

## Current month and projected balance

**Estimated month result** = surplus credit − estimated bill for this month's
readings so far.

**Projected account balance** = current balance + result of the previous
month if HEP has not billed it yet + estimated month result.

The previous month counts as billed once the customer portal shows a bill for
that period (see `sensor.hep_billing_status`). Until then its estimated result
is still part of the projection, so the projected balance does not jump when
the month changes.

## Prepayment forecast

Households with solar panels often build up credit in summer and use it up in
winter. The forecast answers: *will my credit last until production catches
up with consumption again?*

1. Start from the current balance, add the unbilled previous month and the
   current month extrapolated to a full month (month-to-date × days in month /
   days with data).
2. For each of the next 12 months, take the **same month of the previous
   year** from the metering portal and calculate its month result with the
   current tariff (including per-tariff netting).
3. Add the planned monthly payment (if set in the options) to every month
   after the current one.
4. Stop at the first month without history, for example on a metering point
   that is less than a year old. HEP answers HTTP 400 for such months.

From the month-by-month balance:

- **Spring** is the month after the lowest balance – the first month in which
  the balance grows again. Spring is found from energy results only, so a
  planned payment never moves it.
- **Forecast balance at spring** is the lowest balance before spring.
- **Prepayment sufficient** is on when that lowest balance is ≥ 0.
- **Prepayment runway** is the number of months from the end of this month
  until the balance drops below zero (interpolated within the month). When it
  never drops below zero, it is the number of months the forecast covers (12,
  or fewer with `partial_history`) – the prepayment lasts at least that long.
- **Required monthly payment** is the smallest payment from next month on that
  keeps the balance ≥ 0 every month until spring. It ignores the planned
  payment, so it can be compared with it directly.
- **Required one-time payment** is the smallest single payment that keeps the
  balance ≥ 0 until spring, on top of the planned monthly payment. It is the
  depth of the lowest balance before spring, so it has to be paid before the
  balance would drop below zero (`depletion_date`).

The `months` attribute holds the whole forecast for charts and tables.

### Limitations

- Assumes this year's consumption and production will match last year's.
  New appliances, a heat pump, an electric car or a bigger solar system make
  the forecast less accurate until a full year of new data exists.
- Uses today's prices for the whole year.
- Needs a year of history; with less, the sensors show *unknown* and
  `status` is `insufficient_history`.

## Billing validation

After HEP bills the previous month, `sensor.hep_billing_validation` compares
the model's estimate for that month with the real bill:

- HEPI: bill total, surplus credit and net result are compared.
- HEP Elektra: Elektra shows each bill as one net amount, so only the net
  result is compared.

The state is `Validated` when every difference is ≤ 0.10 €, `Minor
difference` when ≤ 1.00 €, otherwise `Difference detected`. Small differences
are normal: HEP rounds each line before VAT, the model does not.
