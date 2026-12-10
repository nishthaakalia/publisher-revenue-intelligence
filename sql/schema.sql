-- Synthetic ad-network ledger (see src/adops/synth.py). SQLite dialect.
DROP TABLE IF EXISTS publishers;
DROP TABLE IF EXISTS campaigns;
DROP TABLE IF EXISTS daily_delivery;
DROP TABLE IF EXISTS payouts;

CREATE TABLE publishers (
  publisher_id TEXT PRIMARY KEY, vertical TEXT NOT NULL, region TEXT NOT NULL, tier TEXT NOT NULL,
  account_manager TEXT NOT NULL, revenue_share REAL NOT NULL CHECK (revenue_share BETWEEN 0 AND 1)
);
CREATE TABLE campaigns (
  campaign_id TEXT PRIMARY KEY, advertiser_vertical TEXT NOT NULL,
  pricing_model TEXT NOT NULL CHECK (pricing_model IN ('CPM','CPC','CPA')), rate REAL NOT NULL
);
CREATE TABLE daily_delivery (
  date TEXT NOT NULL, publisher_id TEXT NOT NULL REFERENCES publishers, campaign_id TEXT NOT NULL REFERENCES campaigns,
  ad_requests INTEGER NOT NULL, impressions INTEGER NOT NULL, clicks INTEGER NOT NULL, conversions INTEGER NOT NULL,
  gross_revenue REAL NOT NULL, PRIMARY KEY (date, publisher_id, campaign_id)
);
CREATE TABLE payouts (
  payout_id TEXT PRIMARY KEY, publisher_id TEXT NOT NULL REFERENCES publishers, month TEXT NOT NULL,
  applied_rate REAL NOT NULL, payout_amount REAL NOT NULL
);
CREATE INDEX ix_delivery_pub_date ON daily_delivery (publisher_id, date);
CREATE INDEX ix_payouts_pub_month ON payouts (publisher_id, month);
