from __future__ import annotations

from typing import Any

from homeassistant.config_entries import ConfigEntry
from homeassistant.helpers.update_coordinator import CoordinatorEntity

from .const import CONF_OMM, CONF_OMM_ADDRESS, DOMAIN
from .coordinator import HepDataCoordinator


class HepEntity(CoordinatorEntity[HepDataCoordinator]):
    """Base entity grouped under the OMM-specific HEP device."""

    # Names come from the translations (translation_key) and are shown after
    # the device name. Entity IDs are set by the platforms: the registry
    # keeps existing ones, new ones match the IDs used before.
    _attr_has_entity_name = True

    def __init__(self, coordinator: HepDataCoordinator, entry: ConfigEntry, key: str) -> None:
        super().__init__(coordinator)
        self._attr_unique_id = f"{entry.entry_id}_{key}"

    @property
    def device_info(self) -> dict[str, Any]:
        omm = self.coordinator.entry_data.get(CONF_OMM)
        # HEP sends addresses with trailing spaces, which would end up
        # doubled between the device name and every entity name.
        address = (self.coordinator.entry_data.get(CONF_OMM_ADDRESS) or "").strip()

        return {
            "identifiers": {(DOMAIN, str(omm))},
            "name": f"HEP Metering - {address or omm}",
            "manufacturer": "HEP",
            "model": "HEP Metering & Account (Unofficial)",
        }


def prepayment_forecast_attrs(d: dict[str, Any]) -> dict[str, Any]:
    """Attributes shared by the prepayment forecast entities."""
    return {
        "status": d.get("forecast_status"),
        "current_balance": d.get("balance"),
        "balance_end_of_month": d.get("forecast_balance_end_of_month"),
        "current_month_result": d.get("forecast_current_month_result"),
        "lowest_balance": d.get("forecast_lowest_balance"),
        "lowest_balance_period": d.get("forecast_lowest_balance_period"),
        "spring_period": d.get("forecast_spring_period"),
        "balance_at_spring": d.get("forecast_balance_at_spring"),
        "prepayment_sufficient": d.get("forecast_prepayment_sufficient"),
        "shortfall": d.get("forecast_shortfall"),
        "runway_months": d.get("forecast_runway_months"),
        "planned_monthly_payment": d.get("forecast_planned_monthly_payment"),
        "required_monthly_payment": d.get("forecast_required_monthly_payment"),
        "required_one_time_payment": d.get("forecast_required_one_time_payment"),
        "depletes_within_horizon": d.get("forecast_depletes_within_horizon"),
        "depletion_date": d.get("forecast_depletion_date"),
        "horizon_months": d.get("forecast_horizon_months"),
        "history_months_used": d.get("forecast_history_months_used"),
        "months": d.get("forecast_months"),
    }


def forecast_value(d: dict[str, Any], key: str) -> Any:
    """Return a forecast value only when HEP Account data is available."""
    if not d.get("forecast_has_account_data"):
        return None
    return d.get(key)
