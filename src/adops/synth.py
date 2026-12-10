"""Seeded generator for a SYNTHETIC ad-network ledger. No real publisher, advertiser or employer data is used.

It produces publishers, campaigns, daily delivery and a monthly payout ledger. Known issues are injected on purpose
(wrong commission rates, duplicate payouts, missing payouts, a fill-rate outage) and returned as ground truth, so the
SQL reconciliation and anomaly checks can be scored honestly.
"""
from dataclasses import dataclass

import numpy as np
import pandas as pd

VERTICALS = ["News & Media", "Gaming", "Finance", "Lifestyle", "Technology", "Education"]
REGIONS = ["IN", "US", "EU", "SEA"]
TIERS = {"Gold": 0.70, "Silver": 0.65, "Bronze": 0.60}  # publisher revenue share
VERTICAL_ECPM = {"News & Media": 1.6, "Gaming": 2.4, "Finance": 4.2, "Lifestyle": 1.9, "Technology": 3.1, "Education": 1.4}
REGION_MULT = {"IN": 0.55, "US": 1.6, "EU": 1.25, "SEA": 0.7}


@dataclass
class Ledger:
    publishers: pd.DataFrame
    campaigns: pd.DataFrame
    delivery: pd.DataFrame
    payouts: pd.DataFrame
    truth: dict


def generate(n_publishers=48, n_campaigns=14, start="2025-01-01", end="2025-06-30", seed=2026) -> Ledger:
    rng = np.random.default_rng(seed)
    days = pd.date_range(start, end, freq="D")
    pubs = pd.DataFrame({
        "publisher_id": [f"PUB-{i:03d}" for i in range(1, n_publishers + 1)],
        "vertical": rng.choice(VERTICALS, n_publishers),
        "region": rng.choice(REGIONS, n_publishers, p=[0.35, 0.25, 0.25, 0.15]),
        "tier": rng.choice(list(TIERS), n_publishers, p=[0.25, 0.4, 0.35]),
        "account_manager": rng.choice(["AM-1", "AM-2", "AM-3", "AM-4"], n_publishers),
    })
    pubs["revenue_share"] = pubs["tier"].map(TIERS)
    pubs["daily_requests"] = (rng.lognormal(11.2, 0.8, n_publishers)).round().astype(int)
    pubs["base_fill"] = rng.uniform(0.55, 0.92, n_publishers).round(3)
    pubs["trend_per_day"] = rng.normal(0.0008, 0.0025, n_publishers).round(5)
    camps = pd.DataFrame({
        "campaign_id": [f"CMP-{i:02d}" for i in range(1, n_campaigns + 1)],
        "advertiser_vertical": rng.choice(["Retail", "Fintech", "Travel", "Gaming", "EdTech", "FMCG", "Auto"], n_campaigns),
        "pricing_model": rng.choice(["CPM", "CPC", "CPA"], n_campaigns, p=[0.5, 0.35, 0.15]),
    })
    camps["rate"] = np.where(camps.pricing_model == "CPM", rng.uniform(0.8, 3.5, n_campaigns),
                             np.where(camps.pricing_model == "CPC", rng.uniform(0.08, 0.6, n_campaigns), rng.uniform(2.0, 9.0, n_campaigns))).round(3)
    rows = []
    outage_pub = pubs["publisher_id"].iloc[int(rng.integers(0, n_publishers))]
    outage_days = days[(days >= "2025-04-07") & (days <= "2025-04-13")]
    if len(outage_days) == 0:  # short custom ranges: use 7 days in the middle
        mid = len(days) // 2
        outage_days = days[mid:mid + 7]
    weekday = np.array([1.0, 1.02, 1.03, 1.02, 0.98, 0.86, 0.82])
    for p in pubs.itertuples():
        my = camps.sample(min(int(rng.integers(3, 7)), n_campaigns), random_state=int(rng.integers(1e9)))
        w = rng.dirichlet(np.ones(len(my)))
        t = np.arange(len(days))
        req = p.daily_requests * np.exp(p.trend_per_day * t) * weekday[days.dayofweek] * rng.lognormal(0, 0.08, len(days))
        fill = np.clip(p.base_fill + rng.normal(0, 0.02, len(days)), 0.2, 0.98)
        if p.publisher_id == outage_pub:
            fill[np.isin(days, outage_days)] *= 0.18
        ecpm_mult = VERTICAL_ECPM[p.vertical] * REGION_MULT[p.region]
        for (c, share) in zip(my.itertuples(), w):
            imps = np.round(req * fill * share).astype(int)
            ctr = np.clip(rng.normal(0.011 if p.vertical != "Gaming" else 0.016, 0.002), 0.002, 0.05)
            clicks = rng.binomial(imps, ctr)
            conv = rng.binomial(clicks, 0.035)
            if c.pricing_model == "CPM":
                gross = imps / 1000 * c.rate * ecpm_mult / 2.2
            elif c.pricing_model == "CPC":
                gross = clicks * c.rate * ecpm_mult / 2.2
            else:
                gross = conv * c.rate * ecpm_mult / 2.2
            rows.append(pd.DataFrame({"date": days.date.astype(str), "publisher_id": p.publisher_id, "campaign_id": c.campaign_id,
                                      "ad_requests": np.round(req * share).astype(int), "impressions": imps, "clicks": clicks,
                                      "conversions": conv, "gross_revenue": np.round(gross, 4)}))
    delivery = pd.concat(rows, ignore_index=True)
    # Monthly payout ledger as a billing system would export it, with injected errors
    d = delivery.assign(month=delivery["date"].str[:7]).groupby(["publisher_id", "month"], as_index=False)["gross_revenue"].sum()
    d = d.merge(pubs[["publisher_id", "revenue_share"]], on="publisher_id")
    d["applied_rate"] = d["revenue_share"]
    idx = rng.choice(len(d), 14, replace=False)
    wrong, dup, missing = idx[:8], idx[8:11], idx[11:]
    d.loc[wrong, "applied_rate"] = d.loc[wrong, "revenue_share"].map(lambda r: {0.70: 0.65, 0.65: 0.60, 0.60: 0.65}[r])
    d["payout_amount"] = (d["gross_revenue"] * d["applied_rate"]).round(2)
    payouts = d[["publisher_id", "month", "applied_rate", "payout_amount"]].copy()
    payouts = pd.concat([payouts.drop(index=missing), payouts.loc[dup]], ignore_index=True)
    payouts.insert(0, "payout_id", [f"PAY-{i:05d}" for i in range(1, len(payouts) + 1)])
    key = lambda i: (d.loc[i, "publisher_id"], d.loc[i, "month"])  # noqa: E731
    truth = {"wrong_rate": sorted(key(i) for i in wrong), "duplicate": sorted(key(i) for i in dup), "missing": sorted(key(i) for i in missing),
             "outage": {"publisher_id": outage_pub, "start": str(outage_days[0].date()), "end": str(outage_days[-1].date())}}
    return Ledger(pubs.drop(columns=["daily_requests", "base_fill", "trend_per_day"]), camps, delivery, payouts, truth)
