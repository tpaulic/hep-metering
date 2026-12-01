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
- Passwords, tokens, request bodies and HEP's responses are never logged;
  logged URLs have the metering point code and customer IDs masked.
- When HEP limits requests (HTTP 429, or 503 with `Retry-After`), the
  integration pauses all requests for that entry for at least an hour,
  doubling the pause on repeated limits (at most 24 hours).

## Reporting a vulnerability

Please do not open a public issue for security problems. Use
[GitHub private vulnerability reporting](https://github.com/tpaulic/hep-metering/security/advisories/new)
instead.
