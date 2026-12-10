import sqlite3
import sys
from pathlib import Path

import pandas as pd
import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))
from adops import anomaly, db, synth  # noqa: E402


@pytest.fixture(scope="module")
def setup(tmp_path_factory):
    led = synth.generate(n_publishers=16, n_campaigns=6, start="2025-01-01", end="2025-04-30", seed=7)
    con = db.build(led, tmp_path_factory.mktemp("db") / "t.db")
    return led, con


def test_generator_is_deterministic():
    a = synth.generate(n_publishers=8, n_campaigns=3, end="2025-02-28", seed=1)
    b = synth.generate(n_publishers=8, n_campaigns=3, end="2025-02-28", seed=1)
    pd.testing.assert_frame_equal(a.delivery, b.delivery)


def test_sql_kpis_match_pandas(setup):
    led, con = setup
    m = db.q(con, "SELECT publisher_id, month, gross_revenue, impressions FROM v_publisher_month")
    p = led.delivery.assign(month=led.delivery.date.str[:7]).groupby(["publisher_id", "month"], as_index=False).agg(gross_revenue=("gross_revenue", "sum"), impressions=("impressions", "sum"))
    j = m.merge(p, on=["publisher_id", "month"], suffixes=("_sql", "_pd"))
    assert len(j) == len(p)
    assert (j.impressions_sql == j.impressions_pd).all()
    assert (j.gross_revenue_sql - j.gross_revenue_pd).abs().max() < 0.01


def test_reconciliation_finds_every_injected_error(setup):
    led, con = setup
    r = db.q(con, "SELECT publisher_id, month, status FROM v_reconciliation WHERE status <> 'Matched'")
    got = {s: {tuple(x) for x in r.loc[r.status == s, ["publisher_id", "month"]].values} for s in r.status.unique()}
    assert got.get("Wrong commission rate", set()) == set(led.truth["wrong_rate"])
    assert got.get("Duplicate payout", set()) == set(led.truth["duplicate"])
    assert got.get("Missing payout", set()) == set(led.truth["missing"])


def test_schema_constraints(setup):
    _, con = setup
    with pytest.raises(sqlite3.IntegrityError):
        con.execute("INSERT INTO campaigns VALUES ('X', 'Retail', 'CPV', 1.0)")


def test_anomaly_detector_flags_outage(setup):
    led, con = setup
    d = db.q(con, "SELECT date, publisher_id, SUM(gross_revenue) AS gross_revenue FROM daily_delivery GROUP BY 1, 2")
    a = anomaly.detect(d)
    o = led.truth["outage"]
    assert ((a.publisher_id == o["publisher_id"]) & (a.start <= o["end"]) & (a.end >= o["start"])).any()
