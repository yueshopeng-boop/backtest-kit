"""Look-ahead self-checks: truncation recompute + future-poison tests.

Also runs a deliberately look-ahead-contaminated function as a negative control; the
checker must FAIL it, otherwise the tool itself would be untrustworthy.

    python examples/05_lookahead_checks.py
"""

import sys

import pandas as pd
from backtest_kit import (
    OrbConfig,
    check_crt,
    check_fvg,
    check_ifvg,
    check_orb,
    load_ohlc,
    lookahead_check,
    resample_ohlc,
)

from _common import ensure_data

df = load_ohlc(ensure_data()["m1"])
small = df.iloc[:6000]
results = {
    "fvg": check_fvg(small, n_samples=4),
    "ifvg": check_ifvg(small, n_samples=4),
    "crt (1h bars)": check_crt(resample_ohlc(df, "1h"), n_samples=5),
    "orb classic": check_orb(df, OrbConfig(mode="classic"), n_samples=5),
    "orb fail_flip": check_orb(df, OrbConfig(mode="fail_flip"), n_samples=5),
}


def contaminated(d: pd.DataFrame) -> pd.DataFrame:
    """BAD on purpose: threshold uses the full-sample median (information from the future)."""
    sel = d[d["close"] > d["close"].median() * 1.001].iloc[:50]
    out = pd.DataFrame({"t": sel.index, "close": sel["close"].to_numpy()})
    out["known_time"] = out["t"] + pd.Timedelta(minutes=1)
    return out


control = lookahead_check(contaminated, small, "known_time", n_samples=4)
ok = True
for name, r in results.items():
    print(f"{name:15s} ok={r['ok']}  runs={r['checked']}")
    ok &= r["ok"]
print(f"{'negative control':15s} detected_lookahead={not control['ok']}")
ok &= not control["ok"]
sys.exit(0 if ok else 1)
