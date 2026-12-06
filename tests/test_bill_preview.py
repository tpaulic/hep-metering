"""Bill preview: the estimate laid out line by line as on the HEPI bill."""

from __future__ import annotations

import json
from pathlib import Path

import pytest

from custom_components.hep_metering.calculations import calculate_bill, calculate_bills
from custom_components.hep_metering.tariffs import elektra_tariff, hepi_tariff

FIXTURE = json.loads(
    (Path(__file__).parent / "fixtures" / "hepi_bill_2026_10.json").read_text(
        encoding="utf-8"
    )
)


def test_bill_lines_match_the_hepi_bill_2026_10() -> None:
    bill = calculate_bill(**FIXTURE["input"], tariff=hepi_tariff("HEPI Bijeli"))

    expected = {
        # Obračun opskrbe
        "net_vt_kwh": -299,
        "energy_vt_price": 0.077751,  # surplus price, shown on a netted line
        "energy_vt": 0.0,
        "net_nt_kwh": 336,
        "energy_nt_price": 0.047688,
        "energy_nt": 16.02,
        "consumption_vt_kwh": 310,
        "consumption_nt_kwh": 336,
        "production_vt_kwh": 609,
        "production_nt_kwh": 0,
        "solidarity_price": 0.003982,
        "solidarity": 1.34,
        "renewable_price": 0.013239,
        "renewable": 4.45,
        "supply_fee_price": 0.982,
        "supply_fee": 0.98,
        "solidarity_discount": 1.34,
        "supply_total": 21.45,
        # Obračun mreže
        "distribution_vt_price": 0.044446,
        "distribution_vt": 0.0,
        "distribution_nt_price": 0.020514,
        "distribution_nt": 6.89,
        "metering_fee_price": 1.983,
        "metering_fee": 1.98,
        "transmission_vt_price": 0.021256,
        "transmission_vt": 0.0,
        "transmission_nt_price": 0.008175,
        "transmission_nt": 2.75,
        "network_total": 11.62,
        # Ukupno
        "vat_base": 33.07,
        "vat": 4.3,
        "bill_total": 37.37,
        "surplus_kwh": 299,
        "surplus_credit": 23.25,
    }
    for key, value in expected.items():
        assert bill[key] == pytest.approx(value, abs=0.005), key
    assert bill["single_rate"] is False


def test_supply_lines_add_up_to_the_supply_total() -> None:
    bill = calculate_bill(**FIXTURE["input"], tariff=hepi_tariff("HEPI Bijeli"))
    supply = (
        bill["energy_vt"] + bill["energy_nt"] + bill["solidarity"]
        + bill["renewable"] + bill["supply_fee"] - bill["solidarity_discount"]
    )
    network = (
        bill["distribution_vt"] + bill["distribution_nt"] + bill["transmission_vt"]
        + bill["transmission_nt"] + bill["metering_fee"]
    )
    assert supply == pytest.approx(bill["supply_total"], abs=0.005)
    assert network == pytest.approx(bill["network_total"], abs=0.005)


def test_single_rate_bill_has_no_nt_lines() -> None:
    bill = calculate_bill(100, 50, 20, 0, tariff=elektra_tariff("Kućanstvo Plavi"))
    assert bill["single_rate"] is True
    assert bill["net_vt_kwh"] == 130
    assert bill["net_nt_kwh"] is None
    assert bill["energy_nt"] is None and bill["distribution_nt"] is None


def test_previous_and_current_month_bills() -> None:
    data = {
        "previous_month_period": "2026-11",
        "previous_import_month_vt_kwh": 310,
        "previous_import_month_nt_kwh": 336,
        "previous_export_month_vt_kwh": 609,
        "previous_export_month_nt_kwh": 0,
        "import_month_vt_kwh": 50,
        "import_month_nt_kwh": 40,
        "export_month_vt_kwh": 5,
        "export_month_nt_kwh": 0,
        "date": "2026-12-05",
    }
    bills = calculate_bills(data, hepi_tariff("HEPI Bijeli"))

    previous = bills["bill_previous"]
    assert (previous["period"], previous["from"], previous["to"]) == (
        "2026-11", "2026-11-01", "2026-11-30"
    )
    assert previous["partial"] is False
    assert previous["bill_total"] == pytest.approx(37.37, abs=0.005)

    current = bills["bill_current"]
    assert (current["period"], current["from"], current["to"]) == (
        "2026-12", "2026-12-01", "2026-12-05"
    )
    assert current["partial"] is True


def test_no_bills_without_metering_periods() -> None:
    assert calculate_bills({}) == {}


def _december(**extra):
    data = {
        "previous_month_period": "2026-11",
        "previous_import_month_vt_kwh": 540,
        "previous_import_month_nt_kwh": 459,
        "previous_export_month_vt_kwh": 149,
        "previous_export_month_nt_kwh": 0,
        "import_month_vt_kwh": 161,
        "import_month_nt_kwh": 145,
        "export_month_vt_kwh": 17,
        "export_month_nt_kwh": 0,
        "date": "2026-12-05",
        "balance": 561.24,
        "previous_month_is_billed": False,
    }
    data.update(extra)
    return calculate_bills(data, hepi_tariff("HEPI Bijeli"))


def test_balance_after_each_bill_while_the_previous_month_is_unbilled() -> None:
    bills = _december()
    previous, current = bills["bill_previous"], bills["bill_current"]

    # The November bill has not been charged yet, so it comes off first.
    assert previous["balance_after"] == pytest.approx(
        561.24 + previous["month_result"], abs=0.005
    )
    assert current["balance_after"] == pytest.approx(
        previous["balance_after"] + current["month_result"], abs=0.005
    )
    assert current["balance_after"] < previous["balance_after"] < 561.24


def test_balance_after_once_the_previous_month_is_billed() -> None:
    bills = _december(previous_month_is_billed=True)

    # The balance already includes the November bill.
    assert bills["bill_previous"]["balance_after"] == 561.24
    assert bills["bill_current"]["balance_after"] == pytest.approx(
        561.24 + bills["bill_current"]["month_result"], abs=0.005
    )


def test_no_balance_after_without_a_balance() -> None:
    bills = _december(balance=None)

    assert bills["bill_previous"]["balance_after"] is None
    assert bills["bill_current"]["balance_after"] is None
