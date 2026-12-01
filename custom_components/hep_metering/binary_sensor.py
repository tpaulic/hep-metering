from __future__ import annotations

from typing import Any

from homeassistant.components.binary_sensor import BinarySensorEntity
from homeassistant.config_entries import ConfigEntry
from homeassistant.core import HomeAssistant
from homeassistant.helpers.entity_platform import AddEntitiesCallback

from .const import DOMAIN
from .coordinator import HepDataCoordinator
from .entity import HepEntity, forecast_value, prepayment_forecast_attrs


async def async_setup_entry(
    hass: HomeAssistant, entry: ConfigEntry, async_add_entities: AddEntitiesCallback
) -> None:
    coordinator: HepDataCoordinator = hass.data[DOMAIN][entry.entry_id]
    async_add_entities([HepPrepaymentSufficientBinarySensor(coordinator, entry)])


class HepPrepaymentSufficientBinarySensor(HepEntity, BinarySensorEntity):
    """On when the forecast balance stays non-negative until spring."""

    _attr_name = "HEP Prepayment Sufficient"

    def __init__(self, coordinator: HepDataCoordinator, entry: ConfigEntry) -> None:
        super().__init__(coordinator, entry, "prepayment_sufficient")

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
