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

    # Every supply line, the monthly supply fee included, adds up to the total.
    assert (
        result["estimated_supply_energy_cost_this_month"]
        + result["estimated_renewable_fee_this_month"]
        + result["estimated_solidarity_fee_this_month"]
        - result["estimated_solidarity_discount_this_month"]
        + result["estimated_supply_fee_this_month"]
    ) == pytest.approx(result["estimated_supply_total_this_month"], abs=0.02)


def test_energy_sensors_use_a_state_class_home_assistant_accepts() -> None:
    from homeassistant.components.sensor import SensorDeviceClass, SensorStateClass

    from custom_components.hep_metering.sensor import SENSORS

    for description in SENSORS:
        if description.device_class == SensorDeviceClass.ENERGY:
            assert description.state_class in (
                SensorStateClass.TOTAL,
                SensorStateClass.TOTAL_INCREASING,
            ), description.key


def test_large_attributes_are_kept_out_of_history() -> None:
    from homeassistant.const import MATCH_ALL

    from custom_components.hep_metering.binary_sensor import (
        HepPrepaymentSufficientBinarySensor,
    )
    from custom_components.hep_metering.sensor import _SENSOR_CLASSES, SENSORS

    for description in SENSORS:
        if description.key.startswith("forecast_"):
            unrecorded = _SENSOR_CLASSES[description.key]._unrecorded_attributes
            assert "months" in unrecorded, description.key
    for key in ("debug", "financial_debug"):
        assert MATCH_ALL in _SENSOR_CLASSES[key]._unrecorded_attributes
    assert "months" in HepPrepaymentSufficientBinarySensor._unrecorded_attributes


def test_last_surplus_is_unknown_without_account_data() -> None:
    from custom_components.hep_metering.sensor import SENSORS

    surplus = next(d for d in SENSORS if d.key == "last_surplus_amount")
    assert surplus.value_fn({}) is None
    assert surplus.value_fn({"last_surplus_amount": -23.25}) == 23.25
    assert surplus.value_fn({"last_surplus_amount": 0.0}) == 0.0


def test_every_entity_has_a_translated_name_and_a_stable_entity_id() -> None:
    import json
    from pathlib import Path

    from custom_components.hep_metering.binary_sensor import (
        HepAccountPortalBinarySensor,
        HepPrepaymentSufficientBinarySensor,
    )
    from custom_components.hep_metering.entity import HepEntity
    from custom_components.hep_metering.sensor import SENSORS

    assert HepEntity.__new__(HepEntity).has_entity_name is True
    translations = Path("custom_components/hep_metering/translations")
    for lang in ("en", "hr"):
        entity = json.loads((translations / f"{lang}.json").read_text())["entity"]
        for description in SENSORS:
            assert entity["sensor"][description.translation_key]["name"], (
                lang,
                description.key,
            )
        for cls in (HepPrepaymentSufficientBinarySensor, HepAccountPortalBinarySensor):
            key = cls.__new__(cls).translation_key
            assert entity["binary_sensor"][key]["name"]

    # Entity IDs from before the names were translated.
    object_ids = {d.key: d.object_id for d in SENSORS}
    assert object_ids["import_this_month"] == "hep_import_this_month"
    assert object_ids["last_surplus_amount"] == "hep_last_surplus_credit"
    assert object_ids["forecast_prepayment_runway"] == "hep_prepayment_runway"
    assert len(set(object_ids.values())) == len(object_ids)


def test_device_name_has_no_trailing_space_from_the_hep_address() -> None:
    from types import SimpleNamespace

    from custom_components.hep_metering.const import CONF_OMM, CONF_OMM_ADDRESS
    from custom_components.hep_metering.entity import HepEntity

    def _name(address):
        entity = HepEntity.__new__(HepEntity)
        entity.coordinator = SimpleNamespace(
            entry_data={CONF_OMM: "0123456789", CONF_OMM_ADDRESS: address}
        )
        return entity.device_info["name"]

    assert _name("10410 BUŠEVEC, STARA ULICA 11 ") == (
        "HEP Metering - 10410 BUŠEVEC, STARA ULICA 11"
    )
    assert _name("   ") == "HEP Metering - 0123456789"
    assert _name(None) == "HEP Metering - 0123456789"
