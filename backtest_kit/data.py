"""OHLC loading, validation, resampling and higher-timeframe alignment.

Conventions used everywhere in this package
-------------------------------------------
* Bars are indexed by a **tz-aware UTC DatetimeIndex** holding the bar **open** time.
* A bar is only *known* once it has closed, i.e. at `index + bar_length`.
* Columns: `open, high, low, close` (float) and optionally `volume`.
"""
from __future__ import annotations

import re
from pathlib import Path
from typing import Optional, Union

import numpy as np
import pandas as pd

OHLC = ["open", "high", "low", "close"]


def _norm(name: str) -> str:
    return re.sub(r"[\s_\-]", "", str(name)).lower()


def load_ohlc(
    path: Union[str, Path],
    price: str = "auto",
    time_format: Optional[str] = None,
) -> pd.DataFrame:
    """Load a CSV of bars into a UTC-indexed OHLC DataFrame.

    Accepted layouts (header names are case/underscore/space insensitive):

    * `time` (or `datetime`, `timestamp`) + `open,high,low,close[,volume]`
    * separate `date` and `time` columns
    * bid/ask style columns `OpenBid, HighBid, LowBid, CloseBid` (and `...Ask`)

    Parameters
    ----------
    price : "auto" | "bid" | "ask" | "mid"
        Which price columns to use when bid/ask columns are present.
        "auto" uses plain open/high/low/close when present, otherwise bid.
    time_format : optional strptime format, needed only for ambiguous dates
        (e.g. `%m/%d/%Y %H:%M:%S`). Timestamps are interpreted as **UTC**.
    """
    raw = pd.read_csv(path, dtype=str, keep_default_na=False)
    cols = {_norm(c): c for c in raw.columns}

    def pick(*names: str) -> Optional[str]:
        for n in names:
            if n in cols:
                return cols[n]
        return None

    # --- time ---
    date_c, time_c = pick("date"), pick("time", "datetime", "timestamp")
    if time_c is None and date_c is None:
        raise ValueError(f"no time column found; headers={list(raw.columns)}")
    if date_c is not None and time_c is not None and _norm(time_c) == "time":
        stamp = raw[date_c].str.strip() + " " + raw[time_c].str.strip()
    else:
        stamp = raw[time_c or date_c].str.strip()
    ts = pd.to_datetime(stamp, format=time_format, utc=True)

    # --- prices ---
    def series(*names: str) -> Optional[pd.Series]:
        c = pick(*names)
        return None if c is None else pd.to_numeric(raw[c], errors="coerce")

    plain = [series(n) for n in OHLC]
    if price in ("auto",) and all(s is not None for s in plain):
        o, h, l, c = plain
    else:
        def side(kind: str):
            return [series(f"{n}{kind}", f"{kind}{n}") for n in OHLC]
        bid, ask = side("bid"), side("ask")
        p = "bid" if price == "auto" else price
        if p == "bid" and all(s is not None for s in bid):
            o, h, l, c = bid
        elif p == "ask" and all(s is not None for s in ask):
            o, h, l, c = ask
        elif p == "mid" and all(s is not None for s in bid + ask):
            o, h, l, c = [(b + a) / 2 for b, a in zip(bid, ask)]
        elif all(s is not None for s in plain):
            o, h, l, c = plain
        else:
            raise ValueError(f"cannot find OHLC columns for price={price!r}; headers={list(raw.columns)}")

    out = pd.DataFrame({"open": o.to_numpy(float), "high": h.to_numpy(float),
                        "low": l.to_numpy(float), "close": c.to_numpy(float)}, index=pd.DatetimeIndex(ts, name="time"))
    vol = series("volume", "ticks", "totalticks", "tickvolume")
    if vol is not None:
        out["volume"] = vol.to_numpy(float)
    out = out[~out.index.duplicated(keep="first")].sort_index()
    out = out.dropna(subset=OHLC)
    out = out[out["high"] >= out["low"]]
    return out


def validate_ohlc(df: pd.DataFrame) -> list:
    """Return a list of human-readable problems (empty list = looks fine)."""
    issues = []
    if not isinstance(df.index, pd.DatetimeIndex) or df.index.tz is None:
        issues.append("index must be a tz-aware (UTC) DatetimeIndex")
        return issues
    if not df.index.is_monotonic_increasing:
        issues.append("index not sorted")
    if df.index.has_duplicates:
        issues.append("duplicate timestamps")
    for c in OHLC:
        if c not in df.columns:
            issues.append(f"missing column {c}")
    if issues:
        return issues
    if (df["high"] < df[["open", "close", "low"]].max(axis=1) - 1e-12).any():
        issues.append("high below open/close/low on some bars")
    if (df["low"] > df[["open", "close", "high"]].min(axis=1) + 1e-12).any():
        issues.append("low above open/close/high on some bars")
    if df[OHLC].isna().any().any():
        issues.append("NaN prices")
    return issues


def infer_bar_seconds(df: pd.DataFrame) -> int:
    """Median spacing between bars, in whole seconds."""
    if len(df) < 2:
        raise ValueError("need at least 2 bars to infer bar length")
    d = np.diff(df.index.tz_convert(None).to_numpy()).astype("timedelta64[s]").astype(np.int64)
    return int(np.median(d))


def resample_ohlc(df: pd.DataFrame, rule: str, offset: str = "0min") -> pd.DataFrame:
    """Aggregate to a higher timeframe. Bars are labelled by their **open**.

    `offset` shifts bucket edges (e.g. rule="4h", offset="3h" gives buckets opening
    at 03,07,11,... UTC). Empty buckets are dropped. Note the last bucket may be
    incomplete if the data ends mid-bucket -- drop it before using it for signals.
    """
    agg = {"open": "first", "high": "max", "low": "min", "close": "last"}
    if "volume" in df.columns:
        agg["volume"] = "sum"
    kw = {"offset": offset} if offset not in ("0min", "0h", "0", None) else {}
    r = df.resample(rule, label="left", closed="left", **kw).agg(agg)
    return r.dropna(subset=["open"])


def align_htf_to_ltf(ltf_index: pd.DatetimeIndex, htf: pd.DataFrame, htf_seconds: int,
                     prefix: str = "htf_") -> pd.DataFrame:
    """For every low-timeframe bar open time, return the latest **closed** HTF bar.

    A HTF bar opening at T with length L is visible to LTF bars opening at >= T+L.
    This is the safe way to use higher-timeframe context inside a lower-timeframe loop.
    """
    h = htf.copy()
    h["_avail"] = h.index + pd.Timedelta(seconds=htf_seconds)
    h = h.reset_index().rename(columns={h.index.name or "index": "htf_open"})
    left = pd.DataFrame({"t": ltf_index}).reset_index(drop=True)
    m = pd.merge_asof(left, h.sort_values("_avail"), left_on="t", right_on="_avail", direction="backward")
    m = m.drop(columns=["t", "_avail"])
    m.columns = [prefix + c if c != "htf_open" else c for c in m.columns]
    m.index = ltf_index
    return m
