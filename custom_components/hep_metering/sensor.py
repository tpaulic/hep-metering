from __future__ import annotations

from dataclasses import dataclass
from typing import Any, Callable

from homeassistant.components.sensor import (
    SensorDeviceClass,
    SensorEntity,
    SensorEntityDescription,
    SensorStateClass,
)
from homeassistant.config_entries import ConfigEntry
from homeassistant.const import MATCH_ALL, UnitOfEnergy
from homeassistant.core import HomeAssistant
from homeassistant.helpers.entity import EntityCategory
from homeassistant.helpers.entity_platform import AddEntitiesCallback

from .const import DOMAIN
from .coordinator import HepDataCoordinator
from .entity import HepEntity, forecast_value, prepayment_forecast_attrs


@dataclass(frozen=True, kw_only=True)
class HepSensorEntityDescription(SensorEntityDescription):
    # Entity ID (without "sensor.") used since before entity names were
    # translated; kept so new installs get the IDs the docs use.
    object_id: str
    value_fn: Callable[[dict[str, Any]], Any]
    attr_fn: Callable[[dict[str, Any]], dict[str, Any]] | None = None


def _last_complete_day_attrs(d: dict[str, Any]) -> dict[str, Any]:
    return {
        "date": d.get("date"),

        "import_kwh": d.get("import_kwh"),
        "export_kwh": d.get("export_kwh"),
        "net_kwh": d.get("net_kwh"),

        "import_vt_kwh": d.get("import_vt_kwh"),
        "import_nt_kwh": d.get("import_nt_kwh"),
        "export_vt_kwh": d.get("export_vt_kwh"),
        "export_nt_kwh": d.get("export_nt_kwh"),

        "import_month_kwh": d.get("import_month_kwh"),
        "export_month_kwh": d.get("export_month_kwh"),
        "net_month_kwh": d.get("net_month_kwh"),

        "import_month_vt_kwh": d.get("import_month_vt_kwh"),
        "import_month_nt_kwh": d.get("import_month_nt_kwh"),
        "export_month_vt_kwh": d.get("export_month_vt_kwh"),
        "export_month_nt_kwh": d.get("export_month_nt_kwh"),

        "import_monthly_average": d.get("import_monthly_average"),
        "export_monthly_average": d.get("export_monthly_average"),

        "import_records": d.get("import_records"),
        "export_records": d.get("export_records"),
        "import_nonzero_records": d.get("import_nonzero_records"),
        "export_nonzero_records": d.get("export_nonzero_records"),

        "import_month_records": d.get("import_month_records"),
        "export_month_records": d.get("export_month_records"),
        "import_month_nonzero_records": d.get("import_month_nonzero_records"),
        "export_month_nonzero_records": d.get("export_month_nonzero_records"),

        "complete_day": d.get("complete_day"),
        "last_update": d.get("last_update"),
    }


def _account_attrs(d: dict[str, Any]) -> dict[str, Any]:
    return {
        "account_provider": d.get("account_provider"),
        "tariff_model": d.get("account_tariff_model"),
        "tariff_name": d.get("tariff_name"),
        "tariff_source": d.get("tariff_source"),
        "tariff_prices_as_of": d.get("tariff_prices_as_of"),
        "label": d.get("label"),
        "is_credit": d.get("is_credit"),
        "customer_id": d.get("customer_id"),
        "last_bill_amount": d.get("last_bill_amount"),
        "last_bill_date": d.get("last_bill_date"),
        "last_bill_due": d.get("last_bill_due"),
        "last_bill_status": d.get("last_bill_status"),
        "last_surplus_amount": d.get("last_surplus_amount"),
        "last_surplus_date": d.get("last_surplus_date"),
        "last_payment_amount": d.get("last_payment_amount"),
        "last_payment_date": d.get("last_payment_date"),
        "account_last_update": d.get("account_last_update"),
        "recent_transactions": d.get("account_recent_transactions"),
    }


def _billing_status_attrs(d: dict[str, Any]) -> dict[str, Any]:
    previous_month_period = d.get("previous_month_period")
    previous_month_billed = d.get("previous_month_is_billed")

    waiting_for_bill = (
        not bool(previous_month_billed)
        if previous_month_period is not None
        else None
    )

    if previous_month_period is None:
        status_detail = "No previous month available"
        suggested_icon = "mdi:file-hidden"
    elif previous_month_billed:
        status_detail = f"HEP bill received ({previous_month_period})"
        suggested_icon = "mdi:file-check"
    else:
        status_detail = f"Waiting for HEP bill ({previous_month_period})"
        suggested_icon = "mdi:file-clock"

    return {
        "status_detail": status_detail,
        "suggested_icon": suggested_icon,
        "waiting_for_bill": waiting_for_bill,
        "previous_month_billed": previous_month_billed,
        "previous_month_period": previous_month_period,
        "expected_next_bill_for": previous_month_period,
        "last_billed_period": d.get("account_last_billed_period"),
        "estimated_previous_month_result": d.get("estimated_previous_month_result"),
        "unbilled_previous_month_result": d.get("unbilled_previous_month_result"),
        "projected_account_balance": d.get("projected_account_balance"),
        "projection_base_balance": d.get("projection_base_balance"),
        "last_bill_date": d.get("last_bill_date"),
        "last_bill_amount": d.get("last_bill_amount"),
        "last_bill_due": d.get("last_bill_due"),
        "last_bill_status": d.get("last_bill_status"),
        "last_surplus_date": d.get("last_surplus_date"),
        "last_surplus_amount": d.get("last_surplus_amount"),
        "account_last_update": d.get("account_last_update"),
        "last_update": d.get("last_update"),
    }


