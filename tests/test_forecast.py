from __future__ import annotations

from datetime import date

import pytest

from custom_components.hep_metering.api import add_months
from custom_components.hep_metering.calculations import (
    calculate_month_result,
    calculate_prepayment_forecast,
)

# Synthetic monthly import/export (kWh) for a solar household, Dec 2025 - Oct 2026.
# Export is all VT, so March still has a net cost: NT import is billed per tariff.
LAST_YEAR = {
    "2025-12": (1100, 60),
    "2026-01": (1150, 90),
    "2026-02": (900, 250),
    "2026-03": (650, 700),
    "2026-04": (400, 1300),
    "2026-05": (300, 1800),
    "2026-06": (290, 2000),
    "2026-07": (300, 1900),
    "2026-08": (320, 1700),
    "2026-09": (380, 1100),
    "2026-10": (600, 500),
}


def _history(rows: dict[str, tuple[float, float]]) -> dict[str, dict[str, float]]:
    return {
        period: {
            "import_vt_kwh": imp * 0.55,
            "import_nt_kwh": imp * 0.45,
            "export_vt_kwh": exp,
            "export_nt_kwh": 0.0,
            "records": 2900,
        }
        for period, (imp, exp) in rows.items()
    }


def _november_data(balance: float) -> dict[str, float | int | bool]:
    return {
        "balance": balance,
        "previous_month_is_billed": True,
        "current_month_days_with_data": 29,
        "import_month_vt_kwh": 512.101,
        "import_month_nt_kwh": 435.19,
        "export_month_vt_kwh": 145.15,
        "export_month_nt_kwh": 0.0,
    }


def test_add_months_crosses_year_boundary() -> None:
    assert add_months(date(2026, 11, 30), 2) == date(2027, 1, 1)
    assert add_months(date(2026, 1, 15), -1) == date(2025, 12, 1)
    assert add_months(date(2026, 11, 1), -12) == date(2025, 11, 1)


def test_forecast_finds_spring_and_reports_sufficient_prepayment() -> None:
    result = calculate_prepayment_forecast(
        _november_data(balance=561.24),
        _history(LAST_YEAR),
        today=date(2026, 11, 30),
    )

    months = result["forecast_months"]
    assert [m["period"] for m in months[:5]] == [
        "2026-11",
        "2026-12",
        "2027-01",
        "2027-02",
        "2027-03",
    ]
    assert months[0]["source"] == "current_extrapolated"
    assert all(m["source"] == "last_year" for m in months[1:12])
    # 2027-11 reuses the running month, extrapolated to a full month.
    assert months[12]["source"] == "current_extrapolated"
    assert months[12]["month_result"] == months[0]["month_result"]

    # Current month is extrapolated from 29 to 30 days.
    expected_current = calculate_month_result(
        import_vt_kwh=512.101 * 30 / 29,
        import_nt_kwh=435.19 * 30 / 29,
        export_vt_kwh=145.15 * 30 / 29,
        export_nt_kwh=0.0,
    )["month_result"]
    assert result["forecast_current_month_result"] == pytest.approx(expected_current)
    assert result["forecast_balance_end_of_month"] == pytest.approx(
        561.24 + expected_current, abs=0.01
    )

    assert result["forecast_lowest_balance_period"] == "2027-03"
    assert result["forecast_spring_period"] == "2027-04"
    assert result["forecast_balance_at_spring"] == result["forecast_lowest_balance"]
    assert result["forecast_balance_at_spring"] > 0
    assert result["forecast_status"] == "ok"
    assert result["forecast_prepayment_sufficient"] is True
    assert result["forecast_shortfall"] == 0
    assert result["forecast_depletes_within_horizon"] is False
    assert result["forecast_runway_months"] == 12
    assert result["forecast_history_months_used"] == 11


def test_forecast_reports_depletion_and_shortfall() -> None:
    result = calculate_prepayment_forecast(
        _november_data(balance=400.0),
        _history(LAST_YEAR),
        today=date(2026, 11, 30),
    )

    assert result["forecast_prepayment_sufficient"] is False
    assert result["forecast_lowest_balance_period"] == "2027-03"
    assert result["forecast_shortfall"] == pytest.approx(
        -result["forecast_lowest_balance"]
    )
    assert result["forecast_depletes_within_horizon"] is True
    # The balance goes below zero during January 2027.
    assert result["forecast_depletion_date"].startswith("2027-01")
    assert 1 < result["forecast_runway_months"] < 2


