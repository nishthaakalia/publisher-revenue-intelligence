"""Build the SQLite database from the synthetic ledger and run the KPI views."""
import sqlite3
from pathlib import Path

import pandas as pd

ROOT = Path(__file__).resolve().parents[2]
SQL = ROOT / "sql"


def build(ledger, path: Path) -> sqlite3.Connection:
    if path.exists():
        path.unlink()
    con = sqlite3.connect(path)
    con.executescript((SQL / "schema.sql").read_text())
    ledger.publishers.to_sql("publishers", con, if_exists="append", index=False)
    ledger.campaigns.to_sql("campaigns", con, if_exists="append", index=False)
    ledger.delivery.to_sql("daily_delivery", con, if_exists="append", index=False)
    ledger.payouts.to_sql("payouts", con, if_exists="append", index=False)
    con.executescript((SQL / "views.sql").read_text())
    con.commit()
    return con


def q(con, sql: str, **params) -> pd.DataFrame:
    return pd.read_sql_query(sql, con, params=params)
