"""One daily update, as GitHub Actions runs it: fetch split- and dividend-adjusted bars from TradingView,
compute the seven breadth series (Bloomberg rules), add the day to the
permanent record (keep_history.py), draw the PNG, and assemble the site in out/.

Runs after the close (18:00 Bangkok) and uses that day's closing prices. Exit 0 = out/ ready to publish.
Exit 3 = no SET session today (holiday, or TradingView has no bar for today yet): nothing to publish; env FORCE=true
builds anyway from the latest session. Exit 2 = data not usable (too many symbols failed, or stale bars): publish
nothing, the live site keeps its last good build."""
import os
import shutil
import subprocess
import sys
from pathlib import Path

import pandas as pd

HERE = Path(__file__).resolve().parent
OUT = HERE / "out"
MAX_FAILED = 0.03          # more than 3% of symbols without bars = a bad fetch


def step(*args):
    print(">>", " ".join(args), flush=True)
    subprocess.run([sys.executable, *args], cwd=HERE, check=True)


def main():
    from tvfeed import tv_daily
    today = pd.Timestamp.now(tz="Asia/Bangkok").tz_localize(None).normalize()
    idx = tv_daily(["SET:SET"], n=5)["SET:SET"]
    last_bar = idx.index[-1] if not isinstance(idx, str) else None
    print(f"SET Index latest bar: {last_bar} | Bangkok today {today.date()}")
    if last_bar != today and os.environ.get("FORCE", "").lower() != "true":
        print("No SET session today (or no bar yet) - nothing to publish.")
        sys.exit(3)
    step("fetch_ohlc.py")
    step("fetch_ohlc.py", "dividends")
    n = pd.read_csv(HERE / "data" / "universe.csv", keep_default_na=False).excluded.eq("").sum() + 1
    for f in ("fetch_errors_ohlc.csv", "fetch_errors_ohlc_div.csv"):
        bad = len(pd.read_csv(HERE / "data" / f))
        print(f"{f}: {bad} of {n} symbols failed")
        if bad > MAX_FAILED * n:
            sys.exit(2)
    step("breadth7.py")
    step("keep_history.py")        # from here on set_breadth_7.csv is the stored history
    step("make_chart.py")

    b = pd.read_csv(HERE / "set_breadth_7.csv", parse_dates=["date"])
    now = pd.Timestamp.now(tz="Asia/Bangkok")
    last = b.date.iloc[-1]
    if (now.tz_localize(None).normalize() - last).days > 6:
        print(f"latest SET bar {last.date()} is stale")
        sys.exit(2)

    if OUT.exists():
        shutil.rmtree(OUT)
    OUT.mkdir()
    shutil.copy(HERE / "site" / "index.html", OUT / "index.html")
    shutil.copy(HERE / "set_breadth_7.csv", OUT / "set_breadth_7.csv")
    shutil.copy(HERE / "SET_Breadth_chart.png", OUT / "SET_Breadth_chart.png")
    (OUT / ".nojekyll").write_text("")
    stamp = f"data={last:%Y-%m-%d} run={now:%Y-%m-%d %H:%M}"
    (OUT / "stamp.txt").write_text(stamp + "\n")
    print("site ready:", stamp)


if __name__ == "__main__":
    main()
