"""One-command pipeline: synthesise ledger -> SQLite + SQL KPI views -> reconciliation, gaps, anomalies -> figures, Excel, web data."""
import json
import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parent
sys.path.insert(0, str(ROOT / "src"))

import matplotlib.pyplot as plt  # noqa: E402
import pandas as pd  # noqa: E402

from adops import anomaly, db, nkstyle, report, synth  # noqa: E402

OUT, FIG, DATA = ROOT / "outputs", ROOT / "outputs" / "figures", ROOT / "data"
QUERIES = {
    "Top publishers by 3-month revenue": "SELECT publisher_id, vertical, region, tier, revenue_3m, ecpm, fill_rate, flag FROM v_performance_gaps ORDER BY revenue_rank LIMIT 10",
    "Commission exceptions": "SELECT publisher_id, month, status, expected_payout, paid_amount, difference FROM v_reconciliation WHERE status <> 'Matched' ORDER BY ABS(difference) DESC",
    "Month-on-month decliners (latest month)": "SELECT publisher_id, month, gross_revenue, prev_revenue, mom_growth FROM v_publisher_mom WHERE month = (SELECT MAX(month) FROM v_publisher_mom) ORDER BY mom_growth LIMIT 8",
    "Revenue by vertical and tier": "SELECT p.vertical, p.tier, ROUND(SUM(m.gross_revenue), 2) AS revenue, ROUND(1000.0*SUM(m.gross_revenue)/SUM(m.impressions), 3) AS ecpm FROM v_publisher_month m JOIN publishers p USING (publisher_id) GROUP BY 1, 2 ORDER BY revenue DESC",
    "Campaign performance": "SELECT campaign_id, pricing_model, publishers, impressions, ctr, cvr, gross_revenue, ecpm FROM v_campaign_performance ORDER BY gross_revenue DESC",
}


def score(found: set, truth: set) -> dict:
    tp = len(found & truth)
    return {"found": len(found), "truth": len(truth), "true_positives": tp,
            "precision": tp / len(found) if found else 1.0, "recall": tp / len(truth) if truth else 1.0}


