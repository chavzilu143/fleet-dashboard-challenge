# Fleet Dashboard

Reads `fleet_status.csv` and builds a single `fleet_dashboard.html` you can
open in any browser. No install, no server, no internet.

The original task brief is kept in [`CHALLENGE.md`](CHALLENGE.md).

## Running it

```bash
python fleet_dashboard.py
```

It reads `fleet_status.csv` from the current folder and writes
`fleet_dashboard.html` beside it. You can override the paths if you want:

```bash
python fleet_dashboard.py path/to/input.csv path/to/output.html
```

Needs Python 3.8+. Nothing else — no pip install, no third-party packages.

## What you get

- A map of Australia with every device that has a valid GPS fix, coloured by
  status, with a tooltip on hover.
- A device table: status, battery, how long since the last ping, and location.
  Devices that need attention sort to the top, and there are filter buttons per
  status.
- Summary cards counting devices per status.
- A "data quality" box listing any rows that came in malformed, so nothing gets
  silently dropped.

See [`TESTING.md`](TESTING.md) for how to check it works.

## My Approach

### How I used AI

I leaned on an AI coding assistant for the whole thing, but kept myself in the
loop on the decisions that mattered.

First I had it read the CSV before writing any code. The data has some
deliberately broken rows (there's even a commit named *"inject noisy rows for
challenge realism"*): a row missing its name/battery/coordinates, a
`maintenance` status that isn't one of the four in the brief, a battery reading
of 150, a latitude of `not_a_lat`, a negative battery, and one timestamp dated
2027. Knowing that up front is what pushed me toward parsing defensively instead
of assuming the file is clean.

After generating the script I actually ran it and opened the HTML in a browser
to check the map, the table, the battery bars, the filters, and the data-quality
box — rather than assuming the generated code was right. The AI was most helpful
on the tedious bits: the lat/lon-to-SVG projection, tracing a rough Australia
outline, and the CSS.

### Colour and status logic

Colours track how urgent something is, so the things a manager should worry
about are the ones that stand out:

- **active** – green. Healthy, reporting normally, nothing to do.
- **idle** – blue. Online but parked. Just informational, so a calm colour.
- **low_battery** – amber. A warning; needs charging before long.
- **offline** – red. The one you actually care about — contact lost.
- anything else (like `maintenance`) – purple, so an unexpected status is
  obvious rather than quietly miscounted.

The same order sorts the table (offline first, active last) and decides which
dots draw on top on the map, so a red dot never hides behind a green one.
Battery bars use their own traffic-light scale (green at 50%+, amber 20–49%,
red below 20%) so charge is readable regardless of status.

One thing worth mentioning: "last seen" is measured against the newest realistic
timestamp in the file, not the current clock. The CSV is a snapshot, so using
real time would just say every device was seen two months ago, which tells you
nothing. Anchoring to the latest ping gives you useful relative ages like
"6m ago".

### What I'd add for a real product

Live data plus alerting. Right now it's a one-shot read of a CSV. In production
I'd poll the tracker API on a timer, draw each vehicle's recent trail on the map,
and push an alert the moment something crosses a line — battery under 10%, no
ping in N minutes, or leaving a geofence. The dashboard already ranks devices by
urgency; the obvious next step is to notify the manager instead of waiting for
them to come look.
