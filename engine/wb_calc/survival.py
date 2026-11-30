"""resilience.family_survival: the Family Crisis Survival Test (Milestone 1).

Answers Rachit's Milestone 1 question for one household, one scenario (or a
compound) and one severity case: can the whole family get through the crisis
without sacrificing essential healthcare, education, housing and long-term
security? Definitions follow blueprint section 5.8 (proposed; D-15 open).
"""
from __future__ import annotations

import hashlib
import json
from decimal import Decimal

from . import ENGINE_VERSION
from .compiler import A, assumptions, compile_plan, packs, scenario_meta
from .model import Household, completeness, parse_household
from .money import ONE, ZERO, D, money, with_precision
from .simulator import GUARD_TEXT, simulate

VERDICT_TEXT = {
    "survives": "Survives: every protected essential is funded in every month and no long-term guard is breached.",
    "survives_with_sacrifices": "Survives with sacrifices: all essentials are funded, but at least one long-term security guard is breached.",
    "does_not_survive": "Does not survive: at least one protected essential goes unfunded.",
    "incomplete": "Incomplete: an adult has not shared data the test needs. The engine does not guess.",
}
DISCLAIMER = ("Demo data only. This is a stress test, not a prediction, and not financial advice. "
              "Parameters are provisional assumptions awaiting review.")
DICGC_LIMIT = Decimal("500000")


def canonical(obj) -> str:
    return json.dumps(obj, sort_keys=True, separators=(",", ":"), ensure_ascii=False)


def _sha(obj) -> str:
    return hashlib.sha256(canonical(obj).encode("utf-8")).hexdigest()


def versions() -> dict:
    return {"engine_version": ENGINE_VERSION, "assumption_set": assumptions()["id"],
            "assumption_set_hash": _sha(assumptions())[:16], "scenario_pack": packs()["id"],
            "scenario_pack_hash": _sha(packs())[:16]}


# ---------------------------------------------------------------------------
# Snapshot metrics (blueprint 5.3 formulas 1-5, 10)
# ---------------------------------------------------------------------------

