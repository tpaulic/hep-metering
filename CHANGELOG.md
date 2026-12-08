# Changelog

## 1.7.4 - 2026-12-08

### Fixed

* HEPI: `sensor.hep_billing_validation` compared the estimate with the
  latest surplus credit, which in a month without surplus is an earlier
  month's (the 11/2026 bill was compared with the 10/2026 credit and
  showed `Difference detected`). The credit is now taken for the compared
  month; a billed month without a credit row had no surplus credit. The
  new `actual_export_credit_period` attribute names that month.

## 1.7.3 - 2026-12-06

### Fixed

* The bill preview showed today's balance on both bills, so the current
  month's bill did not account for the previous month's, which HEP had not
  billed yet. Each bill in `sensor.hep_bill_preview` now has
  `balance_after`, the balance after that bill, and the bill preview
  dashboard ([docs/examples/bill_dashboard.yaml](docs/examples/bill_dashboard.yaml))
  shows it. Copy its `hep_bill` template again.

## 1.7.2 - 2026-12-06

### Fixed

* `sensor.hep_billing_validation` no longer compares the estimate with an
  earlier month's bill while it waits for HEP to bill the previous month:
  the actual and difference attributes are empty until that bill arrives.
  The latest bill is in the new `last_bill_amount` attribute.

### Added

* `sensor.hep_financial_breakdown` lists the monthly supply fee as
  `supply_fee`, so its lines add up to the bill total.

## 1.7.1 - 2026-12-06

### Fixed

* The bill preview dashboard ([docs/examples/bill_dashboard.yaml](docs/examples/bill_dashboard.yaml))
  fits a phone or a pop-up: its text wraps and its blocks shrink, so the
  network table is no longer cut off.
* The bill preview dashboard lists a payment only when it was made within
  the billed period, as HEP's bill does.

## 1.7.0 - 2026-12-06

### Added

* `sensor.hep_bill_preview` lays out the estimate line by line as HEP
  prints its bill, for the previous month and the current month so far:
  each supply and network line with its price, kWh and amount (a netted
  tariff line with a surplus shows the surplus price, as on the bill), VAT
  and its base, the total, surplus buyback, balance and last payment. Its
  attributes are not written to the history database.
* A bill preview dashboard ([docs/examples/bill_dashboard.yaml](docs/examples/bill_dashboard.yaml),
  needs button-card) that shows it laid out like a HEPI bill. It matches the
  10/2026 HEPI bill line by line.

## 1.6.0 - 2026-12-05

### Added

* `sensor.hep_billing_validation` has a `kwh_check` attribute that compares
  kWh with HEP's own monthly figures from the customer portal's
  *Potrošnja* page, so a difference can be traced to kWh or to prices:
  * import per tariff as HEP measured it against the sum of the 15-minute
    readings – with HEP Elektra also export, which HEPI does not report;
  * HEPI: billed kWh after self-supply netting against the model.

  Read once a day; when it cannot be read, balance and bills are updated
  as before.

### Fixed

* HEPI: the tariff model (Bijeli or Plavi) is read from the portal. HEPI
  Plavi customers were estimated with HEPI Bijeli prices and netting.

## 1.5.2 - 2026-12-05

### Fixed

* 15-minute readings are assigned to VT/NT and to a day by the start of
  their interval. HEP stamps each reading with the end of the interval,
  so the quarter hour before VT started (06:45–07:00 in winter time) was
  counted as VT, the last VT quarter hour (20:45–21:00) as NT, and the
  reading at 00:00 as the next day. For one HEPI metering point this put
  about 2 kWh a month into the wrong tariff (November 2026: VT 538.19 /
  NT 460.47 kWh against 540 / 458 kWh on the meter register). Month totals
  were not affected.

### Added

* Test fixture with the import register readings (VT/NT, 12/2025–11/2026)
  of a HEPI metering point from the customer portal, which HEP bills.

## 1.5.1 - 2026-12-05

### Fixed

* Device names (and so every entity name) no longer end in a space when
  HEP sends the address with one, which showed as a double space before
  the entity name.
* HEPI: the balance sign follows the portal's label (*Preplata* / *Dug*),
  as for HEP Elektra, so a debt is negative whether HEPI sends the amount
  signed or not.
* HEPI: the last bill, surplus credit and payment are the latest by date,
  not the first in the portal's list. The last payment could be an older
  one if the portal listed payments oldest first.

### Added

