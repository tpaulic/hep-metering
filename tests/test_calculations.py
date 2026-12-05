from __future__ import annotations

import json
from pathlib import Path

import pytest

from custom_components.hep_metering.calculations import (
    calculate_financial_projection,
    calculate_month_result,
)


FIXTURES = Path(__file__).parent / "fixtures"


def load_fixture(name: str) -> dict:
    return json.loads((FIXTURES / name).read_text(encoding="utf-8"))


def test_calculate_month_result_for_hep_bill_2026_06_current_model() -> None:
    """Lock the current financial calculation model for the 06/2026 HEP bill.

    The fixture also stores the actual HEP bill values for comparison, but this
    test intentionally validates the current model output. Once the model is
    tuned to match HEP line-by-line, update expected_model accordingly.
    """

    fixture = load_fixture("bill_2026_06.json")
    result = calculate_month_result(**fixture["input"])

    for key, expected in fixture["expected_model"].items():
        assert result[key] == pytest.approx(expected, abs=0.01)


def test_hep_bill_2026_06_actual_difference_is_known() -> None:
    """Document the current known difference between model and actual HEP bill."""

    fixture = load_fixture("bill_2026_06.json")
    model = fixture["expected_model"]
    actual = fixture["actual_hep_bill"]

    assert model["estimated_bill_total"] - actual["bill_total"] == pytest.approx(1.56, abs=0.01)
    assert model["export_credit"] - actual["export_credit"] == pytest.approx(1.20, abs=0.01)
    assert model["month_result"] - actual["net_result"] == pytest.approx(-0.36, abs=0.01)


def test_calculate_financial_projection_after_2026_06_bill_is_received() -> None:
    """When 06/2026 is billed, projection uses current balance + current month only."""

    fixture = load_fixture("projection_2026_07.json")
    result = calculate_financial_projection(fixture["data"])

    for key, expected in fixture["expected_model"].items():
        assert result[key] == pytest.approx(expected, abs=0.01)


def test_energy_sensors_use_a_state_class_home_assistant_accepts() -> None:
    from homeassistant.components.sensor import SensorDeviceClass, SensorStateClass

    from custom_components.hep_metering.sensor import SENSORS

    for description in SENSORS:
        if description.device_class == SensorDeviceClass.ENERGY:
            assert description.state_class in (
                SensorStateClass.TOTAL,
                SensorStateClass.TOTAL_INCREASING,
            ), description.key
