# Troubleshooting

**English** | [Hrvatski](hr/troubleshooting.md)

## Setup errors

| Message | Cause and fix |
| --- | --- |
| *Authentication failed. Please check your username and password.* | Wrong mjerenje.hep.hr login. Log in at [mjerenje.hep.hr](https://mjerenje.hep.hr) in a browser to check it. |
| *Could not connect to HEP service.* | The metering portal is unreachable or returned an error. Check that the portal works in a browser and try again later. |
| *No OMM / metering points found for this account.* | The account has no metering point with smart meter data. Add the metering point on mjerenje.hep.hr first. |
| *HEP customer portal login failed.* | Wrong mojracun.hep.hr login, or the wrong portal selected. Try `hepi` instead of `elektra` or the other way round – see [Which customer portal do I have?](configuration.md#which-customer-portal-do-i-have) |
| *Could not connect to the HEP customer portal.* | mojracun.hep.hr is unreachable. Try again later or leave the account empty and add it later in the options. |
| *This OMM is already configured.* | The metering point already has an entry. |
| *This metering point (OMM) is not on that HEP Metering account.* | When changing the login: the new account does not include this entry's metering point. Use the account the metering point belongs to, or add a new entry. |

## Sensors are unavailable or unknown

- **All sensors unavailable:** the last refresh failed. Look in
  **Settings → System → Logs** for `hep_metering` messages. HEP portals are
  sometimes down for maintenance; the integration retries every hour.
- **Account and forecast sensors unknown:** no customer portal login is
  configured – add one under **Configure → HEP customer portal account**.
- **Forecast sensors unknown with `status: insufficient_history`:** there is
  not a year of history yet for this metering point. The forecast becomes
  available as history builds up.
- **Values for "last complete day" are from two days ago:** HEP has not
  published yesterday's readings yet. This is normal early in the day.
- **Login fails after you changed your HEP password:** open the
  *Re-authentication required* notice under **Settings → Devices & services**
  and enter the new password (see
  [Changing a password](configuration.md#changing-a-password)).

## HTTP 400 "Mjerno mjesto ne sadrži podatke"

HEP returns this for months without data, for example before your smart meter
was installed. The forecast stops at such a month; nothing needs to be done.

If it appears for the current month on all entries, make sure you run version
0.2.0 or newer, which keeps each entry's login separate.

## HEP changed its API

The integration detects the metering API version automatically and runs the
detection again if the endpoint disappears. If data still stops, check the
[issues](https://github.com/tpaulic/hep-metering/issues) and see
[Advanced API settings](configuration.md#advanced-api-settings).

## Estimates differ from the bill

Check `sensor.hep_billing_validation` after a bill arrives. Differences of a
few cents come from HEP rounding each bill line. Larger differences usually
mean a different tariff model or changed prices – open an issue with the
validation sensor's attributes (no personal data in them).

## Debug logging

Add to `configuration.yaml` and restart:

```yaml
logger:
  logs:
    custom_components.hep_metering: debug
```

Or temporarily: **Settings → Devices & services → HEP Metering & Account → ⋮ →
Enable debug logging**, reproduce the problem, then **Disable debug logging**
to download the log.

## Sharing logs safely

Before posting logs, screenshots or sensor attributes in an issue, remove:

- your metering point code (OMM) and OIB,
- your name, address and customer ID,
- the attributes of `sensor.hep_debug` and `sensor.hep_account_balance`
  (`customer_id`, `recent_transactions`).

The integration never logs passwords, but HEP's error responses are logged
(first 300 characters) and could contain account details.

## Reporting a problem

Open an issue at
[github.com/tpaulic/hep-metering/issues](https://github.com/tpaulic/hep-metering/issues)
with your Home Assistant version, integration version, portal (`hepi` /
`elektra`), tariff model and the redacted log.