* Tests for HEPI account data, including how bills are dated: a HEPI bill
  carries the first day of the billed month, so the 10/2026 bill bills
  October (confirmed on live data).

## 1.5.0 - 2026-12-05

### Upgrade notes

* Entity IDs, automations, dashboards and history are not affected.
* Entity names change: they are translated and shown after the device
  name (see *Changed*). Dashboard cards without their own `name:` show the
  new, longer names; names you set yourself are kept.

### Changed

* Entity names are translated (English and Croatian, following the Home
  Assistant language) and shown after the device name, as Home Assistant
  recommends: *HEP Metering - <address> Import this month* instead of
  *HEP Import This Month*. Entity IDs stay the same, also on new installs,
  so the IDs in the docs keep working. `sensor.hep_import_monthly_average`
  and `sensor.hep_export_monthly_average` are now named *daily average*,
  which is what they show.
* A rejected customer portal login (HEPI or HEP Elektra) no longer stops
  the metering sensors. Home Assistant asks for the new password, the
  account sensors keep their last values,
  `binary_sensor.hep_account_portal` shows `error: login_rejected`, and the
  portal login is retried only once a day until it is updated, so a wrong
  password cannot lock the account. A rejected HEP Metering login still
  stops the entry and asks for the new password.
* The forecast's month-by-month table (`months` attribute) and the
  attributes of `sensor.hep_financial_debug` are no longer written to the
  history database. They are recalculated every hour; the summary values
  are still recorded.

### Fixed

* VT/NT split follows the actual summer time dates (last Sunday of March to
  last Sunday of October) instead of April–September. From 1 October to
  the clock change, 07:00–08:00 was counted as VT and 21:00–22:00 as NT,
  and the same in the last days of March, which changed the estimated
  bill for two-tariff (Bijeli) models.
* "Today" is taken from Home Assistant's time zone, not the system one.
  In a container running on UTC, the first hour or two after midnight
  counted as the previous day, and on the 1st as the previous month.
* The daily averages and the forecast's current month count a day HEP has
  only partly published as part of a day. Its readings were in the month
  total but the day was not counted, which overstated both early in the
  month.
* Unexpected answers from HEP (no data, a changed format, an HTML page
  instead of JSON) fail the update with a short message instead of
  "Unexpected error" with a traceback, and show as a connection error in
  the setup and options forms.
* The six `*_last_complete_day*` kWh sensors no longer use the energy
  device class, which Home Assistant only allows for totals and warned
  about. Their statistics (mean/min/max) are kept.
* `sensor.hep_last_surplus_credit` is unknown without customer portal data
  instead of 0.
* A stored metering API URL that is not on mjerenje.hep.hr (possible with
  versions before the URL check) is no longer used when checking a new
  login; the default URL is used instead, as for the regular updates.

## 1.4.3 - 2026-12-03

### Fixed

* The estimated bill total is the sum of the supply and network totals and
  VAT, each rounded to whole cents, as on HEP bills (37.37 instead of 37.38
  EUR on the 10/2026 HEPI bill).

### Added

* Test fixture from the 10/2026 HEPI Bijeli bill; the model matches it line
  by line, including the 299 kWh surplus bought at 0.077751 EUR/kWh.

## 1.4.2 - 2026-12-03

### Fixed

* HEPI: the VT energy price was 0.077751 EUR/kWh, which is the surplus
  price, not the energy price. Billed VT import is now priced at 0.097189
  EUR/kWh, and surplus is credited at 80 % of the energy price of its tariff
  (Art. 51(7), NN 138/21, 83/23), so NT surplus is 0.038150 instead of
  0.047688 EUR/kWh. VT surplus is unchanged.

### Changed

* HEPI prices (energy and monthly supply fee) are read daily from HEPI's
  public price list (CSV), with a built-in copy as fallback. Network
  charges, OIE and VAT for HEPI come from the HEP Elektra public price list,
  which carries the regulated HEP ODS tariffs.

## 1.4.1 - 2026-12-03

### Added

* `binary_sensor.hep_account_portal` (diagnostic, connectivity) shows whether
  the customer portal the entry uses (HEPI or HEP Elektra) answered the last
  update, with the error and the time of the last success as attributes. It
  is only created for entries with a portal login.

### Fixed

* The projected account balance is unknown while the account balance is
  unknown, instead of a projection from 0 € that looked like a real balance.
