"""Candle-pattern detectors. Every detector reports *when the pattern becomes known*
(a `confirmed_at` / `known_at` timestamp = close time of the bar that completes it)
so downstream code can avoid look-ahead."""

from .crt import classify_crt, evaluate_crt, summarize_crt
from .fvg import detect_fvgs, track_fvg_fills
from .ifvg import detect_ifvgs
from .smt import align_pair, evaluate_smt, summarize_smt

__all__ = [
    "detect_fvgs",
    "track_fvg_fills",
    "detect_ifvgs",
    "classify_crt",
    "evaluate_crt",
    "summarize_crt",
    "align_pair",
    "evaluate_smt",
    "summarize_smt",
]
