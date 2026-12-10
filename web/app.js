/* Publisher Revenue & Commission Intelligence dashboard (data from web/data.js, produced by run.py). */
const R = RESULTS, S = R.summary;
const usd = v => "$" + fmtInt(v), usd2 = v => "$" + fmt(v, 2);
kpis($("#kpis"), [
  { label: "gross revenue (synthetic USD)", value: "$" + fmt(S["Gross revenue (synthetic USD)"] / 1e6, 2) + "M" },
  { label: "impressions", value: fmt(S["Impressions"] / 1e6, 0) + "M" },
  { label: "network eCPM", value: usd2(S["Network eCPM"]) },
  { label: "network fill rate", value: fmtPct(S["Network fill rate"]) },
  { label: "commission exceptions", value: S["Commission exceptions"], note: usd(S["Net payout correction owed to publishers"]) + " net correction owed to publishers" },
  { label: "publishers flagged", value: S["Publishers flagged (performance gap)"], note: "low eCPM vs peers or low fill rate" },
]);
const TM = [["gross_revenue", "Gross revenue", usd], ["ecpm", "eCPM", usd2], ["fill_rate", "Fill rate", v => fmtPct(v)], ["impressions", "Impressions", v => fmt(v / 1e6, 0) + "M"]];
tabs($("#tTabs"), TM.map(t => t[1]), i => {
  const [k, , f] = TM[i];
  vbars($("#tChart"), R.network_month.map(m => ({ label: m.month, value: m[k], text: f(m[k]), color: i % 2 ? "#E8B04A" : "#1F3A8A" })), { yfmt: f, h: 280 });
});
const G = R.gaps;
[["#fV", "vertical"], ["#fR", "region"], ["#fT", "tier"], ["#fF", "flag"]].forEach(([s, k]) => [...new Set(G.map(g => g[k]))].sort().forEach(v => $(s).appendChild(el("option", { value: v }, v))));
function drawSc() {
  const v = $("#fV").value, r = $("#fR").value, t = $("#fT").value, f = $("#fF").value;
  const rows = G.filter(g => (!v || g.vertical === v) && (!r || g.region === r) && (!t || g.tier === t) && (!f || g.flag === f));
  $("#fN").textContent = rows.length + " publishers";
  table($("#scTable"), ["Rank", "Publisher", "Vertical", "Region", "Tier", "Revenue (3 mo)", "eCPM", "Peer eCPM", "eCPM gap", "Fill rate", "Fill gap", "Flag"],
    rows.map(g => [g.revenue_rank, g.publisher_id, g.vertical, g.region, g.tier, usd(g.revenue_3m), usd2(g.ecpm), usd2(g.peer_avg_ecpm), fmtPct(g.ecpm_gap), fmtPct(g.fill_rate), fmtPct(g.fill_gap),
      `<span class="pill${g.flag === "On track" ? " ok" : " red"}">${g.flag}</span>`]), 5);
}
["#fV", "#fR", "#fT", "#fF"].forEach(s => $(s).onchange = drawSc); drawSc();
kpis($("#rK"), Object.entries(R.status_counts).map(([k, v]) => ({ label: k + " (publisher-months)", value: v })));
table($("#excTable"), ["Publisher", "Month", "Status", "Contracted rate", "Applied rate", "Expected payout", "Paid", "Difference"],
  R.exceptions.sort((a, b) => Math.abs(b.difference) - Math.abs(a.difference)).map(e => [e.publisher_id, e.month, `<span class="pill red">${e.status}</span>`, fmtPct(e.contracted_rate, 0), e.applied_rate === null ? "–" : fmtPct(e.applied_rate, 0), usd2(e.expected_payout), usd2(e.paid_amount), `<b>${usd2(e.difference)}</b>`]), 3);
table($("#scoreTable"), ["Check", "Flagged", "Injected", "Correct", "Precision", "Recall"],
  Object.entries(R.detection_scores).map(([k, v]) => [k + (v.robustness ? ` <span class="kn">(8 more seeds: ${v.robustness.outages_recalled}/8 recalled, ${v.robustness.extra_flags} extra flags)</span>` : ""), v.found, v.truth, v.true_positives, fmtPct(v.precision, 0), fmtPct(v.recall, 0)]));
table($("#anTable"), ["Publisher", "Start", "End", "Days", "Min robust z", "Revenue below baseline"], R.anomalies.map(a => [a.publisher_id, a.start, a.end, a.days, fmt(a.min_robust_z, 2), usd(a.revenue_lost_vs_baseline)]), 3);
table($("#cmTable"), ["Campaign", "Advertiser vertical", "Model", "Rate", "Publishers", "Impressions", "CTR", "CVR", "Revenue", "eCPM"],
  R.campaigns.map(c => [c.campaign_id, c.advertiser_vertical, c.pricing_model, usd2(c.rate), c.publishers, fmtInt(c.impressions), fmtPct(c.ctr, 2), fmtPct(c.cvr, 1), usd(c.gross_revenue), usd2(c.ecpm)]), 3);
const Q = Object.entries(R.queries);
tabs($("#qTabs"), Q.map(q => q[0]), i => {
  const [, q] = Q[i];
  $("#qSql").textContent = q.sql.replace(/ (FROM|WHERE|GROUP BY|ORDER BY|JOIN|LIMIT) /g, "\n$1 ");
  table($("#qRes"), q.rows.columns, q.rows.data.map(r => r.map(v => typeof v === "number" ? (Number.isInteger(v) ? fmtInt(v) : fmt(v, 4)) : v)), 99);
});
