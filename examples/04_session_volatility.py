"""UTC -> America/New_York conversion, session buckets and (High-Low)/Close*100 volatility.

    python examples/04_session_volatility.py
"""
from _common import ensure_data
from backtest_kit import load_ohlc, range_pct, resample_ohlc, session_volatility, to_local

df = load_ohlc(ensure_data()["m1"])
print("UTC open  ->  New York open:", df.index[0], "->", to_local(df.index[:1])[0])
h1 = resample_ohlc(df, "1h")
print("\nmean 1h range% (High-Low)/Close*100:", round(float(range_pct(h1).mean()), 4))
sv = session_volatility(df, "America/New_York")
print("\nsession volatility (example buckets asia/london/us_am/us_pm), vol_pct summary:")
print(sv.groupby("session")["vol_pct"].agg(["count", "mean", "median"]).round(3).to_string())
