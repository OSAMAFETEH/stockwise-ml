"use strict";
// StockWise ML frontend. It only talks to the backend through the /api endpoints.
// To use a backend on another address, set window.STOCKWISE_API before this script.
const BASE = window.STOCKWISE_API || "";

const RISK = {
  Critical:  { c: "#DC2626", bg: "#FEE2E2", fg: "#B91C1C", cap: "Will run out before supply arrives" },
  High:      { c: "#F59E0B", bg: "#FEF3C7", fg: "#B45309", cap: "Order soon" },
  Overstock: { c: "#2563EB", bg: "#DBEAFE", fg: "#1D4ED8", cap: "Too much stock" },
  Healthy:   { c: "#16A34A", bg: "#DCFCE7", fg: "#15803D", cap: "No action needed" },
};
const ORDER = ["Critical", "High", "Overstock", "Healthy"];
const MULT = [0.3, 0.8, 1.5, 3, 10];           // demo stock = multiples of average weekly sales
const DEFAULTS = { lead: 7, overstock: 60, service: "90%" };

const state = { items: [], byId: {}, stock: {}, settings: { ...DEFAULTS }, showAll: false };
const $app = document.getElementById("app");

// ---------- small helpers ----------
const esc = s => String(s).replace(/[&<>"']/g, c => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;" }[c]));
const fmt = n => Number(n).toLocaleString("en-US");
function store(key, val) { try { localStorage.setItem(key, JSON.stringify(val)); } catch (e) { /* storage may be blocked */ } }
function recall(key, fallback) {
  try { const v = localStorage.getItem(key); return v ? JSON.parse(v) : fallback; } catch (e) { return fallback; }
}
function toast(msg) {
  const t = document.getElementById("toast");
  t.textContent = msg; t.classList.add("show");
  setTimeout(() => t.classList.remove("show"), 2200);
}
function badge(risk) {
  const r = RISK[risk];
  return `<span class="badge" style="background:${r.bg};color:${r.fg}">${esc(risk)}</span>`;
}
function settingsPayload() {
  const s = state.settings;
  return { lead_time_days: s.lead, overstock_days: s.overstock, service_level: s.service };
}
async function api(path, body) {
  let resp;
  try {
    resp = await fetch(BASE + path, body === undefined ? {} : {
      method: "POST", headers: { "Content-Type": "application/json" }, body: JSON.stringify(body) });
  } catch (e) {
    throw new Error("Cannot reach the backend. Start it with:  python backend/app.py");
  }
  const data = await resp.json().catch(() => ({}));
  if (!resp.ok) throw new Error(data.error || `Server error (${resp.status})`);
  return data;
}
function showError(e) { $app.innerHTML = `<div class="error"><b>Something went wrong</b><br>${esc(e.message)}</div>`; }

// ---------- pages ----------
async function pageDashboard() {
  $app.innerHTML = `<p class="muted">Loading…</p>`;
  const data = await api("/api/overview", { stock: state.stock, ...settingsPayload() });
  const rows = state.showAll ? data.rows : data.rows.slice(0, 10);
  const kpis = ORDER.map(k => `
    <div class="card kpi" style="--c:${RISK[k].c}">
      <div class="label">${k}</div><div class="num">${data.counts[k]}</div>
      <div class="cap">${RISK[k].cap}</div></div>`).join("");
  const body = rows.map(r => `
    <tr>
      <td class="name">${esc(r.name)}<span class="code">Code ${esc(r.item)}</span></td>
      <td>${fmt(r.current_stock)}</td><td>${fmt(r.forecast_week)} units</td>
      <td>${r.days_of_cover}</td><td>${badge(r.risk)}</td>
      <td class="strong">${r.reorder_qty ? fmt(r.reorder_qty) + " units" : "-"}</td>
      <td><a href="#/product/${encodeURIComponent(r.item)}">View →</a></td></tr>`).join("");
  $app.innerHTML = `
    <h1>Inventory overview</h1>
    <p class="sub">Products sorted by urgency. Forecasts are for next week.</p>
    <div class="kpis">${kpis}</div>
    <div class="card"><div class="table-wrap"><table>
      <thead><tr><th>Product</th><th>Stock</th><th>Forecast (next week)</th><th>Days of cover</th>
        <th>Risk</th><th>Suggested order</th><th></th></tr></thead>
      <tbody>${body}</tbody></table></div>
      <div class="table-foot"><span>Showing ${rows.length} of ${data.rows.length} products</span>
        <button class="btn" id="toggle">${state.showAll ? "Show top 10" : "Show all " + data.rows.length}</button></div>
    </div>`;
  document.getElementById("toggle").onclick = () => { state.showAll = !state.showAll; pageDashboard().catch(showError); };
}

