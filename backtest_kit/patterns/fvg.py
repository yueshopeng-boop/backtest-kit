"""Fair Value Gap (FVG, a.k.a. imbalance) detection -- confirmed only after bar 3 closes.

Definition (three consecutive bars 1, 2, 3):
  * bullish FVG: high[1] < low[3]   -> gap = [high[1], low[3]]
  * bearish FVG: low[1]  > high[3]  -> gap = [high[3], low[1]]

The gap can only be *known* when bar 3 has **closed**, i.e. at `index[3] + bar_length`.
`confirmed_at` carries that time; never use an FVG before it.
"""

from __future__ import annotations

from typing import Optional

import numpy as np
import pandas as pd

from ..data import infer_bar_seconds


def detect_fvgs(df: pd.DataFrame, bar_seconds: Optional[int] = None, min_size: float = 0.0) -> pd.DataFrame:
    """Return one row per FVG.

    Columns: direction (+1 bullish / -1 bearish), bottom, top, i1, i3 (positional bar
    indices of bar 1 and bar 3), t1, t3 (bar open times) and confirmed_at.
    """
    cols = ["direction", "bottom", "top", "i1", "i3", "t1", "t3", "confirmed_at"]
    if len(df) < 3:
        return pd.DataFrame(columns=cols)
    bar_seconds = bar_seconds or infer_bar_seconds(df)
    h, l = df["high"].to_numpy(), df["low"].to_numpy()
    bull = h[:-2] < l[2:]
    bear = l[:-2] > h[2:]
    i1 = np.flatnonzero(bull | bear)
    direction = np.where(bull[i1], 1, -1)
    bottom = np.where(direction == 1, h[i1], h[i1 + 2])
    top = np.where(direction == 1, l[i1 + 2], l[i1])
    i3 = i1 + 2
    out = pd.DataFrame(
        {
            "direction": direction,
            "bottom": bottom,
            "top": top,
            "i1": i1,
            "i3": i3,
            "t1": df.index[i1],
            "t3": df.index[i3],
            "confirmed_at": df.index[i3] + pd.Timedelta(seconds=bar_seconds),
        }
    )
    if min_size > 0:
        out = out[(out["top"] - out["bottom"]) >= min_size].reset_index(drop=True)
    return out


def track_fvg_fills(df: pd.DataFrame, fvgs: pd.DataFrame) -> pd.DataFrame:
    """Add first-touch / full-fill bar indices for each FVG (searching bars after bar 3).

    * first_touch_idx: first later bar whose wick enters the gap
        (bullish: low <= top, bearish: high >= bottom), else -1
    * fully_filled_idx: first later bar whose wick crosses the far edge
        (bullish: low <= bottom, bearish: high >= top), else -1

    Both are *bar* indices; the information is known at the close of that bar.
    """
    h, l = df["high"].to_numpy(), df["low"].to_numpy()
    ft = np.full(len(fvgs), -1, dtype=np.int64)
    ff = np.full(len(fvgs), -1, dtype=np.int64)
    for k, row in enumerate(fvgs.itertuples(index=False)):
        s = int(row.i3) + 1
        if s >= len(df):
            continue
        if row.direction == 1:
            touch, full = l[s:] <= row.top, l[s:] <= row.bottom
        else:
            touch, full = h[s:] >= row.bottom, h[s:] >= row.top
        if touch.any():
            ft[k] = s + int(np.argmax(touch))
        if full.any():
            ff[k] = s + int(np.argmax(full))
    out = fvgs.copy()
    out["first_touch_idx"] = ft
    out["fully_filled_idx"] = ff
    return out
