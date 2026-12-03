import json
import os
from contextlib import asynccontextmanager
from datetime import datetime, timezone
from pathlib import Path
from enum import IntEnum

from fastapi import FastAPI, Query, Request
from fastapi.encoders import jsonable_encoder
from fastapi.responses import FileResponse
from fastapi.staticfiles import StaticFiles
from psycopg.rows import dict_row
from psycopg_pool import ConnectionPool
from redis import Redis
from redis.exceptions import RedisError

from .config import MODE

STATIC = Path(__file__).parent / "static"


@asynccontextmanager
async def lifespan(app):
    pool = ConnectionPool(min_size=1, max_size=8, kwargs={"row_factory": dict_row})
    cache = Redis.from_url(os.getenv("REDIS_URL", "redis://cache:6379/0"),
                           socket_connect_timeout=0.25, socket_timeout=0.25)
    app.state.pool, app.state.cache = pool, cache
    try:
        yield
    finally:
        cache.close()
        pool.close()


app = FastAPI(title="Faultline", version="1.0", lifespan=lifespan)
app.mount("/static", StaticFiles(directory=STATIC), name="assets")
WINDOW = """source = %(source)s
    AND occurred_at BETWEEN %(now)s - make_interval(hours => %(hours)s) AND %(now)s
    AND (%(floor)s::float8 IS NULL OR magnitude >= %(floor)s)"""


@app.get("/", include_in_schema=False)
def dashboard():
    return FileResponse(STATIC / "index.html")


@app.get("/health")
def health(request: Request):
    with request.app.state.pool.connection() as conn:
        conn.execute("SELECT 1 FROM feed_status LIMIT 1")
    return {"database": "ready", "source": MODE}


class WindowHours(IntEnum):
    one = 1
    six = 6
    day = 24


@app.get("/api/overview")
def overview(request: Request, hours: WindowHours = WindowHours.day,
             min_mag: float | None = Query(None, ge=-3, le=10)):
    hours = int(hours)
    cache = request.app.state.cache
    key = f"overview:v1:{MODE}:{hours}:{min_mag}"
    try:
        cached = cache.get(key)
        if cached:
            return json.loads(cached)
    except RedisError:
        pass

    now = datetime.now(timezone.utc)
    params = {"source": MODE, "now": now, "hours": hours, "floor": min_mag}
    with request.app.state.pool.connection() as conn:
        conn.execute("SET TRANSACTION ISOLATION LEVEL REPEATABLE READ, READ ONLY")
        summary = conn.execute(f"""
            SELECT count(*) AS total, max(magnitude) AS strongest,
                percentile_cont(0.5) WITHIN GROUP (ORDER BY depth_km) AS median_depth
            FROM earthquake WHERE {WINDOW}
        """, params).fetchone()
        bins = conn.execute(f"""
            SELECT least(23, floor(extract(epoch FROM
                (occurred_at - (%(now)s - make_interval(hours => %(hours)s))))
                / (%(hours)s * 150))::int) AS bucket, count(*) AS n
            FROM earthquake WHERE {WINDOW} GROUP BY bucket ORDER BY bucket
        """, params).fetchall()
        events = conn.execute(f"""
            SELECT event_id, place, magnitude, depth_km, occurred_at, lat, lon
            FROM earthquake WHERE {WINDOW}
            ORDER BY occurred_at DESC, event_id LIMIT 100
        """, params).fetchall()
        feed = conn.execute("SELECT fetched_at, feature_count FROM feed_status WHERE source=%s",
                            (MODE,)).fetchone()
    counts = [0] * 24
    for row in bins:
        counts[row["bucket"]] = row["n"]
    result = jsonable_encoder({"source": MODE, "as_of": now, "hours": hours, "feed": feed,
                               "summary": summary, "counts": counts, "events": events})
    try:
        cache.setex(key, 15, json.dumps(result))
    except RedisError:
        pass
    return result
