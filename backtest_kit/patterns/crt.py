"""CRT-style three-candle logic (C1 -> C2 -> C3), four branches.

C1 defines a range. C2 interacts with it. After C2 **closes** the setup is classified and
a target on C2 is predicted for C3:

  branch              condition on C2 (vs C1)                  target for C3
  body_break_high     close  > C1.high                        touch C2.high
  wick_break_high     high  >= C1.high and not body break     touch C2.low
  body_break_low      close  < C1.low                         touch C2.low
  wick_break_low      low   <= C1.low  and not body break     touch C2.high

* Equal highs/lows count as a break.
* If C2 breaks both sides: only a body break is tradeable (body break wins); if both
  sides are wick-only breaks the setup is skipped.

Timing: the setup is known at C2's close (`setup_known_at`); the outcome (`hit`: did C3
touch the target?) is known at C3's close (`outcome_known_at`). Never use `hit` to select
setups.
"""

from __future__ import annotations

from collections import defaultdict
from typing import Dict, Optional, Tuple

import numpy as np
import pandas as pd

from ..data import infer_bar_seconds


def classify_crt(
    c1_high: float, c1_low: float, c2_high: float, c2_low: float, c2_close: float
) -> Optional[Tuple[str, str]]:
    """Return (branch, target) with target in {"C2.high", "C2.low"}, or None (no setup)."""
    body_hi = c2_close > c1_high
    wick_hi = c2_high >= c1_high and not body_hi
    body_lo = c2_close < c1_low
    wick_lo = c2_low <= c1_low and not body_lo
    broke_hi, broke_lo = body_hi or wick_hi, body_lo or wick_lo
    if broke_hi and broke_lo:
        if body_hi:
            return ("body_break_high", "C2.high")
        if body_lo:
            return ("body_break_low", "C2.low")
        return None
    if body_hi:
        return ("body_break_high", "C2.high")
    if wick_hi:
        return ("wick_break_high", "C2.low")
    if body_lo:
        return ("body_break_low", "C2.low")
    if wick_lo:
        return ("wick_break_low", "C2.high")
    return None


def evaluate_crt(df: pd.DataFrame, bar_seconds: Optional[int] = None) -> pd.DataFrame:
    """Scan every consecutive (C1, C2, C3) triple of bars.

    Returns columns: i1, i2, i3, t1, t2, t3, branch, target, hit, setup_known_at,
    outcome_known_at.
    """
    cols = ["i1", "i2", "i3", "t1", "t2", "t3", "branch", "target", "hit", "setup_known_at", "outcome_known_at"]
    if len(df) < 3:
        return pd.DataFrame(columns=cols)
    bs = pd.Timedelta(seconds=bar_seconds or infer_bar_seconds(df))
    h, l, c = df["high"].to_numpy(), df["low"].to_numpy(), df["close"].to_numpy()
    rows = []
    for i in range(len(df) - 2):
        cls = classify_crt(h[i], l[i], h[i + 1], l[i + 1], c[i + 1])
        if cls is None:
            continue
        branch, target = cls
        hit = bool(h[i + 2] >= h[i + 1]) if target == "C2.high" else bool(l[i + 2] <= l[i + 1])
        rows.append(
            (
                i,
                i + 1,
                i + 2,
                df.index[i],
                df.index[i + 1],
                df.index[i + 2],
                branch,
                target,
                hit,
                df.index[i + 1] + bs,
                df.index[i + 2] + bs,
            )
        )
    return pd.DataFrame(rows, columns=cols)


def summarize_crt(trades: pd.DataFrame) -> Dict[str, dict]:
    """Counts and hit rate overall and per branch."""

    def pack(t: pd.DataFrame) -> dict:
        n = len(t)
        w = int(t["hit"].sum()) if n else 0
        return {"n": n, "hits": w, "hit_rate_pct": round(100.0 * w / n, 2) if n else None}

    out = {"total": pack(trades)}
    for b, g in trades.groupby("branch"):
        out[str(b)] = pack(g)
    return out
