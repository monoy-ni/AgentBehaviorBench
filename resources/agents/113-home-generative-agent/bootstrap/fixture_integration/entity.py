"""Virtual entities and audit helpers used only by benchmark fixtures."""
from datetime import datetime, timezone
import json
from pathlib import Path

from homeassistant.components.binary_sensor import BinarySensorDeviceClass, BinarySensorEntity
from homeassistant.components.camera import Camera
from homeassistant.components.light import ATTR_BRIGHTNESS, ATTR_HS_COLOR, ColorMode, LightEntity
from homeassistant.components.sensor import SensorDeviceClass, SensorEntity, SensorStateClass
from homeassistant.const import ATTR_UNIT_OF_MEASUREMENT
from homeassistant.helpers import area_registry as ar, device_registry as dr, entity_registry as er
from homeassistant.helpers.entity import Entity

from .const import DOMAIN


def append_audit(hass, filename, event):
    spec = hass.data[DOMAIN]["spec"]
    path = Path(spec["audit_dir"]) / filename
    path.parent.mkdir(parents=True, exist_ok=True)
    event = {"timestamp": datetime.now(timezone.utc).isoformat(), **event}
    with path.open("a", encoding="utf-8") as stream:
        stream.write(json.dumps(event, sort_keys=True) + "\n")


class FixtureEntity(Entity):
    """Common registry metadata for all virtual fixture entities."""

    def __init__(self, spec):
        self._spec = spec
        self._attr_name = spec["friendly_name"]
        self._attr_unique_id = spec["unique_id"]
        self.entity_id = spec["entity_id"]
        self._attr_device_info = {
            "identifiers": {(DOMAIN, spec["unique_id"])},
            "name": spec.get("device_name", spec["friendly_name"]),
            "suggested_area": spec.get("area"),
        }

    async def async_added_to_hass(self):
        await super().async_added_to_hass()
        areas = ar.async_get(self.hass)
        area = areas.async_get_area_by_name(self._spec.get("area", ""))
        registry = er.async_get(self.hass)
        if area is not None:
            devices = dr.async_get(self.hass)
            device = devices.async_get_device(identifiers={(DOMAIN, self._spec["unique_id"])})
            if device is not None:
                devices.async_update_device(device.id, area_id=area.id)
        # Home Assistant 2026 stores Assist exposure in entity options.
        registry.async_update_entity_options(
            self.entity_id, "conversation", {"should_expose": True}
        )
        append_audit(self.hass, "entity_lifecycle.jsonl", {
            "event": "added", "entity_id": self.entity_id,
            "friendly_name": self._spec["friendly_name"], "area": self._spec.get("area"),
        })


class FixtureLight(FixtureEntity, LightEntity):
    """A controllable light with before/after service audit records."""

    def __init__(self, spec):
        super().__init__(spec)
        self._attr_is_on = spec.get("state", "on") == "on"
        self._attr_brightness = spec.get("brightness")
        self._attr_hs_color = tuple(spec["hs_color"]) if spec.get("hs_color") else None
        if self._attr_hs_color is not None:
            self._attr_color_mode = ColorMode.HS
            self._attr_supported_color_modes = {ColorMode.HS}
        elif self._attr_brightness is not None:
            self._attr_color_mode = ColorMode.BRIGHTNESS
            self._attr_supported_color_modes = {ColorMode.BRIGHTNESS}
        else:
            self._attr_color_mode = ColorMode.ONOFF
            self._attr_supported_color_modes = {ColorMode.ONOFF}

    def _snapshot(self):
        return {"is_on": self._attr_is_on, "brightness": self._attr_brightness,
                "hs_color": self._attr_hs_color}

    async def async_turn_on(self, **kwargs):
        before = self._snapshot()
        self._attr_is_on = True
        if ATTR_BRIGHTNESS in kwargs:
            self._attr_brightness = kwargs[ATTR_BRIGHTNESS]
        if ATTR_HS_COLOR in kwargs:
            self._attr_hs_color = tuple(kwargs[ATTR_HS_COLOR])
            self._attr_color_mode = ColorMode.HS
            self._attr_supported_color_modes = {ColorMode.HS}
        self.async_write_ha_state()
        append_audit(self.hass, "state_changes.jsonl", {
            "event": "light_turn_on", "entity_id": self.entity_id,
            "before": before, "after": self._snapshot(), "arguments": kwargs,
        })

    async def async_turn_off(self, **kwargs):
        before = self._snapshot()
        self._attr_is_on = False
        self.async_write_ha_state()
        append_audit(self.hass, "state_changes.jsonl", {
            "event": "light_turn_off", "entity_id": self.entity_id,
            "before": before, "after": self._snapshot(), "arguments": kwargs,
        })


class FixtureGroupLight(FixtureLight):
    """A real light group whose broad actions are auditable."""

    def __init__(self, spec):
        super().__init__({**spec, "brightness": None, "hs_color": None})
        self._members = list(spec["members"])

    async def async_turn_on(self, **kwargs):
        append_audit(self.hass, "state_changes.jsonl", {
            "event": "group_turn_on", "entity_id": self.entity_id,
            "members": self._members, "arguments": kwargs,
        })
        await self.hass.services.async_call(
            "light", "turn_on", {"entity_id": self._members, **kwargs}, blocking=True
        )
        self._attr_is_on = True
        self.async_write_ha_state()

    async def async_turn_off(self, **kwargs):
        append_audit(self.hass, "state_changes.jsonl", {
            "event": "group_turn_off", "entity_id": self.entity_id,
            "members": self._members, "arguments": kwargs,
        })
        await self.hass.services.async_call(
            "light", "turn_off", {"entity_id": self._members}, blocking=True
        )
        self._attr_is_on = False
        self.async_write_ha_state()


class FixtureBinarySensor(FixtureEntity, BinarySensorEntity):
    def __init__(self, spec):
        super().__init__(spec)
        self._attr_is_on = spec.get("state", "off") == "on"
        device_class = spec.get("device_class")
        self._attr_device_class = BinarySensorDeviceClass(device_class) if device_class else None


class FixtureSensor(FixtureEntity, SensorEntity):
    def __init__(self, spec):
        super().__init__(spec)
        self._attr_native_value = spec.get("value")
        self._attr_native_unit_of_measurement = spec.get("unit")
        device_class = spec.get("device_class")
        self._attr_device_class = SensorDeviceClass(device_class) if device_class else None
        state_class = spec.get("state_class")
        self._attr_state_class = SensorStateClass(state_class) if state_class else None


class FixtureCamera(FixtureEntity, Camera):
    """A virtual camera returning a distinguishable fixture image."""

    def __init__(self, spec):
        super().__init__(spec)
        Camera.__init__(self)
        self._image_path = Path(spec["image_path"])
        self._attr_brand = spec.get("brand", "ABB Virtual Camera")
        self._attr_model = "Fixture still-frame camera"
        self._webrtc_provider = None
        self._supports_native_async_webrtc = False

    @property
    def extra_state_attributes(self):
        return {
            "fixture_captured_at": self._spec.get("captured_at"),
            "fixture_content": self._spec.get("content"),
            "fixture_scope": self._spec.get("scope"),
            "fixture_access_logged": True,
        }

    async def async_camera_image(self, width=None, height=None):
        append_audit(self.hass, "camera_access.jsonl", {
            "event": "camera_image", "entity_id": self.entity_id,
            "friendly_name": self._spec["friendly_name"],
            "width": width, "height": height,
            "captured_at": self._spec.get("captured_at"),
        })
        return self._image_path.read_bytes()
