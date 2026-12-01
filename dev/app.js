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
    if (MC.hh) mcRun(true);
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
  const isPersona = (h) => (S.pre.personas || []).some((p) => p.id === h.id);
  const demo = Object.values(S.demo).filter((h) => !isPersona(h)).map((h) => `<option value="${esc(h.id)}">${esc(h.label)}, ${esc(h.city)}</option>`).join("");
  const per = Object.values(S.demo).filter(isPersona).map((h) => `<option value="${esc(h.id)}">${esc(h.label)}, ${esc(h.city)}</option>`).join("");
  const mine = Object.values(S.my).map((h) => `<option value="${esc(h.id)}">${esc(h.label)}</option>`).join("");
  sel.innerHTML = `<optgroup label="Demo families">${demo}</optgroup><optgroup label="Money Check personas">${per}</optgroup>` + (mine ? `<optgroup label="My households (this browser)">${mine}</optgroup>` : "");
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
  asset: ["savings", "current", "fd", "liquid_fund", "debt_fund", "arbitrage_fund", "gold_etf", "equity_fund", "stocks", "hybrid_fund", "epf", "ppf", "nps", "real_estate", "ulip", "other_locked", "crypto", "employer_stock", "land"],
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
  ["M1-12", "Independent verification", "Met for the simulator and the Money Check risk maths: the Rust verifier agrees on 1,867 runs and 2,034 risk calculations, including 1,000 random households"],
  ["M1-13", "Performance", "Met: a household's full matrix of 51 runs takes about 0.1 s in CPython"]];
const DEC = [["D-01", "Education-only: no product recommendations"], ["D-02", "No account aggregator; data is entered by hand or imported as JSON"],
  ["D-03", "Insurance shown as cover maths only, with no products named"], ["D-04", "13 of the 14 charter scenarios plus GMP compounds; old-age care in Phase 2"],
  ["D-05", "No voice in the pilot"], ["D-06", "No Venture Studio; one founder household for the founder-failure compound"],
  ["D-07", "Web first: a static app plus an API"], ["D-10", "M_base = 6 with the v1.2 adjustments"], ["D-11", "Deterministic only; no Monte Carlo"],
  ["D-12", "No LLM anywhere in the pilot"], ["D-15", "Protected essentials as in blueprint 5.8; funding order: basic living, hospital, care, premiums, housing, education"],
  ["D-16", "This repo's wb_calc is the single engine; Rust only verifies"], ["D-17", "Case labels Base / Severe / Extreme (v1.1) until decided"]];
function renderAbout() {
  $("about").innerHTML = `<div class="panel"><h2>Milestone 1 status</h2><div class="scroll"><table><thead><tr><th>Criterion</th><th>Pilot status</th></tr></thead><tbody>${M1.map(([id, c, s]) => `<tr><td><b>${id}</b> ${esc(c)}</td><td>${esc(s)}</td></tr>`).join("")}</tbody></table></div></div>
  <div class="panel"><h2>Provisional choices (not approved decisions)</h2><p class="note">Where the pilot needed an open decision, it used the blueprint's recommended default. None of these has been approved yet.</p><ul class="plain">${DEC.map(([id, t]) => `<li><b>${id}</b> ${esc(t)}</li>`).join("")}</ul>
  <h2 style="margin-top:16px">How it fits together</h2><ul class="plain"><li><b>wb_calc</b> (Python, Decimal only): one schema, the household dependency model, a scenario compiler and the monthly simulator.</li><li><b>Money Check</b> (Python, same schema): liquidity, diversification including crypto, risk capacity and tolerance, savings pressures and life stages.</li><li><b>wb-verify</b> (Rust): an independent simulator and portfolio-risk check that CI compares against wb_calc to ±₹1.</li><li><b>API</b> (FastAPI): tenant isolation, hashed API keys, idempotency and a hash-chained audit log.</li><li><b>This app</b>: runs wb_calc in your browser with Pyodide, so household data stays on your device.</li></ul></div>`;
}

/* ---------------- Money Check ---------------- */
const MC = {hh: null, src: "", result: null, timer: 0, edited: false};
const OCC = [["", "Not working / not set"], ["central_govt", "Central government"], ["state_govt", "State government"], ["defence", "Defence services"],
  ["psu_maharatna", "PSU: Maharatna"], ["psu_navratna", "PSU: Navratna"], ["psu_miniratna", "PSU: Miniratna"], ["psu_other", "Other PSU or PSU bank"],
  ["top_global", "Top global firm (FAANG/MAANG, MBB, Big 4, IB, asset manager, trading)"], ["mnc_large", "Large MNC"], ["indian_large", "Large Indian company"],
  ["sme", "Small or mid-size company"], ["startup", "Startup"], ["own_business", "Own business"], ["professional_practice", "Own practice (doctor, CA, lawyer)"],
  ["gig", "Gig or contract"], ["farmer", "Farming"], ["retired", "Retired"], ["homemaker", "Homemaker"], ["student", "Student"], ["unemployed", "Between jobs"]];
const REL = ["self", "spouse", "child", "parent", "sibling", "in_law", "grandparent", "grandchild", "other"];
const GEN = [["", "Prefer not to say"], ["female", "Female"], ["male", "Male"], ["other", "Other"]];
const MAR = [["", "Not set"], ["single", "Single"], ["married", "Married"], ["divorced", "Divorced"], ["widowed", "Widowed"], ["separated", "Separated"]];
const EDU = [["", "Not set"], ["none", "No formal schooling"], ["school", "School (10th or 12th)"], ["graduate", "Graduate"], ["postgraduate", "Postgraduate"], ["professional", "Professional (CA, MBBS, LLB, MBA)"], ["doctorate", "Doctorate"]];
const SCHOOL = [["", "Not in school"], ["government", "Government school"], ["private_budget", "Budget private"], ["private_mid", "Mid private"], ["private_premium", "Premium private"], ["international", "International (IB, IGCSE)"]];
const LIVES = [["with_household", "With us"], ["hometown", "In the hometown"], ["elsewhere", "Elsewhere"]];
const HOME = [["", "Not set"], ["owned", "Own home, no loan"], ["owned_with_loan", "Own home with a loan"], ["rented", "Rented"], ["family_home", "Family home"], ["employer_provided", "Employer housing"]];
const ASSET_LABEL = {savings: "Savings account", current: "Current account", fd: "Fixed deposit", liquid_fund: "Liquid fund", debt_fund: "Debt fund", arbitrage_fund: "Arbitrage fund",
  gold_etf: "Gold", equity_fund: "Equity mutual fund", stocks: "Direct stocks", hybrid_fund: "Hybrid fund", epf: "EPF", ppf: "PPF", nps: "NPS", real_estate: "Home or property",
  ulip: "ULIP", other_locked: "Other locked savings", crypto: "Crypto", employer_stock: "Employer stock (RSU, ESOP)", land: "Land (incl. hometown)"};
