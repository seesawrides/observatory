"""
What a star's place and colour come from: how violent each day was, and how far below the peak.

A day's values use only that day and the ones before it, so a new day never changes an old one.
"""

import numpy as np
import pandas as pd

DECAY = 0.94            # RiskMetrics' weight for daily data
WARM_UP = 20            # moves needed before volatility is given


def measure(raw):
    """
    From the index's closes, one row per day:

      log_volatility  ln of the exponentially weighted daily volatility, that day included
      depth           ln(close / highest close so far), at most 0
      log_return      ln(close / the close before)

    The first WARM_UP days are left out.
    """
    raw = raw.sort_values("timestamp")
    close = raw["close"].astype(float)
    log_return = np.log(close).diff()
    variance = (log_return ** 2).ewm(alpha=1 - DECAY, min_periods=WARM_UP).mean()
    days = pd.DataFrame({"date": raw["timestamp"], "log_volatility": np.log(np.sqrt(variance)),
                         "depth": np.log(close / close.cummax()), "log_return": log_return})
    return days.dropna(subset=["log_volatility"]).reset_index(drop=True)
