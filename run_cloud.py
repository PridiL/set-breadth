"""One morning update, as GitHub Actions runs it: fetch split- and dividend-adjusted bars from TradingView,
compute the seven breadth series (Bloomberg rules), draw the PNG, and assemble the site in out/.

Exit 0 = out/ ready to publish. Exit 2 = data not usable (too many symbols failed, or stale bars): publish nothing,
the live site keeps its last good build."""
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
    step("fetch_ohlc.py")
    step("fetch_ohlc.py", "dividends")
    n = pd.read_csv(HERE / "data" / "universe.csv", keep_default_na=False).excluded.eq("").sum() + 1
    for f in ("fetch_errors_ohlc.csv", "fetch_errors_ohlc_div.csv"):
        bad = len(pd.read_csv(HERE / "data" / f))
        print(f"{f}: {bad} of {n} symbols failed")
        if bad > MAX_FAILED * n:
            sys.exit(2)
    step("breadth7.py")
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
