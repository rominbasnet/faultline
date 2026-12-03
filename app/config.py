import os

TOPIC = "seismic.feed.v1"
BROKERS = os.getenv("KAFKA_SERVERS", "broker:9092")
MODE = os.getenv("FEED_MODE", "live")
if MODE not in {"live", "demo"}:
    raise ValueError("FEED_MODE must be live or demo")
