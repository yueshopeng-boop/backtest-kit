"""Small trade-statistics helpers (R-multiple based)."""

from __future__ import annotations

from typing import Dict, Optional

import numpy as np
import pandas as pd


def summarize_trades(tr: pd.DataFrame, n_days: Optional[int] = None) -> Dict[str, object]:
    """Core numbers for a trades frame that has columns R, pnl, side, reason."""
    if tr is None or len(tr) == 0:
        return dict(trades=0, win_rate_pct=None, avg_R=None, total_R=0.0, profit_factor_R=None)
    n_days = n_days or tr.attrs.get("or_days")
    gp = tr.loc[tr["R"] > 0, "R"].sum()
    gl = -tr.loc[tr["R"] < 0, "R"].sum()
    out = dict(
        trades=int(len(tr)),
        per_day=round(len(tr) / n_days, 3) if n_days else None,
        win_rate_pct=round(100.0 * float((tr["R"] > 0).mean()), 1),
        avg_R=round(float(tr["R"].mean()), 3),
        total_R=round(float(tr["R"].sum()), 2),
        profit_factor_R=round(float(gp / gl), 2) if gl > 0 else None,
        long_total_R=round(float(tr.loc[tr["side"] == "LONG", "R"].sum()), 2),
        short_total_R=round(float(tr.loc[tr["side"] == "SHORT", "R"].sum()), 2),
    )
    out["by_reason"] = {str(k): int(v) for k, v in tr["reason"].value_counts().items()}
    return out


def yearly_table(tr: pd.DataFrame, year_col: str = "year") -> pd.DataFrame:
    """Trades / win rate / total R per calendar year."""
    if tr is None or len(tr) == 0:
        return pd.DataFrame(columns=["trades", "win_rate_pct", "total_R"])
    g = tr.groupby(year_col)
    return pd.DataFrame(
        {
            "trades": g.size(),
            "win_rate_pct": (g["R"].apply(lambda s: (s > 0).mean()) * 100).round(1),
            "total_R": g["R"].sum().round(2),
        }
    )
