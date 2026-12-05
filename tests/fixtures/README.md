# Test fixtures

These fixtures are based on real HEP bills used to validate the calculation model.
They contain only kWh and euro amounts – no metering point codes, names, addresses or account numbers.

- `bill_2026_06.json` contains the 06/2026 bill reference values.
- `projection_2026_07.json` contains the post-billing projection reference values.
- `elektra_bill_2026_10.json` contains the 10/2026 HEP Elektra (Kućanstvo Plavi) bill reference values.
- `hepi_bill_2026_10.json` contains the 10/2026 HEPI (Bijeli) bill reference values. The model must match it line by line.
- `hepi_potrosnja_2026_12.json` and `hepi_kupci.json` are the HEPI portal's `api/potrosnja/{KupacId}` and `api/kupci` responses for the same metering point, with personal data replaced by `XXX`.
- `elektra_potrosnja_2026_12.json` is HEP Elektra's `potrosnja/{kupacId}` response: monthly import (`tarifa1/2`) and export (`proizv1/2`) kWh per tariff.
- `hepi_meter_readings_2026.json` contains the import register readings (VT/NT) of the same HEPI metering point, 12/2025–11/2026, from the customer portal. They are what HEP bills, so the integration's VT/NT split from 15-minute readings can be checked against them.

The current model is intentionally tested against `expected_model`. The actual HEP bill values are kept in the fixture so future formula improvements can be validated and then promoted into expected values.