def _billing_status_state(d: dict[str, Any]) -> str:
    previous_month_period = d.get("previous_month_period")
    previous_month_billed = d.get("previous_month_is_billed")

    if previous_month_period is None:
        return "No previous month"

    if previous_month_billed:
        return f"Received ({previous_month_period})"

    return f"Waiting ({previous_month_period})"


def _billing_status_icon(d: dict[str, Any]) -> str:
    previous_month_period = d.get("previous_month_period")
    previous_month_billed = d.get("previous_month_is_billed")

    if previous_month_period is None:
        return "mdi:file-hidden"

    if previous_month_billed:
        return "mdi:file-check"

    return "mdi:file-clock"


def _billing_validation_attrs(d: dict[str, Any]) -> dict[str, Any]:
    if d.get("account_bill_is_net"):
        # HEP Elektra lists each bill as one net amount (bill minus surplus),
        # so only the net result can be compared.
        actual_bill_total = None
        actual_export_credit = None
        last_bill = d.get("last_bill_amount")
        actual_net_result = -float(last_bill) if last_bill is not None else None
        actual_export_credit_period = None
    else:
        # The surplus credit of the compared month, not the latest one: a
        # month without surplus has no credit row, and the latest is then
        # for an earlier month. Without the per-month credits nothing is
        # compared.
        actual_bill_total = d.get("last_bill_amount")
        surplus_by_period = d.get("account_surplus_by_period")
        actual_export_credit_period = d.get("previous_month_period")
        if surplus_by_period is None or actual_export_credit_period is None:
            actual_export_credit = None
            actual_net_result = None
        else:
            actual_export_credit = abs(
                float(surplus_by_period.get(actual_export_credit_period, 0.0))
            )
            actual_net_result = actual_export_credit - float(actual_bill_total or 0)

    estimated_bill_total = d.get("estimated_previous_month_bill_total")
    estimated_export_credit = d.get("estimated_previous_month_export_credit")
    estimated_net_result = d.get("estimated_previous_month_result")

    def _diff(estimated: Any, actual: Any) -> float | None:
        if estimated is None or actual is None:
            return None
        return round(float(estimated) - float(actual), 2)

    diff_bill_total = _diff(estimated_bill_total, actual_bill_total)
    diff_export_credit = _diff(estimated_export_credit, actual_export_credit)
    diff_net_result = _diff(estimated_net_result, actual_net_result)

    comparable = [
        diff for diff in (diff_bill_total, diff_export_credit, diff_net_result)
        if diff is not None
    ]
    max_abs_diff = max((abs(diff) for diff in comparable), default=None)

    if d.get("account_bill_is_net"):
        validation_ready = (
            d.get("previous_month_is_billed") is True
            and actual_net_result is not None
            and estimated_net_result is not None
        )
    else:
        validation_ready = (
            d.get("previous_month_is_billed") is True
            and actual_bill_total is not None
            and actual_export_credit is not None
            and estimated_bill_total is not None
            and estimated_export_credit is not None
            and estimated_net_result is not None
        )

    if not validation_ready:
        # The last bill is for an earlier month than the estimate, so
        # comparing them would show a difference that is not one.
        actual_bill_total = actual_export_credit = actual_net_result = None
        actual_export_credit_period = None
        diff_bill_total = diff_export_credit = diff_net_result = None
        max_abs_diff = None
        status = "Waiting for HEP bill"
    elif max_abs_diff is not None and max_abs_diff <= 0.10:
        status = "Validated"
    elif max_abs_diff is not None and max_abs_diff <= 1.00:
        status = "Minor difference"
    else:
        status = "Difference detected"

    return {
        "status": status,
        "validation_ready": validation_ready,
        "period": d.get("previous_month_period"),
        "last_billed_period": d.get("account_last_billed_period"),

        "actual_bill_total": round(float(actual_bill_total), 2) if actual_bill_total is not None else None,
        "actual_export_credit": round(float(actual_export_credit), 2) if actual_export_credit is not None else None,
        # The month whose surplus credit is compared (HEPI).
        "actual_export_credit_period": actual_export_credit_period,
        "actual_net_result": round(float(actual_net_result), 2) if actual_net_result is not None else None,

        "estimated_bill_total": estimated_bill_total,
        "estimated_export_credit": estimated_export_credit,
        "estimated_net_result": estimated_net_result,

        "diff_bill_total": diff_bill_total,
        "diff_export_credit": diff_export_credit,
        "diff_net_result": diff_net_result,
        "max_abs_diff": round(max_abs_diff, 2) if max_abs_diff is not None else None,

        "last_bill_amount": d.get("last_bill_amount"),
        "last_bill_date": d.get("last_bill_date"),
        "last_bill_due": d.get("last_bill_due"),
        "last_bill_status": d.get("last_bill_status"),
        "last_surplus_date": d.get("last_surplus_date"),
        "last_surplus_amount": d.get("last_surplus_amount"),
        "account_last_update": d.get("account_last_update"),
        "last_update": d.get("last_update"),
        # kWh from the meter register and the bill against the model
        # (HEPI only): shows whether a difference comes from kWh or prices.
        "kwh_check": d.get("kwh_check"),
    }


