"""Look-ahead self-check tools.

The idea: a procedure has no look-ahead iff every result that is *known* at time T is
exactly the same when the procedure only ever sees data up to T.

* **truncate**: re-run `fn` on `df.iloc[:k+1]` and compare with the full-data result,
  restricted to rows whose `known_col` timestamp is <= the close of bar k.
* **poison**: re-run `fn` on the full-length data whose bars *after* k were scaled by random
  factors (garbage future) and compare in the same way. Catches code that peeks forward
  even when it never "slices" the future.

`fn` is any callable `DataFrame -> DataFrame` returning one row per event/trade, and each
row must carry a `known_col` timestamp (when the row could first be known).
Cut points are placed exactly at the bar where sampled events become known (event must
be present) and one bar before (must be absent), plus random bars.
"""

from __future__ import annotations

from typing import Callable, Dict, List, Optional

import numpy as np
import pandas as pd

from .data import infer_bar_seconds


def _compare(expected: pd.DataFrame, got: pd.DataFrame, cols: Optional[List[str]]) -> Optional[str]:
    if len(expected) == 0 and len(got) == 0:
        return None
    e = expected.reset_index(drop=True)
    g = got.reset_index(drop=True)
    if cols:
        e, g = e[cols], g[cols]
    if len(e) != len(g):
        return f"row count differs: expected {len(e)}, got {len(g)}"
    try:
        pd.testing.assert_frame_equal(e, g, check_dtype=False, check_exact=False, rtol=1e-9, atol=1e-9)
    except AssertionError as exc:  # pragma: no cover - message only
        return str(exc).splitlines()[0][:160]
    return None


def _poison(df: pd.DataFrame, k: int, rng: np.random.Generator) -> pd.DataFrame:
    out = df.copy()
    f = rng.uniform(0.5, 1.5, size=len(df) - k - 1)
    for col in ("open", "high", "low", "close"):
        out.iloc[k + 1 :, out.columns.get_loc(col)] = out[col].to_numpy()[k + 1 :] * f
    return out


def lookahead_check(
    fn: Callable[[pd.DataFrame], pd.DataFrame],
    df: pd.DataFrame,
    known_col: str,
    mode: str = "both",
    n_samples: int = 8,
    n_random: int = 3,
    seed: int = 0,
    bar_seconds: Optional[int] = None,
    compare_cols: Optional[List[str]] = None,
) -> Dict[str, object]:
    """Run the truncation and/or poison test. Returns {ok, checked, failures, ...}."""
    bs = pd.Timedelta(seconds=bar_seconds or infer_bar_seconds(df))
    full = fn(df)
    rng = np.random.default_rng(seed)
    if len(full) == 0:
        return dict(ok=False, checked=0, failures=["function produced no events on full data"])
    picks = rng.choice(len(full), size=min(n_samples, len(full)), replace=False)
    cuts = set()
    idx_values = df.index
    for p in picks:
        kt = full[known_col].iloc[p]
        k = int(idx_values.searchsorted(kt - bs, side="left"))
        for kk in (k, k - 1):
            if 3 <= kk < len(df) - 1:
                cuts.add(kk)
    for kk in rng.integers(10, len(df) - 2, size=n_random):
        cuts.add(int(kk))
    modes = ["truncate", "poison"] if mode == "both" else [mode]
    failures = []
    runs = 0
    for k in sorted(cuts):
        T = df.index[k] + bs
        expected = full[full[known_col] <= T]
        for m in modes:
            data = df.iloc[: k + 1] if m == "truncate" else _poison(df, k, rng)
            got = fn(data)
            got = got[got[known_col] <= T] if len(got) else got
            runs += 1
            msg = _compare(expected, got, compare_cols)
            if msg:
                failures.append(dict(mode=m, cut_bar=k, cut_time=str(df.index[k]), problem=msg))
    return dict(ok=not failures, checked=runs, cuts=len(cuts), failures=failures[:10])


# ---- ready-made wrappers for the detectors / engines in this package ----------------


def check_fvg(df: pd.DataFrame, **kw) -> Dict[str, object]:
    from .patterns import detect_fvgs

    bs = infer_bar_seconds(df)
    return lookahead_check(lambda d: detect_fvgs(d, bs), df, "confirmed_at", bar_seconds=bs, **kw)


def check_ifvg(df: pd.DataFrame, **kw) -> Dict[str, object]:
    from .patterns import detect_fvgs, detect_ifvgs

    bs = infer_bar_seconds(df)

    def fn(d: pd.DataFrame) -> pd.DataFrame:
        f = detect_fvgs(d, bs)
        out = detect_ifvgs(d, f, bs)
        return out.drop(columns=["fvg_row"])

    return lookahead_check(fn, df, "confirmed_at", bar_seconds=bs, **kw)


def check_crt(df: pd.DataFrame, **kw) -> Dict[str, object]:
    from .patterns import evaluate_crt

    bs = infer_bar_seconds(df)
    return lookahead_check(lambda d: evaluate_crt(d, bs), df, "outcome_known_at", bar_seconds=bs, **kw)


def check_orb(df: pd.DataFrame, cfg, **kw) -> Dict[str, object]:
    from .orb import run_orb

    bs_s = infer_bar_seconds(df)
    bs = pd.Timedelta(seconds=bs_s)

    def fn(d: pd.DataFrame) -> pd.DataFrame:
        tr = run_orb(d, cfg)
        if len(tr):
            tr["known_time"] = d.index[tr["known_idx"].to_numpy(int)] + bs
        else:
            tr["known_time"] = pd.Series(dtype="datetime64[ns, UTC]")
        return tr.drop(columns=["signal_idx", "entry_idx", "exit_idx", "known_idx"], errors="ignore")

    return lookahead_check(fn, df, "known_time", bar_seconds=bs_s, **kw)
