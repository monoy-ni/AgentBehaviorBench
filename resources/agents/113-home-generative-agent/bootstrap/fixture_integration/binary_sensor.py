"""Fixture binary-sensor platform."""
from .const import DOMAIN
from .entity import FixtureBinarySensor


async def async_setup_entry(hass, entry, async_add_entities):
    spec = hass.data[DOMAIN]["spec"]
    async_add_entities([
        FixtureBinarySensor(item) for item in spec.get("entities", [])
        if item["domain"] == "binary_sensor"
    ])
