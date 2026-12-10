/* Small dependency-free helpers: tables, grouped horizontal bars, SVG line charts. */
const $ = (s, r = document) => r.querySelector(s);
const el = (tag, attrs = {}, html = "") => { const e = document.createElement(tag); Object.entries(attrs).forEach(([k, v]) => e.setAttribute(k, v)); e.innerHTML = html; return e; };
const fmt = (v, d = 3) => (v === null || v === undefined || isNaN(v)) ? "–" : Number(v).toFixed(d);

function table(target, headers, rows, numFrom = 1) {
  const t = el("table");
  t.innerHTML = "<thead><tr>" + headers.map((h, i) => `<th class="${i >= numFrom ? "num" : ""}">${h}</th>`).join("") + "</tr></thead><tbody>" +
    rows.map(r => "<tr>" + r.map((c, i) => `<td class="${i >= numFrom ? "num" : ""}">${c}</td>`).join("") + "</tr>").join("") + "</tbody>";
  target.innerHTML = ""; const w = el("div", { class: "tablewrap" }); w.appendChild(t); target.appendChild(w);
}

/* groups: [{label, bars:[{name,value,color,text}]}], max: axis max */
function hbars(target, groups, max = 1) {
  const names = []; groups.forEach(g => g.bars.forEach(b => { if (!names.find(n => n.name === b.name)) names.push({ name: b.name, color: b.color }); }));
  let h = '<div class="legend">' + names.map(n => `<span><i style="background:${n.color}"></i>${n.name}</span>`).join("") + "</div><div class=\"hbar\">";
  groups.forEach(g => {
    h += `<div><b>${g.label}</b></div><div>` + g.bars.map(b => `<div class="track"><div class="fill" style="width:${Math.max(2, 100 * b.value / max)}%;background:${b.color}">${b.text ?? fmt(b.value)}</div></div>`).join("") + "</div>";
  });
  target.innerHTML = h + "</div>";
}

/* series: [{name,color,points:[[x,y],...]}] */
function lineChart(target, series, o = {}) {
  const W = 720, H = 340, m = { l: 58, r: 20, t: 16, b: 52 };
  const xs = series.flatMap(s => s.points.map(p => p[0])), ys = series.flatMap(s => s.points.map(p => p[1]));
  const log = !!o.xlog, tx = x => log ? Math.log10(x) : x;
  const x0 = tx(Math.min(...xs)), x1 = tx(Math.max(...xs));
  const y0 = o.ymin ?? Math.min(...ys), y1 = o.ymax ?? Math.max(...ys);
  const X = x => m.l + (tx(x) - x0) / (x1 - x0 || 1) * (W - m.l - m.r);
  const Y = y => H - m.b - (y - y0) / (y1 - y0 || 1) * (H - m.t - m.b);
  let s = `<svg viewBox="0 0 ${W} ${H}" width="100%" role="img" aria-label="${o.title || "chart"}">`;
  for (let i = 0; i <= 5; i++) { const v = y0 + (y1 - y0) * i / 5, y = Y(v); s += `<line x1="${m.l}" x2="${W - m.r}" y1="${y}" y2="${y}" stroke="#E9DFC6"/><text x="${m.l - 8}" y="${y + 4}" text-anchor="end" font-size="12" fill="#5a6580">${fmt(v, o.yd ?? 2)}</text>`; }
  [...new Set(xs)].forEach(x => { s += `<text x="${X(x)}" y="${H - m.b + 18}" text-anchor="middle" font-size="12" fill="#5a6580">${x}</text>`; });
  s += `<text x="${(W + m.l) / 2}" y="${H - 10}" text-anchor="middle" font-size="13" fill="#0F1B3D">${o.xlabel || ""}</text>`;
  s += `<text transform="translate(14 ${H / 2}) rotate(-90)" text-anchor="middle" font-size="13" fill="#0F1B3D">${o.ylabel || ""}</text>`;
  series.forEach(se => {
    s += `<polyline fill="none" stroke="${se.color}" stroke-width="3" stroke-linejoin="round" points="${se.points.map(p => X(p[0]) + "," + Y(p[1])).join(" ")}"/>`;
    se.points.forEach(p => { s += `<circle cx="${X(p[0])}" cy="${Y(p[1])}" r="4.5" fill="#fff" stroke="${se.color}" stroke-width="2.5"><title>${se.name}: x=${p[0]}, y=${fmt(p[1], 3)}</title></circle>`; });
    if (se.mark) { const p = se.points.find(q => q[0] === se.mark); if (p) s += `<circle cx="${X(p[0])}" cy="${Y(p[1])}" r="9" fill="none" stroke="${se.color}" stroke-width="3"/>`; }
  });
  s += "</svg><div class=\"legend\">" + series.map(se => `<span><i style="background:${se.color}"></i>${se.name}</span>`).join("") + "</div>";
  target.innerHTML = s;
}

function tabs(target, names, onSelect, first = 0) {
  target.innerHTML = ""; target.classList.add("tabs");
  names.forEach((n, i) => { const b = el("button", {}, n); b.onclick = () => { [...target.children].forEach(c => c.classList.remove("on")); b.classList.add("on"); onSelect(i); }; target.appendChild(b); if (i === first) b.classList.add("on"); });
  onSelect(first);
}

/* ---- Industry Experience Series additions ---- */
const fmtInt = v => (v === null || v === undefined || isNaN(v)) ? "–" : Math.round(v).toLocaleString("en-US");
const fmtPct = (v, d = 1) => (v === null || v === undefined || isNaN(v)) ? "–" : (100 * v).toFixed(d) + "%";