* When the HEP customer portal (HEPI or HEP Elektra) is down or times out,
  metering sensors keep updating instead of every sensor becoming
  unavailable. Account sensors keep their last values (`account_last_update`
  shows their age) and a warning is logged. Rejected credentials and rate
  limits are handled as before.

## 1.4.0 - 2026-12-01

### Security

* HEP's responses are no longer written to the log, and logged URLs have the
  metering point code and customer IDs masked. A failed HEPI login no longer
  puts the portal's response into the error message, and update errors no
  longer contain the full request URL.

### Added

* Rate limiting: when HEP answers HTTP 429, or 503 with `Retry-After`, the
  integration pauses all requests for that entry for as long as HEP asks, at
  least one hour, doubling the pause on repeated limits (at most 24 hours).
  The pause also holds across setup retries, and the monthly history fetch
  stops at the first limited request.
* Every tariff records where its prices come from and their date, shown in
  the `tariff_source` and `tariff_prices_as_of` attributes and in the
  documentation.

### Changed

* The integration is named "HEP Metering & Account (Unofficial)" in Home
  Assistant, HACS and the documentation, and the banner and social preview
  say it is unofficial. Entity IDs do not change.

### Removed

* Unused duplicate price constants from `const.py`.

---

## 1.3.0 - 2026-12-01

### Security

* A custom metering API URL is only accepted on `https://mjerenje.hep.hr`.
  The metering login is sent to that URL, so it can no longer be pointed at
  another server or at plain HTTP. A previously saved URL on another host is
  ignored.
* The OIB and customer name are no longer stored in the config entry; they
  are removed from existing entries on start-up.
* The attributes of HEP Debug, and the customer ID, label and transactions of
  HEP Account Balance, are no longer written to the history database.
* The GitHub Actions workflow runs with read-only permissions.

### Added

* Hassfest and HACS validation workflows and Dependabot updates for GitHub
  Actions.

### Changed

* `manifest.json` follows the Home Assistant manifest format (sorted keys,
  `integration_type`, no `icon` key).
* README and documentation explain how the integration uses the HEP portals
  and that HEP names are used only to describe compatibility.

### Removed

* Unused and outdated screenshots and the duplicate `docs/images/icon.png`.

---

## 1.2.0 - 2026-12-01

### Added

* Croatian translation of the setup, options and re-authentication dialogs
  (`translations/hr.json`). Home Assistant uses it when its language is set to
  Croatian.
* Croatian documentation in `docs/hr/`, with a language switch on every page.

---

## 1.1.1 - 2026-12-01

### Changed

* New project logo (meter dial with an energy bolt) for the integration icon,
  README banner and GitHub social preview. It replaces the previous icon,
  which was based on HEP's logo. The source is `docs/images/logo.svg`.

---

## 1.1.0 - 2026-12-01

### Added

* HEP Required One-Time Payment sensor: the smallest single payment that keeps
  the balance above zero until spring, on top of any planned monthly payment.
  Pay it before the forecast `depletion_date`. Also available as the
  `required_one_time_payment` attribute of all prepayment forecast entities.

---

## 1.0.2 - 2026-12-01

### Added

* Integration icon in `custom_components/hep_metering/brand/` (256 and 512 px).
  Home Assistant shows it on the integrations page and in the setup dialog.

### Removed

* Unused `custom_components/hep_metering/icon.png`.

---

## 1.0.1 - 2026-12-01

### Fixed

* HEP Prepayment Runway was unknown when the balance stays above zero but the
  forecast covers fewer than 12 months (`partial_history`). It now shows the
  number of months the forecast covers.

---

## 1.0.0 - 2026-12-01

First public release.

### Features

* Smart meter data from mjerenje.hep.hr: import and export for the last
  complete day and the current month, VT/NT split, net energy and monthly
  averages; automatic discovery of metering points (OMM) and API version.
* Several metering points, each as its own device.
* Account data from mojracun.hep.hr for both customer portals, HEPI and HEP
  Elektra: balance, last bill, surplus credit and payment.
* Estimated bill for the current month with a full breakdown, surplus credit,
  month result and projected account balance, using HEPI Bijeli or the HEP
  Elektra tariff model (Plavi, Bijeli, Crveni) from Elektra's public price
  list.
* Prepayment forecast until spring with planned monthly payments and the
  required monthly payment.
* Billing status and validation of the model against the real HEP bill.

### Added

* Re-authentication: when HEP rejects a stored login, Home Assistant asks for
  the new password instead of failing the entry. A rejected mojracun.hep.hr
  login now also starts re-authentication.
