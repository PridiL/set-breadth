# SET Index Breadth

Daily breadth of the SET Index (SET main-board common stocks), published at
https://pridil.github.io/set-breadth/:

- % of members with new 4-week highs / lows and new 52-week highs / lows (a tie counts),
- % of members above their 10-, 50- and 200-day moving averages (dividend-adjusted prices),
- the SET Index with its 200-day average, and a four-panel chart as a PNG (`SET_Breadth_chart.png`).

Rebuilt Mon-Fri at 18:00 Bangkok, with that day's closing prices, by `.github/workflows/pages.yml` (started by an external scheduler), using
TradingView daily bars: `run_cloud.py` runs `fetch_ohlc.py` (split- and dividend-adjusted), `breadth7.py`,
`make_chart.py` and copies `site/index.html` next to the data.

## Permanent record

`history/breadth_history.csv` holds one row per SET session from 2 January 2020. `keep_history.py` adds each new
session once and the workflow commits it here; stored rows are never recalculated or removed. The `recorded` column
is the date the row was written: rows up to 22 December 2026 were calculated together from the stocks listed then,
later rows are recorded on the day itself. The site's `set_breadth_7.csv` is this record without that column.
