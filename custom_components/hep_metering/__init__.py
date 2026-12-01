from __future__ import annotations

from homeassistant.config_entries import ConfigEntry
from homeassistant.core import HomeAssistant

from .api import metering_api_version
from .const import (
    CONF_METERING_API_URL,
    CONF_METERING_API_VERSION,
    DOMAIN,
    METERING_BASE_URL,
)
from .coordinator import HepDataCoordinator

PLATFORMS = ["sensor", "binary_sensor"]


# Stored by versions before 1.3.0 but never used; removed for data minimisation.
_UNUSED_PERSONAL_KEYS = ("omm_oib", "omm_name")


async def async_setup_entry(hass: HomeAssistant, entry: ConfigEntry) -> bool:
    if any(key in entry.data for key in _UNUSED_PERSONAL_KEYS):
        hass.config_entries.async_update_entry(
            entry,
            data={k: v for k, v in entry.data.items() if k not in _UNUSED_PERSONAL_KEYS},
        )

    if CONF_METERING_API_URL not in entry.options:
        options = dict(entry.options)
        options.update(
            {
                CONF_METERING_API_URL: METERING_BASE_URL,
                CONF_METERING_API_VERSION: metering_api_version(METERING_BASE_URL),
            }
        )
        hass.config_entries.async_update_entry(entry, options=options)

    coordinator = HepDataCoordinator(hass, entry)
    await coordinator.async_config_entry_first_refresh()
    hass.data.setdefault(DOMAIN, {})[entry.entry_id] = coordinator
    entry.async_on_unload(entry.add_update_listener(_async_update_listener))
    await hass.config_entries.async_forward_entry_setups(entry, PLATFORMS)
    return True


async def async_unload_entry(hass: HomeAssistant, entry: ConfigEntry) -> bool:
    unload_ok = await hass.config_entries.async_unload_platforms(entry, PLATFORMS)
    if unload_ok:
        hass.data[DOMAIN].pop(entry.entry_id)
    return unload_ok


async def _async_update_listener(hass: HomeAssistant, entry: ConfigEntry) -> None:
    """Reload the integration after options are changed."""
    await hass.config_entries.async_reload(entry.entry_id)
