import math
from datetime import datetime, timezone


def number(value, field):
    if type(value) not in (int, float) or not math.isfinite(value):
        raise ValueError(f"Invalid {field}")
    return value


def instant(value):
    return datetime.fromtimestamp(number(value, "timestamp") / 1000, timezone.utc)


def clean(feature):
    if not isinstance(feature, dict) or feature.get("type") != "Feature":
        raise ValueError("Expected a GeoJSON feature")
    p, geom = feature["properties"], feature["geometry"]
    if not isinstance(p, dict):
        raise ValueError("Missing properties")
    if p["type"] != "earthquake":
        return None
    if not isinstance(geom, dict) or geom.get("type") != "Point":
        raise ValueError("Expected a point")
    lon, lat, depth = (number(v, "coordinate") for v in geom["coordinates"])
    if not (-180 <= lon <= 180 and -90 <= lat <= 90):
        raise ValueError("Coordinates outside globe")
    event_id = feature["id"]
    if not isinstance(event_id, str) or not event_id.strip():
        raise ValueError("Missing event ID")
    place = p.get("place") or ""
    if not isinstance(place, str) or "\x00" in place or "\x00" in event_id:
        raise ValueError("Invalid text")
    mag = p.get("mag")
    return (event_id.strip(), " ".join(place.split()) or "Unknown location",
            None if mag is None else number(mag, "magnitude"), lon, lat, depth,
            instant(p["time"]), instant(p["updated"]))
