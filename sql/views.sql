-- KPI layer. Every dashboard number is read from these views.

-- 1. Publisher x month KPIs
DROP VIEW IF EXISTS v_publisher_month;
CREATE VIEW v_publisher_month AS
SELECT d.publisher_id, substr(d.date, 1, 7) AS month,
       SUM(d.ad_requests) AS ad_requests, SUM(d.impressions) AS impressions, SUM(d.clicks) AS clicks,
       SUM(d.conversions) AS conversions, ROUND(SUM(d.gross_revenue), 2) AS gross_revenue,
       ROUND(1000.0 * SUM(d.gross_revenue) / NULLIF(SUM(d.impressions), 0), 4) AS ecpm,
       ROUND(1.0 * SUM(d.impressions) / NULLIF(SUM(d.ad_requests), 0), 4) AS fill_rate,
       ROUND(1.0 * SUM(d.clicks) / NULLIF(SUM(d.impressions), 0), 5) AS ctr
FROM daily_delivery d GROUP BY d.publisher_id, substr(d.date, 1, 7);

-- 2. Month-on-month revenue growth with a window function
DROP VIEW IF EXISTS v_publisher_mom;
CREATE VIEW v_publisher_mom AS
SELECT publisher_id, month, gross_revenue,
       LAG(gross_revenue) OVER (PARTITION BY publisher_id ORDER BY month) AS prev_revenue,
       ROUND(gross_revenue / NULLIF(LAG(gross_revenue) OVER (PARTITION BY publisher_id ORDER BY month), 0) - 1, 4) AS mom_growth
FROM v_publisher_month;

-- 3. Expected commission (contracted tier share x gross revenue)
DROP VIEW IF EXISTS v_expected_commission;
CREATE VIEW v_expected_commission AS
SELECT m.publisher_id, m.month, m.gross_revenue, p.revenue_share,
       ROUND(m.gross_revenue * p.revenue_share, 2) AS expected_payout
FROM v_publisher_month m JOIN publishers p USING (publisher_id);

-- 4. Commission reconciliation: expected vs paid, with an exception status
DROP VIEW IF EXISTS v_reconciliation;
CREATE VIEW v_reconciliation AS
WITH paid AS (
  SELECT publisher_id, month, COUNT(*) AS payout_lines, ROUND(SUM(payout_amount), 2) AS paid_amount,
         MAX(applied_rate) AS max_rate, MIN(applied_rate) AS min_rate
  FROM payouts GROUP BY publisher_id, month
)
SELECT e.publisher_id, e.month, e.gross_revenue, e.revenue_share AS contracted_rate, e.expected_payout,
       COALESCE(p.paid_amount, 0) AS paid_amount, COALESCE(p.payout_lines, 0) AS payout_lines, p.max_rate AS applied_rate,
       ROUND(COALESCE(p.paid_amount, 0) - e.expected_payout, 2) AS difference,
       CASE
         WHEN p.payout_lines IS NULL THEN 'Missing payout'
         WHEN p.payout_lines > 1 THEN 'Duplicate payout'
         WHEN ABS(p.max_rate - e.revenue_share) > 1e-9 THEN 'Wrong commission rate'
         WHEN ABS(p.paid_amount - e.expected_payout) > 0.05 THEN 'Amount mismatch'
         ELSE 'Matched'
       END AS status
FROM v_expected_commission e LEFT JOIN paid p USING (publisher_id, month);

-- 5. Performance gaps: eCPM vs peer group (same vertical and region when the group has 3+ publishers, otherwise same
--    region) and fill rate vs the network average, over the last 3 months
DROP VIEW IF EXISTS v_performance_gaps;
CREATE VIEW v_performance_gaps AS
WITH recent AS (
  SELECT m.publisher_id, p.vertical, p.region, p.tier, p.account_manager,
         SUM(m.gross_revenue) AS revenue, SUM(m.impressions) AS impressions, SUM(m.ad_requests) AS ad_requests
  FROM v_publisher_month m JOIN publishers p USING (publisher_id)
  WHERE m.month >= (SELECT substr(date(MAX(date), 'start of month', '-2 months'), 1, 7) FROM daily_delivery)
  GROUP BY m.publisher_id
), k AS (
  SELECT *, 1000.0 * revenue / impressions AS ecpm, 1.0 * impressions / ad_requests AS fill_rate FROM recent
), peers AS (
  SELECT *,
         CASE WHEN COUNT(*) OVER (PARTITION BY vertical, region) >= 3 THEN AVG(ecpm) OVER (PARTITION BY vertical, region)
              ELSE AVG(ecpm) OVER (PARTITION BY region) END AS peer_ecpm,
         CASE WHEN COUNT(*) OVER (PARTITION BY vertical, region) >= 3 THEN 'vertical + region' ELSE 'region' END AS peer_group,
         AVG(fill_rate) OVER () AS net_fill
  FROM k
)
SELECT publisher_id, vertical, region, tier, account_manager, ROUND(revenue, 2) AS revenue_3m, ROUND(ecpm, 3) AS ecpm,
       ROUND(peer_ecpm, 3) AS peer_avg_ecpm, peer_group, ROUND(fill_rate, 4) AS fill_rate, ROUND(net_fill, 4) AS network_avg_fill,
       ROUND(ecpm / peer_ecpm - 1, 4) AS ecpm_gap, ROUND(fill_rate / net_fill - 1, 4) AS fill_gap,
       CASE WHEN fill_rate < 0.8 * net_fill THEN 'Low fill rate'
            WHEN ecpm < 0.75 * peer_ecpm THEN 'Low eCPM vs peers'
            ELSE 'On track' END AS flag,
       RANK() OVER (ORDER BY revenue DESC) AS revenue_rank
FROM peers;

-- 6. Campaign performance
DROP VIEW IF EXISTS v_campaign_performance;
CREATE VIEW v_campaign_performance AS
SELECT c.campaign_id, c.advertiser_vertical, c.pricing_model, c.rate,
       COUNT(DISTINCT d.publisher_id) AS publishers, SUM(d.impressions) AS impressions, SUM(d.clicks) AS clicks,
       SUM(d.conversions) AS conversions, ROUND(SUM(d.gross_revenue), 2) AS gross_revenue,
       ROUND(1.0 * SUM(d.clicks) / NULLIF(SUM(d.impressions), 0), 5) AS ctr,
       ROUND(1.0 * SUM(d.conversions) / NULLIF(SUM(d.clicks), 0), 4) AS cvr,
       ROUND(1000.0 * SUM(d.gross_revenue) / NULLIF(SUM(d.impressions), 0), 4) AS ecpm
FROM daily_delivery d JOIN campaigns c USING (campaign_id) GROUP BY c.campaign_id;

-- 7. Network monthly totals
DROP VIEW IF EXISTS v_network_month;
CREATE VIEW v_network_month AS
SELECT month, SUM(gross_revenue) AS gross_revenue, SUM(impressions) AS impressions,
       ROUND(1000.0 * SUM(gross_revenue) / SUM(impressions), 4) AS ecpm,
       ROUND(1.0 * SUM(impressions) / SUM(ad_requests), 4) AS fill_rate,
       COUNT(DISTINCT publisher_id) AS active_publishers
FROM v_publisher_month GROUP BY month;