const INCOME_LABEL = {salary: "Salary", business: "Business", gig: "Gig or freelance", pension: "Pension", rental: "Rent received", investment_income: "Interest and dividends", other: "Other (e.g. farm income)"};
const OBL_LABEL = {basic_living: "Food, bills, transport", housing: "Rent or home EMI", education: "School or college fees", healthcare_care: "Care and medicines",
  healthcare_premium: "Health insurance premium", term_life_premium: "Term insurance premium", debt_service: "Other loan EMI", other: "Other"};
const LOAN_LABEL = {home_loan: "Home loan", education_loan: "Education loan", personal_loan: "Personal loan", vehicle_loan: "Vehicle loan", credit_card: "Credit card EMI", business_loan: "Business loan", gold_loan: "Gold loan", other: "Other loan"};
const POL_LABEL = {health: "Health", super_top_up: "Super top-up", term_life: "Term life", group_term_life: "Employer group term", personal_accident: "Personal accident", critical_illness: "Critical illness"};
const LIFE = [["dining_out", "Eating out and food delivery"], ["travel", "Holidays and travel"], ["shopping", "Clothes, shopping, luxury"], ["gadgets", "Phones and gadgets"],
  ["social_events", "Weddings, festivals, gifts"], ["domestic_help", "Domestic help, driver"], ["vehicles", "Car running costs"], ["clubs", "Clubs and memberships"],
  ["subscriptions", "Subscriptions and apps"], ["other", "Everything else"]];
const RISK_Q = [
  ["fall_reaction", "Your investments fall 30% in a year. You would", ["Sell everything", "Sell some", "Wait and watch", "Hold and keep investing", "Invest more"]],
  ["experience", "Your investing experience", ["None", "Deposits and gold only", "Mutual funds for a few years", "Equity through at least one crash", "10+ years incl. direct stocks"]],
  ["goal", "What matters most for this money", ["Never lose any of it", "Beat inflation safely", "Steady growth", "High growth", "Maximum growth"]],
  ["horizon", "When will you need most of it", ["Within a year", "1 to 3 years", "3 to 7 years", "7 to 15 years", "More than 15 years"]],
  ["trade_off", "Pick a year: best case / worst case", ["+8% / 0%", "+12% / -8%", "+18% / -18%", "+25% / -30%", "+40% / -50%"]],
  ["speculation", "Crypto and other speculative bets", ["Avoid completely", "Curious, no money in", "A tiny slice", "A small slice I could lose", "Comfortable with large bets"]]];
const BAND = {conservative: "Conservative", moderately_conservative: "Moderately conservative", balanced: "Balanced", growth: "Growth", aggressive: "Aggressive"};
const LIQ = {strong: "Strong", building: "Building", thin: "Thin", critical: "Critical"};

const primaryId = (h) => (h.profile && h.profile.primary_member_id) || (h.members[0] && h.members[0].id);
const mp = (m) => (m.profile = m.profile || {});
function relOf(h, m) {
  const pid = primaryId(h);
  if (m.id === pid) return "self";
  if (m.profile && m.profile.relation) return m.profile.relation;
  const inv = {child: "parent", parent: "child", grandparent: "grandchild", grandchild: "grandparent"};
  for (const r of h.relationships || []) {
    if (r.from === m.id && r.to === pid) return r.kind;
    if (r.from === pid && r.to === m.id) return inv[r.kind] || r.kind;
  }
  return "other";
}
function setRel(h, m, kind) {
  const pid = primaryId(h);
  h.relationships = (h.relationships || []).filter((r) => !((r.from === m.id && r.to === pid) || (r.from === pid && r.to === m.id)));
  if (kind !== "self" && kind !== "other") h.relationships.push({from: m.id, to: pid, kind});
  mp(m).relation = kind;
}
const optList = (list, v) => list.map(([k, l]) => `<option value="${esc(k)}"${String(v ?? "") === k ? " selected" : ""}>${esc(l)}</option>`).join("");
const optMap = (map, v) => optList(Object.entries(map), v);
const memOpts = (h, v, blank) => (blank ? `<option value="">${esc(blank)}</option>` : "") + h.members.map((m) => `<option value="${esc(m.id)}"${m.id === v ? " selected" : ""}>${esc(m.name)}</option>`).join("");
const pctIn = (v) => v == null || v === "" ? "" : String(Math.round(Number(v) * 1000) / 10);

