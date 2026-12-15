"""Synthetic OHLC generator (random, NOT market data) for examples and tests.

Produces a Mon-Fri, 24h UTC-labelled series with a simple intraday volatility profile
(busier around the local 08:00-11:00 of America/New_York) and persistent drift bursts,
so breakouts, gaps and FVGs do occur. Prices are plain random-walk output.
"""

from __future__ import annotations

from typing import Optional, Tuple

import numpy as np
import pandas as pd

from .timeutils import to_local


def _index(start: str, days: int, step_min: int) -> pd.DatetimeIndex:
    per_day = 1440 // step_min
    parts = [
        pd.date_range(d, periods=per_day, freq=f"{step_min}min") for d in pd.bdate_range(start, periods=days, tz="UTC")
    ]
    out = parts[0]
    for p in parts[1:]:
        out = out.append(p)
    return out.rename("time")


def _profile(idx: pd.DatetimeIndex) -> np.ndarray:
    hr = to_local(idx, "America/New_York").hour.to_numpy(int)
    prof = np.where(
        (hr >= 8) & (hr < 11), 1.8, np.where((hr >= 11) & (hr < 17), 1.1, np.where((hr >= 2) & (hr < 8), 0.9, 0.5))
    )
    return prof / np.sqrt(np.mean(prof**2))


def _ohlc_from_returns(
    idx: pd.DatetimeIndex, ret: np.ndarray, sig: np.ndarray, start_price: float, rng: np.random.Generator
) -> pd.DataFrame:
    close = start_price * np.exp(np.cumsum(ret))
    open_ = np.r_[start_price, close[:-1]]
    wick = np.abs(rng.normal(0, 0.5, size=(2, len(ret)))) * sig[None, :]
    high = np.maximum(open_, close) * (1 + wick[0])
    low = np.minimum(open_, close) * (1 - wick[1])
    df = pd.DataFrame(
        {
            "open": open_,
            "high": high,
            "low": low,
            "close": close,
            "volume": rng.integers(50, 500, size=len(ret)).astype(float),
        },
        index=idx,
    )
    df[["open", "high", "low", "close"]] = df[["open", "high", "low", "close"]].round(2)
    df["high"] = df[["open", "high", "low", "close"]].max(axis=1)
    df["low"] = df[["open", "high", "low", "close"]].min(axis=1)
    return df


def _returns(
    idx: pd.DatetimeIndex,
    step_min: int,
    daily_vol_pct: float,
    rng: np.random.Generator,
    common: Optional[np.ndarray] = None,
    rho: float = 1.0,
) -> Tuple[np.ndarray, np.ndarray]:
    n = len(idx)
    sig = daily_vol_pct / 100.0 / np.sqrt(1440 / step_min) * _profile(idx)
    eps = rng.normal(size=n)
    if common is not None:
        eps = rho * common + np.sqrt(1 - rho**2) * eps
    return eps, sig


def generate_ohlc(
    start: str = "2024-01-01",
    days: int = 60,
    step_min: int = 1,
    seed: int = 7,
    start_price: float = 1000.0,
    daily_vol_pct: float = 0.8,
) -> pd.DataFrame:
    """One synthetic instrument."""
    rng = np.random.default_rng(seed)
    idx = _index(start, days, step_min)
    eps, sig = _returns(idx, step_min, daily_vol_pct, rng)
    mu = np.zeros(len(idx))
    shock = rng.normal(size=len(idx))
    for i in range(1, len(idx)):  # persistent drift bursts (AR(1))
        mu[i] = 0.98 * mu[i - 1] + 0.02 * shock[i]
    ret = sig * (eps + 1.0 * mu)  # mu has std ~0.1: a mild persistent drift
    return _ohlc_from_returns(idx, ret, sig, start_price, rng)


def generate_pair(
    start: str = "2024-01-01",
    days: int = 120,
    step_min: int = 1440,
    seed: int = 11,
    rho: float = 0.8,
    daily_vol_pct: float = 1.0,
) -> Tuple[pd.DataFrame, pd.DataFrame]:
    """Two correlated synthetic instruments (for SMT demos). Use step_min=1440 for daily bars."""
    rng = np.random.default_rng(seed)
    idx = _index(start, days, step_min)
    common = rng.normal(size=len(idx))
    ea, sig = _returns(idx, step_min, daily_vol_pct, rng, common, rho)
    eb, _ = _returns(idx, step_min, daily_vol_pct, rng, common, rho)
    a = _ohlc_from_returns(idx, sig * ea, sig, 1000.0, rng)
    b = _ohlc_from_returns(idx, sig * eb, sig, 50.0, rng)
    return a, b
