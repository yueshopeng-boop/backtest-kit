"""Write the README figures from synthetic bars.

matplotlib is used only by this script. It is not a dependency of backtest-kit.
The pictures are illustrations of the API on random numbers, not trading results.

    python docs/make_figures.py
"""

from __future__ import annotations

import os
import sys
from pathlib import Path

os.environ["MPLBACKEND"] = "Agg"
ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

import matplotlib.pyplot as plt
import pandas as pd
from backtest_kit import OrbConfig, check_crt, check_fvg, check_ifvg, check_orb, resample_ohlc, run_orb
from backtest_kit.lookahead import lookahead_check
from backtest_kit.synthetic import generate_ohlc

OUT = Path(__file__).resolve().parent / "images"


def _equity(df: pd.DataFrame) -> None:
    trades = run_orb(df, OrbConfig(mode="classic", or_start="09:30", or_minutes=15, rr=2.0))
    if len(trades) == 0:
        raise SystemExit("classic ORB produced no trades on the synthetic sample")
    equity = trades["R"].cumsum()
    fig, ax = plt.subplots(figsize=(8.2, 4.2), dpi=140)
    ax.plot(range(1, len(equity) + 1), equity.to_numpy(), color="#1565c0", lw=1.6)
    ax.axhline(0, color="#90a4ae", lw=0.8)
    ax.set_xlabel("Trade number")
    ax.set_ylabel("Cumulative R")
    ax.set_title("Synthetic classic ORB — cumulative R (random bars, not a result)")
    ax.grid(True, color="#eceff1")
    fig.tight_layout()
    fig.savefig(OUT / "orb_equity_curve.png")
    plt.close(fig)


def _contaminated(d: pd.DataFrame) -> pd.DataFrame:
    """Intentionally look-ahead: the threshold uses the full-sample median."""
    sel = d[d["close"] > d["close"].median() * 1.001].iloc[:50]
    out = pd.DataFrame({"t": sel.index, "close": sel["close"].to_numpy()})
    out["known_time"] = out["t"] + pd.Timedelta(minutes=1)
    return out


def _checks(df: pd.DataFrame) -> None:
    small = df.iloc[:6000]
    rows = [
        ("FVG", check_fvg(small, n_samples=3), True),
        ("IFVG", check_ifvg(small, n_samples=3), True),
        ("CRT (1h)", check_crt(resample_ohlc(df, "1h"), n_samples=3), True),
        ("ORB classic", check_orb(df, OrbConfig(mode="classic"), n_samples=3), True),
        ("Negative control", lookahead_check(_contaminated, small, "known_time", n_samples=3), False),
    ]
    cell = []
    colors = []
    for name, result, expect_ok in rows:
        ok = bool(result["ok"])
        if ok == expect_ok and expect_ok:
            status = f"pass  ({result['checked']} runs)"
            color = "#e8f5e9"
        elif ok == expect_ok and not expect_ok:
            status = f"lookahead detected  ({result['checked']} runs)"
            color = "#fff8e1"
        else:
            status = f"UNEXPECTED ok={ok}"
            color = "#ffebee"
        cell.append([name, status])
        colors.append(color)
        print(f"{name}: ok={ok} checked={result['checked']} expect_ok={expect_ok}")

    fig, ax = plt.subplots(figsize=(8.2, 3.4), dpi=140)
    ax.axis("off")
    ax.set_title("Lookahead self-checks on synthetic bars", loc="left", pad=12, fontsize=12)
    table = ax.table(cellText=cell, colLabels=["Check", "Result"], loc="center", cellLoc="left")
    table.auto_set_font_size(False)
    table.set_fontsize(10)
    table.scale(1, 1.45)
    for (row, _col), item in table.get_celld().items():
        item.set_edgecolor("#cfd8dc")
        if row == 0:
            item.set_facecolor("#eceff1")
            item.set_text_props(weight="bold")
        else:
            item.set_facecolor(colors[row - 1])
    fig.tight_layout()
    fig.savefig(OUT / "lookahead_checks.png", bbox_inches="tight")
    plt.close(fig)


def main() -> None:
    OUT.mkdir(parents=True, exist_ok=True)
    df = generate_ohlc(days=30, step_min=1, seed=7)
    _equity(df)
    _checks(df)
    print(f"wrote {OUT / 'orb_equity_curve.png'}")
    print(f"wrote {OUT / 'lookahead_checks.png'}")


if __name__ == "__main__":
    main()