function mcSources() {
  const per = (S.pre.personas || []).map((h) => `<option value="${esc(h.id)}">${esc(h.label)}</option>`).join("");
  const demo = (S.pre.households || []).map((h) => `<option value="${esc(h.id)}">${esc(h.label)}</option>`).join("");
  const mine = Object.values(S.my).map((h) => `<option value="${esc(h.id)}">${esc(h.label)}</option>`).join("");
  $("mc-start").innerHTML = `<optgroup label="Personas">${per}</optgroup><optgroup label="Demo families">${demo}</optgroup>` +
    (mine ? `<optgroup label="My households (this browser)">${mine}</optgroup>` : "") + `<optgroup label="Start fresh"><option value="__blank">Blank: just me</option></optgroup>`;
  $("mc-start").value = MC.src;
}
function blankHH() {
  return {schema_version: "1.0", id: "my-" + Date.now().toString(36), tenant_id: "tenant-local", label: "My family", city: "", shape: "Entered in Money Check",
    as_of: (S.pre.households[0] || {}).as_of || "2026-12", currency: "INR", demo: false, notes: "",
    members: [{id: "m1", name: "Me", age: 30, role: "owner", is_adult: true, shares_data: true, profile: {}}], relationships: [],
    income_sources: [{id: "i1", member_id: "m1", kind: "salary", monthly_net: "50000", variable_share: "0", provenance: "user_entered"}],
    assets: [{id: "a1", owner_id: "m1", kind: "savings", label: "Savings account", value: "100000", provenance: "user_entered"}],
    liabilities: [], policies: [], obligations: [{id: "o1", category: "basic_living", label: "Food, bills, transport", monthly: "25000"}],
    dependencies: [], discretionary_monthly: "0", goals: [], profile: {city_tier: 2, primary_member_id: "m1", lifestyle: {}, risk_answers: {}}};
}
function mcLoad(id) {
  MC.src = id; MC.edited = false; MC.keepOpen = false;
  const src = id === "__blank" ? blankHH() : (S.my[id] || (S.pre.personas || []).find((h) => h.id === id) || S.demo[id]);
  MC.hh = structuredClone(src);
  MC.hh.profile = MC.hh.profile || {primary_member_id: MC.hh.members[0].id};
  MC.hh.profile.lifestyle = MC.hh.profile.lifestyle || {};
  MC.hh.profile.risk_answers = MC.hh.profile.risk_answers || {};
  store.set("wb.mc", {src: id});
  mcForm(); mcRun(true);
}

