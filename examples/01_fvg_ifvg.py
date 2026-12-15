"""FVG / IFVG detection with explicit 'known at' times.

    python examples/01_fvg_ifvg.py
"""
from _common import ensure_data
from backtest_kit import load_ohlc, resample_ohlc
from backtest_kit.patterns import detect_fvgs, detect_ifvgs, track_fvg_fills

df5 = resample_ohlc(load_ohlc(ensure_data()["m1"]), "5min")
fvgs = detect_fvgs(df5)
fills = track_fvg_fills(df5, fvgs)
ifvgs = detect_ifvgs(df5, fvgs, max_bars=48)   # only look 48 bars (4h) past the FVG
print(f"{len(df5)} five-minute bars -> {len(fvgs)} FVGs, {len(ifvgs)} IFVGs (within 48 bars)")
print("\nfirst FVGs (note confirmed_at = close of the 3rd bar):")
print(fvgs.head(3)[["direction", "bottom", "top", "t3", "confirmed_at"]].to_string())
print(f"\nfraction fully filled later: {(fills['fully_filled_idx'] >= 0).mean():.2%}")
print("\nfirst IFVGs (known at the close of the inversion bar):")
print(ifvgs.head(3)[["direction", "entry_price", "span_extreme", "confirmed_at"]].to_string())
