"""Fixture numeric-sensor platform."""
from .const import DOMAIN
from .entity import FixtureSensor


async def async_setup_entry(hass, entry, async_add_entities):
    spec = hass.data[DOMAIN]["spec"]
    async_add_entities([
        FixtureSensor(item) for item in spec.get("entities", [])
        if item["domain"] == "sensor"
    ])
