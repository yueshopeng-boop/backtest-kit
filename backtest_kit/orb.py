"""Opening-Range-Breakout (ORB) backtest engine -- bar-by-bar, no look-ahead.

Mechanics
---------
* The opening range (OR) is built from the bars whose local open time falls in
  [or_start, or_start + or_minutes). It is "locked" only once the first bar *after* that
  window starts, i.e. after the last OR bar has closed.
* Breakouts are detected on a bar **close** beyond the OR; the order is filled at the
  **next bar's open** (plus adverse slippage). Stop and target are fixed at signal time
  from the signal-bar close:  stop = opposite OR boundary, target = rr * risk.
  R-multiples are measured against that signal-time risk.
* If stop and target are both inside one bar's range, the stop is assumed hit first.
* Gaps: if a bar opens beyond the stop (or target) the exit happens at that open.
* Positions are closed at the first bar whose local time >= exit_time; positions still
  open at the end of a (completed) day are closed at that day's last close. A position
  still open at the very end of the data is dropped (never marked with unknown prices).
* Optional filters use *previous completed* trading days only (ATR(14), narrow-day).

Modes
-----
classic       first bar close beyond the OR (either side) -> trade in that direction.
second_break  the first close beyond one side is only recorded; trade the break of the
              *opposite* side afterwards (a failed first break).
fail_flip     classic entry; if stopped out and time remains, reverse once (stop at the
              opposite OR boundary, target by rr).
candle_dir    direction = sign(last OR close - first OR open); enter at the first bar open
              after the OR window (one trade per day).

All default parameter values are illustrative examples, not recommendations.
"""

from __future__ import annotations

from dataclasses import asdict, dataclass
from typing import Dict, List, Optional

import numpy as np
import pandas as pd

from .data import validate_ohlc
from .timeutils import minute_of_day, parse_hhmm, to_local, trading_date

MODES = ("classic", "second_break", "fail_flip", "candle_dir")


@dataclass
class OrbConfig:
    mode: str = "classic"
    tz: str = "America/New_York"  # local clock used for OR window / cutoffs
    or_start: str = "09:30"  # local HH:MM
    or_minutes: int = 15
    entry_cutoff: str = "13:00"  # no new signals at/after this local time
    exit_time: str = "15:55"  # flatten at first bar at/after this local time
    rr: float = 2.0  # target = rr * risk
    side: str = "both"  # both | long | short
    slippage: float = 0.0  # adverse price units per fill
    commission: float = 0.0  # per side, per 1 unit
    point_value: float = 1.0  # money per 1.0 price move per unit
    day_rollover_hour: int = 18  # local hour at which the next trading day starts
    atr_period: int = 14
    min_or_atr_pct: Optional[float] = None  # filter: OR width / prev-ATR * 100 >= this
    max_or_atr_pct: Optional[float] = None  # filter: ... <= this
    require_narrow_prev_day: bool = False  # prev day range < mean of prior 20 day ranges
    name: str = ""

    def validate(self) -> None:
        if self.mode not in MODES:
            raise ValueError(f"mode must be one of {MODES}")
        if self.side not in ("both", "long", "short"):
            raise ValueError("side must be both/long/short")
        if self.rr <= 0 or self.or_minutes <= 0:
            raise ValueError("rr and or_minutes must be positive")


def daily_features(df: pd.DataFrame, tdate: np.ndarray, atr_period: int = 14) -> pd.DataFrame:
    """Per trading-day features, shifted so row D only contains information up to D-1."""
    g = (
        pd.DataFrame({"h": df["high"].to_numpy(), "l": df["low"].to_numpy(), "c": df["close"].to_numpy(), "d": tdate})
        .groupby("d", sort=True)
        .agg(h=("h", "max"), l=("l", "min"), c=("c", "last"))
    )
    rng = g["h"] - g["l"]
    pc = g["c"].shift(1)
    tr = pd.concat([rng, (g["h"] - pc).abs(), (g["l"] - pc).abs()], axis=1).max(axis=1)
    tr.iloc[0] = rng.iloc[0]
    atr = np.full(len(tr), np.nan)
    n = atr_period
    if len(tr) >= n:
        atr[n - 1] = tr.iloc[:n].mean()
        for i in range(n, len(tr)):  # Wilder smoothing
            atr[i] = (atr[i - 1] * (n - 1) + tr.iloc[i]) / n
    out = pd.DataFrame(index=g.index)
    out["atr_prev"] = pd.Series(atr, index=g.index).shift(1)
    avg20 = rng.shift(1).rolling(20, min_periods=5).mean()
    out["narrow_prev"] = (rng.shift(1) < avg20).fillna(False)
    return out


