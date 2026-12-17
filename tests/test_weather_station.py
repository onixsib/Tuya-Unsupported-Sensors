"""Weather station shadow payloads and coordinator updates."""

from types import SimpleNamespace

from custom_components.tuya_unsupported_sensors.weather_station import (
    WeatherStationSensor,
    battery_levels,
    station_fields,
)

SAMPLE = {"intemp": 265, "inhum": 410, "ch1temp": -160, "ch1hum": 740,
          "com": "comfortable", "battery": "AAQBBAL/A/8="}


def test_battery_levels():
    assert battery_levels(SAMPLE["battery"]) == {0: 4, 1: 4, 2: None, 3: None}
    assert battery_levels("AwAC/wECAAE=") == {3: 0, 2: None, 1: 2, 0: 1}


def test_bad_battery_packets():
    for value in (None, 42, "not base64!!", "AAQ=", "AAAAAAAAAAA=", "AAQBBAL/CP8="):
        assert battery_levels(value) == {}


def test_station_detection():
    assert not station_fields({"com": "dry", "battery": SAMPLE["battery"]})
    assert station_fields(dict(SAMPLE, battery=50)) == [("com", None)]
    assert len(station_fields(SAMPLE)) == 5


def test_station_updates():
    data = SAMPLE.copy()
    coordinator = SimpleNamespace(data={"sample": data}, last_update_success=True)
    entities = [
        WeatherStationSensor(coordinator, "sample", "Test", code, channel)
        for code, channel in station_fields(data)
    ]
    assert len({entity.unique_id for entity in entities}) == 5
    assert [entity.native_value for entity in entities] == ["comfortable", 4, 4, None, None]
    assert entities[1].native_unit_of_measurement is None
    for value in ("dry", "moist", "na", "unrecognized"):
        data["com"] = value
        assert entities[0].native_value == (value if value in ("dry", "moist") else None)
    data.clear()
    assert all(entity.native_value is None for entity in entities)
