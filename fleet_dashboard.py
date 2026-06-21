#!/usr/bin/env python3
"""
Reads fleet_status.csv and builds fleet_dashboard.html.

The output is one HTML file with everything inline, so it opens in any
browser with no server and no internet. Stdlib only.

    python fleet_dashboard.py [input.csv] [output.html]
"""

import csv
import html
import math
import sys
from datetime import datetime
from pathlib import Path

# Known statuses plus an "unknown" bucket for anything the feed throws at us
# that the spec didn't list (e.g. "maintenance"). Order drives the summary cards.
STATUS_META = {
    "active":      {"label": "Active",      "color": "#22c55e", "blurb": "Moving / reporting normally"},
    "idle":        {"label": "Idle",        "color": "#3b82f6", "blurb": "Parked but online"},
    "low_battery": {"label": "Low Battery", "color": "#f59e0b", "blurb": "Needs charging soon"},
    "offline":     {"label": "Offline",     "color": "#ef4444", "blurb": "No recent contact"},
    "unknown":     {"label": "Other",       "color": "#8b5cf6", "blurb": "Unrecognised status"},
}

DATE_FMT = "%Y-%m-%d %H:%M:%S"


def _parse_float(value, lo=None, hi=None):
    """Parse value as a float in [lo, hi], or None if it's junk."""
    try:
        num = float(value)
    except (TypeError, ValueError):
        return None
    if math.isnan(num) or math.isinf(num):
        return None
    if lo is not None and num < lo:
        return None
    if hi is not None and num > hi:
        return None
    return num


def _parse_dt(value):
    try:
        return datetime.strptime((value or "").strip(), DATE_FMT)
    except (TypeError, ValueError):
        return None


def load_devices(csv_path):
    """Read the CSV into cleaned rows, collecting any data issues per row."""
    devices = []
    with csv_path.open(newline="", encoding="utf-8-sig") as fh:
        reader = csv.DictReader(fh)
        for row in reader:
            device_id = (row.get("device_id") or "").strip()
            if not device_id:
                continue  # a row with no id is unusable

            issues = []

            name = (row.get("name") or "").strip()
            if not name:
                name = "(unnamed)"
                issues.append("missing name")

            raw_status = (row.get("status") or "").strip().lower()
            if raw_status in STATUS_META and raw_status != "unknown":
                status = raw_status
            elif raw_status:
                status = "unknown"
                issues.append(f"unrecognised status '{raw_status}'")
            else:
                status = "unknown"
                issues.append("missing status")

            # Battery: must be a sane 0-100 percentage.
            raw_batt = (row.get("battery_pct") or "").strip()
            battery = _parse_float(raw_batt, lo=0, hi=100)
            if battery is None and raw_batt != "":
                issues.append(f"invalid battery '{raw_batt}'")
            elif battery is None:
                issues.append("missing battery")

            lat = _parse_float(row.get("lat"), lo=-90, hi=90)
            lon = _parse_float(row.get("lon"), lo=-180, hi=180)
            if lat is None or lon is None:
                issues.append("missing / invalid coordinates")

            last_seen = _parse_dt(row.get("last_seen"))
            if last_seen is None:
                issues.append("invalid last_seen")

            location = (row.get("location") or "").strip() or "Unknown"

            devices.append({
                "device_id": device_id,
                "name": name,
                "status": status,
                "raw_status": raw_status,
                "battery": battery,
                "lat": lat,
                "lon": lon,
                "last_seen": last_seen,
                "location": location,
                "issues": issues,
            })
    return devices


def reference_now(devices):
    # The CSV is a snapshot, so wall-clock time would make everything look
    # months stale. Anchor "now" to the most recent realistic ping instead
    # (skip future-dated ones). Fall back to the real clock if nothing fits.
    wall = datetime.now()
    valid = [d["last_seen"] for d in devices if d["last_seen"] and d["last_seen"] <= wall]
    return max(valid) if valid else wall