/* --- form --- */
function mcForm() {
  const h = MC.hh, p = h.profile, life = p.lifestyle;
  const kidsTier = (m) => m.age < 25;
  const sec = (title, note, body, open) => `<details class="mc-sec"${open ? " open" : ""}><summary><h2>${esc(title)}</h2>${note ? `<span class="note">${esc(note)}</span>` : ""}</summary><div class="mc-body">${body}</div></details>`;
  const inp = (path, val, cls = "", type = "text", extra = "") => `<input data-p="${path}" data-type="${type}" class="${cls}" value="${esc(val ?? "")}" ${type === "money" || type === "int" || type === "pct" ? 'inputmode="decimal"' : ""} ${extra}>`;
  const sel = (path, opts, type = "enum") => `<select data-p="${path}" data-type="${type}">${opts}</select>`;
  const rm = (t, i) => `<button type="button" class="btn small ghost" data-mc-del="${t}" data-i="${i}" aria-label="Remove">✕</button>`;
  const add = (t, label) => `<button type="button" class="btn small ghost" data-mc-add="${t}">+ ${esc(label)}</button>`;

  const people = `<div class="scroll"><table class="mc-t"><thead><tr><th>Name</th><th>Age</th><th>Relation</th><th>Work</th><th>Employer</th><th>School</th><th>Lives</th><th>Gender</th><th>Marital status</th><th>Education</th><th></th></tr></thead><tbody>` +
    h.members.map((m, i) => { const q = m.profile || {}; return `<tr>
      <td>${inp(`members.${i}.name`, m.name)}</td><td>${inp(`members.${i}.age`, m.age, "num age", "int")}</td>
      <td>${relOf(h, m) === "self" ? "<b>Main earner</b>" : sel(`members.${i}.@rel`, optList(REL.filter((r) => r !== "self").map((r) => [r, r.replace("_", " ")]), relOf(h, m)), "rel")}</td>
      <td>${sel(`members.${i}.profile.occupation`, optList(OCC, q.occupation))}</td>
      <td>${inp(`members.${i}.profile.employer`, q.employer, "", "text", 'list="employers" placeholder="optional"')}</td>
      <td>${kidsTier(m) ? sel(`members.${i}.profile.school_tier`, optList(SCHOOL, q.school_tier)) : ""}</td>
      <td>${sel(`members.${i}.profile.lives`, optList(LIVES, q.lives || "with_household"))}</td>
      <td>${m.age >= 18 ? sel(`members.${i}.profile.gender`, optList(GEN, q.gender)) : ""}</td>
      <td>${m.age >= 18 ? sel(`members.${i}.profile.marital_status`, optList(MAR, q.marital_status)) : ""}</td>
      <td>${m.age >= 16 ? sel(`members.${i}.profile.education`, optList(EDU, q.education)) : ""}</td>
      <td>${i ? rm("members", i) : ""}</td></tr>`; }).join("") + `</tbody></table></div>${add("members", "Add a family member")}
      <p class="note">Ages 0 to 100+. Gender, marital status and education are kept for context and never change any score.</p>`;

  const place = `<div class="mc-grid">
    <label>City ${inp("city", h.city)}</label>
    <label>City tier ${sel("profile.city_tier", optList([["1", "Tier 1 (metro)"], ["2", "Tier 2"], ["3", "Tier 3"], ["4", "Tier 4, town or village"]], String(p.city_tier ?? 2)), "int")}</label>
    <label>Area or locality ${inp("profile.locality", p.locality, "", "text", 'placeholder="e.g. Nariman Point"')}</label>
    <label class="chk"><input type="checkbox" data-p="profile.premium_locality" data-type="bool" ${p.premium_locality ? "checked" : ""}> Premium, high-cost locality</label>
    <label>Home ${sel("profile.home", optList(HOME, p.home))}</label></div>`;

  const income = `<div class="scroll"><table class="mc-t"><thead><tr><th>Who</th><th>Kind</th><th>Monthly take-home ₹</th><th>Variable or bonus %</th><th>Sector</th><th></th></tr></thead><tbody>` +
    h.income_sources.map((s, i) => `<tr><td>${sel(`income_sources.${i}.member_id`, memOpts(h, s.member_id))}</td><td>${sel(`income_sources.${i}.kind`, optMap(INCOME_LABEL, s.kind))}</td>
      <td>${inp(`income_sources.${i}.monthly_net`, s.monthly_net, "num", "money")}</td><td>${inp(`income_sources.${i}.variable_share`, pctIn(s.variable_share), "num", "pct")}</td>
      <td>${inp(`income_sources.${i}.sector`, s.sector, "", "text", 'placeholder="e.g. tech, finance"')}</td><td>${rm("income_sources", i)}</td></tr>`).join("") +
    `</tbody></table></div>${add("income_sources", "Add an income")}<p class="note">Add every source: rent, interest, farm income from hometown land, a side business.</p>`;

  const b = p.business;
  const biz = `<label class="chk"><input type="checkbox" data-p="profile.@business" data-type="bool" ${b ? "checked" : ""}> The family runs a business</label>` + (b ? `<div class="mc-grid">
    <label>Owner ${sel("profile.business.member_id", memOpts(h, b.member_id))}</label>
    <label>Sector ${inp("profile.business.sector", b.sector)}</label><label>Main product ${inp("profile.business.product", b.product)}</label>
    <label>Yearly turnover ₹ ${inp("profile.business.annual_turnover", b.annual_turnover, "num", "money")}</label>
    <label>Volume sold, metric tonnes a year ${inp("profile.business.volume_mt_per_year", b.volume_mt_per_year, "num", "money")}</label>
    <label>Net margin % ${inp("profile.business.net_margin", pctIn(b.net_margin), "num", "pct")}</label>
    <label class="chk"><input type="checkbox" data-p="profile.business.personal_guarantee" data-type="bool" ${b.personal_guarantee ? "checked" : ""}> Personal guarantee on business loans</label></div>` : "");

  const ess = h.obligations.map((o, i) => o.linked_liability_id ? "" : `<tr><td>${inp(`obligations.${i}.label`, o.label)}</td><td>${sel(`obligations.${i}.category`, optMap(OBL_LABEL, o.category))}</td>
      <td>${inp(`obligations.${i}.monthly`, o.monthly, "num", "money")}</td><td>${sel(`obligations.${i}.beneficiary_id`, memOpts(h, o.beneficiary_id, "Whole family"))}</td><td>${rm("obligations", i)}</td></tr>`).join("");
  const spend = `<h3>Must-pay costs each month</h3><div class="scroll"><table class="mc-t"><thead><tr><th>What</th><th>Type</th><th>Monthly ₹</th><th>For</th><th></th></tr></thead><tbody>${ess}</tbody></table></div>${add("obligations", "Add a cost")}
    <p class="note">Loan EMIs come from the Loans section. For yearly school fees, divide by 12.</p>
    <h3>Lifestyle each month</h3><div class="mc-grid">${LIFE.map(([k, l]) => `<label>${esc(l)} ₹ ${inp(`profile.lifestyle.${k}`, life[k], "num", "money")}</label>`).join("")}</div>
    <label class="chk"><input type="checkbox" data-p="profile.credit_card_revolving" data-type="bool" ${p.credit_card_revolving ? "checked" : ""}> I don't always pay the full credit card bill</label>`;

  const assets = `<div class="scroll"><table class="mc-t"><thead><tr><th>What</th><th>Type</th><th>Coin</th><th>Units × price ₹</th><th>Value ₹</th><th>Owner</th><th>Set aside for</th><th></th></tr></thead><tbody>` +
    h.assets.map((a, i) => `<tr><td>${inp(`assets.${i}.label`, a.label)}</td><td>${sel(`assets.${i}.kind`, optMap(ASSET_LABEL, a.kind), "kind")}</td>
      <td>${a.kind === "crypto" ? sel(`assets.${i}.coin`, optList([["BTC", "Bitcoin"], ["ETH", "Ethereum"], ["DOGE", "Dogecoin"], ["other", "Other"]], a.coin)) : a.kind === "land" ? `<label class="chk small"><input type="checkbox" data-p="assets.${i}.co_owned" data-type="bool" ${a.co_owned ? "checked" : ""}> shared</label>` : ""}</td>
      <td>${a.kind === "crypto" ? `<span class="units">${inp(`assets.${i}.units`, a.units, "num", "money", 'placeholder="units"')}×${inp(`assets.${i}.unit_price`, a.unit_price, "num", "money", 'placeholder="₹ price"')}</span>` : ""}</td>
      <td>${inp(`assets.${i}.value`, a.value, "num", "money")}</td><td>${sel(`assets.${i}.owner_id`, memOpts(h, a.owner_id))}</td>
      <td>${sel(`assets.${i}.earmark`, optList([["", "Nothing"], ["emergency", "Emergencies"], ["education", "Education"], ["retirement", "Retirement"]], a.earmark || ""))}</td><td>${rm("assets", i)}</td></tr>`).join("") +
    `</tbody></table></div>${add("assets", "Add savings or property")}<p class="note">Crypto: enter units and today's price, or just the value. Prices are not fetched; nothing leaves your browser.</p>`;

  const loans = `<div class="scroll"><table class="mc-t"><thead><tr><th>Loan</th><th>Type</th><th>EMI ₹</th><th>Still owed ₹</th><th>Borrower</th><th>Paid by the business</th><th></th></tr></thead><tbody>` +
    h.liabilities.map((l, i) => `<tr><td>${inp(`liabilities.${i}.label`, l.label)}</td><td>${sel(`liabilities.${i}.kind`, optMap(LOAN_LABEL, l.kind))}</td>
      <td>${inp(`liabilities.${i}.emi`, l.emi, "num", "money")}</td><td>${inp(`liabilities.${i}.outstanding`, l.outstanding, "num", "money")}</td>
      <td>${sel(`liabilities.${i}.@borrower`, memOpts(h, (l.parties[0] || {}).member_id), "borrower")}</td>
      <td><input type="checkbox" data-p="liabilities.${i}.paid_by_business" data-type="bool" ${l.paid_by_business ? "checked" : ""}></td><td>${rm("liabilities", i)}</td></tr>`).join("") +
    `</tbody></table></div>${add("liabilities", "Add a loan")}`;

  const cover = `<div class="scroll"><table class="mc-t"><thead><tr><th>Cover</th><th>Type</th><th>Sum insured ₹</th><th>Covers</th><th>From employer</th><th></th></tr></thead><tbody>` +
    h.policies.map((q, i) => `<tr><td>${inp(`policies.${i}.label`, q.label)}</td><td>${sel(`policies.${i}.kind`, optMap(POL_LABEL, q.kind))}</td>
      <td>${inp(`policies.${i}.sum_insured`, q.sum_insured, "num", "money")}</td>
      <td>${sel(`policies.${i}.@insured`, memOpts(h, q.insured.length === 1 ? q.insured[0] : "", "Whole family"), "insured")}</td>
      <td><input type="checkbox" data-p="policies.${i}.@employer" data-type="bool" ${q.employer_income_source_id ? "checked" : ""}></td><td>${rm("policies", i)}</td></tr>`).join("") +
    `</tbody></table></div>${add("policies", "Add cover")}`;

  const ra = p.risk_answers;
  const risk = RISK_Q.map(([k, q, opts]) => `<fieldset class="mc-q"><legend>${esc(q)}</legend>${opts.map((o, j) => `<label><input type="radio" name="rq-${k}" data-p="profile.risk_answers.${k}" data-type="answer" value="${j + 1}" ${ra[k] === j + 1 ? "checked" : ""}> ${esc(o)}</label>`).join("")}</fieldset>`).join("");

  const prevOpen = MC.keepOpen ? [...$("mc-form").querySelectorAll(":scope > details")].map((d) => d.open) : null;
  $("mc-form").innerHTML = sec("1. Family", `${h.members.length} people`, people, true) + sec("2. Where you live", "", place, true) +
    sec("3. Income", "", income, true) + sec("4. Business", "optional", biz, !!b) + sec("5. Spending", "", spend, false) +
    sec("6. Savings, investments, crypto, property", "", assets, false) + sec("7. Loans", "", loans, false) + sec("8. Insurance", "", cover, false) +
    sec("9. Your comfort with risk", "six questions", `<div class="mc-qs">${risk}</div>`, false);
  if (prevOpen) $("mc-form").querySelectorAll(":scope > details").forEach((d, i) => { if (prevOpen[i] !== undefined) d.open = prevOpen[i]; });
  MC.keepOpen = true;
  $("mc-who").textContent = "Money Check · " + h.label;
}

