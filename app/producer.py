import json
import logging
import os
import time
from datetime import datetime, timezone

import httpx
from confluent_kafka import Producer

from . import demo
from .config import BROKERS, MODE, TOPIC

URL = "https://earthquake.usgs.gov/earthquakes/feed/v1.0/summary/all_day.geojson"
log = logging.getLogger("feed")


def publish(producer, records, fetched):
    failures = []

    def delivered(err, message):
        if err:
            failures.append(str(err))

    def send(kind, value):
        body = json.dumps({"source": MODE, "kind": kind, "value": value})
        while True:
            try:
                producer.produce(TOPIC, value=body, partition=0, on_delivery=delivered)
                return
            except BufferError:
                producer.poll(0.5)

    def drain():
        if producer.flush(45) or failures:
            raise RuntimeError(f"Delivery incomplete: {failures[:1]}")

    for record in records:
        send("feature", record)
    drain()
    send("complete", {"fetched_at": fetched.isoformat(), "count": len(records)})
    drain()


def run():
    interval = max(10, int(os.getenv("POLL_SECONDS", "60")))
    producer = Producer({"bootstrap.servers": BROKERS, "enable.idempotence": True,
                         "message.timeout.ms": 30000})
    with httpx.Client(timeout=20, headers={"User-Agent": "Faultline-portfolio/1.0"}) as client:
        while True:
            try:
                fetched = datetime.now(timezone.utc)
                if MODE == "demo":
                    records = demo.features(int(fetched.timestamp() // 3600) * 3600000)
                else:
                    response = client.get(URL)
                    response.raise_for_status()
                    records = response.json()["features"]
                    if not isinstance(records, list):
                        raise ValueError("Expected a feature list")
                publish(producer, records, fetched)
                log.info("Published %d %s features", len(records), MODE)
            except (httpx.HTTPError, ValueError, KeyError, TypeError, RuntimeError):
                log.exception("Poll failed; retrying next interval")
            time.sleep(interval)


if __name__ == "__main__":
    logging.basicConfig(level=logging.INFO)
    run()
