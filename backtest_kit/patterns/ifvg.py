"""Inverse FVG (IFVG) detection.

An FVG is *inverted* when, after it has been confirmed, a later bar's **body** fully
covers the gap (body spans from <= bottom to >= top).

* If the **first** bar that fully covers the gap by body is the *opposite* colour of
  the FVG (bearish bar through a bullish FVG, bullish bar through a bearish FVG) the
  FVG flips into an IFVG of the opposite direction. That bar is the *inversion bar*.
* If the first full-body cover is a same-colour bar, the FVG is simply consumed and
  never becomes an IFVG.
* Wick-only penetration never counts.

The IFVG is known when the inversion bar **closes** (`confirmed_at`); a typical use is
to enter at that close. `span_extreme` is the highest high (bearish IFVG) or lowest low
(bullish IFVG) over the bars from the FVG's first bar through the inversion bar --
a convenient invalidation reference; the module does not impose a stop rule.
"""

from __future__ import annotations

from typing import Optional

import numpy as np
import pandas as pd

from ..data import infer_bar_seconds


def detect_ifvgs(
    df: pd.DataFrame, fvgs: pd.DataFrame, bar_seconds: Optional[int] = None, max_bars: Optional[int] = None
) -> pd.DataFrame:
    """Find the inversion bar of every FVG in `fvgs` (output of detect_fvgs).

    max_bars: optionally stop searching this many bars after bar 3.
    Returns columns: fvg_row, direction (IFVG direction = -FVG direction), inversion_idx,
    inversion_time, confirmed_at, entry_price (close of inversion bar), fvg_bottom, fvg_top,
    span_extreme.
    """
    cols = [
        "fvg_row",
        "direction",
        "inversion_idx",
        "inversion_time",
        "confirmed_at",
        "entry_price",
        "fvg_bottom",
        "fvg_top",
        "span_extreme",
    ]
    if len(fvgs) == 0:
        return pd.DataFrame(columns=cols)
    bar_seconds = bar_seconds or infer_bar_seconds(df)
    o, h, l, c = (df[x].to_numpy() for x in ("open", "high", "low", "close"))
    body_lo, body_hi = np.minimum(o, c), np.maximum(o, c)
    n = len(df)
    rows = []
    for k, f in enumerate(fvgs.itertuples(index=False)):
        s = int(f.i3) + 1
        e = n if max_bars is None else min(n, s + max_bars)
        if s >= e:
            continue
        cover = (body_lo[s:e] <= f.bottom) & (body_hi[s:e] >= f.top)
        if not cover.any():
            continue
        j = s + int(np.argmax(cover))
        opposite = (c[j] < o[j]) if f.direction == 1 else (c[j] > o[j])
        if not opposite:
            continue  # consumed by a same-colour bar: no IFVG
        ifvg_dir = -int(f.direction)
        span = slice(int(f.i1), j + 1)
        extreme = h[span].max() if ifvg_dir == -1 else l[span].min()
        rows.append(
            (
                k,
                ifvg_dir,
                j,
                df.index[j],
                df.index[j] + pd.Timedelta(seconds=bar_seconds),
                c[j],
                f.bottom,
                f.top,
                extreme,
            )
        )
    return pd.DataFrame(rows, columns=cols)
