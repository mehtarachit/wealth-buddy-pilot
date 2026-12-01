/* Wealth Buddy pilot web app. All money maths runs in the Python engine (wb_calc)
   inside Pyodide; this file only renders. Demo data only. */
{
const PYODIDE = "https://cdn.jsdelivr.net/npm/pyodide@0.27.2/";
const S = {pre: null, demo: {}, my: {}, hhId: null, scen: "ai_correction", kase: "severe", horizon: 24,
  scen2: "", case2: "severe", start2: 3, run: null, matrix: null, matrixKey: "", scenarios: [], bridge: null,
  view: "test", busy: false};
const $ = (id) => document.getElementById(id);
const esc = (v) => String(v ?? "").replace(/[&<>"']/g, (c) => ({"&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;"}[c]));
const nf = new Intl.NumberFormat("en-IN", {maximumFractionDigits: 0});
const inr = (v) => "₹" + nf.format(Math.round(Number(v || 0)));
const short = (v) => { const n = Number(v || 0), a = Math.abs(n);
  if (a >= 1e7) return "₹" + (n / 1e7).toFixed(2).replace(/\.?0+$/, "") + " Cr";
  if (a >= 1e5) return "₹" + (n / 1e5).toFixed(1).replace(/\.0$/, "") + " L";
  return inr(n); };
const MON = ["Jan","Feb","Mar","Apr","May","Jun","Jul","Aug","Sep","Oct","Nov","Dec"];
const mon = (l) => l ? MON[+l.slice(5, 7) - 1] + " " + l.slice(0, 4) : "";
const ESS = {basic_living: "food and basic living", housing: "housing (rent or home-loan EMI)", healthcare_event: "a hospital bill",
  healthcare_care: "ongoing medical care", healthcare_premium: "health insurance premiums", education: "school or college fees",
  other: "a protected cost"};
const ESS_SHORT = {basic_living: "Basic living", housing: "Housing", healthcare_event: "Hospital bills", healthcare_care: "Medical care",
  healthcare_premium: "Health premiums", education: "Education", other: "Other protected"};
const GUARD_PHRASE = {G1: "drawing retirement savings", G2: "letting term life cover lapse", G3: "taking on new high-cost debt",
  G4: "selling locked assets", G5: "dipping into the children's education fund"};
const VERDICT = {survives: "Survives", survives_with_sacrifices: "Survives with sacrifices", does_not_survive: "Does not survive", incomplete: "Incomplete"};
const store = {get(k, d) { try { const v = localStorage.getItem(k); return v ? JSON.parse(v) : d; } catch { return d; } },
  set(k, v) { try { localStorage.setItem(k, JSON.stringify(v)); } catch {} }};

/* ---------------- engine ---------------- */
async function bootEngine() {
  const st = $("engine-state");
  try {
    if (typeof loadPyodide !== "function") throw new Error("Pyodide script blocked");
    st.textContent = "Starting the Python engine (first visit downloads about 10 MB)";
    const [py, bundle] = await Promise.all([loadPyodide({indexURL: PYODIDE}), fetch("wb_calc_bundle.json").then((r) => r.json())]);
    for (const [path, text] of Object.entries(bundle.files)) {
      const dir = path.split("/").slice(0, -1).join("/");
      if (dir) py.FS.mkdirTree("/home/pyodide/" + dir);
      py.FS.writeFile("/home/pyodide/" + path, text);
    }
    py.runPython("import sys; sys.path.insert(0, '/home/pyodide')");
    S.bridge = py.pyimport("bridge");
    st.textContent = "Engine ready: wb_calc running in your browser";
    st.classList.add("ready");
    await refresh(true);
  } catch (e) {
    st.textContent = "Engine could not start here, showing a precomputed result (" + e.message + ")";
  }
}
function call(name, payload) {
  if (!S.bridge) return null;
  const r = JSON.parse(S.bridge.call(name, JSON.stringify(payload)));
  if (!r.ok) throw Object.assign(new Error(r.message || r.code), r);
  return r.value;
}

/* ---------------- households ---------------- */
const allHH = () => [...Object.values(S.demo), ...Object.values(S.my)];
const getHH = (id) => S.my[id] || S.demo[id];
function fillHHSelect() {
  const sel = $("hh-select");
  const demo = Object.values(S.demo).map((h) => `<option value="${esc(h.id)}">${esc(h.label)}, ${esc(h.city)}</option>`).join("");
  const mine = Object.values(S.my).map((h) => `<option value="${esc(h.id)}">${esc(h.label)}</option>`).join("");
  sel.innerHTML = `<optgroup label="Demo families">${demo}</optgroup>` + (mine ? `<optgroup label="My households (this browser)">${mine}</optgroup>` : "");
  sel.value = S.hhId;
}
function fillScenarios() {
  const opts = S.scenarios.map((s) => `<option value="${esc(s.template)}">${esc(s.label)}${s.hypothetical ? " (hypothetical)" : ""}</option>`).join("");
  $("scen-select").innerHTML = opts;
  $("scen2-select").innerHTML = `<option value="">None</option>` + opts;
  $("scen-select").value = S.scen;
  $("scen2-select").value = S.scen2;
}
function scenarioReq() {
  const sc = [{template: S.scen, case: S.kase, start: 1}];
  if (S.scen2) sc.push({template: S.scen2, case: S.case2, start: Math.max(1, Math.min(36, +S.start2 || 1))});
  return sc;
}

/* ---------------- run ---------------- */
async function refresh(force) {
  const hh = getHH(S.hhId);
  if (!hh) return;
  if (!S.bridge) { render(); return; }
  try {
    S.run = call("run", {household: hh, scenarios: scenarioReq(), horizon: S.horizon});
    const key = S.hhId + "|" + S.horizon + "|" + JSON.stringify(hh).length;
    if (force || key !== S.matrixKey) { S.matrix = call("matrix", {household: hh, horizon: S.horizon}); S.matrixKey = key; }
  } catch (e) {
    S.run = {verdict: "error", error: e};
  }
  render();
  saveUI();
}
function saveUI() { store.set("wb.ui", {hhId: S.hhId, scen: S.scen, kase: S.kase, horizon: S.horizon}); location.hash = S.view; }

/* ---------------- render: survival test ---------------- */
function render() {
  const r = S.run, hh = getHH(S.hhId);
  document.querySelectorAll("#case-seg button").forEach((b) => b.setAttribute("aria-checked", String(b.dataset.case === S.kase)));
  $("hz").value = S.horizon; $("hz-out").textContent = S.horizon + " months";
  if (!r) return;
  if (r.verdict === "error") {
    $("headline").textContent = "This household needs fixing before it can be tested";
    $("subline").innerHTML = errorList(r.error);
    $("figs").innerHTML = ""; $("chart").innerHTML = ""; $("strip").innerHTML = "";
    return;
  }
  const sc = r.scenarios.map((s) => `${s.label} (${s.case}${s.start > 1 ? ", from month " + s.start : ""})`).join(" + ");
  $("who").innerHTML = `${esc(hh.label)} · ${esc(sc)} · ${r.horizon_months} months from ${esc(mon(nextMonth(r.as_of)))}`;
  $("headline").textContent = headline(r, hh);
  $("subline").innerHTML = `<span class="pill ${esc(r.verdict)}">${esc(VERDICT[r.verdict])}</span> ${esc(r.verdict_text)}`;
  if (r.verdict === "incomplete") {
    $("figs").innerHTML = ""; $("chart").innerHTML = `<p class="note">${esc(r.missing.join("; "))}</p>`; $("strip").innerHTML = "";
    return;
  }
  const m = r.margin, ok = r.verdict === "survives";
  $("figs").innerHTML = [
    ok ? fig(m.months_of_headroom ? m.months_of_headroom + " months" : "n/a", "lowest headroom: reachable money ÷ monthly crisis need", true)
       : fig(short(m.additional_capital_required), "more cash today would let the family get through with nothing sacrificed", true),
    fig(short(r.minimum_cash.amount), "lowest cash and deposits, " + mon(r.minimum_cash.month)),
    fig(r.reserve_exhaustion ? mon(r.reserve_exhaustion) : "Never", "cash and deposits run out"),
    fig(short(r.forced_sale_exposure.gross_sold), "equity sold in the crisis, losing " + short(r.forced_sale_exposure.haircut_cost)),
  ].join("");
  drawChart(); drawStrip(); renderWhy(); renderFamily(); renderMatrix(); renderLedger(); renderTrace();
}
const nextMonth = (asOf) => { let y = +asOf.slice(0, 4), m = +asOf.slice(5, 7) + 1; if (m > 12) { m = 1; y++; } return `${y}-${String(m).padStart(2, "0")}`; };
const fig = (v, l, key) => `<div class="fig-box${key ? " key" : ""}"><b>${esc(v)}</b><span>${esc(l)}</span></div>`;
function headline(r, hh) {
  const fam = hh.label.replace(/\s*\(.*\)$/, "");
  if (r.verdict === "survives") return `${fam} gets through with every essential paid`;
  if (r.verdict === "survives_with_sacrifices") {
    const g = r.guard_breaches[0];
    return `${fam} gets through, but only by ${GUARD_PHRASE[g.guard]} from ${mon(g.month)}`;
  }
  if (r.verdict === "does_not_survive") {
    const fb = r.first_break;
    return `${fam} cannot pay for ${ESS[fb.essential] || fb.essential} from ${mon(fb.month)}`;
  }
  return `${fam}: incomplete data`;
}

function drawChart() {
  const box = $("chart"), r = S.run, tl = r.timeline;
  const draw = () => {
    const W = box.clientWidth, H = box.clientHeight;
    if (!W || !H) return;
    const L = 64, R = 16, T = 24, laneH = 46, B = 28 + laneH;
    const n = tl.length, x = (i) => L + (W - L - R) * i / n;
    const v = tl.map((t) => ({c: +t.liquid_core_net, e: +t.liquid_t3_net, g: +t.guard_pools, u: +t.unfunded}));
    const maxY = Math.max(1, ...v.map((p) => p.c + p.e + p.g)) * 1.08;
    const y = (val) => T + (H - T - B) * (1 - val / maxY);
    const step = (f) => { let d = `M${x(0)},${y(0)}`; v.forEach((p, i) => { d += `L${x(i)},${y(f(p))}L${x(i + 1)},${y(f(p))}`; }); return d + `L${x(n)},${y(0)}Z`; };
    const ticks = niceTicks(maxY, 4);
    const every = W < 520 ? Math.ceil(n / 6) : Math.ceil(n / 12);
    let s = `<svg viewBox="0 0 ${W} ${H}" role="img" aria-label="Reachable money by month">`;
    ticks.forEach((t) => { s += `<line x1="${L}" x2="${W - R}" y1="${y(t)}" y2="${y(t)}" stroke="var(--line)"/><text x="${L - 8}" y="${y(t) + 4}" text-anchor="end">${esc(short(t))}</text>`; });
    s += `<path d="${step((p) => p.c + p.e + p.g)}" fill="var(--guard)" opacity=".9"/>`;
    s += `<path d="${step((p) => p.c + p.e)}" fill="var(--t3)"/>`;
    s += `<path class="reserve" d="${step((p) => p.c)}" fill="var(--core)"/>`;
    const maxU = Math.max(...v.map((p) => p.u));
    const laneTop = H - laneH + 4;
    s += `<text x="${L - 8}" y="${laneTop + 14}" text-anchor="end">Unpaid</text>`;
    if (maxU > 0) {
      v.forEach((p, i) => { if (p.u > 0) { const h = Math.max(3, (laneH - 12) * p.u / maxU); s += `<rect x="${x(i) + 1}" y="${laneTop}" width="${Math.max(2, x(i + 1) - x(i) - 2)}" height="${h}" fill="var(--bad)"><title>${esc(mon(tl[i].label))}: ${esc(inr(p.u))} unpaid</title></rect>`; } });
      s += `<text x="${W - R}" y="${laneTop + laneH - 8}" text-anchor="end">peak ${esc(short(maxU))} in a month</text>`;
    } else s += `<text x="${L + 6}" y="${laneTop + 14}">nothing unpaid in any month</text>`;
    tl.forEach((t, i) => { if (i % every === 0) s += `<text x="${x(i) + 2}" y="${H - laneH - 8}">${esc(MON[+t.label.slice(5, 7) - 1])}${t.label.slice(5, 7) === "01" || i === 0 ? " " + t.label.slice(2, 4) : ""}</text>`; });
    const marks = [];
    (r.guard_breaches || []).forEach((g) => marks.push({i: g.month_index - 1, text: g.guard + " " + (GUARD_PHRASE[g.guard] || ""), col: "var(--ink)"}));
    if (r.first_break) marks.push({i: r.first_break.month_index - 1, text: "First break: " + (ESS_SHORT[r.first_break.essential] || ""), col: "var(--bad)"});
    marks.forEach((mk, k) => { const xx = x(mk.i); const ty = T + 2 + k * 16; const anchor = xx > W * .6 ? "end" : "start";
      s += `<line x1="${xx}" x2="${xx}" y1="${ty + 4}" y2="${H - B}" stroke="${mk.col}" stroke-width="2" stroke-dasharray="4 3"/><text class="strong" x="${xx + (anchor === "end" ? -6 : 6)}" y="${ty + 10}" text-anchor="${anchor}">${esc(mk.text)}</text>`; });
    s += `<line x1="${L}" x2="${W - R}" y1="${y(0)}" y2="${y(0)}" stroke="var(--ink)"/></svg>`;
    box.innerHTML = s;
  };
  draw();
  if (!box._ro) { box._ro = new ResizeObserver(() => S.run && S.run.timeline && draw()); box._ro.observe(box); }
}
function niceTicks(max, count) {
  const raw = max / count, mag = 10 ** Math.floor(Math.log10(raw)), st = [1, 2, 2.5, 5, 10].map((k) => k * mag).find((k) => k >= raw);
  const out = []; for (let t = 0; t <= max; t += st) out.push(t); return out;
}
function drawStrip() {
  const es = S.run.essentials_status, cats = [];
  es.forEach((m) => Object.keys(m.categories).forEach((c) => { if (!cats.includes(c)) cats.push(c); }));
  const order = Object.keys(ESS_SHORT); cats.sort((a, b) => order.indexOf(a) - order.indexOf(b));
  const el = $("strip");
  el.style.gridTemplateColumns = `max-content repeat(${es.length}, minmax(8px,1fr))`;
  el.innerHTML = cats.map((c) => `<span class="lab">${esc(ESS_SHORT[c] || c)}</span>` + es.map((m) => {
    const x = m.categories[c]; if (!x) return `<span class="c" title="${esc(mon(m.label))}: nothing due"></span>`;
    const u = x.status === "unfunded";
    return `<span class="c ${u ? "u" : "f"}" title="${esc(mon(m.label))}: ${esc(inr(x.funded))} paid of ${esc(inr(x.due))}"></span>`; }).join("")).join("");
}
function renderWhy() {
  const r = S.run, items = [];
  if (r.first_break) { const f = r.first_break;
    items.push(`<li><b>First essential to break:</b> ${esc(f.item)} in ${esc(mon(f.month))}, short by ${esc(inr(f.shortfall))}. Affects ${esc(f.members_affected.join(", ") || "the whole household")}.</li>`); }
  r.guard_breaches.forEach((g) => items.push(`<li><b>${esc(g.guard)}:</b> ${esc(g.text)}. First in ${esc(mon(g.month))} (${esc(inr(g.amount))}); ${esc(inr(g.total_over_horizon))} over the horizon.</li>`));
  Object.entries(r.lapsed_policies || {}).forEach(([p, m]) => items.push(`<li>Policy ${esc(p)} lapses in ${esc(mon(m))}; later claims on it are not counted.</li>`));
  r.unfunded_liabilities.forEach((u) => items.push(`<li><b>Missed payments:</b> ${esc(u.label)} from ${esc(mon(u.first_month))}, ${esc(inr(u.total))} in all. Talk to the lender early.</li>`));
  r.goals_at_risk.forEach((g) => items.push(`<li><b>Goal at risk:</b> ${esc(g.label)}${g.off_path_from ? " goes off plan from " + esc(mon(g.off_path_from)) : ". " + esc(g.note || "")}</li>`));
  (r.medical_events || []).forEach((e) => items.push(`<li><b>Hospital event</b> in month ${e.month}: bill ${esc(inr(e.cost))}, insurance pays ${esc(inr(e.covered_by_insurance))}${e.employer_covers_ended.length ? "; employer cover had already ended" : ""}.</li>`));
  if (r.recovery_path.reserve_rebuilt_by) items.push(`<li><b>Recovery:</b> cash and deposits are back to their starting level by ${esc(mon(r.recovery_path.reserve_rebuilt_by))}.</li>`);
  (r.warnings || []).forEach((w) => items.push(`<li class="note">${esc(w.message)}</li>`));
  if (!items.length) items.push(`<li>Every protected essential is paid every month, and no long-term saving is touched.</li>`);
  $("why").innerHTML = `<h2>What happens</h2><ul class="plain">${items.join("")}</ul>`;
}
function renderFamily() {
  const s = S.run.snapshot, hh = getHH(S.hhId), sr = s.static_runway_primary_job_loss;
  const people = hh.members.map((m) => `${esc(m.name)}${m.external ? " (other household)" : ""}, ${m.age}`).join("; ");
  $("family-panel").innerHTML = `<h2>The family before the crisis</h2><dl class="kv">
    <dt>People</dt><dd>${people}</dd>
    <dt>Monthly crisis need (N)</dt><dd>${esc(inr(s.crisis_need_N))} <span class="note">essentials ${esc(short(s.E_ess))}, debt ${esc(short(s.O))}, premiums ${esc(short(s.P))}</span></dd>
    <dt>Household income</dt><dd>${esc(inr(s.household_income))} a month</dd>
    <dt>Core liquidity (L_core)</dt><dd>${esc(inr(s.L_core))}</dd>
    <dt>Runway if the main earner loses their job</dt><dd>${sr.self_sustaining ? "Self-sustaining" : esc(sr.core_months) + " months; " + esc(sr.extended_months_crash) + " selling equity at crash prices"}</dd>
    <dt>Emergency fund target</dt><dd>${esc(inr(s.ef_target.amount))} (${s.ef_target.M} months; coverage ${esc(s.ef_target.coverage_months)} months)<br><span class="note">${esc(s.ef_target.adjustments.map((a) => a.reason + " +" + a.months).join(", ") || "base 6 months")}</span></dd>
    <dt>Debt service ratio</dt><dd>${s.dsr === null ? "n/a" : (Number(s.dsr) * 100).toFixed(1) + "%"}</dd>
    ${s.dicgc_exposure.length ? `<dt>Above deposit insurance</dt><dd>${s.dicgc_exposure.map((d) => `${esc(d.bank)}: ${esc(short(d.above_limit))} above ₹5 L`).join("; ")}</dd>` : ""}
  </dl>`;
}
function renderMatrix() {
  const mx = S.matrix; if (!mx) return;
  const label = {survives: "Survives", survives_with_sacrifices: "Sacrifices", does_not_survive: "Fails"};
  $("matrix-note").textContent = "Select a cell to open that run. " + mx.case_note;
  $("matrix").innerHTML = `<thead><tr><th>Crisis</th>${mx.cases.map((c) => `<th>${esc(c[0].toUpperCase() + c.slice(1))}</th>`).join("")}</tr></thead><tbody>` +
    mx.rows.map((row) => `<tr><td>${esc(row.label)}<div class="kind">${esc(row.kind.replace("_", " "))}${row.hypothetical ? ", hypothetical" : ""}</div></td>` +
      mx.cases.map((c) => { const x = row.cases[c]; const on = !S.scen2 && row.template === S.scen && c === S.kase;
        return `<td class="cell"><button class="${esc(x.verdict)}" aria-pressed="${on}" data-t="${esc(row.template)}" data-c="${esc(c)}">${esc(label[x.verdict] || x.verdict)}${x.guards.length && x.verdict !== "does_not_survive" ? " " + esc(x.guards.join(",")) : ""}</button></td>`; }).join("") + `</tr>`).join("") + `</tbody>`;
}
function renderLedger() {
  const tl = S.run.timeline;
  const tiers = ["T0", "T1", "T2", "T3", "Education corpus (G5)", "EPF (G1)"].filter((k) => tl.some((t) => t.drawn[k]));
  $("ledger").innerHTML = `<thead><tr><th>Month</th><th class="n">Income</th><th class="n">Inflows</th><th class="n">Due</th><th class="n">Unpaid</th>${tiers.map((k) => `<th class="n">Drawn ${esc(k)}</th>`).join("")}<th class="n">Cash and deposits</th><th class="n">Equity (net)</th></tr></thead><tbody>` +
    tl.map((t) => `<tr class="${+t.unfunded > 0 ? "bad" : ""}"><td>${esc(mon(t.label))}</td><td class="n">${inr(t.income)}</td><td class="n">${inr(t.inflows)}</td><td class="n">${inr(t.outflows_due)}</td><td class="n">${inr(t.unfunded)}</td>${tiers.map((k) => `<td class="n">${t.drawn[k] ? inr(t.drawn[k]) : ""}</td>`).join("")}<td class="n">${inr(t.liquid_core_net)}</td><td class="n">${inr(t.liquid_t3_net)}</td></tr>`).join("") + `</tbody>`;
}
function renderTrace() {
  const r = S.run;
  $("trace").innerHTML = `<dl class="kv">
    <dt>Calc run</dt><dd>${esc(r.calc_run_id)}</dd><dt>Input hash</dt><dd style="overflow-wrap:anywhere">${esc(r.input_hash)}</dd>
    <dt>Engine</dt><dd>wb_calc ${esc(r.engine_version)}</dd><dt>Assumption set</dt><dd>${esc(r.assumption_set)} (provisional, not yet signed off)</dd>
    <dt>Scenario pack</dt><dd>${esc(r.scenario_pack)}</dd><dt>Data completeness</dt><dd>${esc((Number(r.data_completeness) * 100).toFixed(0))}%</dd></dl>
    ${r.scenarios.map((s) => `<h3 style="margin-top:14px">${esc(s.label)} (${esc(s.case)})</h3><p class="note">${esc(s.summary)}${s.evidence.length ? " Evidence: " + esc(s.evidence.join(", ")) + "." : ""}</p>`).join("")}
    <h3 style="margin-top:14px">Shown, never counted</h3><ul class="plain">${r.assets_locked.map((a) => `<li>${esc(a.label)}: ${esc(inr(a.value))}. ${esc(a.reason)}</li>`).join("") || "<li>None</li>"}</ul>
    <p class="note">${esc(r.disclaimer)}</p>`;
}
function errorList(e) {
  const errs = e && e.errors ? e.errors : [{path: "", code: e && (e.code || e.message)}];
  return `<ul class="errors">${errs.map((x) => `<li>${esc(x.path)} ${esc(x.code)} ${esc(x.message || "")}</li>`).join("")}</ul>`;
}

/* ---------------- household editor ---------------- */
const KIND = {
  income: ["salary", "business", "gig", "pension", "rental", "investment_income", "other"],
  asset: ["savings", "current", "fd", "liquid_fund", "debt_fund", "arbitrage_fund", "gold_etf", "equity_fund", "stocks", "hybrid_fund", "epf", "ppf", "nps", "real_estate", "ulip", "other_locked"],
  obligation: ["basic_living", "housing", "education", "healthcare_care", "healthcare_premium", "term_life_premium", "debt_service", "other"],
  policy: ["health", "super_top_up", "term_life", "group_term_life", "personal_accident", "critical_illness"],
  earmark: ["", "education", "retirement", "emergency"]};
const TABLES = [
  {key: "members", title: "People", cols: [["name", "Name", "text"], ["age", "Age", "int"], ["shares_data", "Shares data", "bool"], ["external", "Other household", "bool"]], blank: (h) => ({id: nid(h.members, "m"), name: "New member", age: 30, is_adult: true, shares_data: true})},
  {key: "income_sources", title: "Income (monthly, after tax)", cols: [["member_id", "Earner", "member"], ["kind", "Kind", KIND.income], ["monthly_net", "Amount ₹", "money"], ["sector", "Sector", "text"]], blank: (h) => ({id: nid(h.income_sources, "i"), member_id: h.members[0].id, kind: "salary", monthly_net: "0", sector: ""})},
  {key: "assets", title: "Savings and investments", cols: [["label", "Label", "text"], ["kind", "Kind", KIND.asset], ["value", "Value ₹", "money"], ["earmark", "Earmarked for", KIND.earmark], ["owner_id", "Owner", "member"]], blank: (h) => ({id: nid(h.assets, "a"), owner_id: h.members[0].id, kind: "savings", label: "New account", value: "0"})},
  {key: "obligations", title: "Monthly costs (protected essentials are funded first)", cols: [["label", "Label", "text"], ["category", "Category", KIND.obligation], ["monthly", "Monthly ₹", "money"], ["protected", "Protected", "bool"], ["beneficiary_id", "For", "member?"]], blank: (h) => ({id: nid(h.obligations, "o"), category: "basic_living", label: "New cost", monthly: "0"})},
  {key: "policies", title: "Insurance cover", cols: [["label", "Label", "text"], ["kind", "Kind", KIND.policy], ["sum_insured", "Cover ₹", "money"], ["insured", "Insured (ids, comma-separated)", "ids"]], blank: (h) => ({id: nid(h.policies, "p"), kind: "health", label: "New cover", insured: [h.members[0].id], sum_insured: "0"})},
];
const nid = (arr, p) => { let i = arr.length + 1; while (arr.some((x) => x.id === p + i)) i++; return p + i; };
function renderHousehold() {
  const hh = getHH(S.hhId), mine = !!S.my[S.hhId];
  $("hh-title").textContent = hh.label;
  $("hh-sub").textContent = `${hh.city || ""}. ${hh.shape || ""}. ${hh.notes || ""}`;
  $("hh-delete").hidden = !mine; $("hh-reset").hidden = mine;
  $("hh-json").value = JSON.stringify(hh, null, 1);
  hhSnapshot(hh);
  const opt = (v, list) => list.map((o) => `<option value="${esc(o)}"${o === (v ?? "") ? " selected" : ""}>${esc(o ? o.replace(/_/g, " ") : "none")}</option>`).join("");
  const mOpt = (v, blank) => (blank ? `<option value="">whole household</option>` : "") + hh.members.map((m) => `<option value="${esc(m.id)}"${m.id === v ? " selected" : ""}>${esc(m.name)}</option>`).join("");
  $("hh-editor").innerHTML = `<div class="edit-grid">` + TABLES.map((t) => `<div class="panel edit"><div class="panel-head"><h2>${esc(t.title)}</h2><button class="btn small ghost" data-add="${t.key}">Add</button></div><div class="scroll"><table><thead><tr>${t.cols.map((c) => `<th>${esc(c[1])}</th>`).join("")}<th></th></tr></thead><tbody>` +
    (hh[t.key] || []).map((row, i) => `<tr>${t.cols.map(([k, , type]) => {
      const a = `data-t="${t.key}" data-i="${i}" data-k="${k}" data-type="${Array.isArray(type) ? "enum" : type}"`;
      if (Array.isArray(type)) return `<td><select ${a}>${opt(row[k], type)}</select></td>`;
      if (type === "bool") { const v = k === "protected" ? (row[k] ?? ["basic_living", "housing", "education", "healthcare_care", "healthcare_premium"].includes(row.category)) : (row[k] ?? (k === "shares_data")); return `<td><input type="checkbox" ${a} ${v ? "checked" : ""}></td>`; }
      if (type === "member" || type === "member?") return `<td><select ${a}>${mOpt(row[k], type === "member?")}</select></td>`;
      if (type === "ids") return `<td><input ${a} value="${esc((row[k] || []).join(","))}"></td>`;
      return `<td><input ${a} class="${type === "money" || type === "int" ? "num" : ""}" inputmode="${type === "money" || type === "int" ? "numeric" : "text"}" value="${esc(row[k] ?? "")}"></td>`;
    }).join("")}<td><button class="btn small ghost" data-del="${t.key}" data-i="${i}" aria-label="Remove row">Remove</button></td></tr>`).join("") + `</tbody></table></div></div>`).join("") +
    `<div class="panel edit"><h2>Discretionary spending</h2><table><tr><td>Monthly ₹ (80% is cut in a crisis)</td><td><input class="num" data-t="$" data-k="discretionary_monthly" data-type="money" value="${esc(hh.discretionary_monthly || "0")}"></td></tr></table><p class="note">Loans, dependencies and goals are edited in the JSON section below.</p></div></div>`;
}
function hhSnapshot(hh) {
  try {
    const v = S.bridge ? call("validate", {household: hh}) : null;
    const s = v ? v.snapshot : (S.run && S.run.household_id === hh.id ? S.run.snapshot : null);
    $("hh-figs").innerHTML = s ? [fig(short(s.crisis_need_N), "monthly crisis need", true), fig(short(s.L_core), "core liquidity"),
      fig(s.static_runway_primary_job_loss.self_sustaining ? "Self-sustaining" : s.static_runway_primary_job_loss.core_months + " mo", "runway if the main earner loses their job"),
      fig(short(s.ef_target.amount), `emergency fund target (${s.ef_target.M} months)`)].join("") : "";
    setStatus(v && v.warnings.length ? v.warnings.map((w) => w.message).join(" ") : "Valid", false);
  } catch (e) { setStatus("Not valid yet: " + (e.errors ? e.errors.map((x) => x.path + " " + x.code).join("; ") : e.message), true); }
}
function setStatus(t, err) { const s = $("hh-status"); s.textContent = t; s.classList.toggle("err", !!err); }
function editable() {
  if (!S.my[S.hhId]) {
    const base = structuredClone(S.demo[S.hhId]);
    base.id = "my-" + base.id + "-" + Date.now().toString(36);
    base.tenant_id = "tenant-local"; base.label = base.label.replace(/\s*\(.*\)$/, "") + " (my copy)"; base.demo = true;
    S.my[base.id] = base; S.hhId = base.id; fillHHSelect();
  }
  return S.my[S.hhId];
}
function persist() { store.set("wb.my", S.my); S.matrixKey = ""; }
function onEdit(ev) {
  const el = ev.target; if (!el.dataset.k) return;
  const hh = editable();
  const tgt = el.dataset.t === "$" ? hh : hh[el.dataset.t][+el.dataset.i];
  const ty = el.dataset.type; let v = el.type === "checkbox" ? el.checked : el.value;
  if (ty === "int") v = parseInt(v || "0", 10);
  if (ty === "money") v = String(v).replace(/[^0-9.]/g, "") || "0";
  if (ty === "ids") v = v.split(",").map((x) => x.trim()).filter(Boolean);
  if (ty === "member?" && v === "") v = null;
  if (ty === "enum" && v === "") { delete tgt[el.dataset.k]; } else tgt[el.dataset.k] = v;
  if (el.dataset.k === "age") tgt.is_adult = v >= 18;
  persist(); $("hh-title").textContent = hh.label; $("hh-json").value = JSON.stringify(hh, null, 1); hhSnapshot(hh);
  if (el.tagName === "SELECT" || el.type === "checkbox") renderHousehold();
}

/* ---------------- tools ---------------- */
const TOOLS = [
  {id: "emi", title: "Loan EMI", f: [["principal", "Loan amount ₹", 5000000], ["rate", "Interest % a year", 8.5], ["months", "Tenure in months", 240]], out: [["emi", "EMI a month"], ["interest", "Total interest"], ["total_paid", "Total paid"]]},
  {id: "goal", title: "Goal and SIP (two return assumptions)", f: [["cost_today", "Cost today ₹", 2500000], ["inflation", "Cost inflation %", 8], ["years", "Years away", 12], ["return_low", "Lower return %", 6], ["return_high", "Higher return %", 9]], out: [["future_cost", "Future cost"], ["sip_low_return", "Monthly SIP at the lower return"], ["sip_high_return", "Monthly SIP at the higher return"]]},
  {id: "ef", title: "Emergency fund", f: [["monthly_need", "Monthly essentials, EMIs, premiums ₹", 136000], ["months", "Months to hold", 10], ["liquid", "Cash, FDs, liquid funds now ₹", 895000]], out: [["target", "Target"], ["gap", "Gap"], ["coverage_months", "Months covered now"]]},
  {id: "retirement", title: "Retirement corpus", f: [["monthly_expense", "Monthly expense today ₹", 80000], ["years_to_retirement", "Years to retirement", 25], ["inflation", "Inflation %", 6], ["years_in_retirement", "Years in retirement", 25], ["return", "Return in retirement %", 7]], out: [["corpus", "Corpus needed at retirement"]]},
  {id: "hlv", title: "Life cover need (HLV cross-check)", f: [["annual_income", "Annual income ₹", 900000], ["years", "Working years left", 20], ["discount", "Discount rate %", 7], ["growth", "Income growth %", 6], ["liabilities", "Loans outstanding ₹", 4000000], ["assets", "Liquid and investable assets ₹", 1500000]], out: [["life_cover_need", "Life cover need"]]},
];
function renderTools() {
  $("tools").innerHTML = TOOLS.map((t) => `<div class="panel tool" data-tool="${t.id}"><h2>${esc(t.title)}</h2><form>${t.f.map(([k, l, v]) => `<label for="t-${t.id}-${k}">${esc(l)}</label><input id="t-${t.id}-${k}" name="${k}" inputmode="decimal" value="${v}">`).join("")}</form><div class="out" id="out-${t.id}">${S.bridge ? "" : '<span class="note">Waiting for the engine</span>'}</div></div>`).join("");
  TOOLS.forEach(runTool);
}
function runTool(t) {
  if (!S.bridge) return;
  const box = document.querySelector(`[data-tool="${t.id}"]`), args = {};
  box.querySelectorAll("input").forEach((i) => { args[i.name] = i.value.replace(/[^0-9.]/g, "") || "0"; });
  try { const r = call("tool", {tool: t.id, args});
    $("out-" + t.id).innerHTML = t.out.map(([k, l], i) => i === 0 ? `<b>${esc(k === "coverage_months" ? r[k] : inr(r[k]))}</b><span class="note">${esc(l)}</span>` : `<div class="note">${esc(l)}: <strong>${esc(k === "coverage_months" ? r[k] + " months" : inr(r[k]))}</strong></div>`).join("");
  } catch (e) { $("out-" + t.id).innerHTML = `<span class="errors">${esc(e.message)}</span>`; }
}

/* ---------------- about ---------------- */
const M1 = [["M1-01", "Coverage: 9 shocks, 4 life events, built-in compounds at three severities", "Met: 17 scenarios × 3 severities; old-age care is Phase 2"],
  ["M1-02", "Output contract", "Met: verdict, timeline, first break, guards, tiers drawn, margin, labels, calc_run_id"],
  ["M1-03", "Accuracy on 12 golden households", "Partly: the 12 household shapes are seeded and hand-checked cases pass; the independent two-person spreadsheet sign-off is not done"],
  ["M1-04", "Priority order holds", "Met: property tests"], ["M1-05", "Monotonicity", "Met: property tests"],
  ["M1-06", "Dependency correctness", "Met for the cases tested: job loss, employer cover ending, death, cross-household shares, shares over 100% rejected"],
  ["M1-07", "Long-term guards G1-G5", "G1, G2 and G5 are detected; G3 and G4 hold by construction"],
  ["M1-08", "Evidence and rules", "Partly: every parameter traces to the assumption set or a scenario pack with EV ids; reviewer sign-off and primary-source checks are pending"],
  ["M1-09", "Reproducibility", "Met: byte-identical replay"],
  ["M1-10", "Consent and security", "Partly: Incomplete verdict, tenant isolation, hashed keys and audit chain; no Postgres RLS, no encryption at rest and no penetration test yet"],
  ["M1-11", "No UI or LLM dependency", "Met: wb_calc imports no network or LLM module (CI check)"],
  ["M1-12", "Independent verification", "Met for the simulator: the Rust verifier agrees on 1,612 runs, including 1,000 random households"],
  ["M1-13", "Performance", "Met: a household's full matrix of 51 runs takes about 0.1 s in CPython"]];
const DEC = [["D-01", "Education-only: no product recommendations"], ["D-02", "No account aggregator; data is entered by hand or imported as JSON"],
  ["D-03", "Insurance shown as cover maths only, with no products named"], ["D-04", "13 of the 14 charter scenarios plus GMP compounds; old-age care in Phase 2"],
  ["D-05", "No voice in the pilot"], ["D-06", "No Venture Studio; one founder household for the founder-failure compound"],
  ["D-07", "Web first: a static app plus an API"], ["D-10", "M_base = 6 with the v1.2 adjustments"], ["D-11", "Deterministic only; no Monte Carlo"],
  ["D-12", "No LLM anywhere in the pilot"], ["D-15", "Protected essentials as in blueprint 5.8; funding order: basic living, hospital, care, premiums, housing, education"],
  ["D-16", "This repo's wb_calc is the single engine; Rust only verifies"], ["D-17", "Case labels Base / Severe / Extreme (v1.1) until decided"]];
function renderAbout() {
  $("about").innerHTML = `<div class="panel"><h2>Milestone 1 status</h2><div class="scroll"><table><thead><tr><th>Criterion</th><th>Pilot status</th></tr></thead><tbody>${M1.map(([id, c, s]) => `<tr><td><b>${id}</b> ${esc(c)}</td><td>${esc(s)}</td></tr>`).join("")}</tbody></table></div></div>
  <div class="panel"><h2>Provisional choices (not approved decisions)</h2><p class="note">Where the pilot needed an open decision, it used the blueprint's recommended default. Rachit has not approved any of these.</p><ul class="plain">${DEC.map(([id, t]) => `<li><b>${id}</b> ${esc(t)}</li>`).join("")}</ul>
  <h2 style="margin-top:16px">How it fits together</h2><ul class="plain"><li><b>wb_calc</b> (Python, Decimal only): one schema, the household dependency model, a scenario compiler and the monthly simulator.</li><li><b>wb-verify</b> (Rust): an independent simulator that CI compares against wb_calc to ±₹1.</li><li><b>API</b> (FastAPI): tenant isolation, hashed API keys, idempotency and a hash-chained audit log.</li><li><b>This app</b>: runs wb_calc in your browser with Pyodide, so household data stays on your device.</li></ul></div>`;
}

/* ---------------- views and events ---------------- */
function show(view) {
  S.view = ["test", "household", "tools", "about"].includes(view) ? view : "test";
  document.querySelectorAll(".view").forEach((v) => { v.hidden = v.id !== "view-" + S.view; });
  document.querySelectorAll(".top nav a").forEach((a) => { if (a.dataset.view === S.view) a.setAttribute("aria-current", "page"); else a.removeAttribute("aria-current"); });
  if (S.view === "household") renderHousehold();
  if (S.view === "tools") renderTools();
  if (S.view === "about") renderAbout();
  if (S.view === "test") render();
}
function wire() {
  $("hh-select").addEventListener("change", (e) => { S.hhId = e.target.value; S.matrixKey = ""; refresh(); if (S.view === "household") renderHousehold(); });
  $("scen-select").addEventListener("change", (e) => { S.scen = e.target.value; refresh(); });
  $("case-seg").addEventListener("click", (e) => { const b = e.target.closest("button"); if (b) { S.kase = b.dataset.case; refresh(); } });
  $("hz").addEventListener("input", (e) => { S.horizon = +e.target.value; $("hz-out").textContent = S.horizon + " months"; });
  $("hz").addEventListener("change", () => refresh());
  $("scen2-select").addEventListener("change", (e) => { S.scen2 = e.target.value; refresh(); });
  $("case2-select").addEventListener("change", (e) => { S.case2 = e.target.value; refresh(); });
  $("start2").addEventListener("change", (e) => { S.start2 = +e.target.value; refresh(); });
  $("matrix").addEventListener("click", (e) => { const b = e.target.closest("button[data-t]"); if (!b) return;
    S.scen = b.dataset.t; S.kase = b.dataset.c; S.scen2 = ""; fillScenarios(); refresh(); window.scrollTo({top: 0, behavior: "smooth"}); });
  window.addEventListener("hashchange", () => show(location.hash.slice(1)));
  const ed = $("hh-editor");
  ed.addEventListener("change", onEdit);
  ed.addEventListener("click", (e) => {
    const add = e.target.closest("[data-add]"), del = e.target.closest("[data-del]");
    if (!add && !del) return;
    const hh = editable();
    if (add) { const t = TABLES.find((x) => x.key === add.dataset.add); hh[t.key] = hh[t.key] || []; hh[t.key].push(t.blank(hh)); }
    if (del) hh[del.dataset.del].splice(+del.dataset.i, 1);
    persist(); renderHousehold();
  });
  $("hh-new").addEventListener("click", () => { if (S.my[S.hhId]) { const c = structuredClone(S.my[S.hhId]); c.id = "my-" + Date.now().toString(36); c.label = c.label + " (copy)"; S.my[c.id] = c; S.hhId = c.id; } else editable(); persist(); fillHHSelect(); renderHousehold(); });
  $("hh-reset").addEventListener("click", () => renderHousehold());
  $("hh-delete").addEventListener("click", (e) => {
    const b = e.currentTarget;
    if (b.dataset.confirm !== "1") { b.dataset.confirm = "1"; b.textContent = "Select again to delete"; return; }
    delete S.my[S.hhId]; persist(); S.hhId = Object.keys(S.demo)[0]; b.dataset.confirm = ""; b.textContent = "Delete my household"; fillHHSelect(); renderHousehold(); });
  $("hh-export").addEventListener("click", () => {
    const blob = new Blob([JSON.stringify(getHH(S.hhId), null, 1)], {type: "application/json"});
    const a = document.createElement("a"); a.href = URL.createObjectURL(blob); a.download = S.hhId + ".json"; document.body.append(a); a.click(); a.remove();
    setStatus("Exported " + S.hhId + ".json", false); });
  $("hh-import").addEventListener("change", async (e) => {
    const f = e.target.files[0]; if (!f) return;
    try { applyJSON(JSON.parse(await f.text()), true); } catch (err) { setStatus("Import failed: " + err.message, true); } e.target.value = ""; });
  $("hh-json-apply").addEventListener("click", () => { try { applyJSON(JSON.parse($("hh-json").value), false); } catch (err) { $("hh-json-errors").innerHTML = `<p class="errors">${esc(err.message)}</p>`; } });
  document.addEventListener("input", (e) => { const t = e.target.closest(".tool"); if (t) runTool(TOOLS.find((x) => x.id === t.dataset.tool)); });
}
function applyJSON(h, asNew) {
  if (S.bridge) { try { call("validate", {household: h}); } catch (e) { $("hh-json-errors").innerHTML = errorList(e); setStatus("Not applied: fix the errors listed under the JSON editor", true); return; } }
  if (asNew || !S.my[S.hhId] || h.id !== S.hhId) { if (S.demo[h.id]) h.id = "my-" + h.id + "-" + Date.now().toString(36); }
  h.tenant_id = "tenant-local"; S.my[h.id] = h; S.hhId = h.id; persist(); fillHHSelect(); $("hh-json-errors").innerHTML = ""; renderHousehold(); setStatus("Applied", false);
}

/* ---------------- start ---------------- */
async function start() {
  wire();
  try {
    S.pre = await (await fetch("precomputed.json")).json();
  } catch (e) { $("headline").textContent = "Could not load the app data (precomputed.json). Run scripts/build_web.py."; return; }
  S.pre.households.forEach((h) => { S.demo[h.id] = h; });
  S.my = store.get("wb.my", {});
  S.scenarios = S.pre.scenarios;
  const ui = store.get("wb.ui", {});
  const d = S.pre.default;
  S.hhId = getHH(ui.hhId) ? ui.hhId : d.household_id;
  S.scen = ui.scen || d.scenarios[0].template; S.kase = ui.kase || d.scenarios[0].case; S.horizon = ui.horizon || d.horizon;
  const isDefault = S.hhId === d.household_id && S.scen === d.scenarios[0].template && S.kase === d.scenarios[0].case && S.horizon === d.horizon;
  if (isDefault) { S.run = d.run; S.matrix = d.matrix; }
  const envName = {local: "LOCAL", dev: "DEV", prod: "PROD"}[S.pre.environment] || "LOCAL";
  $("versions").textContent = `Environment: ${envName} · wb_calc ${S.pre.versions.engine_version} · ${S.pre.versions.assumption_set} · ${S.pre.versions.scenario_pack}`;
  fillHHSelect(); fillScenarios();
  show(location.hash.slice(1) || "test");
  bootEngine();
}
start();
}
