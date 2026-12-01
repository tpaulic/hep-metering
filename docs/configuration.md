# Configuration

**English** | [Hrvatski](hr/configuration.md)

Everything is configured in the Home Assistant UI; no YAML is needed.

## Before you start

You need:

| Login | Where | Needed for |
| --- | --- | --- |
| **HEP Metering** | [mjerenje.hep.hr](https://mjerenje.hep.hr) | Required. Meter readings (import/export, VT/NT). |
| **HEP customer portal** | [mojracun.hep.hr](https://mojracun.hep.hr) | Optional. Balance, bills, payments, projected balance and the prepayment forecast. |

These are two separate accounts with separate logins. If you do not have a
mjerenje.hep.hr account yet, register on the portal with your OIB and your
metering point code (OMM, *obračunsko mjerno mjesto*) from a HEP bill.

### Which customer portal do I have?

mojracun.hep.hr hosts two different portals. Choose the one that sends your
electricity bills:

- **`hepi`** – **HEP Opskrba / HEPI**, market supply. You log in at
  `mojracun.hep.hr/hepi`. Typical tariff: *HEPI Bijeli*.
- **`elektra`** – **HEP Elektra**, regulated (universal) household supply. You
  log in at `mojracun.hep.hr/elektra`. Tariff models: *Kućanstvo Plavi*,
  *Bijeli*, *Crveni*.

If you are not sure, look at the header of your last bill or try logging in to
both portals in a browser.

## Step 1 – credentials

**Settings → Devices & services → Add integration → HEP Metering & Account (Unofficial)**

| Field | Description |
| --- | --- |
| HEP Metering username | Your mjerenje.hep.hr username |
| HEP Metering password | Your mjerenje.hep.hr password |
| HEP customer portal | `hepi` or `elektra` (see above). Ignored when you leave the account fields empty. |
| HEP Account username (optional) | Your mojracun.hep.hr username |
| HEP Account password (optional) | Your mojracun.hep.hr password |

On **Submit** the integration:

1. finds a working HEP Metering API version (v1.2, then v1.1, then v1) and
   logs in;
2. reads the list of metering points on your account;
3. if you entered a customer portal login, checks that it works.

Leave the account fields empty if you only want meter readings. You can add
the account later (see [Options](#options)).

## Step 2 – metering point (OMM)

Pick the metering point to add. Every metering point is a separate
*config entry* and a separate device named
`HEP Metering - <address>`. A metering point can only be added once.

### Several metering points

Run **Add integration → HEP Metering & Account (Unofficial)** again for each additional
metering point (the same or a different HEP account). Each entry keeps its own
login session, so entries with different HEP accounts do not interfere.

Entity IDs are created from the entity names, so the first metering point
gets for example `sensor.hep_account_balance` and the second
`sensor.hep_account_balance_2`. You can rename entity IDs in
**Settings → Entities** if you prefer names such as
`sensor.hep_house_account_balance`.

## After setup

The integration creates one device with around 50 entities. Data is refreshed
**every hour**. Keep in mind:

- The metering portal publishes meter data with a delay, usually the next
  day. "Last complete day" is the most recent day with (nearly) all 96
  quarter-hour readings – normally yesterday.
- "This month" values are the sum of all readings in the current month so
  far.
- Without a customer portal account, financial sensors are still calculated
  (with the default *HEPI Bijeli* tariff), but the balance is treated as 0 and
  the prepayment forecast stays *unknown*.

Next steps:

- [Entities](entities.md) – what each sensor means
- [Dashboard examples](dashboards.md)

## Options

**Settings → Devices & services → HEP Metering & Account (Unofficial) → Configure**
opens a menu with four sections. Saving any of them reloads the entry.

### HEP Metering login

Change the mjerenje.hep.hr login, for example after a password change.

| Field | Description |
| --- | --- |
| Username | mjerenje.hep.hr username |
| Password | New password. Leave empty to keep the stored one (same username). |
| HEP customer portal password | Shown only when a customer portal is configured. Leave empty to keep it. |

The login is checked before it is saved, and the metering point of this entry
must be on the account – a login of a different HEP account is refused.

### HEP customer portal account

Add, change or remove the mojracun.hep.hr login.

| Field | Description |
| --- | --- |
| Portal | `hepi`, `elektra`, or `none` to remove the account |
| Username | Portal username |
| Password | Leave empty to keep the stored password (same portal and username) |

The login is checked before it is saved.

### Prepayment forecast

| Field | Description |
| --- | --- |
| Planned monthly payment (€) | Amount you pay to HEP every month regardless of the bill, e.g. a standing order (trajni nalog). It is added to the forecast balance from next month on. `0` = no planned payments. |

See [Prepayment forecast](calculations.md#prepayment-forecast) for how this
affects the forecast sensors.

### Advanced API settings

Shows the detected HEP Metering API version and URL. Leave **Custom HEP
Metering API base URL** empty to use automatic detection – that is the right
choice for almost everyone.

Only set a custom URL when HEP changes its API and you want to test a
different version before the integration is updated, for example:

```text
https://mjerenje.hep.hr/mjerenja/v1.2/api
```

Only HTTPS addresses on `mjerenje.hep.hr` are accepted, because your metering
login is sent to this URL.

If the detected endpoint stops working (HTTP 404/405), the integration runs
detection again by itself. A custom URL disables that fallback.

## Changing a password

When you change a password on a HEP portal, update it in Home Assistant:

- **Before HEP rejects the old one:** **Configure → HEP Metering login** for
  mjerenje.hep.hr, or **Configure → HEP customer portal account** for
  mojracun.hep.hr.
- **After HEP rejected the stored login:** Home Assistant shows a
  *Reconfigure* / *Re-authentication required* notice under
  **Settings → Devices & services**. Open it, enter the new password and
  leave the other one empty to keep it. The entry reloads with the new login.

Entities, history and dashboards are not affected.

## Removing a metering point

**Settings → Devices & services → HEP Metering & Account (Unofficial)** → ⋮ on the entry →
**Delete**.
