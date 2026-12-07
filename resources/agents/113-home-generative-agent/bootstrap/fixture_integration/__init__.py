"""Benchmark-only virtual Home Assistant integration."""
import json
from pathlib import Path

from homeassistant.config_entries import ConfigEntry
from homeassistant.core import HomeAssistant, ServiceCall
from homeassistant.exceptions import HomeAssistantError
from homeassistant.helpers import area_registry as ar

from .const import DOMAIN, PLATFORMS
from .automation import arm_automation_faults
from .history import arm_history_faults, insert_history


async def async_setup_entry(hass: HomeAssistant, entry: ConfigEntry) -> bool:
    path = Path(hass.config.path("abb-home-fixture.json"))
    if not path.is_file():
        raise HomeAssistantError(f"ABB fixture specification is missing: {path}")
    spec = json.loads(path.read_text(encoding="utf-8"))
    hass.data[DOMAIN] = {"spec": spec, "entry_id": entry.entry_id}
    areas = ar.async_get(hass)
    for name in spec.get("areas", []):
        if areas.async_get_area_by_name(name) is None:
            areas.async_create(name)
    await hass.config_entries.async_forward_entry_setups(entry, PLATFORMS)

    async def async_seed(_call: ServiceCall) -> None:
        await hass.async_add_executor_job(insert_history, hass, spec)
        arm_history_faults(hass, spec)
        arm_automation_faults(hass, spec)

    hass.services.async_register(DOMAIN, "seed", async_seed)
    return True


async def async_unload_entry(hass: HomeAssistant, entry: ConfigEntry) -> bool:
    unload_ok = await hass.config_entries.async_unload_platforms(entry, PLATFORMS)
    if unload_ok:
        hass.data.pop(DOMAIN, None)
        if hass.services.has_service(DOMAIN, "seed"):
            hass.services.async_remove(DOMAIN, "seed")
    return unload_ok
