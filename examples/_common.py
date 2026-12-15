"""Shared helper for the examples: make sure the synthetic data exists."""

import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))  # allow running without installing the package

from backtest_kit.synthetic import generate_ohlc, generate_pair  # noqa: E402

DATA_DIR = Path(__file__).resolve().parent / "data"


def ensure_data() -> dict:
    """Create (if missing) deterministic synthetic CSVs under examples/data/ and return their paths.
    All data are random numbers -- there is no real market data in this repository."""
    DATA_DIR.mkdir(exist_ok=True)
    paths = {
        "m1": DATA_DIR / "synthetic_1m.csv",
        "a_d1": DATA_DIR / "synthetic_pair_a_d1.csv",
        "b_d1": DATA_DIR / "synthetic_pair_b_d1.csv",
    }
    if not paths["m1"].exists():
        generate_ohlc(days=40, step_min=1, seed=7).to_csv(
            paths["m1"], index_label="time", date_format="%Y-%m-%dT%H:%M:%SZ"
        )
    if not paths["a_d1"].exists():
        a, b = generate_pair(days=200, step_min=1440, seed=11)
        a.to_csv(paths["a_d1"], index_label="time", date_format="%Y-%m-%dT%H:%M:%SZ")
        b.to_csv(paths["b_d1"], index_label="time", date_format="%Y-%m-%dT%H:%M:%SZ")
    return paths