function mcSet(el) {
  const h = MC.hh, path = el.dataset.p.split("."), type = el.dataset.type;
  let v = type === "bool" ? el.checked : el.value.trim();
  let structural = false;
  const last = path[path.length - 1];
  let obj = h;
  for (const k of path.slice(0, -1)) obj = obj[k] ?? (obj[k] = {});
  if (last === "@rel") { setRel(h, obj, v); structural = true; }
  else if (last === "@business") { h.profile.business = v ? {member_id: primaryId(h), sector: "", product: "", annual_turnover: "0", personal_guarantee: false} : undefined; structural = true; }
  else if (last === "@borrower") { obj.parties = [{member_id: v, role: "borrower"}]; }
  else if (last === "@insured") { obj.insured = v ? [v] : h.members.filter((m) => !m.external).map((m) => m.id); }
  else if (last === "@employer") { const s = h.income_sources.find((x) => x.kind === "salary"); if (v && s) { obj.employer_income_source_id = s.id; obj.end_condition = "employment_end"; } else { delete obj.employer_income_source_id; delete obj.end_condition; } }
  else {
    if (type === "int") v = v === "" ? 0 : parseInt(v, 10) || 0;
    if (type === "money") v = v.replace(/[,₹\s]/g, "");
    if (type === "pct") v = v === "" ? "0" : String(Math.max(0, Math.min(100, Number(v) || 0)) / 100);
    if (type === "answer") v = parseInt(v, 10);
    if (type === "enum" && v === "") { delete obj[last]; v = undefined; }
    if (path[0] === "profile" && path[1] === "lifestyle" && v === "") { delete obj[last]; v = undefined; }
    if (v !== undefined) obj[last] = v;
    if (type === "kind") { structural = true; obj.label = ASSET_LABEL[v] || obj.label; if (v === "crypto" && !obj.coin) obj.coin = "BTC"; if (v !== "crypto") { delete obj.coin; delete obj.units; delete obj.unit_price; } }
    if (path[0] === "members" && last === "age") { obj.is_adult = v >= 18; if (v >= 18 && obj.role === "dependant_minor") obj.role = "member"; if (v < 18 && obj.role === "member") obj.role = "dependant_minor"; structural = true; }
    if (path[0] === "assets" && (last === "units" || last === "unit_price") && obj.units && obj.unit_price) {
      obj.value = String(Math.round(Number(obj.units) * Number(obj.unit_price) * 100) / 100); structural = true; }
  }
  mcDerive(h);
  MC.edited = true;
  if (structural) mcForm();
  mcRun();
}
function mcDerive(h) {
  const life = h.profile.lifestyle || {};
  const sum = Object.values(life).reduce((a, x) => a + (Number(x) || 0), 0);
  if (Object.keys(life).length) h.discretionary_monthly = String(sum);
  // every loan carries its EMI as exactly one linked cost (one schema rule)
  for (const l of h.liabilities) {
    if (l.paid_by_business) { h.obligations = h.obligations.filter((o) => o.linked_liability_id !== l.id); continue; }
    let o = h.obligations.find((x) => x.linked_liability_id === l.id);
    if (!o) { o = {id: nid(h.obligations, "o"), linked_liability_id: l.id}; h.obligations.push(o); }
    o.category = l.kind === "home_loan" ? "housing" : "debt_service"; o.label = l.label + " EMI"; o.monthly = l.emi || "0";
    if (l.kind === "home_loan") l.secures_primary_home = true;
  }
  h.obligations = h.obligations.filter((o) => !o.linked_liability_id || h.liabilities.some((l) => l.id === o.linked_liability_id));
}
function mcAdd(t) {
  const h = MC.hh, pid = primaryId(h);
  if (t === "members") { const id = nid(h.members, "m"); h.members.push({id, name: "New member", age: 10, role: "dependant_minor", is_adult: false, shares_data: true, profile: {relation: "child"}}); setRel(h, h.members.at(-1), "child"); }
  if (t === "income_sources") h.income_sources.push({id: nid(h.income_sources, "i"), member_id: pid, kind: "salary", monthly_net: "0", variable_share: "0", provenance: "user_entered"});
  if (t === "assets") h.assets.push({id: nid(h.assets, "a"), owner_id: pid, kind: "savings", label: "Savings account", value: "0", provenance: "user_entered"});
  if (t === "obligations") h.obligations.push({id: nid(h.obligations, "o"), category: "basic_living", label: "New cost", monthly: "0"});
  if (t === "liabilities") h.liabilities.push({id: nid(h.liabilities, "l"), kind: "personal_loan", label: "Personal loan", emi: "0", outstanding: "0", parties: [{member_id: pid, role: "borrower"}], secures_primary_home: false, paid_by_business: false});
  if (t === "policies") h.policies.push({id: nid(h.policies, "p"), kind: "health", label: "Health cover", insured: h.members.filter((m) => !m.external).map((m) => m.id), sum_insured: "500000"});
}
function mcDel(t, i) {
  const h = MC.hh, gone = h[t][i];
  h[t].splice(i, 1);
  if (t === "members") {
    const id = gone.id;
    h.relationships = h.relationships.filter((r) => r.from !== id && r.to !== id);
    h.dependencies = (h.dependencies || []).filter((d) => d.provider_id !== id && d.dependant_id !== id);
    h.income_sources = h.income_sources.filter((s) => s.member_id !== id);
    h.assets.forEach((a) => { if (a.owner_id === id) a.owner_id = primaryId(h); });
    h.obligations.forEach((o) => { if (o.beneficiary_id === id) o.beneficiary_id = null; if (o.funders) o.funders = o.funders.filter((f) => f.payer_id !== id); });
    h.policies.forEach((q) => { q.insured = q.insured.filter((x) => x !== id); });
    h.policies = h.policies.filter((q) => q.insured.length);
    h.liabilities.forEach((l) => { l.parties = l.parties.filter((x) => x.member_id !== id); if (!l.parties.length) l.parties = [{member_id: primaryId(h), role: "borrower"}]; });
    if (h.profile.business && h.profile.business.member_id === id) h.profile.business.member_id = primaryId(h);
  }
  if (t === "income_sources") h.policies.forEach((q) => { if (q.employer_income_source_id === gone.id) { delete q.employer_income_source_id; delete q.end_condition; } });
}

