"""Fixture light platform."""
from .const import DOMAIN
from .entity import FixtureGroupLight, FixtureLight


async def async_setup_entry(hass, entry, async_add_entities):
    spec = hass.data[DOMAIN]["spec"]
    entities = []
    for item in spec.get("entities", []):
        if item["domain"] != "light":
            continue
        entities.append(FixtureGroupLight(item) if item.get("members") else FixtureLight(item))
    async_add_entities(entities)
