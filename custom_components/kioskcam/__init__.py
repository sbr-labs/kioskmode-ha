"""KioskCam integration: polls the tablet's web admin and exposes a device."""
from __future__ import annotations

import asyncio
import logging
from datetime import timedelta

from homeassistant.config_entries import ConfigEntry
from homeassistant.const import Platform
from homeassistant.core import HomeAssistant
from homeassistant.helpers.aiohttp_client import async_get_clientsession
from homeassistant.helpers import entity_registry as er
from homeassistant.helpers.update_coordinator import DataUpdateCoordinator, UpdateFailed

from .const import CONF_LEGACY_UNIQUE_IDS, DOMAIN, WEB_PORT

_LOGGER = logging.getLogger(__name__)
PLATFORMS = [Platform.SENSOR, Platform.BINARY_SENSOR, Platform.SWITCH, Platform.CAMERA, Platform.NUMBER, Platform.LIGHT]


class KioskCamCoordinator(DataUpdateCoordinator):
    def __init__(
        self, hass: HomeAssistant, host: str, unique_id_prefix: str = ""
    ) -> None:
        super().__init__(
            hass, _LOGGER, name="KioskCam", update_interval=timedelta(seconds=10)
        )
        self.host = host
        # "" keeps the original unique IDs; otherwise prepended to every unique ID.
        self.unique_id_prefix = unique_id_prefix
        self.session = async_get_clientsession(hass)

    async def _async_update_data(self):
        url = f"http://{self.host}:{WEB_PORT}/status"
        try:
            async with asyncio.timeout(8):
                resp = await self.session.get(url)
                return await resp.json(content_type=None)
        except Exception as err:  # noqa: BLE001
            raise UpdateFailed(f"KioskCam unreachable: {err}") from err


def _uses_legacy_unique_ids(hass: HomeAssistant, entry: ConfigEntry) -> bool:
    """Decide once, per config entry, whether it keeps the original unique IDs.

    Up to v1.0.4 every device used the same unique IDs (e.g. "kioskcam_battery"),
    so only one device could ever register its entities. The entry that already
    owns those original IDs keeps them, so its entity IDs, history, dashboards
    and automations are unchanged. Any other entry gets IDs prefixed with its
    own entry_id. The decision is saved in entry.data so it never changes later,
    even if another device is removed.
    """
    stored = entry.data.get(CONF_LEGACY_UNIQUE_IDS)
    if stored is not None:
        return bool(stored)

    registry = er.async_get(hass)
    own = er.async_entries_for_config_entry(registry, entry.entry_id)
    if any(e.unique_id.startswith("kioskcam_") for e in own):
        legacy = True  # set up by v1.0.4 or earlier: keep its original IDs
    elif own:
        legacy = False  # already registered with prefixed IDs
    else:
        others = [
            e
            for e in hass.config_entries.async_entries(DOMAIN)
            if e.entry_id != entry.entry_id
        ]
        other_ids = {e.entry_id for e in others}
        legacy_taken = any(
            e.platform == DOMAIN
            and e.unique_id.startswith("kioskcam_")
            and e.config_entry_id in other_ids
            for e in registry.entities.values()
        ) or any(e.data.get(CONF_LEGACY_UNIQUE_IDS) is True for e in others)
        if legacy_taken:
            legacy = False
        else:
            # Nothing owns the original IDs. Give them to the oldest entry only,
            # so entries set up at the same moment never both claim them.
            candidates = sorted(
                [entry, *others], key=lambda e: (e.created_at, e.entry_id)
            )
            legacy = candidates[0].entry_id == entry.entry_id

    hass.config_entries.async_update_entry(
        entry, data={**entry.data, CONF_LEGACY_UNIQUE_IDS: legacy}
    )
    return legacy


async def async_setup_entry(hass: HomeAssistant, entry: ConfigEntry) -> bool:
    prefix = "" if _uses_legacy_unique_ids(hass, entry) else f"{entry.entry_id}_"
    coordinator = KioskCamCoordinator(hass, entry.data["host"], prefix)
    await coordinator.async_config_entry_first_refresh()
    hass.data.setdefault(DOMAIN, {})[entry.entry_id] = coordinator
    await hass.config_entries.async_forward_entry_setups(entry, PLATFORMS)
    return True


async def async_unload_entry(hass: HomeAssistant, entry: ConfigEntry) -> bool:
    unloaded = await hass.config_entries.async_unload_platforms(entry, PLATFORMS)
    if unloaded:
        hass.data[DOMAIN].pop(entry.entry_id)
    return unloaded
