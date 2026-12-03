CREATE TABLE IF NOT EXISTS earthquake (
    source text NOT NULL,
    event_id text NOT NULL,
    place text NOT NULL,
    magnitude double precision,
    lon double precision NOT NULL CHECK (lon BETWEEN -180 AND 180),
    lat double precision NOT NULL CHECK (lat BETWEEN -90 AND 90),
    depth_km double precision NOT NULL,
    occurred_at timestamptz NOT NULL,
    revised_at timestamptz NOT NULL,
    PRIMARY KEY (source, event_id)
);
CREATE INDEX IF NOT EXISTS quake_time ON earthquake (source, occurred_at DESC);
CREATE TABLE IF NOT EXISTS feed_status (
    source text PRIMARY KEY,
    fetched_at timestamptz NOT NULL,
    feature_count integer NOT NULL
);
CREATE TABLE IF NOT EXISTS rejected (
    topic text NOT NULL,
    partition_id integer NOT NULL,
    offset_id bigint NOT NULL,
    reason text NOT NULL,
    payload bytea,
    received_at timestamptz NOT NULL DEFAULT now(),
    PRIMARY KEY (topic, partition_id, offset_id)
);
