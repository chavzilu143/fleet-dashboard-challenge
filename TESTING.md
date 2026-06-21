# Testing

How to check the dashboard works.

## 1. Run it

From the project folder:

```bash
python fleet_dashboard.py
```

You should see:

```
Wrote .../fleet_dashboard.html (35 devices).
```

It should finish almost instantly (well under the 30-second limit). If you get
a "Python was not found" message on Windows, install Python from python.org or
the Microsoft Store first.

## 2. Open the output

Open `fleet_dashboard.html` in any browser — double-click it, or:

```bash
# Windows
start fleet_dashboard.html
# macOS
open fleet_dashboard.html
# Linux
xdg-open fleet_dashboard.html
```

It should render with no internet connection. To prove that, turn off Wi-Fi and
reopen the file — everything (map included) still works because nothing is
loaded from the network.

## 3. What to check

**Summary cards** — the counts should add up to the number of rows in the CSV
(35 with the sample data). With the provided file that's 11 active, 6 idle,
6 low battery, 11 offline, and 1 "other".

**Map**
- Devices appear roughly where they belong (most cluster around Sydney, Perth,
  Melbourne, Ballarat).
- Dot colours match the status legend.
- Hovering a dot shows its ID, name, status, battery and location.
- Devices with no valid GPS fix are *not* on the map (that's expected) but still
  appear in the table.

**Device table**
- Offline / low-battery devices sit near the top; healthy active ones at the
  bottom.
- Battery bars are green / amber / red by level, and show the percentage.
- "Last seen" reads like "6m ago" / "2d 4h ago". Hover it to see the exact
  timestamp.
- The filter buttons show/hide rows by status. "All" brings everything back.

**Data quality box** (bottom of the page) — with the sample data it should flag
five devices: TRK031 (missing fields), TRK032 (`maintenance` status), TRK033
(battery 150), TRK034 (bad latitude) and TRK035 (negative battery). These rows
should still appear in the table, just handled sensibly rather than crashing the
script.

## 4. Edge-case / robustness checks

The point of the noisy rows is that bad input shouldn't break anything. Worth
trying:

- **Empty-ish CSV.** Make a copy with only the header row. The script should
  exit with a clear "no usable device rows" message, not a traceback.
- **Your own file.** Point it at a different CSV with the same columns:
  ```bash
  python fleet_dashboard.py my_fleet.csv my_dashboard.html
  ```
- **Extra bad data.** Add a row with garbage in every column except `device_id`.
  It should show up in the table and the data-quality box, not crash.

## 5. Self-contained check

The HTML must not depend on any external file. Quick way to confirm: search the
generated file for `http`. The only hit should be the SVG namespace
(`http://www.w3.org/2000/svg`), which is an identifier, not a download.

```bash
# any matches other than the w3.org namespace mean something external slipped in
grep -o 'https\?://[^"]*' fleet_dashboard.html | sort -u
```
