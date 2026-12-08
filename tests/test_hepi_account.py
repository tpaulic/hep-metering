"""HEPI customer portal (mojracun.hep.hr/hepi) promet parsing.

The rows mirror what the portal sent for two HEPI Bijeli accounts in
December 2026 (dates, amounts and labels only; no customer data).
"""

from __future__ import annotations

import pytest

from custom_components.hep_metering.api import HepAccountClient
from custom_components.hep_metering.calculations import calculate_financial_projection

PROMET = {
    "Total": {"Iznos": 561.24, "Labela": "Preplata", "DugPreplata": 1.0, "Valuta": "€"},
    "Racuni": [
        # Bills are dated with the first day of the billed period.
        {
            "Datum": "2026-09-01T02:00:00+02:00",
            "Opis": None,
            "Iznos": 31.10,
            "Dospijeva": "2026-10-25T02:00:00+02:00",
            "StatusText": "Podmiren",
        },
        {
            "Datum": "2026-10-01T02:00:00+02:00",
            "Opis": None,
            "Iznos": 37.37,
            "Dospijeva": "2026-11-25T01:00:00+01:00",
            "StatusText": "Podmiren",
        },
        {
            "Datum": "2026-10-01T02:00:00+02:00",
            "Opis": "Višak proizvedene energije",
            "Iznos": -23.25,
        },
        {
            "Datum": "2026-09-01T02:00:00+02:00",
            "Opis": "Višak proizvedene energije",
            "Iznos": -40.02,
        },
    ],
    # Oldest first, to show the latest is found by date.
    "Uplate": [
        {"Datum": "2025-11-03T01:00:00+01:00", "Iznos": 300.0},
        {"Datum": "2026-04-15T02:00:00+02:00", "Iznos": 8.84},
    ],
}


def test_hepi_promet_is_parsed_by_date_not_list_order() -> None:
    result = HepAccountClient.parse_promet(PROMET)

    assert result["balance"] == 561.24
    assert result["is_credit"] is True
    assert result["account_last_billed_period"] == "2026-10"
    assert result["last_bill_amount"] == 37.37
    assert result["last_bill_due"] == "2026-11-25T01:00:00+01:00"
    assert result["last_surplus_amount"] == -23.25
    assert result["last_payment_amount"] == 8.84
    assert result["last_payment_date"] == "2026-04-15T02:00:00+02:00"

    shuffled = {**PROMET, "Racuni": PROMET["Racuni"][::-1], "Uplate": PROMET["Uplate"][::-1]}
    assert HepAccountClient.parse_promet(shuffled) == result


def test_hepi_bill_datum_is_the_billed_period() -> None:
    """The 10/2026 bill (Datum 2026-10-01, due in November) bills October.

    In December the previous month (November) is therefore still unbilled.
    """
    account = HepAccountClient.parse_promet(PROMET)
    december = calculate_financial_projection(
        {**account, "previous_month_period": "2026-11"}
    )
    november = calculate_financial_projection(
        {**account, "previous_month_period": "2026-10"}
    )

    assert december["previous_month_is_billed"] is False
    assert november["previous_month_is_billed"] is True


@pytest.mark.parametrize(
    ("total", "balance"),
    [
        ({"Iznos": 561.24, "Labela": "Preplata", "DugPreplata": 1.0}, 561.24),
        # Debt: correct whether HEPI sends the amount signed or absolute.
        ({"Iznos": 42.5, "Labela": "Dug", "DugPreplata": 0.0}, -42.5),
        ({"Iznos": -42.5, "Labela": "Dug", "DugPreplata": 0.0}, -42.5),
        # Without a label or flag, the amount is taken as sent.
        ({"Iznos": -3.0}, -3.0),
        ({"Iznos": 0}, 0.0),
    ],
)
def test_hepi_balance_sign_follows_the_label(total, balance) -> None:
    result = HepAccountClient.parse_promet({"Total": total})
    assert result["balance"] == balance
    assert result["is_credit"] is (balance > 0)


def test_unreadable_hepi_balance_is_an_error_not_zero() -> None:
    with pytest.raises(ValueError):
        HepAccountClient.parse_promet({"Total": {"Iznos": "n/a", "Labela": "Dug"}})


def test_hepi_surplus_credit_is_kept_per_billed_period() -> None:
    result = HepAccountClient.parse_promet(PROMET)

    assert result["account_surplus_by_period"] == {"2026-09": -40.02, "2026-10": -23.25}
    assert result["last_surplus_period"] == "2026-10"


def test_hepi_surplus_rows_of_one_period_are_added_up() -> None:
    correction = {
        "Datum": "2026-10-01T02:00:00+02:00",
        "Opis": "Višak proizvedene energije",
        "Iznos": 1.25,
    }
    result = HepAccountClient.parse_promet(
        {**PROMET, "Racuni": [*PROMET["Racuni"], correction]}
    )

    assert result["account_surplus_by_period"]["2026-10"] == -22.0


def test_hepi_without_surplus_rows_has_no_surplus_period() -> None:
    result = HepAccountClient.parse_promet(
        {**PROMET, "Racuni": [r for r in PROMET["Racuni"] if not r.get("Opis")]}
    )

    assert result["account_surplus_by_period"] == {}
    assert result["last_surplus_period"] is None
