"""backtest_kit -- small, dependency-light toolkit for look-ahead-free bar backtests.

Modules
-------
data        CSV loading (UTC, open-labelled bars), resampling, safe HTF alignment
timeutils   timezone conversion, session buckets, (High-Low)/Close*100 volatility
patterns    FVG / IFVG / CRT / SMT detectors with explicit "known at" timestamps
orb         opening-range-breakout engine (classic / second_break / fail_flip / candle_dir)
lookahead   truncation + future-poison self-check tools
stats       R-multiple summaries
synthetic   random OHLC generator for examples and tests
"""

from .data import align_htf_to_ltf, infer_bar_seconds, load_ohlc, resample_ohlc, validate_ohlc
from .lookahead import check_crt, check_fvg, check_ifvg, check_orb, lookahead_check
from .orb import OrbConfig, run_orb
from .stats import summarize_trades, yearly_table
from .timeutils import EXAMPLE_SESSIONS, range_pct, session_volatility, to_local, trading_date

__version__ = "0.1.0"
__all__ = [
    "load_ohlc",
    "validate_ohlc",
    "resample_ohlc",
    "align_htf_to_ltf",
    "infer_bar_seconds",
    "OrbConfig",
    "run_orb",
    "summarize_trades",
    "yearly_table",
    "lookahead_check",
    "check_fvg",
    "check_ifvg",
    "check_crt",
    "check_orb",
    "EXAMPLE_SESSIONS",
    "range_pct",
    "session_volatility",
    "to_local",
    "trading_date",
]
