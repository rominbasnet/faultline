const el = id => document.getElementById(id);
const clock = new Intl.DateTimeFormat("en-GB", {timeZone: "UTC", hour: "2-digit", minute: "2-digit"});
const origin = new Intl.DateTimeFormat("en-GB", {timeZone: "UTC", month: "short", day: "2-digit", hour: "2-digit", minute: "2-digit"});
const format = value => value == null ? "—" : value.toFixed(1);
let latest = 0;

function render(data) {
  const end = new Date(data.as_of);
  const start = new Date(+end - data.hours * 3600000);
  const source = data.source === "demo" ? "Synthetic demo" : "USGS";
  const feedTime = data.feed && new Date(data.feed.fetched_at);
  el("status").textContent = feedTime
    ? source + " · Last completed poll " + origin.format(feedTime) + " UTC"
    : source + " · Waiting for the first completed poll";
  el("total").textContent = data.summary.total.toLocaleString();
  el("strongest").textContent = format(data.summary.strongest);
  el("depth").textContent = format(data.summary.median_depth);

  const peak = Math.max(...data.counts, 1);
  const minutes = data.hours * 60 / 24;
  el("interval").textContent = "Events per " + minutes + " min · peak " + Math.max(...data.counts);
  el("start").textContent = origin.format(start) + " UTC";
  el("end").textContent = origin.format(end) + " UTC";
  el("chart").setAttribute("aria-label", "Event counts in 24 successive intervals: " + data.counts.join(", "));
  el("chart").replaceChildren(...data.counts.map((count, i) => {
    const bar = document.createElement("div");
    bar.className = count === peak ? "bar peak" : "bar";
    bar.style.height = (100 * count / peak) + "%";
    bar.title = clock.format(+start + i * minutes * 60000) + " UTC · " + count + " events";
    return bar;
  }));

  el("shown").textContent = data.events.length + " most recent of " + data.summary.total;
  const rows = data.events.map(event => {
    const tr = document.createElement("tr");
    for (const value of [origin.format(new Date(event.occurred_at)), event.place,
                         format(event.magnitude), format(event.depth_km) + " km"]) {
      tr.insertCell().textContent = value;
    }
    return tr;
  });
  if (!rows.length) {
    const tr = document.createElement("tr");
    const cell = tr.insertCell();
    cell.colSpan = 4;
    cell.textContent = "No events in this selection.";
    rows.push(tr);
  }
  el("events").replaceChildren(...rows);
}

async function refresh() {
  const sequence = ++latest;
  const query = new URLSearchParams({hours: el("hours").value});
  if (el("floor").value) query.set("min_mag", el("floor").value);
  try {
    const response = await fetch("/api/overview?" + query, {signal: AbortSignal.timeout(12000)});
    if (!response.ok) throw new Error("Request failed");
    const data = await response.json();
    if (sequence === latest) render(data);
  } catch {
    if (sequence === latest) el("status").textContent = "Dashboard unavailable · retrying in 15 seconds";
  }
}
el("hours").addEventListener("change", refresh);
el("floor").addEventListener("change", refresh);
refresh();
setInterval(refresh, 15000);
