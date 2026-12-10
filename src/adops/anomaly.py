"""Daily revenue anomaly detection per publisher: weekday-adjusted rolling median / MAD robust z-score."""
import numpy as np
import pandas as pd


def detect(daily: pd.DataFrame, window: int = 21, z: float = -4.0, min_run: int = 2) -> pd.DataFrame:
    """daily: columns date, publisher_id, gross_revenue. Returns runs of consecutive days with robust z <= z."""
    out = []
    # remove the network-wide weekly pattern so ordinary weekend dips are not flagged
    net = daily.groupby("date")["gross_revenue"].sum()
    dow = pd.to_datetime(net.index).dayofweek
    ratio = net / net.rolling(7, center=True, min_periods=7).mean()
    factor = ratio.groupby(dow).mean()
    for pub, g in daily.sort_values("date").groupby("publisher_id"):
        s = g.set_index("date")["gross_revenue"]
        s = s / factor.reindex(pd.to_datetime(s.index).dayofweek).values
        base = s.shift(1).rolling(window, min_periods=10)
        med = base.median()
        mad = base.apply(lambda x: np.median(np.abs(x - np.median(x))), raw=True)
        rz = 0.6745 * (s - med) / mad.replace(0, np.nan)
        flag = (rz <= z).fillna(False)
        run_id = (flag != flag.shift()).cumsum()
        for _, r in flag[flag].groupby(run_id[flag]):
            if len(r) >= min_run:
                days = r.index
                out.append({"publisher_id": pub, "start": str(days[0]), "end": str(days[-1]), "days": int(len(r)),
                            "min_robust_z": float(rz.loc[days].min()),
                            "revenue_lost_vs_baseline": float((med.loc[days] - s.loc[days]).sum())})
    return pd.DataFrame(out, columns=["publisher_id", "start", "end", "days", "min_robust_z", "revenue_lost_vs_baseline"])