@with_precision
def snapshot(hh: Household) -> dict:
    tiers = A("asset_tiers")
    e_ess = o_debt = p_prem = ZERO
    for o in hh.obligations:
        monthly = o.monthly + sum((x["amount"] for x in o.annual), ZERO) / 12
        ext = sum((f.share for f in o.funders if hh.member(f.payer_id).external), ZERO)
        monthly = monthly * (ONE - ext)
        if o.category in ("healthcare_premium", "term_life_premium"):
            p_prem += monthly
        elif o.linked_liability_id or o.category == "debt_service":
            o_debt += monthly
        else:
            e_ess += monthly
    cut = D(A("discretionary_cut"))
    n = e_ess + o_debt + p_prem + hh.discretionary_monthly * (ONE - cut)

    by_tier = {"T0": ZERO, "T1": ZERO, "T2": ZERO, "T3": ZERO, "T4": ZERO, "COND": ZERO, "education": ZERO}
    l_core = t3_normal = t3_crash = ZERO
    bank_exposure: dict[tuple, Decimal] = {}
    for a in hh.assets:
        if hh.member(a.owner_id) and hh.member(a.owner_id).external:
            continue
        spec = tiers[a.kind]
        tier = spec["tier"]
        if a.kind in ("savings", "current", "fd") and a.bank:
            key = (a.owner_id, a.bank)
            bank_exposure[key] = bank_exposure.get(key, ZERO) + a.value
        if a.earmark == "education":
            by_tier["education"] += a.value
            continue
        if a.earmark == "retirement" and tier not in ("COND",):
            by_tier["T4"] += a.value
            continue
        by_tier[tier] += a.value
        if tier in ("T0", "T1", "T2"):
            l_core += a.value * (ONE - D(spec["normal"]))
        elif tier == "T3":
            t3_normal += a.value * (ONE - D(spec["normal"]))
            t3_crash += a.value * (ONE - D(spec["crash"]))

    income = sum((s.monthly_net for s in hh.income_sources if not hh.member(s.member_id).external), ZERO)
    earners = hh.earners
    primary = earners[0] if earners else None
    residual = income - (hh.income_of(primary.id) if primary else ZERO)
    burn = n - residual

    def runway(liq):
        if burn <= ZERO:
            return None
        return liq / burn

    # EF multiplier (formula 5, v1.2 recalibration, D-10)
    ef = A("ef_multiplier")
    adj = []
    top_share = (hh.income_of(primary.id) / income) if (primary and income > ZERO) else ONE
    if len(earners) <= 1 or top_share >= D(A("single_income_threshold")):
        adj.append(("single or dominant income", ef["single_income"]))
    if any(s.kind in ("business", "gig") or s.variable_share >= Decimal("0.3") for s in hh.income_sources
           if not hh.member(s.member_id).external):
        adj.append(("variable income, self-employed or founder", ef["variable_or_founder"]))
    dependants = [m for m in hh.internal_members if hh.income_of(m.id) == ZERO]
    if len(dependants) >= ef["substantial_dependants_count"] or any(m.lifelong_dependency for m in hh.internal_members):
        adj.append(("substantial dependants or caregiving", ef["substantial_dependants"]))
    secs = [s.sector for s in hh.income_sources if s.kind == "salary" and s.sector]
    if len(earners) >= 2 and len(secs) >= 2 and len(set(secs)) == 1:
        adj.append(("both earners in one sector", ef["sector_concentration"]))
    if any(m.chronic_illness for m in hh.internal_members):
        adj.append(("chronic illness in the family", ef["chronic_illness"]))
    m_val = max(ef["min"], min(ef["max"], ef["base"] + sum(a for _, a in adj)))
    ef_target = (e_ess + o_debt + p_prem) * m_val

    dicgc = [{"member": hh.member(k[0]).name, "bank": k[1], "deposits": money(v),
              "above_limit": money(v - DICGC_LIMIT)} for k, v in bank_exposure.items() if v > DICGC_LIMIT]

    return {
        "E_ess": money(e_ess), "O": money(o_debt), "P": money(p_prem),
        "E_disc": money(hh.discretionary_monthly), "crisis_need_N": money(n),
        "household_income": money(income),
        "liquidity_by_tier": {k: money(v) for k, v in by_tier.items()},
        "L_core": money(l_core),
        "static_runway_primary_job_loss": {
            "residual_income": money(residual), "monthly_burn": money(burn),
            "core_months": None if runway(l_core) is None else str(runway(l_core).quantize(Decimal("0.1"))),
            "extended_months_crash": None if runway(l_core) is None else str(runway(l_core + t3_crash).quantize(Decimal("0.1"))),
            "self_sustaining": burn <= ZERO,
        },
        "ef_target": {"M": m_val, "adjustments": [{"reason": r, "months": a} for r, a in adj],
                      "amount": money(ef_target),
                      "coverage_months": None if (e_ess + o_debt + p_prem) == ZERO
                      else str((l_core / (e_ess + o_debt + p_prem)).quantize(Decimal("0.01"))),
                      "label": "A (D-10 provisional)"},
        "dsr": None if income == ZERO else str((o_debt / income).quantize(Decimal("0.0001"))),
        "dicgc_exposure": dicgc,
        "formulas": "Blueprint 5.3: N = E_ess + O + P + E_disc x (1 - c); L_core = sum over T0-T2 of L x (1 - h); "
                    "R_static = L_core / (N - I_residual); EF = M x (E_ess + O + P).",
    }


@with_precision
def static_runway(l_core, crisis_need, residual_income, extra_inflow="0") -> Decimal | None:
    """Formula 3. Returns None when self-sustaining (N <= I_residual)."""
    burn = D(crisis_need) - D(residual_income)
    if burn <= ZERO:
        return None
    return (D(l_core) + D(extra_inflow)) / burn


