"""Seven SET breadth series, per SET Index trading day from START, built to Bloomberg's rules (checked against
Bloomberg's SET Index fields in compare_bbg7.py: avg gap about 1 pp or less). Inputs from fetch_ohlc.py:
data/ohlc.parquet (split-adjusted) and data/ohlc_div.parquet (dividend-adjusted).

Members = today's SET main-board common stocks (no mai, DW or preferred) that have a bar within the last
STALE SET sessions (listed and not long-suspended). TradingView has no delisted Thai stocks, so the list is
survivorship-biased (stocks that left the SET since 2020 are missing).

* New 4-week / 52-week high: today's intraday high is at or above every high of the prior 28 / 364 calendar
  days (a tie counts, as on Bloomberg). New low: today's low at or below every prior low. Split-adjusted prices
  (not dividend-adjusted, which fits Bloomberg worse). A member that did not trade keeps its last close as its
  high and low. Its own history must cover the whole window.
* Px > N-day MA: last close above the simple average of its own last N closes (10, 50, 200), on
  dividend-adjusted prices (as Bloomberg). On a day the stock did not trade, its last close and average carry
  forward (up to STALE sessions).
* Each percentage = count / members with enough history for that measure (n_* columns).

TradingView's split adjustment misses some Thai par changes / capital reductions, so a one-day close move of
JUMP x or more is either a bad tick (reverses next bar: dropped) or a level shift: the stock's history then
restarts there (MAs and high/low windows refill). Writes set_breadth_7.csv.
"""
from pathlib import Path

import numpy as np
import pandas as pd

HERE = Path(__file__).resolve().parent
START = "2020-01-01"
STALE = 20
JUMP = np.log(2.5)
MAS = (10, 50, 200)
WINDOWS = {"4wk": 28, "52wk": 364}   # calendar days


def clean(df: pd.DataFrame) -> pd.DataFrame:
    df = df[(df.close > 0) & df.close.notna()].copy()
    r = np.log(df.close).diff()
    spike = (r.abs() > JUMP) & ((r + r.shift(-1)).abs() < np.log(1.3))
    df = df[~spike]
    df["seg"] = (np.log(df.close).diff().abs() > JUMP).cumsum()
    # intraday high/low outside the daily limit band around the close = bad print: use the body instead
    body_hi, body_lo = df[["open", "close"]].max(axis=1), df[["open", "close"]].min(axis=1)
    df["high"] = df.high.where((df.high >= body_hi) & (df.high <= 1.9 * df.close), body_hi)
    df["low"] = df.low.where((df.low <= body_lo) & (df.low >= df.close / 1.9) & (df.low > 0), body_lo)
    return df


def ma_part(df: pd.DataFrame, cal: pd.DatetimeIndex, pos: pd.Series) -> dict:
    """Close above its own N-day SMA (dividend-adjusted bars); carried forward on no-trade days."""
    df = clean(df)
    g = df.groupby("seg")
    active = (pos - pos.reindex(df.index).reindex(cal, method="ffill")) <= STALE
    res = {}
    for n in MAS:
        sma = g.close.transform(lambda x: x.rolling(n).mean())
        v = (df.close > sma).where(sma.notna()).astype(float)
        res[f"above_sma{n}"] = v.reindex(cal, method="ffill").where(active)
    return res


def hl_part(df: pd.DataFrame, cal: pd.DatetimeIndex, pos: pd.Series) -> dict:
    """At a 4/52-week high or low, ties included (split-adjusted bars). A member with no trade that day keeps its
    last close as its high and low, so a flat stock can tie its own high and low."""
    df = clean(df)
    active = (pos - pos.reindex(df.index).reindex(cal, method="ffill")) <= STALE
    f = df.reindex(cal[cal >= df.index[0]])
    f["seg"] = f.seg.ffill()
    f["close"] = f.close.ffill()
    for c in ("high", "low"):
        f[c] = f[c].fillna(f.close)
    first = f.seg.map(f.groupby("seg").apply(lambda x: x.index[0], include_groups=False))
    g = f.groupby("seg")
    res = {}
    for name, days in WINDOWS.items():
        full = first <= f.index - pd.Timedelta(days=days)             # history covers the whole window
        for side, agg in (("high", "max"), ("low", "min")):
            prior = getattr(g[side].rolling(f"{days}D", closed="left"), agg)().droplevel(0)
            hit = (f[side] >= prior) if side == "high" else (f[side] <= prior)
            res[f"new_{name}_{side}"] = hit.astype(float).where(full & prior.notna()).reindex(cal).where(active)
    return res


def main():
    b = pd.read_parquet(HERE / "data" / "ohlc.parquet")
    bd = pd.read_parquet(HERE / "data" / "ohlc_div.parquet")
    idx = b.loc["SET:SET"]
    cal = idx.index
    pos = pd.Series(np.arange(len(cal)), index=cal)
    cols = {}
    for s, df in b.groupby(level=0):
        if s == "SET:SET":
            continue
        df = df.droplevel(0)
        df = df[df.index.isin(cal)]            # odd bars on non-SET days are dropped
        parts = hl_part(df, cal, pos)
        if s in bd.index.get_level_values(0):
            dd = bd.loc[s]
            parts |= ma_part(dd[dd.index.isin(cal)], cal, pos)
        for k, v in parts.items():
            cols.setdefault(k, {})[s] = v

    out = pd.DataFrame({"set_index": idx.close.round(2), "set_open": idx.open.round(2), "set_high": idx.high.round(2),
                        "set_low": idx.low.round(2), "set_sma200": idx.close.rolling(200).mean().round(2)})
    order = ["new_4wk_high", "new_4wk_low", "new_52wk_high", "new_52wk_low",
             "above_sma10", "above_sma50", "above_sma200"]
    for k in order:
        A = pd.DataFrame(cols[k])
        n = A.notna().sum(axis=1)
        hits = (A == 1).sum(axis=1)
        out[f"pct_{k}"] = (100 * hits / n).round(2)
        out[f"cnt_{k}"] = hits
        out[f"n_{k}"] = n
    out = out.loc[START:]
    now = pd.Timestamp.now(tz="Asia/Bangkok")
    if out.index[-1] == now.normalize().tz_localize(None) and now.hour < 17:
        out = out.iloc[:-1]                    # today's bar is still forming (SET closes 16:30)
    out.index.name = "date"
    out.to_csv(HERE / "set_breadth_7.csv")
    pct = [c for c in out if c.startswith("pct_")]
    print(out[["set_index"] + pct].tail(5).to_string())
    print(out[pct].describe().round(1).to_string())
    print(out[[c for c in out if c.startswith("n_")]].iloc[[0, -1]].to_string())


if __name__ == "__main__":
    main()
