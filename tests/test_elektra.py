from __future__ import annotations

import json
from pathlib import Path

import pytest

from custom_components.hep_metering.api import HepElektraAccountClient
from custom_components.hep_metering.calculations import calculate_month_result
from custom_components.hep_metering.tariffs import (
    ELEKTRA_CJENIK_FALLBACK,
    elektra_tariff,
    elektra_tariff_key,
)

FIXTURES = Path(__file__).parent / "fixtures"


def test_elektra_tariff_key_from_model_name() -> None:
    assert elektra_tariff_key("Kućanstvo Plavi") == "plavi"
    assert elektra_tariff_key("Kućanstvo Bijeli") == "bijeli"
    assert elektra_tariff_key("Kućanstvo Crveni") == "crveni"
    assert elektra_tariff_key(None) == "plavi"


def test_elektra_plavi_tariff_from_price_list() -> None:
    tariff = elektra_tariff("Kućanstvo Plavi", ELEKTRA_CJENIK_FALLBACK)

    assert tariff.net_metering == "total"
    assert tariff.import_vt == tariff.import_nt == pytest.approx(0.091324)
    # Surplus is bought at 80 % of the energy price (0.073059 on the bill).
    assert tariff.export_vt == pytest.approx(0.073059)
    assert tariff.solidarity_fee == 0
    assert tariff.metering_monthly_fee == pytest.approx(1.983)
    assert tariff.supply_monthly_fee == pytest.approx(0.982)


def test_elektra_bijeli_tariff_nets_per_tariff() -> None:
    tariff = elektra_tariff("Kućanstvo Bijeli")

    assert tariff.net_metering == "per_tariff"
    assert tariff.import_vt == pytest.approx(0.097189)
    assert tariff.import_nt == pytest.approx(0.047688)


def test_elektra_plavi_matches_october_2026_bill() -> None:
    fixture = json.loads((FIXTURES / "elektra_bill_2026_10.json").read_text("utf-8"))
    actual = fixture["actual_hep_bill"]

    result = calculate_month_result(
        **fixture["input"], tariff=elektra_tariff(fixture["tariff_model"])
    )

    # Whole-month netting: 299.68 kWh imported, 374.77 kWh exported.
    assert result["billed_import_total_kwh"] == 0
    assert result["surplus_export_total_kwh"] == actual["surplus_kwh"]
    assert result["export_credit"] == pytest.approx(actual["export_credit"], abs=0.005)
    # HEP rounds each fee line before VAT, the model does not: within 1 cent.
    assert result["estimated_bill_total"] == pytest.approx(actual["bill_total"], abs=0.011)
    assert result["month_result"] == pytest.approx(actual["net_result"], abs=0.011)


def test_elektra_select_kupac() -> None:
    kupci = [
        {"kupacId": 1, "master": "Y", "ugovorniRacun": "111"},
        {"kupacId": 2, "master": "N", "ugovorniRacun": "222", "rn": "0123456789"},
    ]

    assert HepElektraAccountClient.select_kupac(kupci, "0123456789")["kupacId"] == 2
    assert HepElektraAccountClient.select_kupac(kupci, "999")["kupacId"] == 1
    assert HepElektraAccountClient.select_kupac(kupci[1:], None)["kupacId"] == 2


def test_elektra_parse_promet() -> None:
    # Shape of the real portal response: the balance is an absolute amount
    # labelled "Preplata", bills are net amounts dated with their due date.
    data = {
        "saldo": {"iznos": 290.84, "opis": "Preplata na dan 30.11.2026:", "iznosVal": "EUR"},
        "promet": [
            {"datum": "2026-10-20T02:00:00Z", "opis": "Račun", "duguje": -30.92,
             "potrazuje": 0, "racun": "R-09"},
            {"datum": "2026-11-21T01:00:00Z", "opis": "Račun", "duguje": -2.14,
             "potrazuje": 0, "racun": "R-10"},
            {"datum": "2026-04-22T02:00:00Z", "opis": "Račun", "duguje": 7.41,
             "potrazuje": 0, "racun": "R-03"},
            {"datum": "2024-05-13T02:00:00Z", "opis": "Uplata", "duguje": 0,
             "potrazuje": 8.8, "racun": ""},
        ],
    }

    result = HepElektraAccountClient.parse_promet(data)

    assert result["balance"] == 290.84
    assert result["is_credit"] is True
    assert result["account_bill_is_net"] is True
    # The bill due 21.11.2026 is for October 2026.
    assert result["account_last_billed_period"] == "2026-10"
    assert result["last_bill_period"] == "2026-10"
    assert result["last_bill_amount"] == -2.14
    assert result["last_surplus_amount"] == 0
    assert result["last_payment_amount"] == 8.8
    assert len(result["account_recent_transactions"]) == 4


def test_elektra_parse_promet_debt() -> None:
    result = HepElektraAccountClient.parse_promet(
        {"saldo": {"iznos": 12.5, "opis": "Dug na dan 30.11.2026:"}, "promet": []}
    )

    assert result["balance"] == -12.5
    assert result["is_credit"] is False
    assert result["account_last_billed_period"] is None


def test_billing_validation_compares_net_result_for_elektra() -> None:
    from custom_components.hep_metering.sensor import _billing_validation_attrs

    attrs = _billing_validation_attrs(
        {
            "account_bill_is_net": True,
            "last_bill_amount": -2.14,
            "previous_month_is_billed": True,
            "estimated_previous_month_bill_total": 3.35,
            "estimated_previous_month_export_credit": 5.48,
            "estimated_previous_month_result": 2.13,
        }
    )

    assert attrs["validation_ready"] is True
    assert attrs["status"] == "Validated"


def test_every_tariff_names_its_source_and_date() -> None:
    from datetime import date

    from custom_components.hep_metering.tariffs import (
        DEFAULT_TARIFF,
        ELEKTRA_CJENIK_FALLBACK_DATE,
        ELEKTRA_CJENIK_URL,
    )

    assert DEFAULT_TARIFF.source.startswith("Built-in copy of the HEPI price list")
    assert "HEP ODS" in DEFAULT_TARIFF.source
    assert DEFAULT_TARIFF.prices_as_of == date(2026, 12, 3)

    fallback = elektra_tariff("Kućanstvo Plavi")
    assert fallback.source.startswith("Built-in copy")
    assert ELEKTRA_CJENIK_URL in fallback.source
    assert fallback.prices_as_of == ELEKTRA_CJENIK_FALLBACK_DATE

    live = elektra_tariff("Kućanstvo Plavi", ELEKTRA_CJENIK_FALLBACK, date(2026, 12, 1))
    assert live.source.startswith("HEP Elektra public price list")
    assert live.prices_as_of == date(2026, 12, 1)


def test_projection_reports_tariff_source() -> None:
    from custom_components.hep_metering.calculations import (
        calculate_financial_projection,
    )

    result = calculate_financial_projection({}, elektra_tariff("Kućanstvo Bijeli"))
    assert result["tariff_source"].startswith("Built-in copy")
    assert result["tariff_prices_as_of"] == "2026-11-30"
