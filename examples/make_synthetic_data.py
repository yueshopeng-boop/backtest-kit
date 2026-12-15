"""Write the synthetic example datasets to examples/data/ (also writes a 200-row format sample).

    python examples/make_synthetic_data.py
"""
from _common import DATA_DIR, ensure_data
from backtest_kit import load_ohlc

paths = ensure_data()
df = load_ohlc(paths["m1"])
sample = DATA_DIR / "sample_format.csv"
df.iloc[:200].to_csv(sample, index_label="time", date_format="%Y-%m-%dT%H:%M:%SZ")
for k, p in paths.items():
    print(f"{k}: {p}")
print(f"format sample: {sample}")