def test_forecast_adds_unbilled_previous_month() -> None:
    data = _november_data(balance=561.24)
    data.update(
        {
            "previous_month_is_billed": False,
            "previous_import_month_vt_kwh": 300.0,
            "previous_import_month_nt_kwh": 250.0,
            "previous_export_month_vt_kwh": 400.0,
            "previous_export_month_nt_kwh": 0.0,
        }
    )
    billed = calculate_prepayment_forecast(
        _november_data(balance=561.24), {}, today=date(2026, 11, 30)
    )
    unbilled = calculate_prepayment_forecast(data, {}, today=date(2026, 11, 30))

    previous_result = calculate_month_result(300.0, 250.0, 400.0, 0.0)["month_result"]
    assert unbilled["forecast_balance_end_of_month"] == pytest.approx(
        billed["forecast_balance_end_of_month"] + previous_result, abs=0.01
    )


def test_forecast_without_history_is_unknown() -> None:
    result = calculate_prepayment_forecast(
        _november_data(balance=561.24), {}, today=date(2026, 11, 30)
    )

    assert [m["period"] for m in result["forecast_months"]] == ["2026-11"]
    assert result["forecast_status"] == "insufficient_history"
    assert result["forecast_history_months_used"] == 0
    assert result["forecast_spring_period"] is None
    assert result["forecast_balance_at_spring"] is None
    assert result["forecast_prepayment_sufficient"] is None
    assert result["forecast_shortfall"] is None
    assert result["forecast_runway_months"] is None
    assert result["forecast_depletes_within_horizon"] is False


def test_forecast_stops_at_first_month_without_history() -> None:
    history = _history(LAST_YEAR)
    history["2026-02"]["records"] = 0

    result = calculate_prepayment_forecast(
        _november_data(balance=561.24), history, today=date(2026, 11, 30)
    )

    # Dec and Jan are known; Feb 2027 has no last-year data, so the forecast
    # ends while the balance is still falling.
    assert [m["period"] for m in result["forecast_months"]] == [
        "2026-11",
        "2026-12",
        "2027-01",
    ]
    assert result["forecast_status"] == "insufficient_history"
    assert result["forecast_prepayment_sufficient"] is None
    assert result["forecast_runway_months"] is None


def test_forecast_with_partial_history_still_detects_shortfall() -> None:
    history = _history(LAST_YEAR)
    history["2026-02"]["records"] = 0

    result = calculate_prepayment_forecast(
        _november_data(balance=200.0), history, today=date(2026, 11, 30)
    )

    assert result["forecast_status"] == "partial_history"
    assert result["forecast_prepayment_sufficient"] is False
    assert result["forecast_depletes_within_horizon"] is True
    assert result["forecast_shortfall"] > 0


def test_partial_history_without_depletion_reports_forecast_length_as_runway() -> None:
    history = _history(LAST_YEAR)
    history["2026-08"]["records"] = 0

    result = calculate_prepayment_forecast(
        _november_data(balance=1000.0), history, today=date(2026, 11, 30)
    )

    # Dec 2026 - Jul 2027 are known: the forecast reaches spring but not the
    # full 12 months, and the balance never drops below zero within it.
    assert result["forecast_status"] == "partial_history"
    assert result["forecast_prepayment_sufficient"] is True
    assert result["forecast_depletes_within_horizon"] is False
    assert result["forecast_runway_months"] == 8


def test_forecast_on_first_day_of_month_uses_last_year_for_current_month() -> None:
    data = _november_data(balance=561.24)
    data["current_month_days_with_data"] = 0
    history = _history(LAST_YEAR)
    history["2025-11"] = history["2025-12"]

    result = calculate_prepayment_forecast(data, history, today=date(2026, 11, 1))

    assert result["forecast_months"][0]["source"] == "last_year"


def test_forecast_without_account_data_reports_status() -> None:
    data = _november_data(balance=0.0)
    del data["balance"]

    result = calculate_prepayment_forecast(
        data, _history(LAST_YEAR), today=date(2026, 11, 30)
    )

    assert result["forecast_status"] == "no_account_data"


