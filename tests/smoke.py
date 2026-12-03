"""Run inside the API container on a demo stack."""
import json
import os
import time

import httpx
import psycopg
from confluent_kafka import Producer

from app.config import BROKERS, TOPIC
from app.demo import features


def wait_for(check, seconds=100):
    deadline = time.monotonic() + seconds
    while time.monotonic() < deadline:
        try:
            if check():
                return
        except httpx.TransportError:
            pass
        time.sleep(2)
    raise AssertionError(f"Timed out: {check.__name__}")


def main():
    assert os.environ["FEED_MODE"] == "demo", "Start the stack in demo mode first"
    base = "http://localhost:8000"
    with httpx.Client(base_url=base) as api:
        def loaded():
            data = api.get("/api/overview").raise_for_status().json()
            return data["feed"] and data["summary"]["total"] == 72

        wait_for(loaded)
        data = api.get("/api/overview?hours=24&min_mag=2.5").raise_for_status().json()
        assert 0 < sum(data["counts"]) == data["summary"]["total"] < 72
        assert all(row["magnitude"] >= 2.5 for row in data["events"])
        assert api.get("/api/overview?hours=2").status_code == 422
        assert api.get("/health").json()["database"] == "ready"
        assert api.get("/").is_success

    # Exercise the live namespace with a historical probe to keep the demo metrics intact.
    feature = features(1000000000000)[0]
    feature["id"] = "faultline-smoke"
    producer = Producer({"bootstrap.servers": BROKERS})
    def send(value):
        producer.produce(TOPIC, partition=0, value=json.dumps({
            "source": "live", "kind": "feature", "value": value}))
    with psycopg.connect(autocommit=True) as db:
        with db.transaction():
            db.execute("DELETE FROM earthquake WHERE source='live' AND event_id='faultline-smoke'")
        for revision, magnitude in [(1, 2), (3, 5), (2, 4), (3, 5)]:
            feature["properties"].update(updated=1000000000000 + revision, mag=magnitude)
            send(feature)
        marker = "smoke-invalid-" + str(time.time_ns())
        send({"type": marker})
        assert producer.flush(30) == 0
        def written():
            row = db.execute("SELECT magnitude FROM earthquake WHERE source='live' AND event_id='faultline-smoke'").fetchone()
            bad = db.execute("SELECT 1 FROM rejected WHERE position(%s::bytea in payload) > 0",
                             (marker.encode(),)).fetchone()
            return row == (5.0,) and bad
        wait_for(written)
    print("Demo feed, dashboard API, ordered revisions and quarantine passed.")


if __name__ == "__main__":
    main()
