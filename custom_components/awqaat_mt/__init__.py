"""The Salaah Times integration."""
from __future__ import annotations

import logging
from datetime import timedelta

from homeassistant.config_entries import ConfigEntry
from homeassistant.core import HomeAssistant
from homeassistant.helpers.event import async_track_time_change, async_track_time_interval

from .const import RETRY_INTERVAL_MINUTES
from .coordinator import AwqaatCoordinator

_LOGGER = logging.getLogger(__name__)

PLATFORMS = ["sensor", "button"]

type AwqaatConfigEntry = ConfigEntry[AwqaatCoordinator]


async def async_setup_entry(hass: HomeAssistant, entry: AwqaatConfigEntry) -> bool:
    """Set up Salaah Times from a config entry."""
    coordinator = AwqaatCoordinator(hass, entry)
    await coordinator.async_config_entry_first_refresh()
    entry.runtime_data = coordinator

    await hass.config_entries.async_forward_entry_setups(entry, PLATFORMS)

    async def _midnight_refresh(_now) -> None:
        _LOGGER.debug("Midnight refresh for Salaah Times entry %s", entry.entry_id)
        await coordinator.async_refresh()

    # Just after midnight so the sheet's date rollover has already happened.
    entry.async_on_unload(
        async_track_time_change(hass, _midnight_refresh, hour=0, minute=0, second=10)
    )

    async def _retry_if_failed(_now) -> None:
        if coordinator.fetch_failed:
            _LOGGER.debug("Retrying failed sheet fetch for entry %s", entry.entry_id)
            await coordinator.async_refresh()

    entry.async_on_unload(
        async_track_time_interval(
            hass, _retry_if_failed, timedelta(minutes=RETRY_INTERVAL_MINUTES)
        )
    )

    entry.async_on_unload(entry.add_update_listener(_async_update_listener))
    return True


async def _async_update_listener(hass: HomeAssistant, entry: AwqaatConfigEntry) -> None:
    """Reload the entry when its options/data change."""
    await hass.config_entries.async_reload(entry.entry_id)


async def async_unload_entry(hass: HomeAssistant, entry: AwqaatConfigEntry) -> bool:
    """Unload a config entry."""
    return await hass.config_entries.async_unload_platforms(entry, PLATFORMS)


async def async_remove_entry(hass: HomeAssistant, entry: AwqaatConfigEntry) -> None:
    """Delete the cached sheet when the entry is removed."""
    from homeassistant.helpers.storage import Store

    from .const import STORAGE_VERSION, storage_key

    await Store(hass, STORAGE_VERSION, storage_key(entry.entry_id)).async_remove()
