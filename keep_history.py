"""The permanent day-by-day record: history/breadth_history.csv, committed to the repository.

TradingView only serves a rolling window (fetch_ohlc.BARS sessions) of today's listed stocks, so a recalculation
loses the oldest years in time and shifts past values whenever the stock list changes. Here each SET session is
written ONCE, with the date it was recorded, and never changed or dropped afterwards:

* sessions in set_breadth_7.csv that the record does not have are added (today, plus any day an earlier run missed);
* sessions already in the record keep their stored values, whatever today's recalculation says;
* set_breadth_7.csv is then rewritten from the record, so the site and the chart show the stored history.

Exit 2 (nothing written) if the record is missing, damaged or has other columns, or a new row has a blank value:
the record is never silently recreated. Values are handled as text, so stored rows stay byte-identical."""
import csv
import os
import re
import sys
from pathlib import Path

import pandas as pd

HERE = Path(__file__).resolve().parent
RECORD = HERE / "history" / "breadth_history.csv"
LATEST = HERE / "set_breadth_7.csv"
MIN_ROWS = 1687             # size of the record when it was created (2020-01-02 to 2026-12-21)


def fail(msg):
    print(f"::error::permanent record: {msg}")
    sys.exit(2)


def read(path):
    if not path.exists():
        fail(f"{path.name} is missing")
    with open(path, encoding="utf-8", newline="") as f:
        rows = list(csv.reader(f))
    if len(rows) < 2:
        fail(f"{path.name} is empty")
    head, body = rows[0], rows[1:]
    dates = [r[0] if r else "" for r in body]
    if any(len(r) != len(head) for r in body) or not all(re.fullmatch(r"\d{4}-\d\d-\d\d", d) for d in dates):
        fail(f"{path.name} has a damaged row")
    if dates != sorted(set(dates)):
        fail(f"{path.name} has repeated or unordered dates")
    return head, body


def write(path, head, body):
    tmp = path.with_suffix(".tmp")
    with open(tmp, "w", encoding="utf-8", newline="") as f:
        csv.writer(f, lineterminator="\n").writerows([head, *body])
    os.replace(tmp, path)


def main():
    head, old = read(RECORD)
    new_head, latest = read(LATEST)
    if head != new_head + ["recorded"]:
        fail("columns differ from set_breadth_7.csv")
    if len(old) < MIN_ROWS:
        fail(f"only {len(old)} sessions, expected at least {MIN_ROWS}")
    have = {r[0] for r in old}
    today = f"{pd.Timestamp.now(tz='Asia/Bangkok'):%Y-%m-%d}"
    add = [r + [today] for r in latest if r[0] not in have]
    for r in add:
        if any(v.strip().lower() in ("", "nan") for v in r):
            fail(f"{r[0]} has a blank value")
    body = sorted(old + add, key=lambda r: r[0])
    if add:
        write(RECORD, head, body)
    write(LATEST, new_head, [r[:-1] for r in body])
    print(f"permanent record: {len(body)} sessions, {body[0][0]} to {body[-1][0]}; "
          f"added {len(add)}: {', '.join(r[0] for r in add) or 'none'}")


if __name__ == "__main__":
    main()
