# Faultline

Faultline collects earthquakes from the USGS feed and shows them on a local dashboard. Pick a time window and a minimum magnitude to see how many earthquakes occurred, when they happened, and how deep they were.

The interesting part is the second poll. Most earthquakes in the feed are already in the database, and some have been revised. If USGS changes a magnitude from 4.1 to 4.3, the dashboard should show the correction and still count one earthquake.

## Run it locally

You'll need Docker with Compose. Open a terminal in the folder containing `compose.yaml` and run

```sh
docker compose up --build -d
```

Open [the dashboard](http://localhost:8000). Once the worker finishes the first batch, you'll see a **Last completed poll** time. The producer checks USGS about once a minute, and the dashboard refreshes every 15 seconds.

To stop Faultline and keep its data for next time, run `docker compose stop`.

## How the pipeline works

1. **Collect.** A Python producer reads the [USGS past-day earthquake feed](https://earthquake.usgs.gov/earthquakes/feed/v1.0/summary/all_day.geojson) and sends each record to Kafka.
2. **Clean.** A worker checks coordinates, tidies place names, and converts timestamps to UTC. Missing magnitudes stay empty. Malformed records go into the PostgreSQL `rejected` table with a reason.
3. **Store.** PostgreSQL keeps one row per source and event ID. A newer revision updates that row. The worker commits its Kafka offset after the database write succeeds, so it can safely process the same message again after a restart.
4. **Serve.** FastAPI calculates the event count, strongest magnitude, median depth, and frequency chart. Redis caches each filter combination for 15 seconds. The chart covers all matching events, and the table shows the latest 100.

To see the data behind the dashboard, try [earthquakes of magnitude 2.5 or greater in the past six hours](http://localhost:8000/api/overview?hours=6&min_mag=2.5). You can change the parameters in the [interactive API docs](http://localhost:8000/docs).

## Try the demo

Create a `.env` file next to `compose.yaml` and add this line:

```dotenv
FEED_MODE=demo
```

Run `docker compose up --build -d` again. The producer now sends 72 synthetic earthquakes through the same pipeline. Open the 24-hour view with all magnitudes selected and wait for another poll. The count should still be 72.

To see what Kafka contributes, run `docker compose stop worker` and leave the producer running for a minute. The completed-poll time on the dashboard holds steady while messages accumulate. Run `docker compose start worker` and watch the timestamp catch up.

To return to live data, set `FEED_MODE=live` and rerun Compose.

## Tests

Run the cleaning tests from the project folder:

```sh
python3 -m unittest discover -s tests -v
```

With the demo stack running, check the full pipeline:

```sh
docker compose exec -T api python -m tests.smoke
```

The smoke test checks the filters and chart totals. It also sends a magnitude correction followed by an older revision, then checks that PostgreSQL kept the corrected value. A malformed record exercises the rejection path.

## Troubleshooting

**Port 8000 is already allocated.** Run `docker ps` and look for `:8000->` in the ports column. If you recognize that container and want to stop it, run `docker stop NAME` using its actual name. Then retry `docker compose up -d`.

**The dashboard is empty.** Select the 24-hour window and all magnitudes. If there's still no completed-poll time, check whether the producer fetched the feed and the worker processed it:

```sh
docker compose logs --tail=50 producer worker
```

## Future work

- [ ] **Export filtered events to CSV.** I'd like to open the six-hour view in a spreadsheet. The export should use the selected time window and magnitude threshold and include every matching event, even when the table only shows 100.
- [ ] **Add an earthquake map.** Faultline already stores latitude and longitude for each event. Clicking a point could show its magnitude, depth, and time in UTC.
- [ ] **Fill gaps after downtime.** The live feed covers the past day. If the stack is off for a weekend, I'd like to give it a date range and fetch the missing events from the USGS catalog. Those records should pass through the same cleaning and revision checks as the live feed.

If you'd like to contribute, the CSV export is a good place to start. In demo mode, select the 24-hour window and all magnitudes. The export should contain 72 event rows. Then select M 2.5+ and check that the new row count matches the dashboard total.