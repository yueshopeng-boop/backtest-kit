import numpy as np
import pandas as pd
import pytest

from backtest_kit import OrbConfig, check_crt, check_fvg, check_ifvg, check_orb, run_orb
from backtest_kit.patterns import classify_crt, detect_fvgs, detect_ifvgs
from backtest_kit.synthetic import generate_ohlc
from backtest_kit.timeutils import assign_session, session_date, to_local


@pytest.fixture(scope="module")
def m1():
    return generate_ohlc(days=25, seed=3)


def _bars(rows):
    idx = pd.date_range("2024-01-02", periods=len(rows), freq="1min", tz="UTC")
    return pd.DataFrame(rows, columns=["open", "high", "low", "close"], index=idx)


def test_fvg_confirmed_only_after_third_bar_closes():
    df = _bars([(10, 11, 9, 10.5), (10.5, 13, 10.4, 12.9), (12.9, 14, 12, 13.5)])  # high[0]=11 < low[2]=12
    f = detect_fvgs(df)
    assert len(f) == 1 and f.direction[0] == 1 and (f.bottom[0], f.top[0]) == (11, 12)
    assert f.confirmed_at[0] == df.index[2] + pd.Timedelta(minutes=1)
    assert len(detect_fvgs(df.iloc[:2])) == 0      # nothing before bar 3 exists


def test_ifvg_requires_opposite_full_body_cover():
    base = [(10, 11, 9, 10.5), (10.5, 13, 10.4, 12.9), (12.9, 14, 12, 13.5)]
    inv = _bars(base + [(13.5, 13.6, 10.5, 10.8)])          # bearish body covers [11,12]
    same = _bars(base + [(10.5, 13.6, 10.4, 13.5)])         # bullish body covers it -> consumed
    wick = _bars(base + [(13.5, 13.6, 10.5, 12.5)])         # body 12.5..13.5 does not cover
    assert len(detect_ifvgs(inv, detect_fvgs(inv))) == 1
    assert len(detect_ifvgs(same, detect_fvgs(same))) == 0
    assert len(detect_ifvgs(wick, detect_fvgs(wick))) == 0


def test_crt_branches():
    assert classify_crt(10, 5, 11, 6, 10.5) == ("body_break_high", "C2.high")
    assert classify_crt(10, 5, 10, 6, 9.5) == ("wick_break_high", "C2.low")
    assert classify_crt(10, 5, 8, 4, 4.5) == ("body_break_low", "C2.low")
    assert classify_crt(10, 5, 8, 5, 6) == ("wick_break_low", "C2.high")
    assert classify_crt(10, 5, 11, 4, 7) is None                       # wick-only dual -> skip
    assert classify_crt(10, 5, 11, 4, 10.5) == ("body_break_high", "C2.high")  # dual with body break


def test_sessions_dst_and_midnight_wrap():
    idx = pd.DatetimeIndex(["2024-01-02 01:00", "2024-07-02 00:00"], tz="UTC")   # 20:00 EST / 20:00 EDT prev day
    loc = to_local(idx)
    assert list(loc.hour) == [20, 20]
    assert list(assign_session(loc)) == ["asia", "asia"]
    assert [str(d) for d in session_date(loc)] == ["2024-01-01", "2024-07-01"]


def test_lookahead_checks_pass(m1):
    assert check_fvg(m1.iloc[:4000], n_samples=3)["ok"]
    assert check_ifvg(m1.iloc[:4000], n_samples=3)["ok"]
    assert check_crt(m1.resample("1h").agg({"open": "first", "high": "max", "low": "min", "close": "last"}), n_samples=3)["ok"]
    for mode in ("classic", "second_break", "fail_flip", "candle_dir"):
        assert check_orb(m1, OrbConfig(mode=mode), n_samples=3)["ok"], mode


def test_orb_stop_wins_ties_and_r_bounds(m1):
    tr = run_orb(m1, OrbConfig(mode="classic", rr=2.0))
    assert len(tr) > 0
    assert tr["R"].max() <= 2.0 + 1e-9                    # no slippage -> TP gives exactly +2R at most
    assert set(tr["reason"]) <= {"TP", "SL", "EOD"}
