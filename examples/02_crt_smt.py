"""CRT four-branch statistics and SMT divergence statistics on synthetic daily bars.

python examples/02_crt_smt.py
"""

import json

from backtest_kit import load_ohlc
from backtest_kit.patterns import evaluate_crt, evaluate_smt, summarize_crt, summarize_smt

from _common import ensure_data

p = ensure_data()
a, b = load_ohlc(p["a_d1"]), load_ohlc(p["b_d1"])
print("CRT on instrument A (daily):")
print(json.dumps(summarize_crt(evaluate_crt(a)), indent=1))
print("\nSMT A vs B (daily, aligned by calendar day):")
print(json.dumps(summarize_smt(evaluate_smt(a, b, "D", "A", "B")), indent=1))
print(
    "\nNote: these are hit rates on RANDOM data. Always compare against such a random baseline before reading anything into real-data numbers."
)