def humanise_age(delta_seconds):
    # Seconds -> "2h 15m ago" style text.
    if delta_seconds < 0:
        return "in the future"
    mins = int(delta_seconds // 60)
    if mins < 1:
        return "just now"
    if mins < 60:
        return f"{mins}m ago"
    hours, mins = divmod(mins, 60)
    if hours < 24:
        return f"{hours}h {mins}m ago"
    days, hours = divmod(hours, 24)
    return f"{days}d {hours}h ago"


# Map drawing. We can't pull tiles (must be offline + self-contained), so the
# map is a hand-traced outline of Australia drawn as inline SVG. Coordinates
# below are (lon, lat) vertices of the coastline - low detail on purpose.
MAINLAND = [
    (142.5, -10.7), (141.6, -12.7), (140.9, -17.3), (139.5, -17.0),
    (137.0, -16.0), (135.5, -14.8), (136.8, -12.2), (132.5, -11.2),
    (130.0, -12.5), (129.0, -14.8), (127.0, -14.0), (125.0, -14.0),
    (122.0, -17.5), (121.0, -19.5), (119.0, -20.0), (116.0, -20.8),
    (114.5, -21.8), (113.5, -22.5), (114.0, -26.0), (113.5, -28.0),
    (115.0, -30.5), (115.7, -33.0), (115.0, -34.4), (117.0, -35.1),
    (120.0, -33.9), (123.0, -33.9), (126.0, -32.3), (129.0, -31.6),
    (132.0, -32.0), (134.5, -33.0), (135.5, -34.8), (137.0, -35.0),
    (137.8, -35.5), (138.5, -35.6), (139.5, -37.0), (140.0, -37.5),
    (143.5, -38.8), (144.5, -38.4), (146.3, -39.0), (148.0, -37.8),
    (150.0, -37.5), (150.8, -35.0), (151.5, -33.0), (153.0, -31.0),
    (153.6, -28.6), (153.4, -25.0), (151.0, -24.0), (149.5, -22.5),
    (148.0, -20.5), (146.3, -19.0), (145.8, -17.0), (145.5, -15.0),
    (143.5, -13.5), (142.5, -10.7),
]
TASMANIA = [
    (144.7, -40.7), (148.3, -40.8), (148.3, -43.0), (146.5, -43.6),
    (145.5, -42.5), (144.7, -40.7),
]

# Projection window covering the continent (with a little margin).
LON_MIN, LON_MAX = 112.0, 155.0
LAT_MIN, LAT_MAX = -44.5, -10.0
MAP_W, MAP_H = 760, 640
PAD = 20


def _project(lon, lat):
    # Equirectangular projection into the SVG box, with longitude squashed by
    # cos(latitude) so the continent doesn't look stretched sideways.
    cos_mid = math.cos(math.radians((LAT_MIN + LAT_MAX) / 2))
    lon_span = (LON_MAX - LON_MIN) * cos_mid
    lat_span = LAT_MAX - LAT_MIN
    scale = min((MAP_W - 2 * PAD) / lon_span, (MAP_H - 2 * PAD) / lat_span)

    draw_w = lon_span * scale
    draw_h = lat_span * scale
    off_x = (MAP_W - draw_w) / 2
    off_y = (MAP_H - draw_h) / 2

    x = off_x + (lon - LON_MIN) * cos_mid * scale
    y = off_y + (LAT_MAX - lat) * scale  # flip: north is up
    return x, y


def _poly_points(coords):
    return " ".join(f"{x:.1f},{y:.1f}" for x, y in (_project(lo, la) for lo, la in coords))


def build_map_svg(devices):
    parts = [
        f'<svg viewBox="0 0 {MAP_W} {MAP_H}" class="map" '
        'xmlns="http://www.w3.org/2000/svg" role="img" '
        'aria-label="Map of Australia with device locations">'
    ]
    parts.append(f'<polygon points="{_poly_points(MAINLAND)}" class="land"/>')
    parts.append(f'<polygon points="{_poly_points(TASMANIA)}" class="land"/>')

    # Plot located devices. Draw offline/low-battery last so they sit on top.
    priority = {"active": 0, "idle": 1, "unknown": 2, "low_battery": 3, "offline": 4}
    plotted = [d for d in devices if d["lat"] is not None and d["lon"] is not None]
    plotted.sort(key=lambda d: priority.get(d["status"], 0))

    for d in plotted:
        x, y = _project(d["lon"], d["lat"])
        color = STATUS_META[d["status"]]["color"]
        batt = "N/A" if d["battery"] is None else f"{int(round(d['battery']))}%"
        tip = html.escape(f"{d['device_id']} — {d['name']} | "
                          f"{STATUS_META[d['status']]['label']} | {batt} | {d['location']}")
        parts.append(
            f'<circle cx="{x:.1f}" cy="{y:.1f}" r="6" fill="{color}" '
            f'class="dot" stroke="#0b1220" stroke-width="1.5">'
            f'<title>{tip}</title></circle>'
        )
    parts.append("</svg>")

    unlocated = len(devices) - len(plotted)
    return "".join(parts), len(plotted), unlocated


def battery_cell(battery):
    if battery is None:
        return '<span class="muted">N/A</span>'
    pct = int(round(battery))
    if pct >= 50:
        bar = "#22c55e"
    elif pct >= 20:
        bar = "#f59e0b"
    else:
        bar = "#ef4444"
    return (
        f'<div class="batt"><div class="batt-track">'
        f'<div class="batt-fill" style="width:{pct}%;background:{bar}"></div></div>'
        f'<span class="batt-num">{pct}%</span></div>'
    )


def render_html(devices, ref_now):
    # Summary counts.
    counts = {key: 0 for key in STATUS_META}
    for d in devices:
        counts[d["status"]] += 1
    total = len(devices)

    summary_cards = []
    for key, meta in STATUS_META.items():
        if key == "unknown" and counts[key] == 0:
            continue  # don't show the catch-all card unless it's needed
        summary_cards.append(
            f'<div class="card" style="--accent:{meta["color"]}">'
            f'<div class="card-count">{counts[key]}</div>'
            f'<div class="card-label">{meta["label"]}</div>'
            f'<div class="card-blurb">{html.escape(meta["blurb"])}</div></div>'
        )

    map_svg, n_plotted, n_unlocated = build_map_svg(devices)

    # Device table rows, sorted by status severity then staleness.
    severity = {"offline": 0, "low_battery": 1, "unknown": 2, "idle": 3, "active": 4}

    def sort_key(d):
        age = (ref_now - d["last_seen"]).total_seconds() if d["last_seen"] else float("inf")
        return (severity.get(d["status"], 5), -age)

    rows = []
    for d in sorted(devices, key=sort_key):
        meta = STATUS_META[d["status"]]
        if d["last_seen"]:
            age_secs = (ref_now - d["last_seen"]).total_seconds()
            age_txt = humanise_age(age_secs)
            seen_title = d["last_seen"].strftime(DATE_FMT)
            stale = age_secs > 6 * 3600  # >6h with no contact
        else:
            age_txt = "unknown"
            seen_title = "no valid timestamp"
            stale = True

        loc = html.escape(d["location"])
        if d["lat"] is None or d["lon"] is None:
            loc += ' <span class="flag" title="No GPS fix — not shown on map">⚑</span>'

        issue_attr = ""
        if d["issues"]:
            issue_attr = f' title="Data issues: {html.escape("; ".join(d["issues"]))}"'

        rows.append(
            f'<tr data-status="{d["status"]}">'
            f'<td class="mono">{html.escape(d["device_id"])}'
            f'{" <span class=flag" + issue_attr + ">!</span>" if d["issues"] else ""}</td>'
            f'<td>{html.escape(d["name"])}</td>'
            f'<td><span class="pill" style="--accent:{meta["color"]}">{meta["label"]}</span></td>'
            f'<td>{battery_cell(d["battery"])}</td>'
            f'<td class="{"stale" if stale else ""}" title="Last ping: {seen_title}">{age_txt}</td>'
            f'<td>{loc}</td>'
            "</tr>"
        )

    # Data-quality notes.
    flagged = [d for d in devices if d["issues"]]
    if flagged:
        items = "".join(
            f'<li><span class="mono">{html.escape(d["device_id"])}</span> '
            f'({html.escape(d["name"])}): {html.escape("; ".join(d["issues"]))}</li>'
            for d in flagged
        )
        quality = (
            f'<details class="quality" open><summary>Data quality: '
            f'{len(flagged)} device(s) had problems in the feed</summary>'
            f'<ul>{items}</ul></details>'
        )
    else:
        quality = ""

    generated = ref_now.strftime("%A %d %B %Y, %H:%M")
    filter_buttons = ['<button class="filter active" data-filter="all">All</button>']
    for key, meta in STATUS_META.items():
        if counts[key]:
            filter_buttons.append(
                f'<button class="filter" data-filter="{key}" '
                f'style="--accent:{meta["color"]}">{meta["label"]} ({counts[key]})</button>'
            )

    return _PAGE.format(
        generated=html.escape(generated),
        total=total,
        n_plotted=n_plotted,
        n_unlocated=n_unlocated,
        cards="".join(summary_cards),
        map_svg=map_svg,
        filters="".join(filter_buttons),
        rows="".join(rows),
        quality=quality,
    )


_PAGE = """<!DOCTYPE html>
<html lang="en">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>Fleet Dashboard</title>
<style>
  :root {{
    --bg:#0b1220; --panel:#121a2b; --panel2:#0f1626; --line:#223; --text:#e7edf6;
    --muted:#8a99b3; --accent:#22c55e;
  }}
  * {{ box-sizing:border-box; }}
  body {{ margin:0; background:var(--bg); color:var(--text);
    font:15px/1.5 system-ui,-apple-system,"Segoe UI",Roboto,sans-serif; }}
  header {{ padding:24px 28px 8px; }}
  h1 {{ margin:0; font-size:24px; letter-spacing:.3px; }}
  .sub {{ color:var(--muted); font-size:13px; margin-top:4px; }}
  .wrap {{ padding:16px 28px 48px; }}
  .cards {{ display:grid; grid-template-columns:repeat(auto-fit,minmax(150px,1fr));
    gap:14px; margin:18px 0 26px; }}
  .card {{ background:var(--panel); border:1px solid var(--line);
    border-left:4px solid var(--accent); border-radius:12px; padding:14px 16px; }}
  .card-count {{ font-size:32px; font-weight:700; line-height:1; }}
  .card-label {{ color:var(--text); font-weight:600; margin-top:6px; }}
  .card-blurb {{ color:var(--muted); font-size:12px; margin-top:2px; }}
  .grid {{ display:grid; grid-template-columns:minmax(320px,1fr) 1.3fr; gap:22px; align-items:start; }}
  @media (max-width:900px) {{ .grid {{ grid-template-columns:1fr; }} }}
  .panel {{ background:var(--panel); border:1px solid var(--line); border-radius:14px; padding:16px; }}
  .panel h2 {{ margin:0 0 12px; font-size:15px; color:var(--muted); font-weight:600;
    text-transform:uppercase; letter-spacing:.6px; }}
  .map {{ width:100%; height:auto; background:var(--panel2); border-radius:10px; }}
  .land {{ fill:#1c2740; stroke:#33476e; stroke-width:1; }}
  .dot {{ cursor:pointer; transition:r .1s; }}
  .dot:hover {{ r:9; }}
  .legend {{ display:flex; flex-wrap:wrap; gap:12px; margin-top:12px; font-size:13px; color:var(--muted); }}
  .legend span {{ display:inline-flex; align-items:center; gap:6px; }}
  .legend i {{ width:11px; height:11px; border-radius:50%; display:inline-block; }}
  .filters {{ display:flex; flex-wrap:wrap; gap:8px; margin-bottom:12px; }}
  .filter {{ background:var(--panel2); color:var(--text); border:1px solid var(--line);
    border-radius:999px; padding:5px 12px; font-size:13px; cursor:pointer; }}
  .filter.active {{ border-color:var(--accent); box-shadow:inset 0 0 0 1px var(--accent); }}
  table {{ width:100%; border-collapse:collapse; font-size:14px; }}
  th, td {{ text-align:left; padding:9px 10px; border-bottom:1px solid var(--line); }}
  th {{ color:var(--muted); font-size:12px; text-transform:uppercase; letter-spacing:.5px; }}
  tbody tr:hover {{ background:#16203400; background:rgba(255,255,255,.03); }}
  .mono {{ font-family:ui-monospace,Menlo,Consolas,monospace; font-size:13px; }}
  .pill {{ display:inline-block; padding:2px 10px; border-radius:999px; font-size:12px;
    font-weight:600; color:var(--accent); background:color-mix(in srgb,var(--accent) 16%,transparent);
    border:1px solid color-mix(in srgb,var(--accent) 45%,transparent); }}
  .batt {{ display:flex; align-items:center; gap:8px; }}
  .batt-track {{ width:64px; height:8px; border-radius:6px; background:#0a0f1c; overflow:hidden; }}
  .batt-fill {{ height:100%; }}
  .batt-num {{ font-variant-numeric:tabular-nums; color:var(--muted); font-size:13px; }}
  .stale {{ color:#fca5a5; }}
  .muted {{ color:var(--muted); }}
  .flag {{ color:#fbbf24; font-weight:700; cursor:help; }}
  .quality {{ margin-top:22px; background:#1a1407; border:1px solid #5b4406;
    border-radius:12px; padding:12px 16px; }}
  .quality summary {{ cursor:pointer; font-weight:600; color:#fcd34d; }}
  .quality ul {{ margin:10px 0 2px; padding-left:20px; color:#e6d6a8; font-size:13px; }}
  footer {{ color:var(--muted); font-size:12px; padding:0 28px 28px; }}
</style>
</head>
<body>
<header>
  <h1>Fleet Dashboard</h1>
  <div class="sub">{total} devices &middot; snapshot as of {generated} &middot; {n_plotted} on map &middot; {n_unlocated} without a GPS fix</div>
</header>

<div class="wrap">
  <div class="cards">{cards}</div>

  <div class="grid">
    <div class="panel">
      <h2>Live Map</h2>
      {map_svg}
      <div class="legend">
        <span><i style="background:#22c55e"></i>Active</span>
        <span><i style="background:#3b82f6"></i>Idle</span>
        <span><i style="background:#f59e0b"></i>Low battery</span>
        <span><i style="background:#ef4444"></i>Offline</span>
        <span><i style="background:#8b5cf6"></i>Other</span>
      </div>
    </div>

    <div class="panel">
      <h2>Devices</h2>
      <div class="filters">{filters}</div>
      <table>
        <thead><tr>
          <th>ID</th><th>Vehicle</th><th>Status</th><th>Battery</th><th>Last seen</th><th>Location</th>
        </tr></thead>
        <tbody id="rows">{rows}</tbody>
      </table>
    </div>
  </div>

  {quality}
</div>

<footer>Built by fleet_dashboard.py from fleet_status.csv. Works fully offline.</footer>

<script>
  const rows = Array.from(document.querySelectorAll('#rows tr'));
  document.querySelectorAll('.filter').forEach(btn => {{
    btn.addEventListener('click', () => {{
      document.querySelectorAll('.filter').forEach(b => b.classList.remove('active'));
      btn.classList.add('active');
      const f = btn.dataset.filter;
      rows.forEach(r => {{
        r.style.display = (f === 'all' || r.dataset.status === f) ? '' : 'none';
      }});
    }});
  }});
</script>
</body>
</html>
"""


def main(argv):
    here = Path(__file__).resolve().parent
    csv_path = Path(argv[1]) if len(argv) > 1 else here / "fleet_status.csv"
    out_path = Path(argv[2]) if len(argv) > 2 else here / "fleet_dashboard.html"

    if not csv_path.exists():
        sys.exit(f"Input CSV not found: {csv_path}")

    devices = load_devices(csv_path)
    if not devices:
        sys.exit("No usable device rows found in the CSV.")

    ref_now = reference_now(devices)
    out_path.write_text(render_html(devices, ref_now), encoding="utf-8")
    print(f"Wrote {out_path} ({len(devices)} devices).")


if __name__ == "__main__":
    main(sys.argv)
