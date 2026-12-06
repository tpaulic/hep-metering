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
        )
    )

    assert attrs["validation_ready"] is True
    assert attrs["actual_bill_total"] == 25.43
    assert attrs["actual_export_credit"] == 46.65
    assert attrs["diff_bill_total"] == -0.03
    assert attrs["status"] == "Validated"


def test_financial_breakdown_lists_the_supply_fee() -> None:
    attrs = _financial_breakdown_attrs({"estimated_supply_fee_this_month": 0.98})

    assert attrs["supply_fee"] == 0.98
