"""Daily split-adjusted OHLC from TradingView for today's SET main-board common stocks + the SET Index,
enough bars to cover 52 weeks / 200 sessions before 2020. Refreshes data/universe.csv and writes
data/ohlc.parquet (`python fetch_ohlc.py dividends`: same universe, dividend-adjusted, data/ohlc_div.parquet) (long: symbol, date, open, high, low, close, volume)."""
import sys
import time
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

import pandas as pd

from fetch import universe
from tvfeed import tv_daily

HERE = Path(__file__).resolve().parent
DATA = HERE / "data"
BATCH = 40
WORKERS = 4
BARS = 2600   # ~10.5 years of SET sessions


def main(adjustment: str = "splits"):
    DATA.mkdir(exist_ok=True)
    suffix = "_div" if adjustment == "dividends" else ""
    if suffix:
        u = pd.read_csv(DATA / "universe.csv", keep_default_na=False)
    else:
        u = universe()
        u.to_csv(DATA / "universe.csv", index=False)
    keep = u[u.excluded == ""].symbol.tolist()
    print(f"screener {len(u)} | excluded {u.excluded.ne('').sum()} | universe {len(keep)}", flush=True)

    syms = ["SET:SET"] + keep
    batches = [syms[i:i + BATCH] for i in range(0, len(syms), BATCH)]

    def run(part):
        for attempt in range(3):
            try:
                return tv_daily(part, n=BARS, adjustment=adjustment)
            except Exception as e:  # dropped socket: retry the batch
                print(f"  batch {part[0]} attempt {attempt + 1} failed: {e}", flush=True)
                time.sleep(5)
        return {s: "batch failed" for s in part}

    frames, errors, done = [], {}, 0
    with ThreadPoolExecutor(WORKERS) as pool:     # one socket per worker; 4 is clean, 10 drops ~half
        for got in pool.map(run, batches):
            for s, v in got.items():
                if isinstance(v, str):
                    errors[s] = v
                else:
                    frames.append(v.assign(symbol=s))
            done += len(got)
            print(f"  {done}/{len(syms)}", flush=True)
    # one sequential retry for symbols that timed out
    retry = [s for s, e in errors.items() if e in ("timeout", "batch failed")]
    if retry:
        got = run(retry)
        for s, v in got.items():
            if not isinstance(v, str):
                frames.append(v.assign(symbol=s))
                errors.pop(s)

    df = pd.concat(frames)
    df.index.name = "date"
    df = df.reset_index().set_index(["symbol", "date"]).sort_index()
    df.to_parquet(DATA / f"ohlc{suffix}.parquet")
    pd.Series(errors, name="error").to_csv(DATA / f"fetch_errors_ohlc{suffix}.csv")
    print(f"bars for {df.index.get_level_values(0).nunique()} series; errors {len(errors)}: {errors}")


if __name__ == "__main__":
    main(sys.argv[1] if len(sys.argv) > 1 else "splits")