def main():
    t0 = time.time()
    for d in (OUT, FIG, DATA):
        d.mkdir(exist_ok=True)
    led = synth.generate()
    con = db.build(led, DATA / "adnetwork.db")
    for name, df in [("publishers", led.publishers), ("campaigns", led.campaigns), ("payouts", led.payouts)]:
        df.to_csv(DATA / f"{name}.csv", index=False)
    led.delivery.to_csv(DATA / "daily_delivery.csv.gz", index=False)
    net = db.q(con, "SELECT * FROM v_network_month ORDER BY month")
    pm = db.q(con, "SELECT * FROM v_publisher_month")
    recon = db.q(con, "SELECT * FROM v_reconciliation ORDER BY publisher_id, month")
    gaps = db.q(con, "SELECT * FROM v_performance_gaps ORDER BY revenue_rank")
    camps = db.q(con, "SELECT * FROM v_campaign_performance ORDER BY gross_revenue DESC")
    daily = db.q(con, "SELECT date, publisher_id, SUM(gross_revenue) AS gross_revenue FROM daily_delivery GROUP BY 1, 2")
    anoms = anomaly.detect(daily)
    exc = recon[recon.status != "Matched"].copy()
    # honest scoring against the injected ground truth
    T = led.truth
    sc = {
        "Wrong commission rate": score({tuple(x) for x in exc.loc[exc.status == "Wrong commission rate", ["publisher_id", "month"]].values}, set(T["wrong_rate"])),
        "Duplicate payout": score({tuple(x) for x in exc.loc[exc.status == "Duplicate payout", ["publisher_id", "month"]].values}, set(T["duplicate"])),
        "Missing payout": score({tuple(x) for x in exc.loc[exc.status == "Missing payout", ["publisher_id", "month"]].values}, set(T["missing"])),
    }
    o = T["outage"]
    hit = anoms[(anoms.publisher_id == o["publisher_id"]) & (anoms.start <= o["end"]) & (anoms.end >= o["start"])]
    sc["Fill-rate outage (anomaly detector)"] = {"found": int(len(anoms)), "truth": 1, "true_positives": int(len(hit) > 0),
                                                 "precision": (int(len(hit) > 0) / len(anoms)) if len(anoms) else 1.0, "recall": float(len(hit) > 0)}
    # robustness: re-run the detector on 8 independently seeded ledgers
    rob = {"seeds": 8, "outages_recalled": 0, "extra_flags": 0}
    for seed in range(1, 9):
        L = synth.generate(seed=seed)
        a = anomaly.detect(L.delivery.groupby(["date", "publisher_id"], as_index=False)["gross_revenue"].sum())
        oo = L.truth["outage"]
        h = a[(a.publisher_id == oo["publisher_id"]) & (a.start <= oo["end"]) & (a.end >= oo["start"])]
        rob["outages_recalled"] += int(len(h) > 0)
        rob["extra_flags"] += int(len(a) - len(h))
    sc["Fill-rate outage (anomaly detector)"]["robustness"] = rob
    total_rev = float(pm.gross_revenue.sum())
    summary = {
        "Publishers": int(len(led.publishers)), "Campaigns": int(len(led.campaigns)), "Days": int(led.delivery.date.nunique()),
        "Delivery rows": int(len(led.delivery)), "Gross revenue (synthetic USD)": round(total_rev, 2),
        "Impressions": int(pm.impressions.sum()), "Network eCPM": round(1000 * total_rev / pm.impressions.sum(), 4),
        "Network fill rate": round(float(pm.impressions.sum() / pm.ad_requests.sum()), 4),
        "Commission exceptions": int(len(exc)), "Net payout correction owed to publishers": round(float(-exc.difference.sum()), 2),
        "Publishers flagged (performance gap)": int((gaps.flag != "On track").sum()),
        "Revenue anomalies detected": int(len(anoms)),
    }
    # figures
    nkstyle.apply()
    fig, ax = plt.subplots(figsize=(6.8, 3.6))
    ax.bar(net.month, net.gross_revenue / 1e3, color=nkstyle.ROYAL)
    ax2 = ax.twinx(); ax2.plot(net.month, net.ecpm, color=nkstyle.AMBER, marker="o", lw=2.5); ax2.set_ylabel("eCPM (USD)"); ax2.grid(False)
    ax.set_ylabel("Gross revenue (USD thousands)"); ax.set_title("Network revenue and eCPM by month (synthetic)")
    nkstyle.save(fig, FIG / "network_month.png")
    fig, ax = plt.subplots(figsize=(6.8, 3.6))
    st = recon.status.value_counts()
    ax.barh(st.index[::-1], st.values[::-1], color=[nkstyle.ROYAL if s == "Matched" else nkstyle.RED for s in st.index[::-1]])
    for i, v in enumerate(st.values[::-1]):
        ax.text(v + 1, i, str(v), va="center", color=nkstyle.NAVY)
    ax.set_xlabel("Publisher-months"); ax.set_title("Commission reconciliation outcome")
    nkstyle.save(fig, FIG / "reconciliation.png")
    fig, ax = plt.subplots(figsize=(6.8, 4.0))
    colors = {"On track": nkstyle.ROYAL, "Low eCPM vs peers": nkstyle.AMBER, "Low fill rate": nkstyle.RED}
    for f, g in gaps.groupby("flag"):
        ax.scatter(100 * g.fill_gap, 100 * g.ecpm_gap, s=20 + g.revenue_3m / gaps.revenue_3m.max() * 300, color=colors[f], label=f, alpha=0.85, edgecolor="white")
    ax.axhline(-25, color=nkstyle.AMBER, ls="--", lw=1); ax.axvline(-20, color=nkstyle.RED, ls="--", lw=1)
    ax.set_xlabel("Fill rate vs network average (%)"); ax.set_ylabel("eCPM vs peer average (%)"); ax.set_title("Performance gaps (bubble = 3-month revenue)"); ax.legend(fontsize=8, frameon=False)
    nkstyle.save(fig, FIG / "performance_gaps.png")
    op = daily[daily.publisher_id == o["publisher_id"]].sort_values("date")
    fig, ax = plt.subplots(figsize=(6.8, 3.4))
    ax.plot(pd.to_datetime(op.date), op.gross_revenue, color=nkstyle.ROYAL, lw=1.6)
    for a in anoms.itertuples():
        if a.publisher_id == o["publisher_id"]:
            ax.axvspan(pd.to_datetime(a.start), pd.to_datetime(a.end), color=nkstyle.RED, alpha=0.18, label="detected anomaly")
    ax.set_ylabel("Daily gross revenue (USD)"); ax.set_title(f"Anomaly detection: {o['publisher_id']} daily revenue"); ax.legend(fontsize=8, frameon=False)
    nkstyle.save(fig, FIG / "anomaly.png")
    # Excel report pack
    matrix = pm.pivot_table(index="publisher_id", columns="month", values="gross_revenue").round(2).reset_index()
    report.write(OUT / "publisher_revenue_report.xlsx", summary, gaps, exc.reset_index(drop=True), matrix, camps)
    query_results = {k: {"sql": v, "rows": json.loads(db.q(con, v).head(12).to_json(orient="split", index=False))} for k, v in QUERIES.items()}
    res = {"data_note": "SYNTHETIC data generated by src/adops/synth.py (seed 2026); no real publisher, advertiser or employer data.",
           "summary": summary, "detection_scores": sc, "network_month": json.loads(net.to_json(orient="records")),
           "status_counts": {k: int(v) for k, v in recon.status.value_counts().items()},
           "exceptions": json.loads(exc.to_json(orient="records")), "gaps": json.loads(gaps.to_json(orient="records")),
           "campaigns": json.loads(camps.to_json(orient="records")), "anomalies": json.loads(anoms.to_json(orient="records")),
           "publisher_month": json.loads(pm.to_json(orient="records")), "queries": query_results}
    res["runtime_seconds"] = round(time.time() - t0, 2)
    (OUT / "results.json").write_text(json.dumps({k: v for k, v in res.items() if k != "publisher_month"}, indent=2))
    (ROOT / "web" / "data.js").write_text("const RESULTS = " + json.dumps(res) + ";\n")
    print(json.dumps(summary, indent=1)); print(json.dumps(sc, indent=1)); print("runtime", res["runtime_seconds"], "s")


if __name__ == "__main__":
    main()
