<p align="center">
  <img src="docs/images/banner.png" alt="HEP Metering & Account – unofficial Home Assistant integration for HEP customers in Croatia">
</p>

# HEP Metering & Account (Unofficial)

**English** | [Hrvatski](README.hr.md)

<p align="center">
  Home Assistant integration for Croatian electricity customers of HEP:<br>
  smart meter data from <b>mjerenje.hep.hr</b> and account data from <b>mojracun.hep.hr</b> (HEPI and HEP Elektra).
</p>

<p align="center">
  Import • Export • VT/NT tariffs • Self-supply netting • Account balance • Bill estimate • Prepayment forecast
</p>

---

> [!NOTE]
> **Unofficial.** This is an independent, community project. It is not affiliated with,
> endorsed by or supported by HEP d.d., HEP ODS, HEP Elektra or HEPI.
> All calculations are estimates; the bill issued by HEP is always authoritative.

## What it does

The integration logs in to the HEP web portals with your own credentials,
reads your smart meter's 15-minute data and your account balance, and turns
them into Home Assistant sensors. Typical use: households with solar panels
on the *self-supply* (samoopskrba) scheme who want to know, during the month,
what the next bill will look like and whether their prepayment will last
through winter.

### Metering data (mjerenje.hep.hr) – always available

- Automatic discovery of all metering points (OMM) on your account; pick one
  from a list during setup
- Several metering points, each as its own Home Assistant device
- Import (consumption from the grid) and export (delivery to the grid) for the
  last complete day and the current month
- Split into high (VT) and low (NT) tariff
- Net energy (import − export), monthly averages
- Automatic detection of the HEP Metering API version (v1.2 → v1.1 → v1)

### Account data (mojracun.hep.hr) – optional

Supports both customer portals:

| Portal | URL | Used by |
| --- | --- | --- |
| **HEPI** | `mojracun.hep.hr/hepi` | Market supply (e.g. HEPI Bijeli) |
| **HEP Elektra** | `mojracun.hep.hr/elektra` | Regulated household supply (Kućanstvo Plavi / Bijeli / Crveni) |

- Current balance (credit / debt)
- Last bill, last surplus energy credit, last payment
- Whether the previous month has been billed yet
- For HEP Elektra: tariff model taken from your contract and prices from
  Elektra's public price list (refreshed daily)

### Financial estimates

- Estimated bill for the current month, broken down into energy supply,
  network (distribution, transmission, metering), fees and VAT
- Estimated surplus credit and the month's net result
- Projected account balance at the end of the month, including a previous
  month that HEP has not billed yet
- Comparison of the model with the last real HEP bill (validation sensor)

### Prepayment forecast

- Forecast of the balance month by month for the next 12 months, based on the
  same months of the previous year
- Lowest balance before "spring" (when production again exceeds consumption)
- Whether the prepayment lasts until spring, how many months it lasts, and
  the smallest monthly or one-time payment that would keep the balance above
  zero
- Optional planned monthly payment (e.g. a standing order) included in the
  forecast

See [the entity reference](docs/entities.md) for every sensor and attribute.

---

## Requirements