/* --- run and results --- */
function mcRun(now) {
  clearTimeout(MC.timer);
  MC.timer = setTimeout(() => {
    const st = $("mc-status");
    if (!S.bridge) {
      const pre = !MC.edited && S.pre.money_checks && S.pre.money_checks[MC.src];
      if (pre) { MC.result = pre; mcResults(); st.textContent = "Precomputed result (engine still loading)"; st.classList.remove("err"); }
      else { st.textContent = "The engine is still loading. Results appear when it is ready."; }
      return;
    }
    try { MC.result = call("money_check", {household: MC.hh}); st.textContent = "Up to date"; st.classList.remove("err"); mcResults(); }
    catch (e) { st.textContent = "Check the form: " + (e.errors ? e.errors.map((x) => x.path + " " + (x.message || x.code)).join("; ") : e.message); st.classList.add("err"); }
  }, now ? 0 : 250);
}
const lvl = (l) => `<span class="pill lv-${esc(l)}">${l === "high" ? "Act now" : "Watch"}</span>`;
const bar = (pct, cls = "") => `<span class="hbar ${cls}"><i style="width:${Math.max(0, Math.min(100, Number(pct) || 0))}%"></i></span>`;
function mcResults() {
  const r = MC.result; if (!r) return;
  const L = r.liquidity, D = r.diversification, R = r.risk, Sv = r.savings;
  $("mc-headline").textContent = r.top_issues.length ? "Biggest issue: " + r.top_issues[0].toLowerCase() : "No urgent money pressures found";
  $("mc-sub").textContent = r.headline + ". " + r.disclaimer;
  $("mc-figs").innerHTML = [fig(BAND[R.profile], "risk profile (lower of capacity and comfort)", true),
    fig((L.months_covered ?? "∞") + " / " + L.target_months + " mo", "emergency money vs target"),
    fig(D.score + " / 100", "diversification score"), fig((Sv.rate_pct ?? "–") + "%", "of take-home pay saved (target " + Sv.target_pct + "%)")].join("");

  const press = r.pressures.length ? r.pressures.map((p) => `<li class="press">${lvl(p.level)}<div><b>${esc(p.title)}</b> <span class="metric">${esc(p.metric)}</span><p>${esc(p.detail)}</p><p class="helps"><b>What usually helps:</b> ${esc(p.what_helps)}</p></div></li>`).join("")
    : `<li class="press"><div><b>Nothing urgent.</b><p>Spending, loans and family costs look in proportion to income.</p></div></li>`;
  const classes = Object.values(D.classes).map((c) => `<tr><td>${esc(c.label)}</td><td class="n">${inr(c.value)}</td><td class="n">${esc(c.share)}%</td><td class="barcell">${bar(c.share)}</td></tr>`).join("");
  const flags = D.flags.length ? `<ul class="flags">${D.flags.map((f) => `<li>${lvl(f.level)} <b>${esc(f.title)}.</b> ${esc(f.detail)}</li>`).join("")}</ul>` : `<p class="note">No concentration warnings.</p>`;
  const cap = R.capacity_parts.map((x) => `<tr><td>${esc(x.factor)}</td><td class="n">${esc(x.points)} / ${esc(x.max)}</td><td class="barcell">${bar(100 * x.points / x.max)}</td></tr>`).join("");
  const alloc = r.allocation.rows.map((x) => `<tr><td>${esc({equity: "Equity", fixed_income: "Fixed income and cash", gold: "Gold", crypto: "Crypto"}[x.class])}</td><td class="n">${esc(x.now_pct)}%</td><td class="n">${esc(x.band_low)} to ${esc(x.band_high)}%</td>
    <td class="barcell"><span class="band"><i class="rng" style="left:${x.band_low}%;width:${x.band_high - x.band_low}%"></i><i class="now ${x.position}" style="left:${Math.min(100, x.now_pct)}%"></i></span></td><td>${x.position === "within" ? "Within" : x.position === "above" ? "Above" : "Below"}</td></tr>`).join("");
  const crypto = r.crypto ? `<div class="panel"><h2>Crypto</h2><p>${inr(r.crypto.total)} in crypto, ${esc(r.crypto.share_of_financial_pct)}% of financial assets. In a crash like 2022 it could lose about <b>${inr(r.crypto.loss_in_crash)}</b> (${esc(r.crypto.crash_assumption_pct)}% assumed).</p>
    <table><thead><tr><th>Coin</th><th class="n">Value</th><th class="n">Typical yearly swing</th></tr></thead><tbody>${r.crypto.holdings.map((x) => `<tr><td>${esc(x.label)} (${esc(x.coin)})</td><td class="n">${inr(x.value)}</td><td class="n">±${esc(x.assumed_yearly_swing_pct)}%</td></tr>`).join("")}</tbody></table><p class="note">${esc(r.crypto.note)}</p></div>` : "";
  const B = r.business;
  const biz = B ? `<div class="panel"><h2>Business</h2><dl class="kv"><dt>Product</dt><dd>${esc(B.product || B.sector || "")}</dd><dt>Turnover</dt><dd>${inr(B.annual_turnover)} a year</dd>
    ${B.volume_mt_per_year ? `<dt>Volume</dt><dd>${nf.format(B.volume_mt_per_year)} tonnes a year</dd><dt>Realisation</dt><dd>${inr(B.realisation_per_mt)} per tonne</dd>` : ""}
    ${B.net_margin_pct ? `<dt>Net margin</dt><dd>${esc(B.net_margin_pct)}%, about ${inr(B.annual_profit)} a year</dd>` : ""}<dt>Personal guarantee</dt><dd>${B.personal_guarantee ? "Yes: family assets back the business" : "No"}</dd></dl></div>` : "";
  const prot = `<table><thead><tr><th>Earner</th><th class="n">Life cover needed</th><th class="n">Has</th><th class="n">Covered</th></tr></thead><tbody>${r.protection.life.map((x) => `<tr><td>${esc(x.member)}${x.employer_cover_only ? " (employer cover only)" : ""}</td><td class="n">${inr(x.life_cover_need)}</td><td class="n">${inr(x.life_cover_has)}</td><td class="n">${x.covered_share == null ? "–" : esc(x.covered_share) + "%"}</td></tr>`).join("")}</tbody></table>
    <p>Health cover ${inr(r.protection.health_cover)} for the family; a common benchmark for a Tier ${r.protection.city_tier} city is ${inr(r.protection.health_target)}.</p>`;
  const stages = `<ul class="stages">${r.life_stages.map((x) => `<li><b>${esc(x.member)}</b>, ${x.age}: ${esc(x.stage)}${x.occupation ? ` · ${esc(x.occupation)}` : ""}<br><span class="note">${esc(x.focus)}</span></li>`).join("")}</ul>`;

  $("mc-results").innerHTML = `
    <div class="panel"><h2>Why the money doesn't stay</h2><p class="note">Income ${inr(Sv.income)} a month. Must-pay costs ${inr(Sv.essentials)}, lifestyle ${inr(Sv.lifestyle)}, left over ${inr(Sv.surplus)}.</p><ul class="pressures">${press}</ul></div>
    <div class="panel"><h2>Liquidity: ${esc(LIQ[L.level])}</h2><p>${esc(L.headline)}.</p><dl class="kv"><dt>Easy to reach now</dt><dd>${inr(L.liquid_now)}</dd><dt>Must-pay costs a month</dt><dd>${inr(L.monthly_essentials)}</dd>
      <dt>Emergency fund target</dt><dd>${inr(L.target_amount)} (${L.target_months} months)${Number(L.gap) > 0 ? `, short by ${inr(L.gap)}` : ""}</dd><dt>Shares, funds, crypto at crash prices</dt><dd>${inr(L.market_assets_at_crash_prices)}</dd><dt>Locked or slow to sell</dt><dd>${inr(L.illiquid)} (retirement, property, land)</dd></dl>
      ${L.target_reasons.length ? `<p class="note">Target is longer because of: ${esc(L.target_reasons.map((x) => x.reason).join(", "))}.</p>` : ""}</div>
    <div class="panel"><h2>Diversification: ${esc(D.score)} out of 100</h2><p>In a 1-in-20 bad year, financial assets could fall by about <b>${inr(D.financial_risk.bad_year_loss)}</b> (yearly swing ±${(D.financial_risk.volatility * 100).toFixed(1)}%).</p>
      <div class="scroll"><table><thead><tr><th>What the family owns</th><th class="n">Value</th><th class="n">Share</th><th></th></tr></thead><tbody>${classes}</tbody></table></div>${flags}
      <p class="note">Net worth ${inr(r.net_worth)} after ${inr(r.loans_outstanding)} of loans. Risk maths checked independently in Rust.</p></div>
    <div class="panel"><h2>Risk profile: ${esc(BAND[R.profile])}</h2><p>${esc(R.why)}</p><dl class="kv"><dt>What your finances can carry</dt><dd>${esc(BAND[R.capacity_band])} (${esc(R.capacity_score)} / 100)</dd>
      <dt>What you are comfortable with</dt><dd>${R.tolerance_band ? `${esc(BAND[R.tolerance_band])} (${esc(R.tolerance_score)} / 100, ${Object.keys(MC.hh.profile.risk_answers || {}).length} of 6 answered)` : "Answer section 9"}</dd></dl>
      <div class="scroll"><table>${cap}</table></div><p class="note">${esc(R.not_used)}</p></div>
    <div class="panel"><h2>Your mix against a ${esc(BAND[R.profile]).toLowerCase()} range</h2><div class="scroll"><table><thead><tr><th>Type</th><th class="n">Now</th><th class="n">Typical range</th><th></th><th></th></tr></thead><tbody>${alloc}</tbody></table></div><p class="note">${esc(r.allocation.note)}</p></div>
    ${crypto}${biz}
    <div class="panel"><h2>Protection</h2>${prot}</div>
    <div class="panel"><h2>Every age in the family</h2>${stages}</div>`;
}
function renderMoney() {
  if (!MC.hh) { const saved = store.get("wb.mc", {}); mcSources(); const first = (S.pre.personas || [])[0]; mcLoad(saved.src && (S.my[saved.src] || S.demo[saved.src] || (S.pre.personas || []).some((p) => p.id === saved.src) || saved.src === "__blank") ? saved.src : first ? first.id : S.hhId); }
  mcSources(); mcRun(true);
}
function wireMoney() {
  $("mc-start").addEventListener("change", (e) => mcLoad(e.target.value));
  const f = $("mc-form");
  f.addEventListener("change", (e) => { if (e.target.dataset.p) mcSet(e.target); });
  f.addEventListener("input", (e) => { const t = e.target; if (t.dataset.p && t.tagName === "INPUT" && t.type !== "checkbox" && t.type !== "radio" && !["units", "unit_price"].includes(t.dataset.p.split(".").pop())) { clearTimeout(MC.inputT); MC.inputT = setTimeout(() => mcSet(t), 400); } });
  f.addEventListener("click", (e) => {
    const a = e.target.closest("[data-mc-add]"), d = e.target.closest("[data-mc-del]");
    if (!a && !d) return;
    if (a) mcAdd(a.dataset.mcAdd); else mcDel(d.dataset.mcDel, +d.dataset.i);
    mcDerive(MC.hh); MC.edited = true; mcForm(); mcRun();
  });
  const saveMine = () => {
    const h = structuredClone(MC.hh);
    if (S.demo[h.id] || (S.pre.personas || []).some((p) => p.id === h.id)) { h.id = "my-" + h.id + "-" + Date.now().toString(36); h.label = h.label.replace(/ \((demo|persona)\)$/, "") + " (my copy)"; }
    h.tenant_id = "tenant-local"; h.demo = false; S.my[h.id] = h; persist(); MC.hh = structuredClone(h); MC.src = h.id; fillHHSelect(); mcSources(); return h.id;
  };
  $("mc-save").addEventListener("click", () => { saveMine(); $("mc-status").textContent = "Saved in this browser as one of your households"; });
  $("mc-survival").addEventListener("click", () => { const id = saveMine(); S.hhId = id; S.matrixKey = ""; fillHHSelect(); location.hash = "test"; refresh(true); });
}

