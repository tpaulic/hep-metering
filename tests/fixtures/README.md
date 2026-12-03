# Test fixtures

These fixtures are based on real HEP bills used to validate the calculation model.
They contain only kWh and euro amounts – no metering point codes, names, addresses or account numbers.

- `bill_2026_06.json` contains the 06/2026 bill reference values.
- `projection_2026_07.json` contains the post-billing projection reference values.
- `elektra_bill_2026_10.json` contains the 10/2026 HEP Elektra (Kućanstvo Plavi) bill reference values.
- `hepi_bill_2026_10.json` contains the 10/2026 HEPI (Bijeli) bill reference values. The model must match it line by line.

The current model is intentionally tested against `expected_model`. The actual HEP bill values are kept in the fixture so future formula improvements can be validated and then promoted into expected values.