function niceMax(v) {
  const m = Math.max(v * 1.1, 10), p = Math.pow(10, Math.floor(Math.log10(m)));
  return Math.ceil(m / p) * p;
}
function chartSVG(c) {
  const W = 1100, H = 400, L = 70, R = 70, T = 16, B = 46, n = c.dates.length;
  const vals = [...c.actual, ...c.forecast].filter(v => v !== null);
  const max = niceMax(Math.max(...vals));
  const x = i => L + (W - L - R) * i / (n - 1), y = v => T + (H - T - B) * (1 - v / max);
  const pts = arr => arr.map((v, i) => v === null ? null : `${x(i).toFixed(1)},${y(v).toFixed(1)}`).filter(Boolean).join(" ");
  const label = d => new Date(d + "T00:00:00Z").toLocaleDateString("en-US", { month: "short", day: "2-digit", timeZone: "UTC" });
  let g = "";
  for (let k = 0; k <= 4; k++) {
    const v = max * k / 4;
    g += `<line x1="${L}" x2="${W - R}" y1="${y(v)}" y2="${y(v)}" stroke="#E5E7EB"/>
          <text x="${L - 10}" y="${y(v) + 4}" text-anchor="end" font-size="12" fill="#6B7280">${fmt(Math.round(v))}</text>`;
  }
  const fi = c.forecast.map((v, i) => v === null ? -1 : i).filter(i => i >= 0), last = fi[fi.length - 1];
  for (const i of [0, Math.floor(n / 2), last - 1]) {
    g += `<text x="${x(i)}" y="${H - 16}" text-anchor="middle" font-size="12" fill="#6B7280">${label(c.dates[i])}</text>`;
  }
  g += `<text x="${x(last)}" y="${H - 16}" text-anchor="middle" font-size="12" font-weight="600" fill="#B45309">Next week</text>`;
  return `<svg class="chart" viewBox="0 0 ${W} ${H}" role="img" aria-label="Weekly demand and forecast">${g}
    <polyline points="${pts(c.actual)}" fill="none" stroke="#2563EB" stroke-width="3" stroke-linejoin="round"/>
    <polyline points="${pts(c.forecast)}" fill="none" stroke="#F59E0B" stroke-width="3" stroke-dasharray="8 6"/>
    <circle cx="${x(last)}" cy="${y(c.forecast[last])}" r="7" fill="#F59E0B" stroke="#fff" stroke-width="2"/>
    <text x="${x(last)}" y="${y(c.forecast[last]) + 28}" text-anchor="middle" font-size="13" font-weight="700" fill="#B45309">${fmt(Math.round(c.forecast[last]))}</text></svg>`;
}

async function pageProduct(id) {
  const info = state.byId[id];
  if (!info) { $app.innerHTML = `<div class="error">Unknown product ${esc(id)}. <a href="#/">Back to dashboard</a></div>`; return; }
  $app.innerHTML = `<p class="muted">Loading…</p>`;
  const stock = state.stock[id];
  const { decision: d, chart } = await api("/api/decision", { item: id, current_stock: stock, ...settingsPayload() });
  const r = RISK[d.risk];
  const metric = (label, val, unit) => `<div class="card metric"><div class="label">${label}</div>
    <div class="val">${val}${unit ? `<small>${unit}</small>` : ""}</div></div>`;
  $app.innerHTML = `
    <a class="back" href="#/">← Dashboard</a>
    <h1>${esc(d.name)}</h1>
    <p class="sub">Product code ${esc(d.item)}</p>
    <div class="toolbar">
      <div><label class="field" for="stockInput">Current stock (units)</label>
        <input class="small" type="number" id="stockInput" min="0" step="1" value="${d.current_stock}"></div>
      <button class="btn primary" id="recalc">Recalculate</button></div>
    <div class="metrics">
      ${metric("Forecast next week", fmt(d.forecast_week), "units")}
      ${metric("Days of cover", d.days_of_cover, "days")}
      <div class="card metric"><div class="label">Risk level</div>
        <div class="val" style="color:${r.c}">${esc(d.risk)}</div></div>
      ${metric("Suggested order", fmt(d.reorder_qty), "units")}
    </div>
    <div class="alert" style="--c:${r.c};--bg-c:${r.bg};--fg-c:${r.fg}"><b>Why this alert?</b><span>${esc(d.message)}</span></div>
    <div class="card chart-card"><h3>Weekly demand and next week's forecast</h3>
      <div class="legend"><span><i style="background:#2563EB"></i>Actual</span><span><i style="background:#F59E0B"></i>Forecast</span></div>
      ${chartSVG(chart)}</div>`;
  document.getElementById("recalc").onclick = () => {
    const v = Number(document.getElementById("stockInput").value);
    if (!Number.isInteger(v) || v < 0) { toast("Enter a whole number, 0 or more"); return; }
    state.stock[id] = v; store("sw_stock", state.stock); pageProduct(id).catch(showError);
  };
}