def _billing_validation_state(d: dict[str, Any]) -> str:
    attrs = _billing_validation_attrs(d)

    if not attrs["validation_ready"]:
        return "Waiting"

    return attrs["status"]


def _financial_breakdown_attrs(d: dict[str, Any]) -> dict[str, Any]:
    return {
        "period": d.get("date"),
        "last_update": d.get("last_update"),

        "billed_import_vt_kwh": d.get("billed_import_vt_kwh_this_month"),
        "billed_import_nt_kwh": d.get("billed_import_nt_kwh_this_month"),
        "billed_import_total_kwh": d.get("billed_import_total_kwh_this_month"),

        "surplus_export_vt_kwh": d.get("surplus_export_vt_kwh_this_month"),
        "surplus_export_nt_kwh": d.get("surplus_export_nt_kwh_this_month"),
        "surplus_export_total_kwh": d.get("surplus_export_total_kwh_this_month"),

        "supply_energy_cost": d.get("estimated_supply_energy_cost_this_month"),
        "renewable_fee": d.get("estimated_renewable_fee_this_month"),
        "solidarity_fee": d.get("estimated_solidarity_fee_this_month"),
        "solidarity_discount": d.get("estimated_solidarity_discount_this_month"),
        "supply_fee": d.get("estimated_supply_fee_this_month"),
        "supply_total": d.get("estimated_supply_total_this_month"),

        "distribution_cost": d.get("estimated_distribution_cost_this_month"),
        "transmission_cost": d.get("estimated_transmission_cost_this_month"),
        "metering_fee": d.get("estimated_metering_fee_this_month"),
        "network_total": d.get("estimated_network_total_this_month"),

        "vat": d.get("estimated_vat_this_month"),
        "bill_total": d.get("estimated_bill_total_this_month"),
        "export_credit": d.get("estimated_export_credit_this_month"),
        "month_result": d.get("estimated_month_result"),
    }


def _bill_preview_attrs(d: dict[str, Any]) -> dict[str, Any]:
    return {
        "previous": d.get("bill_previous"),
        "current": d.get("bill_current"),
        "balance": d.get("balance"),
        "balance_label": d.get("label"),
        "last_payment_amount": d.get("last_payment_amount"),
        "last_payment_date": d.get("last_payment_date"),
        "last_bill_amount": d.get("last_bill_amount"),
        "last_bill_date": d.get("last_bill_date"),
        "last_billed_period": d.get("account_last_billed_period"),
        "tariff_source": d.get("tariff_source"),
        "tariff_prices_as_of": d.get("tariff_prices_as_of"),
        "last_update": d.get("last_update"),
    }


def _financial_breakdown_state(d: dict[str, Any]) -> Any:
    return d.get("estimated_bill_total_this_month")


