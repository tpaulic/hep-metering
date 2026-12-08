"""Billing validation while waiting for a bill, and the supply fee line."""

from __future__ import annotations

from custom_components.hep_metering.sensor import (
    _billing_validation_attrs,
    _financial_breakdown_attrs,
)


def _hepi(**extra):
    data = {
        "account_bill_is_net": False,
        "last_bill_amount": 25.43,
        "last_surplus_amount": -46.65,
        "previous_month_period": "2026-11",
        "account_last_billed_period": "2026-10",
        "estimated_previous_month_bill_total": 116.49,
        "estimated_previous_month_export_credit": 0.0,
        "estimated_previous_month_result": -116.49,
    }
    data.update(extra)
    return data


def test_waiting_does_not_compare_with_an_earlier_bill() -> None:
    attrs = _billing_validation_attrs(_hepi(previous_month_is_billed=False))

    assert attrs["validation_ready"] is False
    assert attrs["status"] == "Waiting for HEP bill"
    for key in (
        "actual_bill_total",
        "actual_export_credit",
        "actual_net_result",
        "diff_bill_total",
        "diff_export_credit",
        "diff_net_result",
        "max_abs_diff",
    ):
        assert attrs[key] is None, key
    # The estimate and the last bill stay available on their own.
    assert attrs["estimated_bill_total"] == 116.49
    assert attrs["last_bill_amount"] == 25.43
    assert attrs["last_billed_period"] == "2026-10"


def test_billed_month_is_compared() -> None:
    attrs = _billing_validation_attrs(
        _hepi(
            previous_month_is_billed=True,
            estimated_previous_month_bill_total=25.40,
            estimated_previous_month_export_credit=46.65,
            estimated_previous_month_result=21.25,
            account_surplus_by_period={"2026-11": -46.65},
        )
    )

    assert attrs["validation_ready"] is True
    assert attrs["actual_bill_total"] == 25.43
    assert attrs["actual_export_credit"] == 46.65
    assert attrs["diff_bill_total"] == -0.03
    assert attrs["status"] == "Validated"


# The 11/2026 HEPI bill: no surplus in November, so HEP posted no credit
# row for it; the latest credit row is October's 23.25 €.
NOVEMBER_BILLED = {
    "account_bill_is_net": False,
    "previous_month_period": "2026-11",
    "account_last_billed_period": "2026-11",
    "previous_month_is_billed": True,
    "last_bill_amount": 127.64,
    "last_surplus_amount": -23.25,
    "last_surplus_date": "2026-10-01T02:00:00+02:00",
    "account_surplus_by_period": {"2026-09": -40.02, "2026-10": -23.25},
    "estimated_previous_month_bill_total": 127.64,
    "estimated_previous_month_export_credit": 0.0,
    "estimated_previous_month_result": -127.64,
}


def test_an_earlier_month_surplus_credit_is_not_compared() -> None:
    attrs = _billing_validation_attrs(NOVEMBER_BILLED)

    assert attrs["validation_ready"] is True
    assert attrs["actual_export_credit"] == 0.0
    assert attrs["actual_export_credit_period"] == "2026-11"
    assert attrs["actual_net_result"] == -127.64
    assert attrs["diff_export_credit"] == 0.0
    assert attrs["max_abs_diff"] == 0.0
    assert attrs["status"] == "Validated"
    # The latest credit stays available on its own.
    assert attrs["last_surplus_amount"] == -23.25


def test_a_missing_credit_for_an_expected_surplus_is_a_difference() -> None:
    attrs = _billing_validation_attrs(
        {
            **NOVEMBER_BILLED,
            "estimated_previous_month_export_credit": 20.0,
            "estimated_previous_month_result": -107.64,
        }
    )

    assert attrs["actual_export_credit"] == 0.0
    assert attrs["diff_export_credit"] == 20.0
    assert attrs["status"] == "Difference detected"


def test_the_billed_month_surplus_credit_is_compared() -> None:
    attrs = _billing_validation_attrs(
        {
            **NOVEMBER_BILLED,
            "account_surplus_by_period": {"2026-10": -23.25, "2026-11": -5.0},
            "estimated_previous_month_export_credit": 5.0,
            "estimated_previous_month_result": -122.64,
        }
    )

    assert attrs["actual_export_credit"] == 5.0
    assert attrs["status"] == "Validated"

    differs = _billing_validation_attrs(
        {**NOVEMBER_BILLED, "account_surplus_by_period": {"2026-11": -5.0}}
    )
    assert differs["diff_export_credit"] == -5.0
    assert differs["status"] == "Difference detected"


def test_without_surplus_credits_per_month_nothing_is_compared() -> None:
    data = {k: v for k, v in NOVEMBER_BILLED.items() if k != "account_surplus_by_period"}
    attrs = _billing_validation_attrs(data)

    assert attrs["validation_ready"] is False
    assert attrs["actual_export_credit"] is None
    assert attrs["actual_export_credit_period"] is None
    assert attrs["max_abs_diff"] is None


def test_customer_without_solar_is_validated() -> None:
    attrs = _billing_validation_attrs(
        {
            **NOVEMBER_BILLED,
            "last_surplus_amount": 0.0,
            "last_surplus_date": None,
            "account_surplus_by_period": {},
        }
    )

    assert attrs["actual_export_credit"] == 0.0
    assert attrs["status"] == "Validated"


def test_december_bill_is_compared_in_january() -> None:
    attrs = _billing_validation_attrs(
        {
            **NOVEMBER_BILLED,
            "previous_month_period": "2026-12",
            "account_last_billed_period": "2026-12",
            "account_surplus_by_period": {"2026-10": -23.25, "2026-12": -1.0},
            "estimated_previous_month_export_credit": 1.0,
            "estimated_previous_month_result": -126.64,
        }
    )

    assert attrs["actual_export_credit"] == 1.0
    assert attrs["actual_export_credit_period"] == "2026-12"
    assert attrs["status"] == "Validated"


def test_net_bills_are_compared_as_before() -> None:
    attrs = _billing_validation_attrs(
        {
            "account_bill_is_net": True,
            "previous_month_period": "2026-11",
            "previous_month_is_billed": True,
            "last_bill_amount": 52.27,
            "estimated_previous_month_bill_total": 52.33,
            "estimated_previous_month_export_credit": 0.0,
            "estimated_previous_month_result": -52.33,
        }
    )

    assert attrs["actual_export_credit"] is None
    assert attrs["actual_export_credit_period"] is None
    assert attrs["diff_net_result"] == -0.06
    assert attrs["status"] == "Validated"


def test_financial_breakdown_lists_the_supply_fee() -> None:
    attrs = _financial_breakdown_attrs({"estimated_supply_fee_this_month": 0.98})

    assert attrs["supply_fee"] == 0.98