* Options → HEP Metering login to change the mjerenje.hep.hr username or
  password. Changing to an account without the entry's metering point is
  refused.
* Complete documentation in `docs/`: installation, configuration, entity
  reference, calculations, dashboard examples and troubleshooting, plus a
  Croatian README.
* CONTRIBUTING.md, SECURITY.md and GitHub issue templates.

### Changed

* The README lists the entities of each part of the integration instead of
  screenshots.

---

## Development history

The versions below were development releases before the public release.

## 0.2.1 - 2026-11-30

### Added

* Added planned monthly payments to the prepayment forecast (Configure →
  Prepayment forecast) and a HEP Required Monthly Payment sensor with the
  smallest monthly payment that keeps the balance above zero until spring.

---

## 0.2.0 - 2026-11-30

### Added

* Added prepayment forecast: HEP Forecast Balance At Spring, HEP Prepayment Runway
  and HEP Prepayment Sufficient (binary sensor). It walks the balance forward
  month by month using the same months of the previous year and shows whether
  the prepayment lasts until production again exceeds consumption.
* Added monthly history fetch (last 12 months) to the metering client, cached in
  the coordinator.
* Added HEP Elektra customer portal (mojracun.hep.hr/elektra) support: balance,
  bills and payments, and Elektra tariffs (Plavi/Bijeli/Crveni) from the public
  price list, with 80 % surplus price and whole-month netting for Plavi.
* Added options menu to set or change the HEP customer portal account (HEPI or
  Elektra).
* Added automatic metering API version detection (v1.2, v1.1, v1) and an
  advanced option to override the API URL.
* Added HEP Billing Status and HEP Billing Validation sensors, and financial
  breakdown diagnostics.
* Added HEP Debug and HEP Financial Debug diagnostic sensors.
* Added previous month financial projection and last billed period detection
  from HEP Account.
* Added a tariff model (HEPI Bijeli 2026) separate from the calculations.
* Added pytest test suite with bill fixtures and a GitHub Actions workflow.
* Added OMM auto-discovery after successful metering portal login.
* Added OMM dropdown selection in Config Flow.
* Added OMM address, OIB and customer metadata to Config Entry data.
* Added Home Assistant device grouping per OMM.
* Added HACS metadata file (`hacs.json`).
* Added integration branding assets and icon.
* Added README screenshots for dashboard, device view and configuration flow.

### Changed

* Updated the default metering API to v1.1.
* Projected balance now includes the unbilled previous month until the next HEP
  bill is issued.
* Removed manual OMM entry from the initial Config Flow step.
* Config Flow now uses a multi-step setup: credentials first, OMM selection second.
* Updated documentation URL in manifest.
* Improved README documentation.
* Improved Home Assistant entity categorization.
* Moved technical update and date sensors to Diagnostics.

### Fixed

* Fixed config entries with different HEP accounts overwriting each other's
  metering portal login: each entry now uses its own cookie jar instead of
  Home Assistant's shared one. This caused requests to run as the wrong user
  and HTTP 400 "Mjerno mjesto ne sadrži podatke" errors.
* Fixed state class for daily and monthly energy sensors.
* Fixed OMM selection workflow.
* Fixed integration setup for multiple Config Entries.
* Fixed device grouping for OMM-based entities.

---

## 0.1.5

### Added

* Added master sensor `sensor.hep_last_complete_day`
* Added full compatibility with existing command_line implementation
* Added all meter attributes to `sensor.hep_last_complete_day`
* Added VT/NT daily and monthly attributes
* Added monthly average attributes
* Added records and non-zero records attributes
* Added complete day status attribute
* Added last update attribute

### Improved

* Improved compatibility with existing Home Assistant dashboards
* Improved migration path from command_line sensors to HACS integration

### Fixed

* Removed hardcoded OMM examples
* Removed user-specific example values
* Fixed missing compatibility layer for dashboard templates

---

## 0.1.2

### Added

* Monthly average sensors
* Account balance sensors
* Surplus credit sensors
* Fixed fees sensor

### Improved

* Coordinator startup handling

### Changed

* Removed hardcoded OMM value from Config Flow
* Prepared integration for public HACS release

---

## 0.1.0

### Initial Release

* mjerenje.hep.hr integration
* mojracun.hep.hr integration
* Config Flow support
* OMM configuration
* Import / Export calculation
* VT / NT tariff calculation
* Monthly totals
* Account balance integration
* Monthly financial projection
