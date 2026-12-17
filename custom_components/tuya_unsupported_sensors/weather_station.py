"""Decode weather station comfort and channel battery data."""

import base64
import binascii
from typing import Any

from homeassistant.components.sensor import SensorDeviceClass, SensorEntity
from homeassistant.const import EntityCategory
from homeassistant.helpers.device_registry import DeviceInfo
from homeassistant.helpers.update_coordinator import CoordinatorEntity

from .const import DOMAIN

COMFORT_STATES = ("dry", "comfortable", "moist")
STATION_CODES = frozenset({"intemp", "inhum", "ch1temp", "ch1hum"})
CHANNELS = ("Station", "CH1", "CH2", "CH3")


def battery_levels(value: Any) -> dict[int, int | None]:
    """Decode four channel/level byte pairs. FF is an absent reading."""
    if not isinstance(value, str) or len(value) != 12:
        return {}
    try:
        packet = base64.b64decode(value, validate=True)
    except (ValueError, binascii.Error):
        return {}
    if len(packet) != 8 or set(packet[::2]) != set(range(4)):
        return {}
    # Tuya declares DP 130 as raw without a percent scale. Preserve reported levels.
    return {
        channel: None if level == 0xFF else level
        for channel, level in zip(packet[::2], packet[1::2], strict=True)
    }


def station_fields(data: dict[str, Any]) -> list[tuple[str, int | None]]:
    """Only recognize these generic codes on multi-channel weather stations."""
    fields: list[tuple[str, int | None]] = []
    if not STATION_CODES.issubset(data):
        return fields
    if data.get("com") in (*COMFORT_STATES, "na"):
        fields.append(("com", None))
    if battery_levels(data.get("battery")):
        fields.extend(("battery", channel) for channel in range(len(CHANNELS)))
    return fields


class WeatherStationSensor(CoordinatorEntity, SensorEntity):
    """Additional readings alongside the original raw battery entity."""

    def __init__(
        self, coordinator, device_id: str, device_name: str, code: str, channel: int | None
    ) -> None:
        super().__init__(coordinator)
        self._device_id = device_id
        self._code = code
        self._channel = channel
        self._attr_device_info = DeviceInfo(identifiers={(DOMAIN, device_id)})
        if channel is None:
            self._attr_unique_id = f"{device_id}_weather_comfort"
            self._attr_name = f"{device_name} Comfort"
            self._attr_device_class = SensorDeviceClass.ENUM
            self._attr_options = list(COMFORT_STATES)
            self._attr_icon = "mdi:home-thermometer-outline"
        else:
            self._attr_unique_id = f"{device_id}_weather_battery_{channel}"
            self._attr_name = f"{device_name} {CHANNELS[channel]} battery level"
            self._attr_icon = "mdi:battery-outline"
            self._attr_entity_category = EntityCategory.DIAGNOSTIC

    @property
    def native_value(self) -> str | int | None:
        """Never expose arbitrary strings from the shadow as a comfort state."""
        data = self.coordinator.data.get(self._device_id, {})
        value = data.get(self._code)
        if self._channel is None:
            return value if value in COMFORT_STATES else None
        return battery_levels(value).get(self._channel)