SENSORS: tuple[HepSensorEntityDescription, ...] = (

    HepSensorEntityDescription(
        key="financial_debug",
        translation_key="financial_debug",
        object_id="hep_financial_debug",
        icon="mdi:calculator-variant",
        entity_category=EntityCategory.DIAGNOSTIC,
        value_fn=lambda d: d.get("projected_account_balance"),
        attr_fn=lambda d: {
            "formula": (
                f"{d.get('projection_base_balance')} + {d.get('unbilled_previous_month_result',0)} + {d.get('estimated_month_result',0)} = {d.get('projected_account_balance')}"
                if d.get("projected_account_balance") is not None
                else None
            ),
            "tariff_name": d.get("tariff_name"),
            "tariff_source": d.get("tariff_source"),
            "tariff_prices_as_of": d.get("tariff_prices_as_of"),
            "projection_base_balance": d.get("projection_base_balance"),
            "current_balance": d.get("balance"),
            "last_billed_period": d.get("account_last_billed_period"),
            "previous_month_period": d.get("previous_month_period"),
            "previous_month_billed": d.get("previous_month_is_billed"),
            "previous_month_result": d.get("estimated_previous_month_result"),
            "unbilled_previous_month_result": d.get("unbilled_previous_month_result"),
            "current_month_result": d.get("estimated_month_result"),
            "projected_account_balance": d.get("projected_account_balance"),
            "estimated_import_cost_this_month": d.get("estimated_import_cost_this_month"),
            "estimated_export_credit_this_month": d.get("estimated_export_credit_this_month"),
            "estimated_fixed_fees_this_month": d.get("estimated_fixed_fees_this_month"),
            "estimated_bill_total_this_month": d.get("estimated_bill_total_this_month"),
            "estimated_supply_total_this_month": d.get("estimated_supply_total_this_month"),
            "estimated_network_total_this_month": d.get("estimated_network_total_this_month"),
            "estimated_vat_this_month": d.get("estimated_vat_this_month"),
            "estimated_supply_energy_cost_this_month": d.get("estimated_supply_energy_cost_this_month"),
            "estimated_distribution_cost_this_month": d.get("estimated_distribution_cost_this_month"),
            "estimated_transmission_cost_this_month": d.get("estimated_transmission_cost_this_month"),
            "estimated_metering_fee_this_month": d.get("estimated_metering_fee_this_month"),
            "estimated_renewable_fee_this_month": d.get("estimated_renewable_fee_this_month"),
            "estimated_solidarity_fee_this_month": d.get("estimated_solidarity_fee_this_month"),
            "estimated_solidarity_discount_this_month": d.get("estimated_solidarity_discount_this_month"),
            "billed_import_total_kwh_this_month": d.get("billed_import_total_kwh_this_month"),
            "surplus_export_total_kwh_this_month": d.get("surplus_export_total_kwh_this_month"),
        },
    ),
    HepSensorEntityDescription(
        key="billing_validation",
        translation_key="billing_validation",
        object_id="hep_billing_validation",
        icon="mdi:check-decagram",
        entity_category=EntityCategory.DIAGNOSTIC,
        value_fn=_billing_validation_state,
        attr_fn=_billing_validation_attrs,
    ),
    HepSensorEntityDescription(
        key="billing_status",
        translation_key="billing_status",
        object_id="hep_billing_status",
        icon="mdi:file-clock",
        entity_category=EntityCategory.DIAGNOSTIC,
        value_fn=_billing_status_state,
        attr_fn=_billing_status_attrs,
    ),
    HepSensorEntityDescription(
        key="debug",
        translation_key="debug",
        object_id="hep_debug",
        icon="mdi:bug-check",
        entity_category=EntityCategory.DIAGNOSTIC,
        value_fn=lambda d: d.get("last_update"),
        attr_fn=lambda d: dict(sorted(d.items())),
    ),
    HepSensorEntityDescription(
        key="last_complete_day",
        translation_key="last_complete_day",
        object_id="hep_last_complete_day",
        icon="mdi:calendar-check",
        value_fn=lambda d: d.get("date"),
        attr_fn=_last_complete_day_attrs,
    ),
    HepSensorEntityDescription(
        key="data_date",
        translation_key="data_date",
        object_id="hep_data_date",
        icon="mdi:calendar-check",
        entity_category=EntityCategory.DIAGNOSTIC,
        value_fn=lambda d: d.get("date"),
    ),
    HepSensorEntityDescription(
        key="last_update",
        translation_key="last_update",
        object_id="hep_last_update",
        icon="mdi:update",
        entity_category=EntityCategory.DIAGNOSTIC,
        value_fn=lambda d: d.get("last_update"),
    ),

    # Last complete day. One day's energy, reported a day or more late: kept
    # as a measurement without the energy device class, which Home Assistant
    # only accepts for totals (and the Energy dashboard must not use these).
    HepSensorEntityDescription(
        key="import_last_complete_day",
        translation_key="import_last_complete_day",
        object_id="hep_import_last_complete_day",
        icon="mdi:transmission-tower-import",
        native_unit_of_measurement=UnitOfEnergy.KILO_WATT_HOUR,
        state_class=SensorStateClass.MEASUREMENT,
        value_fn=lambda d: d.get("import_kwh"),
    ),
    HepSensorEntityDescription(
        key="export_last_complete_day",
        translation_key="export_last_complete_day",
        object_id="hep_export_last_complete_day",
        icon="mdi:transmission-tower-export",
        native_unit_of_measurement=UnitOfEnergy.KILO_WATT_HOUR,
        state_class=SensorStateClass.MEASUREMENT,
        value_fn=lambda d: d.get("export_kwh"),
    ),
    HepSensorEntityDescription(
        key="net_last_complete_day",
        translation_key="net_last_complete_day",
        object_id="hep_net_last_complete_day",
        icon="mdi:scale-balance",
        native_unit_of_measurement=UnitOfEnergy.KILO_WATT_HOUR,
        state_class=SensorStateClass.MEASUREMENT,
        value_fn=lambda d: d.get("net_kwh"),
    ),
    HepSensorEntityDescription(
        key="import_last_complete_day_vt",
        translation_key="import_last_complete_day_vt",
        object_id="hep_import_last_complete_day_vt",
        icon="mdi:white-balance-sunny",
        native_unit_of_measurement=UnitOfEnergy.KILO_WATT_HOUR,
        state_class=SensorStateClass.MEASUREMENT,
        value_fn=lambda d: d.get("import_vt_kwh"),
    ),
    HepSensorEntityDescription(
        key="import_last_complete_day_nt",
        translation_key="import_last_complete_day_nt",
        object_id="hep_import_last_complete_day_nt",
        icon="mdi:weather-night",
        native_unit_of_measurement=UnitOfEnergy.KILO_WATT_HOUR,
        state_class=SensorStateClass.MEASUREMENT,
        value_fn=lambda d: d.get("import_nt_kwh"),
    ),
    HepSensorEntityDescription(
        key="export_last_complete_day_vt",
        translation_key="export_last_complete_day_vt",
        object_id="hep_export_last_complete_day_vt",
        icon="mdi:white-balance-sunny",
        native_unit_of_measurement=UnitOfEnergy.KILO_WATT_HOUR,
        state_class=SensorStateClass.MEASUREMENT,
        value_fn=lambda d: d.get("export_vt_kwh"),
    ),
    HepSensorEntityDescription(
        key="export_last_complete_day_nt",
        translation_key="export_last_complete_day_nt",
        object_id="hep_export_last_complete_day_nt",
        icon="mdi:weather-night",
        native_unit_of_measurement=UnitOfEnergy.KILO_WATT_HOUR,
        state_class=SensorStateClass.MEASUREMENT,
        value_fn=lambda d: d.get("export_nt_kwh"),
    ),

    # Current month
    HepSensorEntityDescription(
        key="import_this_month",
        translation_key="import_this_month",
        object_id="hep_import_this_month",
        icon="mdi:transmission-tower-import",
        native_unit_of_measurement=UnitOfEnergy.KILO_WATT_HOUR,
        device_class=SensorDeviceClass.ENERGY,
        state_class=SensorStateClass.TOTAL_INCREASING,
        value_fn=lambda d: d.get("import_month_kwh"),
    ),
    HepSensorEntityDescription(
        key="export_this_month",
        translation_key="export_this_month",
        object_id="hep_export_this_month",
        icon="mdi:transmission-tower-export",
        native_unit_of_measurement=UnitOfEnergy.KILO_WATT_HOUR,
        device_class=SensorDeviceClass.ENERGY,
        state_class=SensorStateClass.TOTAL_INCREASING,
        value_fn=lambda d: d.get("export_month_kwh"),
    ),
    HepSensorEntityDescription(
        key="net_this_month",
        translation_key="net_this_month",
        object_id="hep_net_this_month",
        icon="mdi:scale-balance",
        native_unit_of_measurement=UnitOfEnergy.KILO_WATT_HOUR,
        value_fn=lambda d: d.get("net_month_kwh"),
    ),
    HepSensorEntityDescription(
        key="import_month_vt",
        translation_key="import_month_vt",
        object_id="hep_import_month_vt",
        icon="mdi:white-balance-sunny",
        native_unit_of_measurement=UnitOfEnergy.KILO_WATT_HOUR,
        device_class=SensorDeviceClass.ENERGY,
        state_class=SensorStateClass.TOTAL_INCREASING,
        value_fn=lambda d: d.get("import_month_vt_kwh"),
    ),
    HepSensorEntityDescription(
        key="import_month_nt",
        translation_key="import_month_nt",
        object_id="hep_import_month_nt",
        icon="mdi:weather-night",
        native_unit_of_measurement=UnitOfEnergy.KILO_WATT_HOUR,
        device_class=SensorDeviceClass.ENERGY,
        state_class=SensorStateClass.TOTAL_INCREASING,
        value_fn=lambda d: d.get("import_month_nt_kwh"),
    ),
    HepSensorEntityDescription(
        key="export_month_vt",
        translation_key="export_month_vt",
        object_id="hep_export_month_vt",
        icon="mdi:white-balance-sunny",
        native_unit_of_measurement=UnitOfEnergy.KILO_WATT_HOUR,
        device_class=SensorDeviceClass.ENERGY,
        state_class=SensorStateClass.TOTAL_INCREASING,
        value_fn=lambda d: d.get("export_month_vt_kwh"),
    ),
    HepSensorEntityDescription(
        key="export_month_nt",
        translation_key="export_month_nt",
        object_id="hep_export_month_nt",
        icon="mdi:weather-night",
        native_unit_of_measurement=UnitOfEnergy.KILO_WATT_HOUR,
        device_class=SensorDeviceClass.ENERGY,
        state_class=SensorStateClass.TOTAL_INCREASING,
        value_fn=lambda d: d.get("export_month_nt_kwh"),
    ),
    HepSensorEntityDescription(
        key="import_monthly_average",
        translation_key="import_monthly_average",
        object_id="hep_import_monthly_average",
        icon="mdi:chart-line",
        native_unit_of_measurement=UnitOfEnergy.KILO_WATT_HOUR,
        value_fn=lambda d: d.get("import_monthly_average"),
    ),
    HepSensorEntityDescription(
        key="export_monthly_average",
        translation_key="export_monthly_average",
        object_id="hep_export_monthly_average",
        icon="mdi:chart-line",
        native_unit_of_measurement=UnitOfEnergy.KILO_WATT_HOUR,
        value_fn=lambda d: d.get("export_monthly_average"),
    ),

    # Account and billing
    HepSensorEntityDescription(
        key="account_balance",
        translation_key="account_balance",
        object_id="hep_account_balance",
        icon="mdi:cash",
        native_unit_of_measurement="€",
        device_class=SensorDeviceClass.MONETARY,
        value_fn=lambda d: d.get("balance"),
        attr_fn=_account_attrs,
    ),
    HepSensorEntityDescription(
        key="last_bill_amount",
        translation_key="last_bill_amount",
        object_id="hep_last_bill_amount",
        icon="mdi:receipt-text",
        native_unit_of_measurement="€",
        device_class=SensorDeviceClass.MONETARY,
        value_fn=lambda d: d.get("last_bill_amount"),
    ),
    HepSensorEntityDescription(
        key="last_surplus_amount",
        translation_key="last_surplus_amount",
        object_id="hep_last_surplus_credit",
        icon="mdi:solar-power",
        native_unit_of_measurement="€",
        device_class=SensorDeviceClass.MONETARY,
        value_fn=lambda d: (
            abs(float(d["last_surplus_amount"]))
            if d.get("last_surplus_amount") is not None
            else None
        ),
    ),
    HepSensorEntityDescription(
        key="last_payment_amount",
        translation_key="last_payment_amount",
        object_id="hep_last_payment_amount",
        icon="mdi:cash-clock",
        native_unit_of_measurement="€",
        device_class=SensorDeviceClass.MONETARY,
        value_fn=lambda d: d.get("last_payment_amount"),
    ),

    # Financial projection
    HepSensorEntityDescription(
        key="estimated_import_cost_this_month",
        translation_key="estimated_import_cost_this_month",
        object_id="hep_estimated_import_cost_this_month",
        icon="mdi:cash-minus",
        native_unit_of_measurement="€",
        device_class=SensorDeviceClass.MONETARY,
        value_fn=lambda d: d.get("estimated_import_cost_this_month"),
    ),
    HepSensorEntityDescription(
        key="estimated_export_credit_this_month",
        translation_key="estimated_export_credit_this_month",
        object_id="hep_estimated_export_credit_this_month",
        icon="mdi:cash-plus",
        native_unit_of_measurement="€",
        device_class=SensorDeviceClass.MONETARY,
        value_fn=lambda d: d.get("estimated_export_credit_this_month"),
    ),
    HepSensorEntityDescription(
        key="estimated_fixed_fees_this_month",
        translation_key="estimated_fixed_fees_this_month",
        object_id="hep_estimated_fixed_fees_this_month",
        icon="mdi:receipt-text-outline",
        native_unit_of_measurement="€",
        device_class=SensorDeviceClass.MONETARY,
        value_fn=lambda d: d.get("estimated_fixed_fees_this_month"),
    ),

    HepSensorEntityDescription(
        key="estimated_bill_total_this_month",
        translation_key="estimated_bill_total_this_month",
        object_id="hep_estimated_bill_total_this_month",
        icon="mdi:receipt-text-check",
        native_unit_of_measurement="€",
        device_class=SensorDeviceClass.MONETARY,
        value_fn=lambda d: d.get("estimated_bill_total_this_month"),
    ),
    HepSensorEntityDescription(
        key="estimated_supply_total_this_month",
        translation_key="estimated_supply_total_this_month",
        object_id="hep_estimated_supply_total_this_month",
        icon="mdi:flash",
        native_unit_of_measurement="€",
        device_class=SensorDeviceClass.MONETARY,
        value_fn=lambda d: d.get("estimated_supply_total_this_month"),
    ),
    HepSensorEntityDescription(
        key="estimated_network_total_this_month",
        translation_key="estimated_network_total_this_month",
        object_id="hep_estimated_network_total_this_month",
        icon="mdi:transmission-tower",
        native_unit_of_measurement="€",
        device_class=SensorDeviceClass.MONETARY,
        value_fn=lambda d: d.get("estimated_network_total_this_month"),
    ),
    HepSensorEntityDescription(
        key="estimated_vat_this_month",
        translation_key="estimated_vat_this_month",
        object_id="hep_estimated_vat_this_month",
        icon="mdi:percent",
        native_unit_of_measurement="€",
        device_class=SensorDeviceClass.MONETARY,
        value_fn=lambda d: d.get("estimated_vat_this_month"),
    ),

    HepSensorEntityDescription(
        key="bill_preview",
        translation_key="bill_preview",
        object_id="hep_bill_preview",
        icon="mdi:receipt-text",
        native_unit_of_measurement="€",
        device_class=SensorDeviceClass.MONETARY,
        value_fn=lambda d: (d.get("bill_previous") or {}).get("bill_total"),
        attr_fn=_bill_preview_attrs,
    ),
    HepSensorEntityDescription(
        key="financial_breakdown",
        translation_key="financial_breakdown",
        object_id="hep_financial_breakdown",
        icon="mdi:format-list-bulleted-type",
        entity_category=EntityCategory.DIAGNOSTIC,
        native_unit_of_measurement="€",
        device_class=SensorDeviceClass.MONETARY,
        value_fn=_financial_breakdown_state,
        attr_fn=_financial_breakdown_attrs,
    ),
    HepSensorEntityDescription(
        key="estimated_supply_energy_cost_this_month",
        translation_key="estimated_supply_energy_cost_this_month",
        object_id="hep_estimated_supply_energy_cost_this_month",
        icon="mdi:flash",
        native_unit_of_measurement="€",
        device_class=SensorDeviceClass.MONETARY,
        entity_category=EntityCategory.DIAGNOSTIC,
        value_fn=lambda d: d.get("estimated_supply_energy_cost_this_month"),
    ),
    HepSensorEntityDescription(
        key="estimated_distribution_cost_this_month",
        translation_key="estimated_distribution_cost_this_month",
        object_id="hep_estimated_distribution_cost_this_month",
        icon="mdi:transmission-tower",
        native_unit_of_measurement="€",
        device_class=SensorDeviceClass.MONETARY,
        entity_category=EntityCategory.DIAGNOSTIC,
        value_fn=lambda d: d.get("estimated_distribution_cost_this_month"),
    ),
    HepSensorEntityDescription(
        key="estimated_transmission_cost_this_month",
        translation_key="estimated_transmission_cost_this_month",
        object_id="hep_estimated_transmission_cost_this_month",
        icon="mdi:transmission-tower",
        native_unit_of_measurement="€",
        device_class=SensorDeviceClass.MONETARY,
        entity_category=EntityCategory.DIAGNOSTIC,
        value_fn=lambda d: d.get("estimated_transmission_cost_this_month"),
    ),
    HepSensorEntityDescription(
        key="estimated_metering_fee_this_month",
        translation_key="estimated_metering_fee_this_month",
        object_id="hep_estimated_metering_fee_this_month",
        icon="mdi:counter",
        native_unit_of_measurement="€",
        device_class=SensorDeviceClass.MONETARY,
        entity_category=EntityCategory.DIAGNOSTIC,
        value_fn=lambda d: d.get("estimated_metering_fee_this_month"),
    ),
    HepSensorEntityDescription(
        key="estimated_renewable_fee_this_month",
        translation_key="estimated_renewable_fee_this_month",
        object_id="hep_estimated_renewable_fee_this_month",
        icon="mdi:leaf",
        native_unit_of_measurement="€",
        device_class=SensorDeviceClass.MONETARY,
        entity_category=EntityCategory.DIAGNOSTIC,
        value_fn=lambda d: d.get("estimated_renewable_fee_this_month"),
    ),
    HepSensorEntityDescription(
        key="estimated_solidarity_fee_this_month",
        translation_key="estimated_solidarity_fee_this_month",
        object_id="hep_estimated_solidarity_fee_this_month",
        icon="mdi:hand-heart",
        native_unit_of_measurement="€",
        device_class=SensorDeviceClass.MONETARY,
        entity_category=EntityCategory.DIAGNOSTIC,
        value_fn=lambda d: d.get("estimated_solidarity_fee_this_month"),
    ),
    HepSensorEntityDescription(
        key="estimated_solidarity_discount_this_month",
        translation_key="estimated_solidarity_discount_this_month",
        object_id="hep_estimated_solidarity_discount_this_month",
        icon="mdi:cash-refund",
        native_unit_of_measurement="€",
        device_class=SensorDeviceClass.MONETARY,
        entity_category=EntityCategory.DIAGNOSTIC,
        value_fn=lambda d: d.get("estimated_solidarity_discount_this_month"),
    ),
    HepSensorEntityDescription(
        key="billed_import_total_kwh_this_month",
        translation_key="billed_import_total_kwh_this_month",
        object_id="hep_billed_import_total_this_month",
        icon="mdi:transmission-tower-import",
        native_unit_of_measurement=UnitOfEnergy.KILO_WATT_HOUR,
        entity_category=EntityCategory.DIAGNOSTIC,
        value_fn=lambda d: d.get("billed_import_total_kwh_this_month"),
    ),
    HepSensorEntityDescription(
        key="surplus_export_total_kwh_this_month",
        translation_key="surplus_export_total_kwh_this_month",
        object_id="hep_surplus_export_total_this_month",
        icon="mdi:transmission-tower-export",
        native_unit_of_measurement=UnitOfEnergy.KILO_WATT_HOUR,
        entity_category=EntityCategory.DIAGNOSTIC,
        value_fn=lambda d: d.get("surplus_export_total_kwh_this_month"),
    ),
    HepSensorEntityDescription(
        key="estimated_month_result",
        translation_key="estimated_month_result",
        object_id="hep_estimated_month_result",
        icon="mdi:cash-sync",
        native_unit_of_measurement="€",
        device_class=SensorDeviceClass.MONETARY,
        value_fn=lambda d: d.get("estimated_month_result"),
    ),
    HepSensorEntityDescription(
        key="projected_account_balance",
        translation_key="projected_account_balance",
        object_id="hep_projected_account_balance",
        icon="mdi:cash-check",
        native_unit_of_measurement="€",
        device_class=SensorDeviceClass.MONETARY,
        value_fn=lambda d: d.get("projected_account_balance"),
    ),

    # Prepayment forecast
    HepSensorEntityDescription(
        key="forecast_balance_at_spring",
        translation_key="forecast_balance_at_spring",
        object_id="hep_forecast_balance_at_spring",
        icon="mdi:weather-sunny-alert",
        native_unit_of_measurement="€",
        device_class=SensorDeviceClass.MONETARY,
        value_fn=lambda d: forecast_value(d, "forecast_balance_at_spring"),
        attr_fn=prepayment_forecast_attrs,
    ),
    HepSensorEntityDescription(
        key="forecast_prepayment_runway",
        translation_key="forecast_prepayment_runway",
        object_id="hep_prepayment_runway",
        icon="mdi:calendar-clock",
        native_unit_of_measurement="months",
        value_fn=lambda d: forecast_value(d, "forecast_runway_months"),
        attr_fn=prepayment_forecast_attrs,
    ),
    HepSensorEntityDescription(
        key="forecast_required_monthly_payment",
        translation_key="forecast_required_monthly_payment",
        object_id="hep_required_monthly_payment",
        icon="mdi:cash-plus",
        native_unit_of_measurement="€",
        device_class=SensorDeviceClass.MONETARY,
        value_fn=lambda d: forecast_value(d, "forecast_required_monthly_payment"),
        attr_fn=prepayment_forecast_attrs,
    ),
    HepSensorEntityDescription(
        key="forecast_required_one_time_payment",
        translation_key="forecast_required_one_time_payment",
        object_id="hep_required_one_time_payment",
        icon="mdi:cash-fast",
        native_unit_of_measurement="€",
        device_class=SensorDeviceClass.MONETARY,
        value_fn=lambda d: forecast_value(d, "forecast_required_one_time_payment"),
        attr_fn=prepayment_forecast_attrs,
    ),
)


