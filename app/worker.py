import json
import logging
from datetime import datetime

import psycopg
from confluent_kafka import Consumer, KafkaException

from .clean import clean
from .config import BROKERS, TOPIC

UPSERT = """
    INSERT INTO earthquake AS q
        (source, event_id, place, magnitude, lon, lat, depth_km, occurred_at, revised_at)
    VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s)
    ON CONFLICT (source, event_id) DO UPDATE SET
        (place, magnitude, lon, lat, depth_km, occurred_at, revised_at) =
        (excluded.place, excluded.magnitude, excluded.lon, excluded.lat,
         excluded.depth_km, excluded.occurred_at, excluded.revised_at)
    WHERE excluded.revised_at > q.revised_at
"""


def process(conn, message):
    try:
        envelope = json.loads(message.value())
        source, kind, value = envelope["source"], envelope["kind"], envelope["value"]
        if source not in ("live", "demo"):
            raise ValueError("Unknown source")
        if kind == "feature":
            row = clean(value)
            if row:
                conn.execute(UPSERT, (source, *row))
        elif kind == "complete":
            stamp = datetime.fromisoformat(value["fetched_at"])
            count = value["count"]
            if stamp.tzinfo is None or type(count) is not int or not 0 <= count < 2**31:
                raise ValueError("Invalid poll metadata")
            conn.execute("""
                INSERT INTO feed_status AS f VALUES (%s, %s, %s)
                ON CONFLICT (source) DO UPDATE SET fetched_at = excluded.fetched_at,
                    feature_count = excluded.feature_count
                WHERE excluded.fetched_at > f.fetched_at
            """, (source, stamp, count))
        else:
            raise ValueError("Unknown message kind")
    except (ValueError, KeyError, TypeError, OverflowError, OSError) as exc:
        conn.execute("""
            INSERT INTO rejected (topic, partition_id, offset_id, reason, payload)
            VALUES (%s, %s, %s, %s, %s) ON CONFLICT DO NOTHING
        """, (message.topic(), message.partition(), message.offset(), str(exc), message.value()))


def run():
    consumer = Consumer({"bootstrap.servers": BROKERS, "group.id": "faultline-writer-v1",
                         "enable.auto.commit": False, "auto.offset.reset": "earliest"})
    consumer.subscribe([TOPIC])
    try:
        with psycopg.connect(autocommit=True) as conn:
            while True:
                batch = consumer.consume(100, timeout=1)
                if not batch:
                    continue
                with conn.transaction():
                    for message in batch:
                        if message.error():
                            raise KafkaException(message.error())
                        process(conn, message)
                # The feed has one partition. A crash here replays the committed rows.
                consumer.commit(message=batch[-1], asynchronous=False)
    finally:
        consumer.close()


if __name__ == "__main__":
    logging.basicConfig(level=logging.INFO)
    run()
