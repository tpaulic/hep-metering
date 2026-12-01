# Security

## Credentials

The integration stores your HEP usernames and passwords in Home Assistant's
config entry storage (`.storage/core.config_entries`), the same way as other
integrations. They are sent only to `mjerenje.hep.hr` and `mojracun.hep.hr`
over HTTPS. Each config entry uses its own cookie jar, so logins of different
HEP accounts are never mixed.

Protect your Home Assistant backups: they contain these credentials.

Other safeguards:

- A custom metering API URL is only accepted on `https://mjerenje.hep.hr`,
  so the login cannot be sent to another server.
- Only the data the integration needs is stored; OIB and customer name are
  not kept in the config entry.
- Attributes with personal account details (customer ID, supply address,
  transactions) are excluded from Home Assistant's history database.
- Passwords and request bodies are never logged.

## Reporting a vulnerability

Please do not open a public issue for security problems. Use
[GitHub private vulnerability reporting](https://github.com/tpaulic/hep-metering/security/advisories/new)
instead.
