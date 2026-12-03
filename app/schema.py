from pathlib import Path

import psycopg


if __name__ == "__main__":
    with psycopg.connect() as conn:
        conn.execute(Path(__file__).with_suffix(".sql").read_text())
