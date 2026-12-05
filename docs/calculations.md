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
| mojracun.hep.hr (HEPI) | Tariff model, billed kWh per month, meter register readings | Once a day |
| mojracun.hep.hr (HEP Elektra) | Balance, bills, payments, tariff model | Every hour |
| mojracun.hep.hr (HEP Elektra) | Monthly import and export kWh per tariff | Once a day |
| HEP Elektra public price list | Energy and network prices (network, OIE and VAT also for HEPI) | Once a day |
| HEPI public price list (hepi.hep.hr) | HEPI energy prices and monthly supply fee | Once a day |

## VT / NT split

Readings are assigned to the high (VT) or low (NT) tariff by time of day:

| Period | VT | NT |
| --- | --- | --- |
| Summer time (last Sunday of March – last Sunday of October) | 08:00 – 22:00 | 22:00 – 08:00 |
| Winter time (rest of the year) | 07:00 – 21:00 | 21:00 – 07:00 |

Summer time follows the exact clock change dates (Europe/Zagreb time zone).
Sundays and holidays are not treated differently.

HEP stamps each 15-minute reading with the **end** of its interval: the
reading at 07:00 is the energy from 06:45 to 07:00 (NT in winter time), and
the reading at 00:00 belongs to the previous day. Readings are assigned to a
tariff and a day by the start of their interval.

## Tariffs

The tariff is chosen by the customer portal:

| Portal | Tariff used | Prices | Source | Prices as of |
| --- | --- | --- | --- | --- |
| HEPI | Your tariff model from the portal: HEPI Bijeli or Plavi | Energy and supply fee: HEPI's public price list (CSV), fetched daily | [HEPI cjenik](https://hepi.hep.hr/sto-je-hepi/hepi-cjenik-74/74) (public, no login) | Day of the last successful fetch |
| None configured | HEPI Bijeli | as above | as above | as above |
| HEPI, price list unreachable | as above | Built-in copy of that price list | as above | 2026-12-03 |
| HEP Elektra | Your tariff model: Plavi, Bijeli or Crveni | Elektra's public price list, fetched daily | [`obracun/cjenik`](https://mojracun.hep.hr/elektra/v1/api/obracun/cjenik) (public, no login) | Day of the last successful fetch |
| HEP Elektra, price list unreachable | as above | Built-in copy of that price list | as above | 2026-11-30 |

The tariff in use, its source and date are shown in the `tariff_name`,
`tariff_source` and `tariff_prices_as_of` attributes of
`sensor.hep_account_balance` and `sensor.hep_financial_debug`.

Network charges (distribution, transmission, metering fee) are regulated by
HERA and the same for every supplier. Their official source is
[HEP ODS](https://www.hep.hr/ods/kupci/kucanstvo/tarifne-stavke-cijene/160),
which publishes them only as an image and a PDF, so the integration reads the
same values from HEP Elektra's public price list for HEPI and HEP Elektra
alike, together with the OIE fee and VAT. The built-in copy matches the HEP
ODS tariffs in force from 1 January 2026 (NN 150/2025).

The bill model:

- **Supply:** energy price × billed import + renewable energy fee (OIE) +
  solidarity fee − solidarity discount (HEPI) + monthly supply fee.
- **Network:** distribution and transmission price × billed import + monthly
  metering fee.
- **VAT:** 13 % of supply + network.
- **Surplus credit:** surplus export × surplus price.
  - HEPI and HEP Elektra: 80 % of the energy price of the same tariff
    (Art. 51(7) of the Renewable Energy Act, NN 138/21, 83/23), e.g. HEPI
    Bijeli VT 0.8 × 0.097189 = 0.077751 EUR/kWh.
  - HEP Elektra rounds the surplus to whole kWh.

Not modelled: the power charge of the *Crveni* tariff model, price changes
during the year (the current prices are used for the whole forecast), and the
self-supply rules in force from 1 January 2026 (NN 78/25: no netting, surplus
valued at kSO × average energy price). They apply only to households that
applied to HEP ODS after 31 December 2025; earlier ones keep netting for ten
years from the start of permanent operation.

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
the month changes. HEPI dates a bill with the first day of the billed month
(the 10/2026 bill: 1.10.2026, due 25.11.2026); HEP Elektra dates it with its
due date in the following month, which the integration moves back a month.

## Prepayment forecast

Households with solar panels often build up credit in summer and use it up in
winter. The forecast answers: *will my credit last until production catches
up with consumption again?*

1. Start from the current balance, add the unbilled previous month and the
   current month extrapolated to a full month (month-to-date × days in month /
   days covered by the readings; a day HEP has only partly published counts
   as part of a day).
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