@with_precision
def l_core(assets: list[tuple[str, str]]) -> Decimal:
    """Formula 2 with normal haircuts, for [(kind, value)] pairs."""
    tiers = A("asset_tiers")
    total = ZERO
    for kind, value in assets:
        spec = tiers[kind]
        if spec["tier"] in ("T0", "T1", "T2"):
            total += D(value) * (ONE - D(spec["normal"]))
    return total


# ---------------------------------------------------------------------------
# The survival test
# ---------------------------------------------------------------------------

def _liquid_net(plan, balances, t) -> tuple[Decimal, Decimal]:
    """(T0-T2 net, T3 net) at month t's haircuts, excluding guard pools."""
    core = ext = ZERO
    for p in plan["pools"]:
        if p["guard"]:
            continue
        v = balances[p["id"]] * (ONE - D(p["haircut"][t - 1]))
        if p["tier"] in ("T0", "T1", "T2"):
            core += v
        elif p["tier"] == "T3":
            ext += v
    return core, ext


@with_precision
def _additional_capital(plan: dict, step=Decimal("1000")) -> Decimal:
    """Smallest extra opening cash (to the nearest Rs 1,000 above) that turns the
    verdict into Survives. Found by bisection; cash is never haircut, so the
    verdict is monotone in it (property-tested)."""
    hi = sum((D(o["amount"]) for m in plan["months"] for o in m["outflows"]), ZERO)
    hi = (hi / step).to_integral_value(rounding="ROUND_CEILING") * step + step

    def ok(x):
        p2 = dict(plan)
        p2["pools"] = [dict(p) for p in plan["pools"]]
        p2["pools"][0]["value"] = str(D(plan["pools"][0]["value"]) + x)
        return simulate(p2)["verdict"] == "survives"

    if not ok(hi):
        return hi
    lo_k, hi_k = 0, int(hi / step)
    while lo_k < hi_k:
        mid = (lo_k + hi_k) // 2
        if ok(step * mid):
            hi_k = mid
        else:
            lo_k = mid + 1
    return step * hi_k