async def async_setup_entry(hass: HomeAssistant, entry: ConfigEntry, async_add_entities: AddEntitiesCallback) -> None:
    coordinator: HepDataCoordinator = hass.data[DOMAIN][entry.entry_id]
    async_add_entities(
        _SENSOR_CLASSES.get(description.key, HepSensor)(coordinator, entry, description)
        for description in SENSORS
    )


class HepSensor(HepEntity, SensorEntity):
    entity_description: HepSensorEntityDescription

    def __init__(self, coordinator: HepDataCoordinator, entry: ConfigEntry, description: HepSensorEntityDescription) -> None:
        super().__init__(coordinator, entry, description.key)
        self.entity_description = description
        # Only a suggestion: an entity already in the registry keeps its ID.
        self.entity_id = f"sensor.{description.object_id}"

    @property
    def icon(self) -> str | None:
        if self.entity_description.key == "billing_status":
            return _billing_status_icon(self.coordinator.data or {})
        return self.entity_description.icon

    @property
    def native_value(self) -> Any:
        return self.entity_description.value_fn(self.coordinator.data or {})

    @property
    def extra_state_attributes(self) -> dict[str, Any] | None:
        if self.entity_description.attr_fn is None:
            return None
        return self.entity_description.attr_fn(self.coordinator.data or {})


class HepAccountBalanceSensor(HepSensor):
    """Account balance; personal account details are kept out of history."""

    _unrecorded_attributes = frozenset(
        {"customer_id", "label", "recent_transactions"}
    )


class HepDebugSensor(HepSensor):
    """Troubleshooting data, never written to history.

    The attributes are large (HEP Debug holds every value the integration
    has, including the customer ID and supply address) and only the current
    values are useful.
    """

    _unrecorded_attributes = frozenset({MATCH_ALL})


class HepForecastSensor(HepSensor):
    """Prepayment forecast; the month-by-month table is not kept in history.

    It is recalculated every hour and is large; the summary values are
    recorded.
    """

    _unrecorded_attributes = frozenset({"months"})


_SENSOR_CLASSES: dict[str, type[HepSensor]] = {
    "bill_preview": HepDebugSensor,
    "account_balance": HepAccountBalanceSensor,
    "debug": HepDebugSensor,
    "financial_debug": HepDebugSensor,
    "forecast_balance_at_spring": HepForecastSensor,
    "forecast_prepayment_runway": HepForecastSensor,
    "forecast_required_monthly_payment": HepForecastSensor,
    "forecast_required_one_time_payment": HepForecastSensor,
}