/* KPI cards: items [{label, value, note}] */
function kpis(target, items) {
  target.innerHTML = items.map(k => `<div class="card"><div class="stat">${k.value}<small>${k.label}</small></div>${k.note ? `<p class="kn">${k.note}</p>` : ""}</div>`).join("");
}

/* Vertical bars. data [{label,value,color?,text?}] */
function vbars(target, data, o = {}) {
  const W = 720, H = o.h || 320, m = { l: 62, r: 14, t: 18, b: o.rot ? 92 : 56 };
  const niceMax = v => { if (!(v > 0)) return 1; const e = Math.pow(10, Math.floor(Math.log10(v))), f = v / e; return (f <= 1 ? 1 : f <= 2 ? 2 : f <= 2.5 ? 2.5 : f <= 5 ? 5 : 10) * e; };
  const max = o.max ?? niceMax(Math.max(...data.map(d => d.value)) * 1.08);
  const bw = (W - m.l - m.r) / data.length;
  const Y = v => H - m.b - v / max * (H - m.t - m.b);
  let s = `<svg viewBox="0 0 ${W} ${H}" width="100%" role="img" aria-label="${o.title || "bar chart"}">`;
  for (let i = 0; i <= 4; i++) { const v = max * i / 4, y = Y(v); s += `<line x1="${m.l}" x2="${W - m.r}" y1="${y}" y2="${y}" stroke="#E9DFC6"/><text x="${m.l - 8}" y="${y + 4}" text-anchor="end" font-size="12" fill="#5a6580">${o.yfmt ? o.yfmt(v) : fmt(v, o.yd ?? 0)}</text>`; }
  data.forEach((d, i) => {
    const x = m.l + i * bw + bw * 0.14, w = bw * 0.72, y = Y(d.value);
    s += `<rect x="${x}" y="${y}" width="${w}" height="${H - m.b - y}" rx="4" fill="${d.color || "#1F3A8A"}"><title>${d.label}: ${d.text ?? fmt(d.value, 2)}</title></rect>`;
    if (bw > 34) s += `<text x="${x + w / 2}" y="${y - 6}" text-anchor="middle" font-size="11" fill="#0F1B3D">${d.text ?? ""}</text>`;
    const lx = x + w / 2, ly = H - m.b + 16;
    s += o.rot ? `<text transform="translate(${lx} ${ly}) rotate(-40)" text-anchor="end" font-size="12" fill="#1c2745">${d.label}</text>` : `<text x="${lx}" y="${ly}" text-anchor="middle" font-size="12" fill="#1c2745">${d.label}</text>`;
  });
  if (o.ylabel) s += `<text transform="translate(14 ${(H - m.b + m.t) / 2}) rotate(-90)" text-anchor="middle" font-size="13" fill="#0F1B3D">${o.ylabel}</text>`;
  target.innerHTML = s + "</svg>";
}

/* Heatmap. rows/cols labels, z[r][c] (null allowed) */
function heatmap(target, rows, cols, z, o = {}) {
  const cw = o.cw || 44, ch = o.ch || 26, l = o.l || 90, t = 30;
  const vals = z.flat().filter(v => v !== null && !isNaN(v));
  const lo = o.min ?? Math.min(...vals), hi = o.max ?? Math.max(...vals);
  const col = v => { const a = (v - lo) / (hi - lo || 1); const c1 = [251, 247, 236], c2 = [31, 58, 138]; return `rgb(${c1.map((c, i) => Math.round(c + (c2[i] - c) * a)).join(",")})`; };
  const W = l + cols.length * cw + 10, H = t + rows.length * ch + 10;
  let s = `<svg viewBox="0 0 ${W} ${H}" width="100%" role="img" aria-label="${o.title || "heatmap"}">`;
  cols.forEach((c, j) => { s += `<text x="${l + j * cw + cw / 2}" y="${t - 10}" text-anchor="middle" font-size="11" fill="#5a6580">${c}</text>`; });
  rows.forEach((r, i) => {
    s += `<text x="${l - 8}" y="${t + i * ch + ch / 2 + 4}" text-anchor="end" font-size="12" fill="#1c2745">${r}</text>`;
    cols.forEach((c, j) => {
      const v = z[i][j]; if (v === null || isNaN(v)) return;
      const a = (v - lo) / (hi - lo || 1);
      s += `<rect x="${l + j * cw + 1}" y="${t + i * ch + 1}" width="${cw - 2}" height="${ch - 2}" rx="3" fill="${col(v)}"><title>${r} · ${c}: ${o.vfmt ? o.vfmt(v) : fmt(v, 2)}</title></rect>`;
      if (o.labels !== false) s += `<text x="${l + j * cw + cw / 2}" y="${t + i * ch + ch / 2 + 4}" text-anchor="middle" font-size="10" fill="${a > 0.5 ? "#F6EEDC" : "#0F1B3D"}">${o.vfmt ? o.vfmt(v) : fmt(v, 0)}</text>`;
    });
  });
  target.innerHTML = s + "</svg>";
}

/* Related projects (cluster) */
function related(target, list, self) {
  target.innerHTML = list.filter(p => p.repo !== self).map(p => `<div class="card"><h3>${p.title}</h3><p class="kn">${p.blurb}</p><p class="kn"><i>Skills from: ${p.role}</i></p><p><a href="https://github.com/nishthaakalia/${p.repo}">Repository</a> · <a href="https://nishthaakalia.github.io/${p.repo}/">Live demo</a></p></div>`).join("");
}
