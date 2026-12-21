"""Universe = today's SET main-board common stocks (TradingView screener, mai / DW / preferred dropped),
then daily split-adjusted bars for each plus the SET Index. Writes data/universe.csv and data/closes.parquet.
`python fetch.py dividends` reuses that universe and writes dividend-adjusted closes to data/closes_div.parquet."""
import re
import sys
from pathlib import Path

import pandas as pd
import requests

from tvfeed import tv_daily

HERE = Path(__file__).resolve().parent
DATA = HERE / "data"
BATCH = 40


def universe() -> pd.DataFrame:
    body = {"columns": ["name", "description", "typespecs", "indexes", "sector", "market_cap_basic"],
            "filter": [{"left": "type", "operation": "equal", "right": "stock"}],
            "range": [0, 5000], "markets": ["thailand"]}
    r = requests.post("https://scanner.tradingview.com/thailand/scan", json=body, timeout=60)
    r.raise_for_status()
    rows = []
    for x in r.json()["data"]:
        name, desc, specs, idx, sector, mcap = x["d"]
        idx_names = [i["name"] for i in idx or []]
        if "SET MAI" in idx_names:
            why = "mai"
        elif re.search(r"\d\d[CP]\d{4}", name):
            why = "derivative warrant"
        elif "preferred" in (specs or []):
            why = "preferred"
        else:
            why = ""
        rows.append({"symbol": x["s"], "name": name, "description": desc, "sector": sector,
                     "market_cap": mcap, "set50": "SET50" in idx_names, "excluded": why})
    return pd.DataFrame(rows).sort_values("symbol").reset_index(drop=True)


def main(adjustment: str = "splits"):
    DATA.mkdir(exist_ok=True)
    suffix = "_div" if adjustment == "dividends" else ""
    if suffix:
        u = pd.read_csv(DATA / "universe.csv", keep_default_na=False)
    else:
        u = universe()
        u.to_csv(DATA / "universe.csv", index=False)
    keep = u[u.excluded == ""].symbol.tolist()
    print(f"screener {len(u)} | excluded {u.excluded.ne('').sum()} ({u.excluded.value_counts().to_dict()}) | universe {len(keep)}")

    syms = ["SET:SET"] + keep
    closes, errors = {}, {}
    for i in range(0, len(syms), BATCH):
        part = syms[i:i + BATCH]
        for attempt in range(3):
            try:
                got = tv_daily(part, adjustment=adjustment)
                break
            except Exception as e:  # dropped socket: retry the batch
                print(f"  batch {i} attempt {attempt + 1} failed: {e}")
        else:
            got = {s: "batch failed" for s in part}
        for s, v in got.items():
            if isinstance(v, str):
                errors[s] = v
            else:
                closes[s] = v.close
        print(f"  {min(i + BATCH, len(syms))}/{len(syms)}", flush=True)

    df = pd.DataFrame(closes).sort_index()
    df.to_parquet(DATA / f"closes{suffix}.parquet")
    pd.Series(errors, name="error").to_csv(DATA / f"fetch_errors{suffix}.csv")
    print(f"bars for {df.shape[1]} series, {df.index[0].date()}..{df.index[-1].date()}; errors {len(errors)}")
    if "SET:SET" not in closes:
        sys.exit("SET Index missing")


if __name__ == "__main__":
    main(sys.argv[1] if len(sys.argv) > 1 else "splits")