@with_precision
def family_survival(household: dict, scenarios: list[dict], horizon_months: int = 24,
                    include_margin: bool = True, include_timeline: bool = True) -> dict:
    hh, warnings = parse_household(household)
    request = {"scenarios": [{"template": s["template"], "case": s["case"], "start": int(s.get("start", 1))}
                             for s in scenarios], "horizon_months": int(horizon_months)}
    v = versions()
    input_hash = _sha({"household": household, "request": request, "versions": v})
    comp, missing = completeness(hh)
    meta = [dict(scenario_meta(s["template"]), template=s["template"], case=s["case"], start=s["start"])
            for s in request["scenarios"]]
    base = {"calc_run_id": "run_" + input_hash[:24], "input_hash": input_hash, **v,
            "household_id": hh.id, "household_label": hh.label, "as_of": hh.as_of,
            "horizon_months": request["horizon_months"], "scenarios": meta,
            "data_completeness": str(comp), "missing": missing, "demo": hh.demo,
            "disclaimer_code": "STRESS_TEST_NOT_PREDICTION", "disclaimer": DISCLAIMER,
            "labels": {"verdict": "Stress test, not a prediction", "amounts": "Computed by the engine [C]",
                       "parameters": "Provisional assumptions [A]; see assumption set and scenario pack"}}
    if missing:
        return dict(base, verdict="incomplete", verdict_text=VERDICT_TEXT["incomplete"], warnings=warnings)

    plan = compile_plan(hh, request["scenarios"], request["horizon_months"])
    sim = simulate(plan)
    snap = snapshot(hh)
    n_need = D(snap["crisis_need_N"])

    # timeline and derived outputs
    tier_of = {p["id"]: p["tier"] for p in plan["pools"]}
    guard_of = {p["id"]: p["guard"] for p in plan["pools"]}
    timeline, essentials = [], []
    min_cash = None
    reserve_exhausted = None
    forced_gross = forced_cost = ZERO
    unfunded_liab: dict[str, dict] = {}
    start_core, _ = _liquid_net(plan, {p["id"]: D(p["value"]) for p in plan["pools"]}, 1)
    min_core_month = None
    headroom = None
    for pm, sm in zip(plan["months"], sim["months"]):
        t = pm["t"]
        income = sum((D(c["amount"]) for c in pm["cash_in"] if c["kind"] == "income"), ZERO)
        inflows = sum((D(c["amount"]) for c in pm["cash_in"] if c["kind"] != "income"
                       and c["id"] not in sm["skipped_inflows"]), ZERO)
        drawn = {}
        for d in sm["draws"]:
            key = guard_of[d["pool"]] and ("EPF (G1)" if guard_of[d["pool"]] == "G1" else "Education corpus (G5)") \
                or tier_of[d["pool"]]
            drawn[key] = drawn.get(key, ZERO) + d["gross"]
            if tier_of[d["pool"]] == "T3":
                forced_gross += d["gross"]
                forced_cost += d["haircut_cost"]
        core, ext = _liquid_net(plan, sm["balances"], t)
        if min_cash is None or core < min_cash[0]:
            min_cash = (core, pm["label"])
            min_core_month = t
        if reserve_exhausted is None and core <= Decimal("1"):
            reserve_exhausted = pm["label"]
        if n_need > ZERO:
            h = (core + ext) / n_need
            headroom = h if headroom is None or h < headroom else headroom
        cats: dict[str, dict] = {}
        due_total = unf_total = ZERO
        for o_plan, row in zip(pm["outflows"], sm["outflows"]):
            due_total += row["due"] if not row["skipped"] else ZERO
            unf_total += row["unfunded"]
            if row["class"] == 1:
                c = cats.setdefault(row["category"], {"due": ZERO, "unfunded": ZERO})
                c["due"] += row["due"]
                c["unfunded"] += row["unfunded"]
            elif row["class"] == 3 and row["unfunded"] > ZERO:
                u = unfunded_liab.setdefault(row["id"], {"id": row["id"], "label": o_plan["label"],
                                                         "first_month": pm["label"], "total": ZERO})
                u["total"] += row["unfunded"]
        essentials.append({"t": t, "label": pm["label"], "categories": {
            k: {"due": money(c["due"]), "funded": money(c["due"] - c["unfunded"]),
                "status": "funded" if c["unfunded"] == ZERO else "unfunded"} for k, c in cats.items()}})
        if include_timeline:
            timeline.append({"t": t, "label": pm["label"], "income": money(income), "inflows": money(inflows),
                             "outflows_due": money(due_total), "unfunded": money(unf_total),
                             "drawn": {k: money(v) for k, v in drawn.items()},
                             "liquid_core_net": money(core), "liquid_t3_net": money(ext),
                             "guard_pools": money(sum((sm["balances"][p["id"]] for p in plan["pools"] if p["guard"]), ZERO))})

    recovery = None
    if min_core_month is not None and min_cash[0] < start_core:
        for pm, sm in zip(plan["months"], sim["months"]):
            if pm["t"] > min_core_month:
                core, _ = _liquid_net(plan, sm["balances"], pm["t"])
                if core >= start_core:
                    recovery = pm["label"]
                    break

    goals_at_risk = []
    g5 = next((g for g in sim["guards"] if g["guard"] == "G5"), None)
    if g5:
        for g in hh.goals:
            if g.corpus_asset_id:
                goals_at_risk.append({"goal_id": g.id, "label": g.label, "off_path_from":
                                      plan["months"][g5["month"] - 1]["label"]})
    for g in hh.goals:
        if g.corpus_asset_id is None and g.kind == "education":
            goals_at_risk.append({"goal_id": g.id, "label": g.label, "off_path_from": None,
                                  "note": "No corpus earmarked for this goal"})

    extra = ZERO
    if include_margin and sim["verdict"] != "survives":
        extra = _additional_capital(plan)

    fb = sim["first_break"]
    result = dict(base,
        verdict=sim["verdict"], verdict_text=VERDICT_TEXT[sim["verdict"]],
        first_break=None if not fb else {
            "month": fb["label"], "month_index": fb["month"], "essential": fb["category"],
            "item": fb["outflow_label"], "members_affected": [hh.member(m).name for m in fb["members"] if hh.member(m)],
            "shortfall": money(fb["shortfall"])},
        guard_breaches=[{"guard": g["guard"], "text": GUARD_TEXT[g["guard"]],
                         "month": plan["months"][g["month"] - 1]["label"], "month_index": g["month"],
                         "amount": money(g["amount"]), "total_over_horizon": money(g["total"])}
                        for g in sim["guards"]],
        margin={"months_of_headroom": None if headroom is None else str(headroom.quantize(Decimal("0.1"))),
                "additional_capital_required": money(extra),
                "additional_capital_label": "estimate: extra opening cash that turns the verdict into Survives (to the next Rs 1,000)"},
        reserve_exhaustion=reserve_exhausted,
        minimum_cash={"amount": money(min_cash[0]), "month": min_cash[1]} if min_cash else None,
        forced_sale_exposure={"gross_sold": money(forced_gross), "haircut_cost": money(forced_cost), "tiers": ["T3"] if forced_gross else []},
        unfunded_liabilities=[dict(u, total=money(u["total"])) for u in unfunded_liab.values()],
        goals_at_risk=goals_at_risk,
        recovery_path={"reserve_rebuilt_by": recovery,
                       "note": "Month the core reserve (T0-T2) returns to its starting level within the horizon; null if not within the horizon. Assets earn nothing in the pilot."},
        lapsed_policies={k: plan["months"][v - 1]["label"] for k, v in sim["lapsed_policies"].items()},
        essentials_status=essentials,
        timeline=timeline,
        assets_locked=plan["locked_assets"],
        medical_events=plan["medical_events"],
        snapshot=snap,
        warnings=warnings + [{"path": "scenario", "code": "note", "message": n} for n in plan["notes"]],
    )
    return result


