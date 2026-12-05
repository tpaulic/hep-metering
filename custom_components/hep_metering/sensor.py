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
    else:
        actual_bill_total = d.get("last_bill_amount")
        actual_export_credit = abs(float(d.get("last_surplus_amount") or 0))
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
        "actual_net_result": round(float(actual_net_result), 2) if actual_net_result is not None else None,

        "estimated_bill_total": estimated_bill_total,
        "estimated_export_credit": estimated_export_credit,
        "estimated_net_result": estimated_net_result,

        "diff_bill_total": diff_bill_total,
        "diff_export_credit": diff_export_credit,
        "diff_net_result": diff_net_result,
        "max_abs_diff": round(max_abs_diff, 2) if max_abs_diff is not None else None,

        "last_bill_date": d.get("last_bill_date"),
        "last_bill_due": d.get("last_bill_due"),
        "last_bill_status": d.get("last_bill_status"),
        "last_surplus_date": d.get("last_surplus_date"),
        "last_surplus_amount": d.get("last_surplus_amount"),
        "account_last_update": d.get("account_last_update"),
        "last_update": d.get("last_update"),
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


def _financial_breakdown_state(d: dict[str, Any]) -> Any:
    return d.get("estimated_bill_total_this_month")


SENSORS: tuple[HepSensorEntityDescription, ...] = (

    HepSensorEntityDescription(
        key="financial_debug",
        name="HEP Financial Debug",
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
        name="HEP Billing Validation",
        icon="mdi:check-decagram",
        entity_category=EntityCategory.DIAGNOSTIC,
        value_fn=_billing_validation_state,
        attr_fn=_billing_validation_attrs,
    ),
    HepSensorEntityDescription(
        key="billing_status",
        name="HEP Billing Status",
        icon="mdi:file-clock",
        entity_category=EntityCategory.DIAGNOSTIC,
        value_fn=_billing_status_state,
        attr_fn=_billing_status_attrs,
    ),
    HepSensorEntityDescription(
        key="debug",
        name="HEP Debug",
        icon="mdi:bug-check",
        entity_category=EntityCategory.DIAGNOSTIC,
        value_fn=lambda d: d.get("last_update"),
        attr_fn=lambda d: dict(sorted(d.items())),
    ),
    HepSensorEntityDescription(
        key="last_complete_day",
        name="HEP Last Complete Day",
        icon="mdi:calendar-check",
        value_fn=lambda d: d.get("date"),
        attr_fn=_last_complete_day_attrs,
    ),
    HepSensorEntityDescription(
        key="data_date",
        name="HEP Data Date",
        icon="mdi:calendar-check",
        entity_category=EntityCategory.DIAGNOSTIC,
        value_fn=lambda d: d.get("date"),
    ),
    HepSensorEntityDescription(
        key="last_update",
        name="HEP Last Update",
        icon="mdi:update",
        entity_category=EntityCategory.DIAGNOSTIC,
        value_fn=lambda d: d.get("last_update"),
    ),

    # Last complete day. One day's energy, reported a day or more late: kept
    # as a measurement without the energy device class, which Home Assistant
    # only accepts for totals (and the Energy dashboard must not use these).
    HepSensorEntityDescription(
        key="import_last_complete_day",
        name="HEP Import Last Complete Day",
        icon="mdi:transmission-tower-import",
        native_unit_of_measurement=UnitOfEnergy.KILO_WATT_HOUR,
        state_class=SensorStateClass.MEASUREMENT,
        value_fn=lambda d: d.get("import_kwh"),
    ),
    HepSensorEntityDescription(
        key="export_last_complete_day",
        name="HEP Export Last Complete Day",
        icon="mdi:transmission-tower-export",
        native_unit_of_measurement=UnitOfEnergy.KILO_WATT_HOUR,
        state_class=SensorStateClass.MEASUREMENT,
        value_fn=lambda d: d.get("export_kwh"),
    ),
    HepSensorEntityDescription(
        key="net_last_complete_day",
        name="HEP Net Last Complete Day",
        icon="mdi:scale-balance",
        native_unit_of_measurement=UnitOfEnergy.KILO_WATT_HOUR,
        state_class=SensorStateClass.MEASUREMENT,
        value_fn=lambda d: d.get("net_kwh"),
    ),
    HepSensorEntityDescription(
        key="import_last_complete_day_vt",
        name="HEP Import Last Complete Day VT",
        icon="mdi:white-balance-sunny",
        native_unit_of_measurement=UnitOfEnergy.KILO_WATT_HOUR,
        state_class=SensorStateClass.MEASUREMENT,
        value_fn=lambda d: d.get("import_vt_kwh"),
    ),
    HepSensorEntityDescription(
        key="import_last_complete_day_nt",
        name="HEP Import Last Complete Day NT",
        icon="mdi:weather-night",
        native_unit_of_measurement=UnitOfEnergy.KILO_WATT_HOUR,
        state_class=SensorStateClass.MEASUREMENT,
        value_fn=lambda d: d.get("import_nt_kwh"),
    ),
    HepSensorEntityDescription(
        key="export_last_complete_day_vt",
        name="HEP Export Last Complete Day VT",
        icon="mdi:white-balance-sunny",
        native_unit_of_measurement=UnitOfEnergy.KILO_WATT_HOUR,
        state_class=SensorStateClass.MEASUREMENT,
        value_fn=lambda d: d.get("export_vt_kwh"),
    ),
    HepSensorEntityDescription(
        key="export_last_complete_day_nt",
        name="HEP Export Last Complete Day NT",
        icon="mdi:weather-night",
        native_unit_of_measurement=UnitOfEnergy.KILO_WATT_HOUR,
        state_class=SensorStateClass.MEASUREMENT,
        value_fn=lambda d: d.get("export_nt_kwh"),
    ),

    # Current month
    HepSensorEntityDescription(
        key="import_this_month",
        name="HEP Import This Month",
        icon="mdi:transmission-tower-import",
        native_unit_of_measurement=UnitOfEnergy.KILO_WATT_HOUR,
        device_class=SensorDeviceClass.ENERGY,
        state_class=SensorStateClass.TOTAL_INCREASING,
        value_fn=lambda d: d.get("import_month_kwh"),
    ),
    HepSensorEntityDescription(
        key="export_this_month",
        name="HEP Export This Month",
        icon="mdi:transmission-tower-export",
        native_unit_of_measurement=UnitOfEnergy.KILO_WATT_HOUR,
        device_class=SensorDeviceClass.ENERGY,
        state_class=SensorStateClass.TOTAL_INCREASING,
        value_fn=lambda d: d.get("export_month_kwh"),
    ),
    HepSensorEntityDescription(
        key="net_this_month",
        name="HEP Net This Month",
        icon="mdi:scale-balance",
        native_unit_of_measurement=UnitOfEnergy.KILO_WATT_HOUR,
        value_fn=lambda d: d.get("net_month_kwh"),
    ),
    HepSensorEntityDescription(
        key="import_month_vt",
        name="HEP Import Month VT",
        icon="mdi:white-balance-sunny",
        native_unit_of_measurement=UnitOfEnergy.KILO_WATT_HOUR,
        device_class=SensorDeviceClass.ENERGY,
        state_class=SensorStateClass.TOTAL_INCREASING,
        value_fn=lambda d: d.get("import_month_vt_kwh"),
    ),
    HepSensorEntityDescription(
        key="import_month_nt",
        name="HEP Import Month NT",
        icon="mdi:weather-night",
        native_unit_of_measurement=UnitOfEnergy.KILO_WATT_HOUR,
        device_class=SensorDeviceClass.ENERGY,
        state_class=SensorStateClass.TOTAL_INCREASING,
        value_fn=lambda d: d.get("import_month_nt_kwh"),
    ),
    HepSensorEntityDescription(
        key="export_month_vt",
        name="HEP Export Month VT",
        icon="mdi:white-balance-sunny",
        native_unit_of_measurement=UnitOfEnergy.KILO_WATT_HOUR,
        device_class=SensorDeviceClass.ENERGY,
        state_class=SensorStateClass.TOTAL_INCREASING,
        value_fn=lambda d: d.get("export_month_vt_kwh"),
    ),
    HepSensorEntityDescription(
        key="export_month_nt",
        name="HEP Export Month NT",
        icon="mdi:weather-night",
        native_unit_of_measurement=UnitOfEnergy.KILO_WATT_HOUR,
        device_class=SensorDeviceClass.ENERGY,
        state_class=SensorStateClass.TOTAL_INCREASING,
        value_fn=lambda d: d.get("export_month_nt_kwh"),
    ),
    HepSensorEntityDescription(
        key="import_monthly_average",
        name="HEP Import Monthly Average",
        icon="mdi:chart-line",
        native_unit_of_measurement=UnitOfEnergy.KILO_WATT_HOUR,
        value_fn=lambda d: d.get("import_monthly_average"),
    ),
    HepSensorEntityDescription(
        key="export_monthly_average",
        name="HEP Export Monthly Average",
        icon="mdi:chart-line",
        native_unit_of_measurement=UnitOfEnergy.KILO_WATT_HOUR,
        value_fn=lambda d: d.get("export_monthly_average"),
    ),

    # Account and billing
    HepSensorEntityDescription(
        key="account_balance",
        name="HEP Account Balance",
        icon="mdi:cash",
        native_unit_of_measurement="€",
        device_class=SensorDeviceClass.MONETARY,
        value_fn=lambda d: d.get("balance"),
        attr_fn=_account_attrs,
    ),
    HepSensorEntityDescription(
        key="last_bill_amount",
        name="HEP Last Bill Amount",
        icon="mdi:receipt-text",
        native_unit_of_measurement="€",
        device_class=SensorDeviceClass.MONETARY,
        value_fn=lambda d: d.get("last_bill_amount"),
    ),
    HepSensorEntityDescription(
        key="last_surplus_amount",
        name="HEP Last Surplus Credit",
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
        name="HEP Last Payment Amount",
        icon="mdi:cash-clock",
        native_unit_of_measurement="€",
        device_class=SensorDeviceClass.MONETARY,
        value_fn=lambda d: d.get("last_payment_amount"),
    ),

    # Financial projection
    HepSensorEntityDescription(
        key="estimated_import_cost_this_month",
        name="HEP Estimated Import Cost This Month",
        icon="mdi:cash-minus",
        native_unit_of_measurement="€",
        device_class=SensorDeviceClass.MONETARY,
        value_fn=lambda d: d.get("estimated_import_cost_this_month"),
    ),
    HepSensorEntityDescription(
        key="estimated_export_credit_this_month",
        name="HEP Estimated Export Credit This Month",
        icon="mdi:cash-plus",
        native_unit_of_measurement="€",
        device_class=SensorDeviceClass.MONETARY,
        value_fn=lambda d: d.get("estimated_export_credit_this_month"),
    ),
    HepSensorEntityDescription(
        key="estimated_fixed_fees_this_month",
        name="HEP Estimated Fixed Fees This Month",
        icon="mdi:receipt-text-outline",
        native_unit_of_measurement="€",
        device_class=SensorDeviceClass.MONETARY,
        value_fn=lambda d: d.get("estimated_fixed_fees_this_month"),
    ),

    HepSensorEntityDescription(
        key="estimated_bill_total_this_month",
        name="HEP Estimated Bill Total This Month",
        icon="mdi:receipt-text-check",
        native_unit_of_measurement="€",
        device_class=SensorDeviceClass.MONETARY,
        value_fn=lambda d: d.get("estimated_bill_total_this_month"),
    ),
    HepSensorEntityDescription(
        key="estimated_supply_total_this_month",
        name="HEP Estimated Supply Total This Month",
        icon="mdi:flash",
        native_unit_of_measurement="€",
        device_class=SensorDeviceClass.MONETARY,
        value_fn=lambda d: d.get("estimated_supply_total_this_month"),
    ),
    HepSensorEntityDescription(
        key="estimated_network_total_this_month",
        name="HEP Estimated Network Total This Month",
        icon="mdi:transmission-tower",
        native_unit_of_measurement="€",
        device_class=SensorDeviceClass.MONETARY,
        value_fn=lambda d: d.get("estimated_network_total_this_month"),
    ),
    HepSensorEntityDescription(
        key="estimated_vat_this_month",
        name="HEP Estimated VAT This Month",
        icon="mdi:percent",
        native_unit_of_measurement="€",
        device_class=SensorDeviceClass.MONETARY,
        value_fn=lambda d: d.get("estimated_vat_this_month"),
    ),

    HepSensorEntityDescription(
        key="financial_breakdown",
        name="HEP Financial Breakdown",
        icon="mdi:format-list-bulleted-type",
        entity_category=EntityCategory.DIAGNOSTIC,
        native_unit_of_measurement="€",
        device_class=SensorDeviceClass.MONETARY,
        value_fn=_financial_breakdown_state,
        attr_fn=_financial_breakdown_attrs,
    ),
    HepSensorEntityDescription(
        key="estimated_supply_energy_cost_this_month",
        name="HEP Estimated Supply Energy Cost This Month",
        icon="mdi:flash",
        native_unit_of_measurement="€",
        device_class=SensorDeviceClass.MONETARY,
        entity_category=EntityCategory.DIAGNOSTIC,
        value_fn=lambda d: d.get("estimated_supply_energy_cost_this_month"),
    ),
    HepSensorEntityDescription(
        key="estimated_distribution_cost_this_month",
        name="HEP Estimated Distribution Cost This Month",
        icon="mdi:transmission-tower",
        native_unit_of_measurement="€",
        device_class=SensorDeviceClass.MONETARY,
        entity_category=EntityCategory.DIAGNOSTIC,
        value_fn=lambda d: d.get("estimated_distribution_cost_this_month"),
    ),
    HepSensorEntityDescription(
        key="estimated_transmission_cost_this_month",
        name="HEP Estimated Transmission Cost This Month",
        icon="mdi:transmission-tower",
        native_unit_of_measurement="€",
        device_class=SensorDeviceClass.MONETARY,
        entity_category=EntityCategory.DIAGNOSTIC,
        value_fn=lambda d: d.get("estimated_transmission_cost_this_month"),
    ),
    HepSensorEntityDescription(
        key="estimated_metering_fee_this_month",
        name="HEP Estimated Metering Fee This Month",
        icon="mdi:counter",
        native_unit_of_measurement="€",
        device_class=SensorDeviceClass.MONETARY,
        entity_category=EntityCategory.DIAGNOSTIC,
        value_fn=lambda d: d.get("estimated_metering_fee_this_month"),
    ),
    HepSensorEntityDescription(
        key="estimated_renewable_fee_this_month",
        name="HEP Estimated Renewable Fee This Month",
        icon="mdi:leaf",
        native_unit_of_measurement="€",
        device_class=SensorDeviceClass.MONETARY,
        entity_category=EntityCategory.DIAGNOSTIC,
        value_fn=lambda d: d.get("estimated_renewable_fee_this_month"),
    ),
    HepSensorEntityDescription(
        key="estimated_solidarity_fee_this_month",
        name="HEP Estimated Solidarity Fee This Month",
        icon="mdi:hand-heart",
        native_unit_of_measurement="€",
        device_class=SensorDeviceClass.MONETARY,
        entity_category=EntityCategory.DIAGNOSTIC,
        value_fn=lambda d: d.get("estimated_solidarity_fee_this_month"),
    ),
    HepSensorEntityDescription(
        key="estimated_solidarity_discount_this_month",
        name="HEP Estimated Solidarity Discount This Month",
        icon="mdi:cash-refund",
        native_unit_of_measurement="€",
        device_class=SensorDeviceClass.MONETARY,
        entity_category=EntityCategory.DIAGNOSTIC,
        value_fn=lambda d: d.get("estimated_solidarity_discount_this_month"),
    ),
    HepSensorEntityDescription(
        key="billed_import_total_kwh_this_month",
        name="HEP Billed Import Total This Month",
        icon="mdi:transmission-tower-import",
        native_unit_of_measurement=UnitOfEnergy.KILO_WATT_HOUR,
        entity_category=EntityCategory.DIAGNOSTIC,
        value_fn=lambda d: d.get("billed_import_total_kwh_this_month"),
    ),
    HepSensorEntityDescription(
        key="surplus_export_total_kwh_this_month",
        name="HEP Surplus Export Total This Month",
        icon="mdi:transmission-tower-export",
        native_unit_of_measurement=UnitOfEnergy.KILO_WATT_HOUR,
        entity_category=EntityCategory.DIAGNOSTIC,
        value_fn=lambda d: d.get("surplus_export_total_kwh_this_month"),
    ),
    HepSensorEntityDescription(
        key="estimated_month_result",
        name="HEP Estimated Month Result",
        icon="mdi:cash-sync",
        native_unit_of_measurement="€",
        device_class=SensorDeviceClass.MONETARY,
        value_fn=lambda d: d.get("estimated_month_result"),
    ),
    HepSensorEntityDescription(
        key="projected_account_balance",
        name="HEP Projected Account Balance",
        icon="mdi:cash-check",
        native_unit_of_measurement="€",
        device_class=SensorDeviceClass.MONETARY,
        value_fn=lambda d: d.get("projected_account_balance"),
    ),

    # Prepayment forecast
    HepSensorEntityDescription(
        key="forecast_balance_at_spring",
        name="HEP Forecast Balance At Spring",
        icon="mdi:weather-sunny-alert",
        native_unit_of_measurement="€",
        device_class=SensorDeviceClass.MONETARY,
        value_fn=lambda d: forecast_value(d, "forecast_balance_at_spring"),
        attr_fn=prepayment_forecast_attrs,
    ),
    HepSensorEntityDescription(
        key="forecast_prepayment_runway",
        name="HEP Prepayment Runway",
        icon="mdi:calendar-clock",
        native_unit_of_measurement="months",
        value_fn=lambda d: forecast_value(d, "forecast_runway_months"),
        attr_fn=prepayment_forecast_attrs,
    ),
    HepSensorEntityDescription(
        key="forecast_required_monthly_payment",
        name="HEP Required Monthly Payment",
        icon="mdi:cash-plus",
        native_unit_of_measurement="€",
        device_class=SensorDeviceClass.MONETARY,
        value_fn=lambda d: forecast_value(d, "forecast_required_monthly_payment"),
        attr_fn=prepayment_forecast_attrs,
    ),
    HepSensorEntityDescription(
        key="forecast_required_one_time_payment",
        name="HEP Required One-Time Payment",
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
        self._attr_name = description.name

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
    "account_balance": HepAccountBalanceSensor,
    "debug": HepDebugSensor,
    "financial_debug": HepDebugSensor,
    "forecast_balance_at_spring": HepForecastSensor,
    "forecast_prepayment_runway": HepForecastSensor,
    "forecast_required_monthly_payment": HepForecastSensor,
    "forecast_required_one_time_payment": HepForecastSensor,
}