- Home Assistant **2025.1** or newer
- A user account on [mjerenje.hep.hr](https://mjerenje.hep.hr) with at least
  one metering point (OMM) – this requires a smart (AMI) meter
- Optional: an account on [mojracun.hep.hr](https://mojracun.hep.hr) (HEPI or
  HEP Elektra) for balance, bills and the prepayment forecast

## Quick start

1. Install through HACS as a custom repository (or manually) –
   see [Installation](docs/installation.md).
2. Restart Home Assistant.
3. **Settings → Devices & services → Add integration → HEP Metering & Account (Unofficial)**.
4. Enter your mjerenje.hep.hr login and, optionally, your mojracun.hep.hr
   portal and login.
5. Pick your metering point (OMM).

Full walkthrough and all options: [Configuration](docs/configuration.md).

## Documentation

| Topic | |
| --- | --- |
| [Installation](docs/installation.md) | HACS, manual install, updating, removing |
| [Configuration](docs/configuration.md) | Setup, choosing the portal, several metering points, options |
| [Entities](docs/entities.md) | Every sensor, its unit and attributes |
| [How the calculations work](docs/calculations.md) | Tariffs, self-supply netting, projection, forecast, limitations |
| [Dashboard examples](docs/dashboards.md) | Ready-to-use cards and Energy dashboard notes |
| [Troubleshooting](docs/troubleshooting.md) | Common errors, debug logging, reporting issues |
| [Contributing](CONTRIBUTING.md) | Development setup and tests |

The documentation is also available [in Croatian](README.hr.md#dokumentacija).

---

## Entities

Each metering point becomes one device with the entities below. Entity IDs are
shown for the first metering point; a second one gets a `_2` suffix. Full
list with attributes: [Entities](docs/entities.md).

### Metering – always created

| Entity | Meaning |
| --- | --- |
| `sensor.hep_last_complete_day` | Date of the last day with complete meter data (usually yesterday) |
| `sensor.hep_import_last_complete_day` (+ `_vt`, `_nt`) | Energy taken from the grid that day, total and per tariff |
| `sensor.hep_export_last_complete_day` (+ `_vt`, `_nt`) | Energy delivered to the grid that day, total and per tariff |
| `sensor.hep_net_last_complete_day` | Import − export that day |
| `sensor.hep_import_this_month` | Energy taken from the grid this month |
| `sensor.hep_import_month_vt`, `sensor.hep_import_month_nt` | Import this month in high / low tariff |
| `sensor.hep_export_this_month` | Energy delivered to the grid this month |
| `sensor.hep_export_month_vt`, `sensor.hep_export_month_nt` | Export this month in high / low tariff |
| `sensor.hep_net_this_month` | Import − export this month |
| `sensor.hep_import_monthly_average`, `sensor.hep_export_monthly_average` | Average daily import / export this month |

### Bill estimate – always created

Calculated from this month's readings and your tariff.

| Entity | Meaning |
| --- | --- |
| `sensor.hep_estimated_bill_total_this_month` | Estimated bill: supply + network + VAT |
| `sensor.hep_estimated_supply_total_this_month` | Energy, fees and supply charge |
| `sensor.hep_estimated_network_total_this_month` | Distribution, transmission and metering |
| `sensor.hep_estimated_vat_this_month` | VAT |
| `sensor.hep_estimated_fixed_fees_this_month` | Monthly fixed fees |
| `sensor.hep_estimated_import_cost_this_month` | Same as the bill total (kept for older dashboards) |
| `sensor.hep_estimated_export_credit_this_month` | Estimated credit for surplus energy |
| `sensor.hep_estimated_month_result` | Surplus credit − bill; positive adds to your credit |
| `sensor.hep_projected_account_balance` | Balance + unbilled previous month + this month's result |

### Account – needs a mojracun.hep.hr login

| Entity | Meaning |
| --- | --- |
| `sensor.hep_account_balance` | Current balance; positive is credit (prepayment), negative is debt |
| `sensor.hep_last_bill_amount` | Last bill (net amount on HEP Elektra) |
| `sensor.hep_last_surplus_credit` | Last credit for surplus energy |
| `sensor.hep_last_payment_amount` | Last payment |

### Prepayment forecast – needs a mojracun.hep.hr login

| Entity | Meaning |
| --- | --- |
| `binary_sensor.hep_prepayment_sufficient` | On when the credit lasts until spring |
| `sensor.hep_forecast_balance_at_spring` | Lowest expected balance before production catches up with consumption |
| `sensor.hep_prepayment_runway` | Months until the balance would drop below zero (or the forecast length when it does not) |
| `sensor.hep_required_monthly_payment` | Smallest monthly payment that keeps the balance above zero until spring |
| `sensor.hep_required_one_time_payment` | Smallest single payment that keeps the balance above zero until spring |

### Diagnostics

| Entity | Meaning |
| --- | --- |
| `sensor.hep_billing_status` | Whether HEP has billed the previous month yet |
| `sensor.hep_billing_validation` | How close the estimate was to the last real bill |
| `sensor.hep_financial_breakdown` and per-line cost sensors | Every line of the bill estimate (energy, distribution, transmission, fees, kWh billed and credited) |
| `sensor.hep_data_date`, `sensor.hep_last_update` | Date of the latest data and time of the last refresh |
| `sensor.hep_financial_debug`, `sensor.hep_debug` | Calculation inputs and raw data for troubleshooting |

---

## Privacy

- Your HEP usernames and passwords are stored in Home Assistant's config entry
  storage (`.storage/core.config_entries`), like any other integration's
  credentials. They are only sent to `mjerenje.hep.hr` and `mojracun.hep.hr`.
- The integration does not send data anywhere else.
- The integration stores only what it needs: your logins, the metering
  point code and its address. Your OIB and name are not stored.
- **HEP Debug** and **HEP Account Balance** carry your customer ID, supply
  address and transactions in their attributes. These attributes are not
  written to Home Assistant's history database, but they are visible in the
  UI. Remove them from screenshots and logs before sharing – see
  [Troubleshooting](docs/troubleshooting.md#sharing-logs-safely).
- A custom metering API URL is only accepted on `https://mjerenje.hep.hr`, so
  your login cannot be sent to another server.

## Use of the HEP portals

The integration reads the same data you see when you log in to
mjerenje.hep.hr and mojracun.hep.hr in a browser, with your own login, about
once an hour, at most four requests at a time. If HEP asks it to slow down
(HTTP 429), it pauses for at least an hour. It does not use a public HEP API: HEP may change its portals at
any time, which can stop the integration until it is updated. You use it at
your own risk and remain bound by the terms of use of the HEP portals – for
example, keep your password safe and do not share it.

"HEP", "HEP Elektra", "HEPI" and "HEP ODS" are names and trademarks of HEP
d.d. and its subsidiaries. They are used only to say which services the
integration works with; the project does not use HEP's logos.

## License

[MIT](LICENSE)
