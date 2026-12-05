from __future__ import annotations

from typing import Any

from homeassistant.components.binary_sensor import (
    BinarySensorDeviceClass,
    BinarySensorEntity,
)
from homeassistant.config_entries import ConfigEntry
from homeassistant.core import HomeAssistant
from homeassistant.helpers.entity import EntityCategory
from homeassistant.helpers.entity_platform import AddEntitiesCallback

from .const import CONF_ACCOUNT_PASSWORD, CONF_ACCOUNT_USERNAME, DOMAIN
from .coordinator import HepDataCoordinator
from .entity import HepEntity, forecast_value, prepayment_forecast_attrs


async def async_setup_entry(
    hass: HomeAssistant, entry: ConfigEntry, async_add_entities: AddEntitiesCallback
) -> None:
    coordinator: HepDataCoordinator = hass.data[DOMAIN][entry.entry_id]
    entities: list[BinarySensorEntity] = [
        HepPrepaymentSufficientBinarySensor(coordinator, entry)
    ]
    # Only entries with a customer portal login have a portal to check.
    if coordinator.entry_data.get(CONF_ACCOUNT_USERNAME) and coordinator.entry_data.get(
        CONF_ACCOUNT_PASSWORD
    ):
        entities.append(HepAccountPortalBinarySensor(coordinator, entry))
    async_add_entities(entities)


class HepPrepaymentSufficientBinarySensor(HepEntity, BinarySensorEntity):
    """On when the forecast balance stays non-negative until spring."""

    _attr_translation_key = "prepayment_sufficient"
    # Recalculated every hour and large; the summary values are recorded.
    _unrecorded_attributes = frozenset({"months"})

    def __init__(self, coordinator: HepDataCoordinator, entry: ConfigEntry) -> None:
        super().__init__(coordinator, entry, "prepayment_sufficient")
        self.entity_id = "binary_sensor.hep_prepayment_sufficient"

    @property
    def is_on(self) -> bool | None:
        return forecast_value(
            self.coordinator.data or {}, "forecast_prepayment_sufficient"
        )

    @property
    def icon(self) -> str:
        if self.is_on is False:
            return "mdi:cash-remove"
        return "mdi:cash-check"

    @property
    def extra_state_attributes(self) -> dict[str, Any]:
        return prepayment_forecast_attrs(self.coordinator.data or {})


class HepAccountPortalBinarySensor(HepEntity, BinarySensorEntity):
    """On when the last request to the HEP customer portal succeeded.

    Covers the portal this entry is set up with (HEPI or HEP Elektra), not
    HEP Metering: when metering is down every sensor is unavailable anyway.
    """

    _attr_translation_key = "account_portal"
    _attr_device_class = BinarySensorDeviceClass.CONNECTIVITY
    _attr_entity_category = EntityCategory.DIAGNOSTIC

    def __init__(self, coordinator: HepDataCoordinator, entry: ConfigEntry) -> None:
        super().__init__(coordinator, entry, "account_portal")
        self.entity_id = "binary_sensor.hep_account_portal"

    @property
    def is_on(self) -> bool | None:
        return (self.coordinator.data or {}).get("account_portal_available")

    @property
    def extra_state_attributes(self) -> dict[str, Any]:
        d = self.coordinator.data or {}
        return {
            "provider": self.coordinator.account_provider,
            "error": d.get("account_portal_error"),
            "last_checked": d.get("account_portal_checked"),
            "last_success": d.get("account_portal_last_success"),
            "account_last_update": d.get("account_last_update"),
        }
