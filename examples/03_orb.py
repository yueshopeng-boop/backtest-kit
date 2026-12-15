"""ORB engine: run every mode on synthetic 1-minute data and print summaries.

The numbers are meaningless (random data) -- the point is to show the API.

    python examples/03_orb.py
"""

import pandas as pd
from backtest_kit import OrbConfig, load_ohlc, run_orb, summarize_trades, yearly_table

from _common import ensure_data

df = load_ohlc(ensure_data()["m1"])
rows = []
for mode in ("classic", "second_break", "fail_flip", "candle_dir"):
    cfg = OrbConfig(mode=mode, or_start="09:30", or_minutes=15, rr=2.0, slippage=0.05, commission=0.1)
    tr = run_orb(df, cfg)
    s = summarize_trades(tr)
    rows.append(
        {
            "mode": mode,
            "trades": s["trades"],
            "win%": s["win_rate_pct"],
            "avg_R": s["avg_R"],
            "total_R": s["total_R"],
            "reasons": s["by_reason"],
        }
    )
print(pd.DataFrame(rows).to_string(index=False))
print("\nPer-year table for classic mode:")
print(yearly_table(run_orb(df, OrbConfig(mode="classic"))).to_string())