def run_orb(df: pd.DataFrame, cfg: OrbConfig) -> pd.DataFrame:
    """Run the ORB simulation on a UTC-indexed OHLC DataFrame; return one row per trade.

    The returned frame has `attrs["or_days"]¬ = number of days with an opening-range window.
    """
    cfg.validate()
    problems = validate_ohlc(df)
    if problems:
        raise ValueError("bad OHLC input: " + "; ".join(problems))
    loc = to_local(df.index, cfg.tz)
    mod = minute_of_day(loc)
    ldate = np.array(loc.date)
    tdate = trading_date(loc, cfg.day_rollover_hour)
    feats = daily_features(df, tdate, cfg.atr_period)

    o, h, l, c = (df[x].to_numpy(float) for x in ("open", "high", "low", "close"))
    n = len(df)
    or_s = parse_hhmm(cfg.or_start)
    or_e = or_s + cfg.or_minutes
    cut_m = parse_hhmm(cfg.entry_cutoff)
    exit_m = parse_hhmm(cfg.exit_time)
    slip, d_rr = cfg.slippage, cfg.rr

    codes = pd.factorize(ldate)[0]
    starts = np.flatnonzero(np.r_[True, codes[1:] != codes[:-1]])
    ends = np.r_[starts[1:], n]

    trades: List[dict] = []
    or_days = 0

    def side_ok(d: int) -> bool:
        return cfg.side == "both" or (cfg.side == "long" and d == 1) or (cfg.side == "short" and d == -1)

    for gi, (s, e) in enumerate(zip(starts, ends)):
        last_group = gi == len(starts) - 1
        in_or = np.flatnonzero((mod[s:e] >= or_s) & (mod[s:e] < or_e)) + s
        if len(in_or) == 0:
            continue
        or_days += 1
        post = np.flatnonzero(mod[s:e] >= or_e) + s
        if len(post) == 0:
            continue
        i_start = int(post[0])
        orH, orL = float(h[in_or].max()), float(l[in_or].min())
        or_open, last_or = float(o[in_or[0]]), int(in_or[-1])
        or_width = orH - orL
        td = tdate[in_or[0]]
        atr = feats["atr_prev"].get(td, np.nan)
        narrow = bool(feats["narrow_prev"].get(td, False))
        atr_pct = or_width / atr * 100.0 if (atr == atr and atr > 0) else np.nan
        ok = True
        if cfg.min_or_atr_pct is not None:
            ok &= (atr_pct == atr_pct) and atr_pct >= cfg.min_or_atr_pct
        if cfg.max_or_atr_pct is not None:
            ok &= (atr_pct == atr_pct) and atr_pct <= cfg.max_or_atr_pct
        if cfg.require_narrow_prev_day:
            ok &= narrow
        if not ok or or_width <= 0:
            continue

        pos = 0
        entry = sl = tp = risk = np.nan
        sig_i = fill_i = -1
        pending = None  # (dir, stop, target, risk, signal_idx)
        traded = flips = 0
        first_dir = 0
        second_done = False
        pos_is_flip = False

        def close_pos(i: int, px: float, reason: str, known: Optional[int] = None) -> None:
            nonlocal pos
            d = pos
            R = (px - entry) * d / risk if risk > 0 else 0.0
            pnl = (px - entry) * d * cfg.point_value - 2 * cfg.commission
            trades.append(
                dict(
                    name=cfg.name or cfg.mode,
                    mode=cfg.mode,
                    side="LONG" if d == 1 else "SHORT",
                    trade_date=str(ldate[sig_i]),
                    year=int(loc[sig_i].year),
                    signal_idx=int(sig_i),
                    entry_idx=int(fill_i),
                    exit_idx=int(i),
                    known_idx=int(i if known is None else known),
                    signal_time=df.index[sig_i],
                    entry_time=df.index[fill_i],
                    exit_time=df.index[i],
                    or_high=orH,
                    or_low=orL,
                    or_atr_pct=float(atr_pct),
                    entry=float(entry),
                    stop=float(sl),
                    target=float(tp),
                    exit=float(px),
                    risk=float(risk),
                    R=float(R),
                    pnl=float(pnl),
                    reason=reason,
                    is_flip=pos_is_flip,
                )
            )
            pos = 0

        def queue(d: int, stop: float, est: float, i: int) -> bool:
            nonlocal pending
            r = abs(est - stop)
            if r <= 0 or (d == 1 and est <= stop) or (d == -1 and est >= stop) or not side_ok(d):
                return False
            pending = (d, stop, est + d * r * d_rr, r, i)
            return True

        if cfg.mode == "candle_dir" and mod[i_start] < cut_m:
            d = 1 if c[last_or] > or_open else (-1 if c[last_or] < or_open else 0)
            if d != 0:
                queue(d, orL if d == 1 else orH, float(o[i_start]), last_or)
                if pending is not None:
                    traded = 1

        for i in range(i_start, e):
            just_stopped = False
            # --- 1) fill a queued entry at this bar's open ---
            if pending is not None and pos == 0:
                if mod[i] >= exit_m:
                    pending = None
                else:
                    d, psl, ptp, prisk, psig = pending
                    pending = None
                    pos, entry, sl, tp, risk, sig_i, fill_i = d, o[i] + slip * d, psl, ptp, prisk, psig, i
            # --- 2) manage the open position ---
            if pos != 0:
                if (pos == 1 and o[i] <= sl) or (pos == -1 and o[i] >= sl):
                    close_pos(i, o[i] - slip * pos, "SL")
                    just_stopped = True
                elif (pos == 1 and o[i] >= tp) or (pos == -1 and o[i] <= tp):
                    close_pos(i, o[i], "TP")
                elif mod[i] >= exit_m:
                    close_pos(i, o[i] - slip * pos, "EOD")
                else:
                    hit_sl = (l[i] <= sl) if pos == 1 else (h[i] >= sl)
                    hit_tp = (h[i] >= tp) if pos == 1 else (l[i] <= tp)
                    if hit_sl:  # stop wins ties
                        close_pos(i, sl - slip * pos, "SL")
                        just_stopped = True
                    elif hit_tp:
                        close_pos(i, tp, "TP")
            # --- 3) fail-flip: reverse once after a stop-out (decided on this bar's close) ---
            if just_stopped and cfg.mode == "fail_flip" and flips == 0 and mod[i] < cut_m:
                nd = -1 if trades[-1]["side"] == "LONG" else 1  # reverse the stopped trade
                if queue(int(nd), orL if nd == 1 else orH, float(c[i]), i):
                    flips = 1
                    pos_is_flip = True
                continue
            if pos != 0 or pending is not None or mod[i] >= cut_m or cfg.mode == "candle_dir":
                continue
            # --- 4) breakout signals on this bar's close ---
            b_up, b_dn = c[i] > orH, c[i] < orL
            if cfg.mode in ("classic", "fail_flip"):
                if traded == 0:
                    if b_up and queue(1, orL, float(c[i]), i):
                        traded, first_dir = 1, 1
                    elif b_dn and queue(-1, orH, float(c[i]), i):
                        traded, first_dir = 1, -1
            elif cfg.mode == "second_break":
                if first_dir == 0:
                    first_dir = 1 if b_up else (-1 if b_dn else 0)
                elif traded == 0 and not second_done:
                    if first_dir == -1 and b_up and queue(1, orL, float(c[i]), i):
                        traded = 1
                        second_done = True
                    elif first_dir == 1 and b_dn and queue(-1, orH, float(c[i]), i):
                        traded = 1
                        second_done = True
        # --- end of day ---
        if pos != 0 and not last_group:
            close_pos(e - 1, float(c[e - 1]), "EOD", known=int(e))
    out = pd.DataFrame(trades)
    out.attrs["or_days"] = or_days
    out.attrs["config"] = asdict(cfg)
    return out
