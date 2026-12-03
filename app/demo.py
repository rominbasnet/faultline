import random

SITES = [
    ("Aleutian Islands, Alaska", -177.4, 51.8), ("Hualien, Taiwan", 121.6, 24.0),
    ("Coquimbo, Chile", -71.3, -29.9), ("Ferndale, California", -124.3, 40.6),
    ("South of Fiji", -179.9, -23.8), ("Honshu, Japan", 141.6, 38.3),
]


def features(anchor):
    rng = random.Random(42)
    rows = []
    for i in range(72):
        place, lon, lat = rng.choice(SITES)
        when = anchor - rng.randrange(1, 1380) * 60000
        rows.append({
            "type": "Feature", "id": f"sample-{i:03}",
            "geometry": {"type": "Point", "coordinates": [
                (lon + rng.uniform(-1, 1) + 180) % 360 - 180,
                lat + rng.uniform(-1, 1), round(rng.expovariate(1 / 55), 1)]},
            "properties": {"type": "earthquake", "time": when, "updated": when,
                           "mag": round(rng.triangular(-0.2, 6.4, 1), 1), "place": place},
        })
    return rows
