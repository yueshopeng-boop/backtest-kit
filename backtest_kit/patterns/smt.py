"""SMT (smart-money-divergence) between two correlated instruments.

Both instruments are aligned bar-for-bar by a calendar key (day, ISO week, or exact
timestamp). Keys missing from either side are dropped, and C1/C2 are *consecutive aligned
keys*. "Touch" uses the same convention as CRT: high >= C1.high / low <= C1.low
(equality counts).

After C2 closes (setup known then):
  * high divergence: exactly one instrument touched its C1.high
        -> "hit" if either instrument's C2 also touched its own C1.low
  * low divergence: exactly one instrument touched its C1.low
        -> "hit" if either instrument's C2 also touched its own C1.high
The outcome is evaluated within the same C2 bar (it is known at C2 close).
"""

from __future__ import annotations

from typing import Dict, Optional, Tuple

import pandas as pd

from ..data import infer_bar_seconds


def _keys(df: pd.DataFrame, freq: str) -> pd.Series:
    idx = df.index
    if freq == "D":
        k = idx.strftime("%Y-%m-%d")
    elif freq == "W":
        iso = idx.isocalendar()
        k = iso["year"].astype(str).to_numpy() + "-W" + iso["week"].astype(str).str.zfill(2).to_numpy()
    elif freq == "exact":
        k = idx.strftime("%Y-%m-%d %H:%M:%S")
    else:
        raise ValueError("freq must be 'D', 'W' or 'exact'")
    return pd.Series(df.index, index=pd.Index(k, name="key"))


def align_pair(a: pd.DataFrame, b: pd.DataFrame, freq: str = "D") -> Tuple[pd.DataFrame, pd.DataFrame]:
    """Keep only bars whose calendar key exists on both sides; one bar per key (the last)."""
    ka, kb = _keys(a, freq), _keys(b, freq)
    ka, kb = ka[~ka.index.duplicated(keep="last")], kb[~kb.index.duplicated(keep="last")]
    common = ka.index.intersection(kb.index).sort_values()
    aa = a.loc[ka.loc[common].to_numpy()].copy()
    bb = b.loc[kb.loc[common].to_numpy()].copy()
    aa["key"], bb["key"] = common, common
    return aa, bb


def evaluate_smt(
    a: pd.DataFrame,
    b: pd.DataFrame,
    freq: str = "D",
    label_a: str = "A",
    label_b: str = "B",
    bar_seconds: Optional[int] = None,
) -> pd.DataFrame:
    """Return one row per divergence setup (columns: key, t_c2, branch, leader, hit, touches, known_at)."""
    aa, bb = align_pair(a, b, freq)
    bs = pd.Timedelta(seconds=bar_seconds or infer_bar_seconds(a))
    ah, al, bh, bl = (x.to_numpy() for x in (aa["high"], aa["low"], bb["high"], bb["low"]))
    rows = []
    for i in range(len(aa) - 1):
        a_hi, a_lo = ah[i + 1] >= ah[i], al[i + 1] <= al[i]
        b_hi, b_lo = bh[i + 1] >= bh[i], bl[i + 1] <= bl[i]
        t2 = aa.index[i + 1]
        base = dict(
            key=aa["key"].iloc[i + 1],
            t_c2=t2,
            a_touch_high=a_hi,
            a_touch_low=a_lo,
            b_touch_high=b_hi,
            b_touch_low=b_lo,
            known_at=t2 + bs,
        )
        if a_hi != b_hi:
            rows.append(
                {**base, "branch": "high_div", "leader": label_a if a_hi else label_b, "hit": bool(a_lo or b_lo)}
            )
        if a_lo != b_lo:
            rows.append(
                {**base, "branch": "low_div", "leader": label_a if a_lo else label_b, "hit": bool(a_hi or b_hi)}
            )
    cols = [
        "key",
        "t_c2",
        "branch",
        "leader",
        "hit",
        "a_touch_high",
        "a_touch_low",
        "b_touch_high",
        "b_touch_low",
        "known_at",
    ]
    return pd.DataFrame(rows, columns=cols)


def summarize_smt(trades: pd.DataFrame) -> Dict[str, dict]:
    def pack(t: pd.DataFrame) -> dict:
        n = len(t)
        w = int(t["hit"].sum()) if n else 0
        return {"n": n, "hits": w, "hit_rate_pct": round(100.0 * w / n, 2) if n else None}

    out = {"total": pack(trades)}
    for b, g in trades.groupby("branch"):
        out[str(b)] = pack(g)
    return out