def test_planned_payment_is_added_from_next_month() -> None:
    base = calculate_prepayment_forecast(
        _november_data(balance=400.0), _history(LAST_YEAR), today=date(2026, 11, 30)
    )
    paid = calculate_prepayment_forecast(
        _november_data(balance=400.0),
        _history(LAST_YEAR),
        today=date(2026, 11, 30),
        planned_monthly_payment=50.0,
    )

    assert paid["forecast_planned_monthly_payment"] == 50.0
    assert paid["forecast_months"][0]["payment"] == 0
    assert paid["forecast_months"][0]["balance"] == base["forecast_months"][0]["balance"]
    # Three payments by the end of February 2027.
    assert paid["forecast_months"][3]["balance"] == pytest.approx(
        base["forecast_months"][3]["balance"] + 150.0, abs=0.01
    )
    # A payment never moves spring.
    assert paid["forecast_spring_period"] == base["forecast_spring_period"] == "2027-04"


def test_required_monthly_payment_lasts_until_spring() -> None:
    base = calculate_prepayment_forecast(
        _november_data(balance=400.0), _history(LAST_YEAR), today=date(2026, 11, 30)
    )
    required = base["forecast_required_monthly_payment"]

    assert base["forecast_prepayment_sufficient"] is False
    assert required > 0

    paid = calculate_prepayment_forecast(
        _november_data(balance=400.0),
        _history(LAST_YEAR),
        today=date(2026, 11, 30),
        planned_monthly_payment=required,
    )
    # With the required payment the balance stays >= 0 until spring ...
    months = paid["forecast_months"]
    spring_index = [m["period"] for m in months].index("2027-04")
    assert min(m["balance"] for m in months[:spring_index]) >= 0
    assert paid["forecast_balance_at_spring"] >= 0
    # ... and one cent less is not enough.
    short = calculate_prepayment_forecast(
        _november_data(balance=400.0),
        _history(LAST_YEAR),
        today=date(2026, 11, 30),
        planned_monthly_payment=required - 0.02,
    )
    assert short["forecast_balance_at_spring"] < 0 or min(
        m["balance"] for m in short["forecast_months"][:spring_index]
    ) < 0


def test_no_payment_required_when_prepayment_lasts() -> None:
    result = calculate_prepayment_forecast(
        _november_data(balance=561.24), _history(LAST_YEAR), today=date(2026, 11, 30)
    )

    assert result["forecast_prepayment_sufficient"] is True
    assert result["forecast_required_monthly_payment"] == 0
    assert result["forecast_required_one_time_payment"] == 0


def test_required_one_time_payment_lasts_until_spring() -> None:
    base = calculate_prepayment_forecast(
        _november_data(balance=400.0), _history(LAST_YEAR), today=date(2026, 11, 30)
    )
    required = base["forecast_required_one_time_payment"]

    assert required > 0
    assert required == pytest.approx(-base["forecast_lowest_balance"], abs=0.01)

    def _lowest_before_spring(balance: float) -> float:
        result = calculate_prepayment_forecast(
            _november_data(balance=balance), _history(LAST_YEAR), today=date(2026, 11, 30)
        )
        months = result["forecast_months"]
        spring_index = [m["period"] for m in months].index(result["forecast_spring_period"])
        return min(m["balance"] for m in months[:spring_index])

    # Paid once now, the payment keeps the balance >= 0 until spring;
    # two cents less is not enough.
    assert _lowest_before_spring(400.0 + required) >= 0
    assert _lowest_before_spring(400.0 + required - 0.02) < 0


def test_planned_payments_reduce_the_one_time_payment() -> None:
    base = calculate_prepayment_forecast(
        _november_data(balance=400.0), _history(LAST_YEAR), today=date(2026, 11, 30)
    )
    paid = calculate_prepayment_forecast(
        _november_data(balance=400.0),
        _history(LAST_YEAR),
        today=date(2026, 11, 30),
        planned_monthly_payment=base["forecast_required_monthly_payment"],
    )

    assert paid["forecast_required_one_time_payment"] == 0


def test_current_month_is_extrapolated_from_the_readings_it_covers() -> None:
    # 10 days of import readings, 9.5 days of export readings (the last day
    # only partly published) in a 30-day month.
    data = {
        "balance": 100.0,
        "previous_month_is_billed": True,
        "current_month_days_with_data": 9,
        "import_month_days_covered": 10.0,
        "export_month_days_covered": 9.5,
        "import_month_vt_kwh": 100.0,
        "import_month_nt_kwh": 50.0,
        "export_month_vt_kwh": 95.0,
        "export_month_nt_kwh": 0.0,
    }

    result = calculate_prepayment_forecast(data, {}, today=date(2026, 11, 11))
    current = result["forecast_months"][0]

    assert current["source"] == "current_extrapolated"
    assert current["import_kwh"] == 450.0
    assert current["export_kwh"] == 300.0
