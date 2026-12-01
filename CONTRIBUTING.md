# Contributing

Bug reports, tariff corrections and pull requests are welcome.

## Branches

- `main` – stable releases only
- `develop` – active development; open pull requests against this branch
- `feature/*` – new features and fixes

## Development setup

```bash
git clone https://github.com/tpaulic/hep-metering.git
cd hep-metering
python3 -m venv .venv
. .venv/bin/activate
pip install pytest pytest-asyncio homeassistant
pytest
```

To try changes in Home Assistant, copy or symlink
`custom_components/hep_metering` into the `custom_components` folder of a test
instance and restart it.

## Project layout

| Path | Contents |
| --- | --- |
| `custom_components/hep_metering/api.py` | Clients for mjerenje.hep.hr, HEPI and HEP Elektra |
| `custom_components/hep_metering/coordinator.py` | Hourly refresh, history cache, tariff selection |
| `custom_components/hep_metering/calculations.py` | Bill model, projection and prepayment forecast |
| `custom_components/hep_metering/tariffs.py` | Tariff definitions and the Elektra price list mapping |
| `custom_components/hep_metering/sensor.py`, `binary_sensor.py` | Entities |
| `custom_components/hep_metering/config_flow.py` | Setup, options and re-authentication flows |
| `custom_components/hep_metering/brand/` | Integration icon shown by Home Assistant (`icon.png` 256 px, `icon@2x.png` 512 px) |
| `docs/images/logo.svg` | Source of the logo; the integration icons in `brand/`, `banner.png` (README) and `social-preview.png` (GitHub social preview) are rendered from it |
| `tests/` | Pytest suite; `tests/fixtures/` holds anonymised bill values |

## Guidelines

- Keep entity IDs and unique IDs stable – users' dashboards depend on them.
- Prefer config entries and options over YAML.
- Use type hints and keep calculations in `calculations.py`, free of Home
  Assistant imports, so they can be tested.
- Add or update tests for calculation changes. When a change is validated
  against a real bill, add the bill's values as a fixture.
- Document user-visible changes in `CHANGELOG.md` and in both languages:
  `docs/` (English) and `docs/hr/` (Croatian), and UI strings in both
  `translations/en.json` and `translations/hr.json`.

## Personal data

Never commit real personal data: metering point codes (OMM), OIB, names,
addresses, customer or contract numbers, passwords, bill PDFs or screenshots
that show any of these. Use `0123456789` and `Example City` in examples and
tests. Bill fixtures may contain only kWh and euro amounts.

## Releases

1. Update `version` in `custom_components/hep_metering/manifest.json`.
2. Move the *Unreleased* section of `CHANGELOG.md` under the new version.
3. Merge `develop` into `main`, tag `vX.Y.Z` and publish a GitHub release
   (HACS installs from releases).