async function pageStock() {
  const rows = state.items.map(it => `
    <tr><td class="name">${esc(it.name)}<span class="code">Code ${esc(it.item)}</span></td>
      <td>${fmt(it.avg_last_4_weeks)}</td>
      <td><input class="small stock-input" type="number" min="0" step="1" data-item="${esc(it.item)}" value="${state.stock[it.item]}"></td></tr>`).join("");
  $app.innerHTML = `
    <h1>Update current stock</h1>
    <p class="sub">Enter how many units you have right now for each product. Risk levels update after you save.</p>
    <div class="card"><div class="table-wrap"><table>
      <thead><tr><th>Product</th><th>Avg weekly sales (last 4 weeks)</th><th>Current stock (units)</th></tr></thead>
      <tbody>${rows}</tbody></table></div></div>
    <div class="actions"><button class="btn" id="demo">Reset to demo values</button>
      <button class="btn primary" id="save">Save and calculate</button></div>`;
  document.getElementById("save").onclick = () => {
    const next = {};
    for (const el of document.querySelectorAll(".stock-input")) {
      const v = Number(el.value);
      if (el.value === "" || !Number.isInteger(v) || v < 0) { el.focus(); toast("Stock must be a whole number, 0 or more"); return; }
      next[el.dataset.item] = v;
    }
    state.stock = next; store("sw_stock", next); toast("Stock saved"); location.hash = "#/";
  };
  document.getElementById("demo").onclick = () => { state.stock = demoStock(); store("sw_stock", state.stock); pageStock(); toast("Demo values restored"); };
}

function pageSettings() {
  const s = state.settings;
  const opts = ["80%", "90%", "95%", "99%"].map(o => `<option ${o === s.service ? "selected" : ""}>${o}</option>`).join("");
  const rules = [
    ["Critical", "Days of cover is less than the supply lead time."],
    ["High", "Cover is only slightly above lead time, with no safety buffer."],
    ["Healthy", "Enough cover for the lead time plus a safety buffer."],
    ["Overstock", "Days of cover is above the overstock threshold."]].map(([k, t]) =>
      `<div class="rule" style="--c:${RISK[k].c}">${badge(k)}<p>${t}</p></div>`).join("");
  $app.innerHTML = `
    <h1>Settings</h1><p class="sub">These values control how risk levels and order quantities are calculated.</p>
    <div class="settings">
      <div class="card">
        <label class="field" for="lead">Supply lead time (days)</label>
        <input type="number" id="lead" min="1" max="60" value="${s.lead}"><p class="hint">How long a new order takes to arrive.</p>
        <label class="field" for="over">Overstock threshold (days of cover)</label>
        <input type="number" id="over" min="14" max="365" value="${s.overstock}"><p class="hint">Above this, a product is flagged as overstocked.</p>
        <label class="field" for="svc">Service level</label>
        <select id="svc">${opts}</select><p class="hint">Higher means a bigger safety buffer and fewer stock-outs.</p>
        <div class="actions" style="justify-content:flex-start"><button class="btn primary" id="saveS">Save</button>
          <button class="btn" id="resetS">Reset</button></div></div>
      <div class="card"><h3 style="margin-top:0">How risk is decided</h3>
        <p class="muted">Days of cover = current stock ÷ expected daily demand</p>${rules}</div></div>`;
  document.getElementById("saveS").onclick = () => {
    const lead = Number(document.getElementById("lead").value), over = Number(document.getElementById("over").value);
    if (!Number.isInteger(lead) || lead < 1 || lead > 60) { toast("Lead time must be between 1 and 60 days"); return; }
    if (!Number.isInteger(over) || over < 14 || over > 365) { toast("Overstock threshold must be between 14 and 365 days"); return; }
    state.settings = { lead, overstock: over, service: document.getElementById("svc").value };
    store("sw_settings", state.settings); toast("Settings saved");
  };
  document.getElementById("resetS").onclick = () => { state.settings = { ...DEFAULTS }; store("sw_settings", state.settings); pageSettings(); toast("Settings reset"); };
}

// ---------- start-up and routing ----------
function demoStock() {
  const out = {};
  state.items.forEach((it, n) => { out[it.item] = Math.round(it.avg_last_4_weeks * MULT[n % MULT.length]); });
  return out;
}
async function route() {
  const parts = location.hash.replace(/^#\/?/, "").split("/");
  const page = parts[0] || "dashboard";
  document.querySelectorAll("nav a").forEach(a => a.classList.toggle("active",
    a.dataset.page === (page === "product" ? "dashboard" : page)));
  window.scrollTo(0, 0);
  try {
    if (page === "product") await pageProduct(decodeURIComponent(parts[1] || ""));
    else if (page === "stock") await pageStock();
    else if (page === "settings") pageSettings();
    else await pageDashboard();
  } catch (e) { showError(e); }
}
async function init() {
  try {
    state.items = await api("/api/items");
    state.items.forEach(it => { state.byId[it.item] = it; });
    state.settings = { ...DEFAULTS, ...recall("sw_settings", {}) };
    const saved = recall("sw_stock", null), demo = demoStock();
    state.stock = {};
    for (const it of state.items) {                      // use saved values when they are valid numbers
      const v = saved && Number(saved[it.item]);
      state.stock[it.item] = Number.isInteger(v) && v >= 0 ? v : demo[it.item];
    }
  } catch (e) { showError(e); return; }
  window.addEventListener("hashchange", route);
  route();
}
init();
