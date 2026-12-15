"""Timezone, session and volatility helpers.

Input timestamps are UTC bar-open times. All session logic is done on the *local*
wall clock of a configurable IANA timezone (DST aware), e.g. "America/New_York".
"""

from __future__ import annotations

from typing import Dict, Tuple

import numpy as np
import pandas as pd

# Example session buckets (local wall-clock hours, half-open [start, end), may wrap
# midnight). These are just a common FX-style split -- pass your own dict to override.
EXAMPLE_SESSIONS: Dict[str, Tuple[int, int]] = {
    "asia": (20, 2),
    "london": (2, 8),
    "us_am": (8, 12),
    "us_pm": (12, 20),
}


def to_local(index: pd.DatetimeIndex, tz: str = "America/New_York") -> pd.DatetimeIndex:
    """UTC index -> tz-aware local index (DST aware)."""
    if index.tz is None:
        index = index.tz_localize("UTC")
    return index.tz_convert(tz)


def minute_of_day(local_index: pd.DatetimeIndex) -> np.ndarray:
    """Local wall-clock minutes since midnight (int array)."""
    return (local_index.hour * 60 + local_index.minute).to_numpy(int)


def parse_hhmm(s: str) -> int:
    """'09:30' -> 570 (minutes since midnight)."""
    h, m = s.split(":")
    return int(h) * 60 + int(m)


def trading_date(local_index: pd.DatetimeIndex, rollover_hour: int = 18) -> np.ndarray:
    """Trading-day label for futures/FX style sessions that roll at `rollover_hour` local time.

    Bars at or after the rollover belong to the *next* calendar date.
    """
    shifted = local_index + pd.Timedelta(hours=24 - rollover_hour)
    return np.array(shifted.date)


def assign_session(local_index: pd.DatetimeIndex, sessions: Dict[str, Tuple[int, int]] = EXAMPLE_SESSIONS) -> pd.Series:
    """Label every bar with the session name its local hour falls in (NaN if none)."""
    hours = local_index.hour.to_numpy(int)
    out = np.full(len(hours), None, dtype=object)
    for name, (a, b) in sessions.items():
        m = (hours >= a) & (hours < b) if a < b else (hours >= a) | (hours < b)
        out[m] = name
    return pd.Series(out, index=local_index, name="session")


def session_date(local_index: pd.DatetimeIndex, sessions: Dict[str, Tuple[int, int]] = EXAMPLE_SESSIONS) -> np.ndarray:
    """Date a session instance belongs to. For sessions wrapping midnight, the part
    after midnight belongs to the previous calendar date (the session's start date)."""
    hours = local_index.hour.to_numpy(int)
    days = pd.DatetimeIndex(local_index.normalize().tz_localize(None))
    sess = assign_session(local_index, sessions).to_numpy()
    shift = np.zeros(len(hours), dtype=bool)
    for name, (a, b) in sessions.items():
        if a > b:  # wraps midnight
            shift |= (sess == name) & (hours < b)
    days = days - pd.to_timedelta(shift.astype(int), unit="D")
    return np.array(days.date)


def range_pct(df: pd.DataFrame) -> pd.Series:
    """Bar range as a percentage of the close: (High - Low) / Close * 100."""
    return (df["high"] - df["low"]) / df["close"] * 100.0


def session_volatility(
    df: pd.DataFrame, tz: str = "America/New_York", sessions: Dict[str, Tuple[int, int]] = EXAMPLE_SESSIONS
) -> pd.DataFrame:
    """One row per (session_date, session): high, low, last close and
    `vol_pct = (max high - min low) / last close * 100`.

    The last (possibly incomplete) session instance is kept; drop it if you need
    complete sessions only.
    """
    loc = to_local(df.index, tz)
    sess = assign_session(loc, sessions).to_numpy()
    sdate = session_date(loc, sessions)
    t = pd.DataFrame(
        {
            "session": sess,
            "session_date": sdate,
            "high": df["high"].to_numpy(),
            "low": df["low"].to_numpy(),
            "close": df["close"].to_numpy(),
        },
        index=df.index,
    )
    t = t[t["session"].notna()]
    g = t.groupby(["session_date", "session"], sort=True)
    out = g.agg(
        high=("high", "max"),
        low=("low", "min"),
        close=("close", "last"),
        start=("high", lambda s: s.index[0]),
        bars=("high", "size"),
    ).reset_index()
    out["vol_pct"] = (out["high"] - out["low"]) / out["close"] * 100.0
    return out