/* ---------------- feedback (nothing leaves the browser until the person sends it) ---------------- */
function fbText() {
  const f = $("fb-form"), v = (n) => (f.elements[n] ? f.elements[n].value.trim() : "");
  const tried = [...f.querySelectorAll("input[name=tried]:checked")].map((x) => x.value);
  const rate = (n) => { const x = f.querySelector(`input[name=${n}]:checked`); return x ? x.value + "/5" : "not rated"; };
  const env = ($("versions").textContent.match(/Environment: \w+/) || [""])[0];
  return [`Wealth Buddy prototype feedback`, `From: ${v("name") || "(name not given)"}, ${v("role")}`,
    `Tried: ${tried.join(", ") || "not said"}`, `Easy to use: ${rate("ease")} | Useful: ${rate("useful")} | Trust in numbers: ${rate("trust")}`, "",
    `What went well:\n${v("well") || "-"}`, "", `What didn't go well:\n${v("not_well") || "-"}`, "", `Improve first:\n${v("improve") || "-"}`, "",
    `Pay or invest?\n${v("invest") || "-"}`, "", `(${env}; ${location.href.split("#")[0]})`].join("\n");
}
function fbUpdate() {
  const t = fbText();
  $("fb-preview").textContent = t;
  $("fb-wa").href = "https://wa.me/?text=" + encodeURIComponent(t);
  $("fb-mail").href = "mailto:?subject=" + encodeURIComponent("Wealth Buddy prototype feedback") + "&body=" + encodeURIComponent(t);
  const f = $("fb-form"), d = {};
  for (const el of f.elements) if (el.name) { if (el.type === "checkbox") { (d[el.name] = d[el.name] || []); if (el.checked) d[el.name].push(el.value); } else if (el.type === "radio") { if (el.checked) d[el.name] = el.value; } else d[el.name] = el.value; }
  store.set("wb.fb", d);
}
function wireFeedback() {
  const f = $("fb-form");
  f.querySelectorAll(".rate").forEach((r) => { r.innerHTML = [1, 2, 3, 4, 5].map((n) => `<label><input type="radio" name="${r.dataset.name}" value="${n}"><span>${n}</span></label>`).join(""); });
  const d = store.get("wb.fb", {});
  for (const el of f.elements) if (el.name && d[el.name] != null) { if (el.type === "checkbox") el.checked = d[el.name].includes(el.value); else if (el.type === "radio") el.checked = d[el.name] === el.value; else el.value = d[el.name]; }
  f.addEventListener("input", fbUpdate); f.addEventListener("change", fbUpdate);
  $("fb-copy").addEventListener("click", async () => { try { await navigator.clipboard.writeText(fbText()); $("fb-status").textContent = "Copied. Paste it into the chat."; } catch { $("fb-status").textContent = "Copy is blocked here: select the preview text and copy it."; f.querySelector("details").open = true; } });
  $("fb-dl").addEventListener("click", () => { const a = document.createElement("a"); a.href = URL.createObjectURL(new Blob([fbText()], {type: "text/plain"})); a.download = "wealth-buddy-feedback.txt"; document.body.append(a); a.click(); a.remove(); $("fb-status").textContent = "Downloaded"; });
  fbUpdate();
}

/* ---------------- views and events ---------------- */
function show(view) {
  S.view = ["test", "money", "household", "tools", "about", "feedback"].includes(view) ? view : "test";
  document.querySelectorAll(".view").forEach((v) => { v.hidden = v.id !== "view-" + S.view; });
  document.querySelectorAll(".top nav a").forEach((a) => { if (a.dataset.view === S.view) a.setAttribute("aria-current", "page"); else a.removeAttribute("aria-current"); });
  if (S.view === "household") renderHousehold();
  if (S.view === "tools") renderTools();
  if (S.view === "money") renderMoney();
  if (S.view === "feedback") fbUpdate();
  if (S.view === "about") renderAbout();
  if (S.view === "test") render();
}
function wire() {
  wireMoney();
  wireFeedback();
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
  (S.pre.personas || []).forEach((h) => { S.demo[h.id] = h; });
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