def run_json(household: dict, scenarios: list[dict], horizon_months: int = 24) -> str:
    """Canonical JSON of a run: replaying the same input gives byte-identical output (M1-09)."""
    return canonical(family_survival(household, scenarios, horizon_months))


@with_precision
def survival_matrix(household: dict, horizon_months: int = 24, include_margin: bool = False) -> dict:
    """Every scenario x case (M1-01). Margins are skipped by default for speed."""
    p = packs()
    rows = []
    for tmpl in p["order"]:
        row = {"template": tmpl, "label": scenario_meta(tmpl)["label"], "kind": scenario_meta(tmpl)["kind"],
               "hypothetical": scenario_meta(tmpl).get("hypothetical", False), "cases": {}}
        for case in p["cases"]:
            r = family_survival(household, [{"template": tmpl, "case": case, "start": 1}], horizon_months,
                                include_margin=include_margin, include_timeline=False)
            row["cases"][case] = {"verdict": r["verdict"], "calc_run_id": r["calc_run_id"],
                                  "first_break": r.get("first_break"),
                                  "guards": [g["guard"] for g in r.get("guard_breaches", [])],
                                  "additional_capital_required": r.get("margin", {}).get("additional_capital_required")}
        rows.append(row)
    return {"household_id": household.get("id"), "horizon_months": horizon_months, "cases": p["cases"],
            "case_note": p["case_note"], "rows": rows, **versions()}


def list_scenarios() -> list[dict]:
    p = packs()
    return [dict(scenario_meta(t), template=t) for t in p["order"]]
