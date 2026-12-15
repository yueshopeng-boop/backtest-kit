"""Command line interface:  python -m backtest_kit <command> --help

Commands: synth, orb, fvg, crt, smt, vol, check. Every command reads CSVs from paths
you pass in; nothing is hard-coded.
"""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

import pandas as pd

from . import (
    OrbConfig,
    check_crt,
    check_fvg,
    check_ifvg,
    check_orb,
    load_ohlc,
    resample_ohlc,
    run_orb,
    session_volatility,
    summarize_trades,
    yearly_table,
)
from .patterns import detect_fvgs, detect_ifvgs, evaluate_crt, evaluate_smt, summarize_crt, summarize_smt
from .synthetic import generate_ohlc


def _load(a: argparse.Namespace, attr: str = "csv") -> pd.DataFrame:
    df = load_ohlc(getattr(a, attr), price=a.price, time_format=a.time_format)
    if getattr(a, "resample", None):
        df = resample_ohlc(df.iloc[:-1] if len(df) else df, a.resample)  # drop last (maybe incomplete) base bar
    return df


def _common(p: argparse.ArgumentParser, csv: bool = True) -> None:
    if csv:
        p.add_argument("--csv", required=True, help="OHLC CSV (UTC bar-open timestamps)")
    p.add_argument("--price", default="auto", choices=["auto", "bid", "ask", "mid"])
    p.add_argument("--time-format", default=None, help="strptime format if timestamps are ambiguous")
    p.add_argument("--resample", default=None, help="optional pandas rule, e.g. 15min, 1h, 1D")


def _dump(obj) -> None:
    print(json.dumps(obj, ensure_ascii=False, indent=2, default=str))


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(prog="backtest_kit", description=__doc__.splitlines()[0])
    sub = ap.add_subparsers(dest="cmd", required=True)

    s = sub.add_parser("synth", help="write a synthetic OHLC CSV (random data, not market data)")
    s.add_argument("--out", required=True)
    s.add_argument("--days", type=int, default=40)
    s.add_argument("--step-min", type=int, default=1)
    s.add_argument("--seed", type=int, default=7)

    s = sub.add_parser("orb", help="opening range breakout backtest")
    _common(s)
    s.add_argument("--mode", default="classic", choices=["classic", "second_break", "fail_flip", "candle_dir"])
    s.add_argument("--tz", default="America/New_York")
    s.add_argument("--or-start", default="09:30")
    s.add_argument("--or-minutes", type=int, default=15)
    s.add_argument("--entry-cutoff", default="13:00")
    s.add_argument("--exit-time", default="15:55")
    s.add_argument("--rr", type=float, default=2.0)
    s.add_argument("--side", default="both", choices=["both", "long", "short"])
    s.add_argument("--slippage", type=float, default=0.0)
    s.add_argument("--commission", type=float, default=0.0)
    s.add_argument("--point-value", type=float, default=1.0)
    s.add_argument("--min-or-atr-pct", type=float, default=None)
    s.add_argument("--max-or-atr-pct", type=float, default=None)
    s.add_argument("--narrow-prev-day", action="store_true")
    s.add_argument("--trades-out", default=None, help="write trades CSV here")

    s = sub.add_parser("fvg", help="list FVGs (and IFVGs with --ifvg)")
    _common(s)
    s.add_argument("--ifvg", action="store_true")
    s.add_argument("--out", default=None)

    s = sub.add_parser("crt", help="CRT four-branch statistics")
    _common(s)
    s.add_argument("--out", default=None)

    s = sub.add_parser("smt", help="SMT divergence statistics for two instruments")
    s.add_argument("--a", required=True)
    s.add_argument("--b", required=True)
    s.add_argument("--freq", default="D", choices=["D", "W", "exact"])
    s.add_argument("--label-a", default="A")
    s.add_argument("--label-b", default="B")
    _common(s, csv=False)
    s.add_argument("--out", default=None)

    s = sub.add_parser("vol", help="session volatility (High-Low)/Close*100")
    _common(s)
    s.add_argument("--tz", default="America/New_York")
    s.add_argument("--out", default=None)

    s = sub.add_parser("check", help="look-ahead self-check (truncate + poison)")
    _common(s)
    s.add_argument("--what", required=True, choices=["fvg", "ifvg", "crt", "orb"])
    s.add_argument("--samples", type=int, default=6)
    s.add_argument("--mode", default="classic", help="ORB mode when --what orb")

    a = ap.parse_args(argv)

    if a.cmd == "synth":
        df = generate_ohlc(days=a.days, step_min=a.step_min, seed=a.seed)
        Path(a.out).parent.mkdir(parents=True, exist_ok=True)
        df.to_csv(a.out, index_label="time", date_format="%Y-%m-%dT%H:%M:%SZ")
        print(f"wrote {len(df)} synthetic bars to {a.out}")
        return 0

    if a.cmd == "smt":
        da, db = _load(a, "a"), _load(a, "b")
        tr = evaluate_smt(da, db, a.freq, a.label_a, a.label_b)
        _dump(summarize_smt(tr))
        if a.out:
            tr.to_csv(a.out, index=False)
        return 0

    df = _load(a)
    if a.cmd == "orb":
        cfg = OrbConfig(
            mode=a.mode,
            tz=a.tz,
            or_start=a.or_start,
            or_minutes=a.or_minutes,
            entry_cutoff=a.entry_cutoff,
            exit_time=a.exit_time,
            rr=a.rr,
            side=a.side,
            slippage=a.slippage,
            commission=a.commission,
            point_value=a.point_value,
            min_or_atr_pct=a.min_or_atr_pct,
            max_or_atr_pct=a.max_or_atr_pct,
            require_narrow_prev_day=a.narrow_prev_day,
        )
        tr = run_orb(df, cfg)
        _dump(summarize_trades(tr))
        print(yearly_table(tr).to_string(), file=sys.stderr)
        if a.trades_out:
            tr.to_csv(a.trades_out, index=False)
    elif a.cmd == "fvg":
        f = detect_fvgs(df)
        out = detect_ifvgs(df, f) if a.ifvg else f
        print(f"{len(f)} FVGs" + (f", {len(out)} IFVGs" if a.ifvg else ""))
        if a.out:
            out.to_csv(a.out, index=False)
    elif a.cmd == "crt":
        tr = evaluate_crt(df)
        _dump(summarize_crt(tr))
        if a.out:
            tr.to_csv(a.out, index=False)
    elif a.cmd == "vol":
        v = session_volatility(df, a.tz)
        print(v.groupby("session")["vol_pct"].describe().round(3).to_string())
        if a.out:
            v.to_csv(a.out, index=False)
    elif a.cmd == "check":
        if a.what == "fvg":
            r = check_fvg(df, n_samples=a.samples)
        elif a.what == "ifvg":
            r = check_ifvg(df, n_samples=a.samples)
        elif a.what == "crt":
            r = check_crt(df, n_samples=a.samples)
        else:
            r = check_orb(df, OrbConfig(mode=a.mode), n_samples=a.samples)
        _dump(r)
        return 0 if r["ok"] else 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
