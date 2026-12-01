"""Scenario compiler: household + scenario parameter packs -> monthly plan.

The plan is a plain-data contract (docs/ENGINE.md, "Monthly plan"). The
simulator (simulator.py) and the independent Rust verifier (verify-rs) both run
the same plan, which is how Milestone 1 criterion M1-12 is checked.

Composition rule for overlapping shocks (blueprint 5.5): the more severe value
wins (lowest income factor, highest haircut, highest inflation); lumps add.
"""
from __future__ import annotations

import json
from dataclasses import dataclass, field
from decimal import Decimal
from importlib import resources
from typing import Any

from .model import DEFAULT_PROTECTED, Household
from .money import ONE, ZERO, D, money, with_precision

TARGET_WORDS = {
    "primary_earner": "the main earner", "second_earner": "a second earner", "all_earners": "any earner",
    "sector_peers": "another earner in the main earner's sector", "tech_primary": "an earner in a tech or AI-exposed sector",
    "tech_others": "a second earner in a tech sector", "salaried": "a salaried earner",
    "business_or_gig": "a self-employed or gig earner", "rental": "rental income", "investment_income": "investment income",
    "gig": "a gig earner", "business_owners": "a business owner", "caregiver": "a second earner to act as caregiver",
    "maternity_parent": "a second earner taking parental leave", "youngest_child": "a child",
    "eldest_member": "an older family member", "medical_patient": "a patient"}


def _no_target(target: str, what: str) -> str:
    return f"This household has no {TARGET_WORDS.get(target, target)}, so the part of the scenario about {what} does not apply."


TECH_SECTORS = {"it_services", "software", "tech", "ai", "startup", "saas"}
CLASS_ESSENTIAL, CLASS_TERM_PREMIUM, CLASS_OTHER_DEBT, CLASS_DISCRETIONARY = 1, 2, 3, 4


def _load(name: str) -> dict:
    return json.loads(resources.files("wb_calc").joinpath("data", name).read_text(encoding="utf-8"))


_ASSUMPTIONS: dict | None = None
_PACKS: dict | None = None


def assumptions() -> dict:
    global _ASSUMPTIONS
    if _ASSUMPTIONS is None:
        _ASSUMPTIONS = _load("assumptions.json")
    return _ASSUMPTIONS


def packs() -> dict:
    global _PACKS
    if _PACKS is None:
        _PACKS = _load("scenarios.json")
    return _PACKS


def A(key: str) -> Any:
    return assumptions()["entries"][key]["value"]


def month_label(as_of: str, t: int) -> str:
    y, m = int(as_of[:4]), int(as_of[5:7])
    idx = y * 12 + (m - 1) + t
    return f"{idx // 12:04d}-{idx % 12 + 1:02d}"


def calendar_month(as_of: str, t: int) -> int:
    return int(month_label(as_of, t)[5:7])


# ---------------------------------------------------------------------------
# Scenario resolution
# ---------------------------------------------------------------------------

class ScenarioError(ValueError):
    pass


def resolve_primitives(template: str, case: str, start: int = 1) -> list[dict]:
    """Expand a template or compound + case into primitive shocks, shifted so
    the scenario begins in month `start`."""
    p = packs()
    if case not in p["cases"]:
        raise ScenarioError(f"unknown case {case!r}; use one of {p['cases']}")
    out: list[dict] = []
    if template in p["templates"]:
        prims = [dict(x) for x in p["templates"][template]["cases"][case]]
        out.extend(prims)
    elif template in p["compounds"]:
        comp = p["compounds"][template]
        for part in comp["compose"]:
            out.extend(resolve_primitives(part["template"], case, part.get("at", 1)))
        out.extend(dict(x) for x in comp.get("extra", {}).get(case, []))
    else:
        raise ScenarioError(f"unknown scenario {template!r}")
    shift = start - 1
    if shift:
        for x in out:
            for k in ("start", "month"):
                if k in x and x[k] is not None:
                    x[k] = x[k] + shift
    return out


def scenario_meta(template: str) -> dict:
    p = packs()
    meta = p["templates"].get(template) or p["compounds"].get(template)
    if meta is None:
        raise ScenarioError(f"unknown scenario {template!r}")
    return {k: meta.get(k) for k in ("label", "kind", "mvp_form", "evidence", "summary", "hypothetical")}


# ---------------------------------------------------------------------------
# Target resolution (who a shock hits)
# ---------------------------------------------------------------------------

def _sector(hh: Household, mid: str) -> str | None:
    s = [x for x in hh.income_sources if x.member_id == mid]
    return s[0].sector if s else None


def resolve_target(hh: Household, target: str | None) -> list[str]:
    if target is None:
        return []
    earners = [m.id for m in hh.earners]
    internal = hh.internal_members
    if target.startswith("member:"):
        mid = target.split(":", 1)[1]
        return [mid] if hh.member(mid) else []
    if target == "primary_earner":
        return earners[:1]
    if target == "second_earner":
        return earners[1:2]
    if target == "all_earners":
        return earners
    if target == "sector_peers":
        if not earners:
            return []
        sec = _sector(hh, earners[0])
        return [m for m in earners[1:] if sec and _sector(hh, m) == sec]
    if target == "tech_primary":
        tech = [m for m in earners if _sector(hh, m) in TECH_SECTORS]
        return tech[:1]
    if target == "tech_others":
        tech = [m for m in earners if _sector(hh, m) in TECH_SECTORS]
        return tech[1:]
    if target in ("salaried", "business_or_gig", "rental", "investment_income", "gig", "business_owners"):
        kinds = {"salaried": {"salary"}, "business_or_gig": {"business", "gig"}, "rental": {"rental"},
                 "investment_income": {"investment_income"}, "gig": {"gig"},
                 "business_owners": {"business"}}[target]
        ids = []
        for s in hh.income_sources:
            if s.kind in kinds and s.member_id not in ids and not hh.member(s.member_id).external:
                ids.append(s.member_id)
        return ids
    if target == "medical_patient":
        chronic = [m.id for m in internal if m.chronic_illness]
        return chronic[:1] or earners[:1] or [internal[0].id]
    if target == "caregiver":
        # the second earner looks after the patient; with one earner, nobody loses pay
        return earners[1:2]
    if target == "maternity_parent":
        return earners[1:2]
    if target == "eldest_member":
        return [max(internal, key=lambda m: m.age).id] if internal else []
    if target == "youngest_child":
        kids = [m for m in internal if not m.is_adult]
        return [min(kids, key=lambda m: m.age).id] if kids else []
    raise ScenarioError(f"unknown target {target!r}")


# ---------------------------------------------------------------------------
# Plan building
# ---------------------------------------------------------------------------

@dataclass
class Pool:
    id: str
    label: str
    tier: str
    kind: str
    value: Decimal
    guard: str | None
    classes: list[int]
    haircut: list[Decimal]
    blocked: list[int] = field(default_factory=list)
    available_from: int = 1
    owner_id: str | None = None

    def to_json(self) -> dict:
        return {"id": self.id, "label": self.label, "tier": self.tier, "kind": self.kind,
                "value": str(self.value), "guard": self.guard, "classes": self.classes,
                "haircut": [str(h) for h in self.haircut], "blocked": self.blocked,
                "available_from": self.available_from, "owner_id": self.owner_id}


INCOME_SHOCK_KINDS = {"salary", "business", "gig", "other"}


@with_precision
def compile_plan(hh: Household, scenarios: list[dict], horizon: int) -> dict:
    """Build the monthly plan. `scenarios` = [{"template", "case", "start"}]."""
    if not 1 <= horizon <= 36:
        raise ScenarioError("horizon_months must be between 1 and 36")
    H = horizon
    prims: list[dict] = []
    for sc in scenarios:
        prims.extend(resolve_primitives(sc["template"], sc["case"], int(sc.get("start", 1))))
    notes: list[str] = []
    scenario_start = min((int(sc.get("start", 1)) for sc in scenarios), default=1)

    months = range(1, H + 1)
    tiers = A("asset_tiers")

    # ---- income factors per source per month (min wins) -------------------
    factor = {s.id: [ONE] * (H + 2) for s in hh.income_sources}
    employment_end: dict[str, int] = {}
    unemployed_from: dict[str, int] = {}
    deaths: dict[str, dict] = {}

    for pr in prims:
        if pr["type"] == "death":
            for mid in resolve_target(hh, pr["target"]):
                if mid not in deaths or pr["month"] < deaths[mid]["month"]:
                    deaths[mid] = pr

    for pr in prims:
        if pr["type"] != "income":
            continue
        targets = resolve_target(hh, pr["target"])
        if not targets:
            notes.append(_no_target(pr["target"], "lost or reduced income"))
            continue
        kinds = INCOME_SHOCK_KINDS
        if pr["target"] in ("salaried",):
            kinds = {"salary"}
        elif pr["target"] in ("business_or_gig",):
            kinds = {"business", "gig"}
        elif pr["target"] in ("business_owners",):
            kinds = {"business"}
        elif pr["target"] in ("gig",):
            kinds = {"gig"}
        elif pr["target"] == "rental":
            kinds = {"rental"}
        elif pr["target"] == "investment_income":
            kinds = {"investment_income"}
        start, n = int(pr["start"]), pr.get("months")
        end = H if n is None else start + int(n) - 1
        f = D(pr["factor"])
        vf = D(pr["variable_factor"]) if pr.get("variable_factor") is not None else None
        rf = D(pr["reentry_factor"]) if pr.get("reentry_factor") is not None else None
        for s in hh.income_sources:
            if s.member_id not in targets or s.kind not in kinds:
                continue
            eff = f if vf is None else (ONE - s.variable_share) * f + s.variable_share * vf
            for t in months:
                if start <= t <= end:
                    factor[s.id][t] = min(factor[s.id][t], eff)
                elif t > end and rf is not None:
                    factor[s.id][t] = min(factor[s.id][t], rf)
            if pr.get("ends_employment") and s.kind == "salary" and int(n or 1) > 0 and f == ZERO:
                employment_end[s.id] = min(employment_end.get(s.id, 10**6), start)
                unemployed_from[s.member_id] = min(unemployed_from.get(s.member_id, 10**6), start)

    for mid, pr in deaths.items():
        for s in hh.income_sources:
            if s.member_id == mid:
                for t in months:
                    if t >= pr["month"]:
                        factor[s.id][t] = ZERO
                if s.kind == "salary":
                    employment_end.setdefault(s.id, pr["month"])

    def policy_ended_by(pol, t: int) -> bool:
        if pol.employer_income_source_id and pol.employer_income_source_id in employment_end:
            return employment_end[pol.employer_income_source_id] <= t
        return False

    # ---- market regime and friction -------------------------------------
    crash = {t: {} for t in months}           # t -> {"equity","tech_equity","debt_credit"}
    blocked_tiers: dict[str, set[int]] = {"T1": set(), "T2": set(), "T3": set()}
    for pr in prims:
        if pr["type"] == "market":
            s, n = int(pr["start"]), pr.get("months")
            end = H if n is None else s + int(n) - 1
            for t in months:
                if s <= t <= end:
                    for k in ("equity", "tech_equity", "debt_credit"):
                        if pr.get(k) is not None:
                            crash[t][k] = max(crash[t].get(k, ZERO), D(pr[k]))
        elif pr["type"] == "friction":
            s, n = int(pr["start"]), int(pr["months"])
            for tier in pr["tiers"]:
                blocked_tiers.setdefault(tier, set()).update(range(s, s + n))

    def haircuts_for(asset) -> list[Decimal]:
        spec = tiers[asset.kind]
        normal, crash_default = D(spec["normal"]), D(spec["crash"])
        out = []
        for t in months:
            c = crash[t]
            if not c:
                out.append(normal)
                continue
            if asset.kind == "crypto":
                out.append(max(normal, D(spec["crash"]), c.get("equity", ZERO)))
            elif spec["tier"] == "T3":
                key = "tech_equity" if asset.theme == "tech" and "tech_equity" in c else "equity"
                h = c.get(key, crash_default)
                if asset.kind == "hybrid_fund":
                    h = h * Decimal("0.6")       # [A] hybrid funds carry ~60% equity
                out.append(max(normal, h))
            elif asset.kind == "debt_fund":
                out.append(max(crash_default, c.get("debt_credit", ZERO)))
            else:
                out.append(crash_default)
        return [min(h, Decimal("0.95")) for h in out]

    # ---- pools ---------------------------------------------------------------
    pools: list[Pool] = [Pool("household_cash", "Cash surplus kept during the crisis", "T0", "savings",
                              ZERO, None, [1, 2, 3, 4], [ZERO] * H)]
    locked: list[dict] = []
    edu_pools, ret_pools = [], []
    by_tier = {"T0": [], "T1": [], "T2": [], "T3": []}
    for a in hh.assets:
        spec = tiers[a.kind]
        tier = spec["tier"]
        owner = hh.member(a.owner_id)
        if owner and owner.external:
            continue
        if a.earmark == "education" and tier in by_tier:
            edu_pools.append(Pool(a.id, a.label, tier, a.kind, a.value, "G5", [1, 2], haircuts_for(a),
                                  sorted(blocked_tiers.get(tier, set())), 1, a.owner_id))
            continue
        if tier == "COND":
            ret_pools.append(a)
            continue
        if tier == "T4" or a.earmark == "retirement":
            locked.append({"id": a.id, "label": a.label, "kind": a.kind, "value": money(a.value),
                           "reason": "T4 or retirement-earmarked: shown, never counted (G1/G4)"})
            continue
        classes = [1, 2, 3, 4] if tier in ("T0", "T1", "T2") else [1, 2, 3]
        by_tier[tier].append(Pool(a.id, a.label, tier, a.kind, a.value, None, classes, haircuts_for(a),
                                  sorted(blocked_tiers.get(tier, set())), 1, a.owner_id))
    for tier in ("T0", "T1", "T2", "T3"):
        pools.extend(by_tier[tier])
    pools.extend(edu_pools)

    rule = A("epf_unemployment_rule")
    cash_in: dict[int, list[dict]] = {t: [] for t in months}
    for a in ret_pools:
        if a.owner_id in deaths:
            d = deaths[a.owner_id]
            t = int(d["month"]) + int(d["claim_delay_months"])
            if t <= H:
                cash_in[t].append({"id": f"{a.id}:nominee", "kind": "conditional",
                                   "label": f"{a.label} paid to nominee", "amount": str(a.value),
                                   "requires_policy": None})
            continue
        if a.owner_id in unemployed_from:
            avail = unemployed_from[a.owner_id] + int(rule["after_months"])
            if avail <= H:
                pools.append(Pool(a.id, f"{a.label} (rule-permitted unemployment withdrawal)", "COND", a.kind,
                                  a.value * D(rule["fraction"]), "G1", [1, 2], [ZERO] * H, [], avail,
                                  a.owner_id))
                continue
        locked.append({"id": a.id, "label": a.label, "kind": a.kind, "value": money(a.value),
                       "reason": "EPF: not released by any rule in this scenario (G1)"})

    # ---- income cash-in ------------------------------------------------------
    for s in hh.income_sources:
        if hh.member(s.member_id).external:
            continue
        for t in months:
            amt = s.monthly_net * factor[s.id][t]
            if amt > ZERO:
                cash_in[t].append({"id": s.id, "kind": "income", "label": f"{hh.member(s.member_id).name}: {s.kind}",
                                   "amount": str(amt), "requires_policy": None})

    for pr in prims:
        if pr["type"] == "severance":
            for mid in resolve_target(hh, pr["target"]):
                sal = sum((s.monthly_net for s in hh.income_sources if s.member_id == mid and s.kind == "salary"), ZERO)
                amt = sal * int(pr["months_of_pay"])
                t = int(pr["month"])
                if amt > ZERO and t <= H:
                    cash_in[t].append({"id": f"severance:{mid}", "kind": "conditional",
                                       "label": f"Severance for {hh.member(mid).name}", "amount": str(amt),
                                       "requires_policy": None})

    # ---- outflows ----------------------------------------------------------
    out: dict[int, list[dict]] = {t: [] for t in months}
    cut = D(A("discretionary_cut"))
    order = A("essential_funding_order")

    expense_pct = {t: {} for t in months}
    for pr in prims:
        if pr["type"] == "expense":
            s, n = int(pr["start"]), int(pr["months"])
            for t in months:
                if s <= t < s + n:
                    for c in pr["categories"]:
                        expense_pct[t][c] = max(expense_pct[t].get(c, ZERO), D(pr["pct"]))

    support_factor = {t: ONE for t in months}
    for pr in prims:
        if pr["type"] == "support_withdrawn":
            s, n = int(pr["start"]), pr.get("months")
            end = H if n is None else s + int(n) - 1
            for t in months:
                if s <= t <= end:
                    support_factor[t] = min(support_factor[t], D(pr["factor"]))

    policy_of = {p.id: p for p in hh.policies}
    first_death = min((d["month"] for d in deaths.values()), default=None)

    def obligation_class(o) -> int:
        if o.category == "term_life_premium":
            return CLASS_TERM_PREMIUM
        if o.protected and o.category in DEFAULT_PROTECTED | {"healthcare_care"}:
            return CLASS_ESSENTIAL
        if o.protected and o.category == "other":
            return CLASS_ESSENTIAL
        return CLASS_OTHER_DEBT

    def ext_share(o) -> Decimal:
        return sum((f.share for f in o.funders if hh.member(f.payer_id).external), ZERO)

    for o in hh.obligations:
        cls = obligation_class(o)
        pol = policy_of.get(o.linked_policy_id) if o.linked_policy_id else None
        members = [o.beneficiary_id] if o.beneficiary_id else [m.id for m in hh.internal_members]
        es = ext_share(o)
        for t in months:
            if o.beneficiary_id in deaths and t >= deaths[o.beneficiary_id]["month"]:
                continue
            if pol and pol.insured and all(m in deaths and t >= deaths[m]["month"] for m in pol.insured):
                continue
            if pol and policy_ended_by(pol, t) and o.category in ("healthcare_premium",):
                continue
            base = o.monthly + sum((x["amount"] for x in o.annual if x["month"] == calendar_month(hh.as_of, t)), ZERO)
            if base == ZERO:
                continue
            amt = base * (ONE + expense_pct[t].get(o.category, ZERO))
            if o.category == "basic_living" and o.beneficiary_id is None and first_death and t >= first_death:
                amt = amt * (ONE - max(D(d["personal_cost_cut"]) for d in deaths.values()))
            amt = amt * (ONE - es * support_factor[t])
            out[t].append({"id": o.id, "label": o.label, "category": o.category,
                           "class": cls, "amount": str(amt), "members": members,
                           "policy_id": pol.id if (pol and o.category == "term_life_premium") else None,
                           "funded_externally": str(es * support_factor[t]) if es else None})

    # life-cover claims, final expenses
    for mid, d in deaths.items():
        dm, delay = int(d["month"]), int(d["claim_delay_months"])
        if dm <= H:
            out[dm].append({"id": f"final_expenses:{mid}", "label": "Final expenses", "category": "basic_living",
                            "class": CLASS_ESSENTIAL, "amount": str(D(d["final_expenses"])), "members": [mid],
                            "policy_id": None, "funded_externally": None})
        for pol in hh.policies:
            if pol.kind in ("term_life", "group_term_life") and mid in pol.insured:
                if pol.kind == "group_term_life" and policy_ended_by(pol, dm - 1):
                    notes.append(f"{pol.label} had ended before the death; no claim.")
                    continue
                t = dm + delay
                if t <= H:
                    cash_in[t].append({"id": f"claim:{pol.id}", "kind": "conditional",
                                       "label": f"Claim: {pol.label}", "amount": str(pol.sum_insured),
                                       "requires_policy": pol.id if pol.kind == "term_life" else None})

    # medical events
    remaining_si = {p.id: p.sum_insured for p in hh.policies if p.kind in ("health", "super_top_up")}
    spread = int(A("post_discharge_spread_months"))
    medical_log = []
    for pr in sorted((p for p in prims if p["type"] == "medical_event"), key=lambda x: x["month"]):
        targets = resolve_target(hh, pr["target"])
        if not targets:
            notes.append(_no_target(pr["target"], "a hospital event"))
            continue
        mid, e = targets[0], int(pr["month"])
        if e > H:
            continue
        cost = D(pr["cost"])
        payable = cost * (ONE - D(pr["non_payable_pct"]))
        in_force = [p for p in hh.policies if p.kind in ("health", "super_top_up") and mid in p.insured
                    and not policy_ended_by(p, e)]
        in_force.sort(key=lambda p: 0 if p.kind == "health" else 1)
        cover = ZERO
        for p in in_force:
            take = min(payable - cover, remaining_si[p.id])
            if take > ZERO:
                remaining_si[p.id] -= take
                cover += take
        delay = int(pr["claim_delay_months"])
        name = hh.member(mid).name
        if delay == 0:
            oop = cost - cover
            if oop > ZERO:
                out[e].append({"id": f"medical:{mid}:{e}", "label": f"Hospital bill for {name} (after cashless claim)",
                               "category": "healthcare_event", "class": CLASS_ESSENTIAL, "amount": str(oop),
                               "members": [mid], "policy_id": None, "funded_externally": None})
        else:
            out[e].append({"id": f"medical:{mid}:{e}", "label": f"Hospital bill for {name} (reimbursement claim)",
                           "category": "healthcare_event", "class": CLASS_ESSENTIAL, "amount": str(cost),
                           "members": [mid], "policy_id": None, "funded_externally": None})
            if cover > ZERO and e + delay <= H:
                cash_in[e + delay].append({"id": f"health_claim:{mid}:{e}", "kind": "conditional",
                                           "label": f"Health claim reimbursed for {name}", "amount": str(cover),
                                           "requires_policy": None})
        pd_total = cost * D(pr["post_discharge_pct"])
        for k in range(1, spread + 1):
            if e + k <= H and pd_total > ZERO:
                out[e + k].append({"id": f"post_discharge:{mid}:{e}", "label": f"Post-discharge care for {name}",
                                   "category": "healthcare_care", "class": CLASS_ESSENTIAL,
                                   "amount": str(pd_total / spread), "members": [mid], "policy_id": None,
                                   "funded_externally": None})
        medical_log.append({"member": mid, "month": e, "cost": money(cost), "covered_by_insurance": money(cover),
                            "covers_in_force": [p.id for p in in_force],
                            "employer_covers_ended": [p.id for p in hh.policies if mid in p.insured and policy_ended_by(p, e)]})

    for pr in prims:
        t_ = pr["type"]
        if t_ == "care_cost":
            for mid in resolve_target(hh, pr["target"]):
                s, n = int(pr["start"]), pr.get("months")
                end = H if n is None else s + int(n) - 1
                for t in months:
                    if s <= t <= end:
                        out[t].append({"id": f"care:{mid}", "label": f"Care costs for {hh.member(mid).name}",
                                       "category": "healthcare_care", "class": CLASS_ESSENTIAL,
                                       "amount": str(D(pr["monthly"])), "members": [mid], "policy_id": None,
                                       "funded_externally": None})
        elif t_ == "lump":
            t = int(pr["month"])
            if t > H:
                continue
            tgt = resolve_target(hh, pr.get("target")) if pr.get("target") else []
            if pr.get("target") and not tgt:
                notes.append(_no_target(pr["target"], pr["label"].lower()))
                continue
            protected = pr.get("protected", pr["category"] in DEFAULT_PROTECTED | {"healthcare_care"})
            out[t].append({"id": f"lump:{pr['label']}", "label": pr["label"], "category": pr["category"],
                           "class": CLASS_ESSENTIAL if protected else CLASS_OTHER_DEBT,
                           "amount": str(D(pr["amount"])), "members": tgt or [m.id for m in hh.internal_members],
                           "policy_id": None, "funded_externally": None})
        elif t_ == "new_obligation":
            tgt = resolve_target(hh, pr.get("target")) if pr.get("target") else []
            if pr.get("target") and not tgt:
                notes.append(_no_target(pr["target"], pr["label"].lower()))
                continue
            for t in months:
                if t >= int(pr["start"]):
                    out[t].append({"id": f"new:{pr['label']}", "label": pr["label"], "category": pr["category"],
                                   "class": CLASS_ESSENTIAL, "amount": str(D(pr["monthly"])),
                                   "members": tgt or [m.id for m in hh.internal_members], "policy_id": None,
                                   "funded_externally": None})
        elif t_ == "guarantee_called":
            for l in hh.liabilities:
                if not l.paid_by_business:
                    continue
                if not any(p.role == "guarantor" for p in l.parties):
                    continue
                s = int(pr["start"])
                for t in months:
                    if t >= s:
                        out[t].append({"id": f"guarantee:{l.id}", "label": f"Guarantee called: {l.label}",
                                       "category": "debt_service", "class": CLASS_OTHER_DEBT,
                                       "amount": str(l.emi * D(pr["share_of_emi"])),
                                       "members": [p.member_id for p in l.parties], "policy_id": None,
                                       "funded_externally": None})
                lump = l.outstanding * D(pr["lump_pct"])
                if lump > ZERO and s <= H:
                    out[s].append({"id": f"guarantee_lump:{l.id}", "label": f"Lender demand on guarantee: {l.label}",
                                   "category": "debt_service", "class": CLASS_OTHER_DEBT, "amount": str(lump),
                                   "members": [p.member_id for p in l.parties], "policy_id": None,
                                   "funded_externally": None})

    if hh.discretionary_monthly > ZERO:
        for t in months:
            amt = hh.discretionary_monthly * ((ONE - cut) if t >= scenario_start else ONE)
            if amt > ZERO:
                out[t].append({"id": "discretionary", "label": "Discretionary spending (cut in crisis)",
                               "category": "discretionary", "class": CLASS_DISCRETIONARY, "amount": str(amt),
                               "members": [], "policy_id": None, "funded_externally": None})

    # order: class, then essential funding order, then stable insertion order
    def sort_key(item_idx):
        idx, item = item_idx
        cat = item["category"]
        if item["class"] == CLASS_ESSENTIAL:
            pos = order.index(cat) if cat in order else order.index("other_protected")
        else:
            pos = 0
        return (item["class"], pos, idx)

    plan_months = []
    for t in months:
        items = [x for _, x in sorted(enumerate(out[t]), key=sort_key)]
        plan_months.append({"t": t, "label": month_label(hh.as_of, t), "cash_in": cash_in[t], "outflows": items})

    return {
        "plan_version": "1",
        "household_id": hh.id,
        "horizon": H,
        "pools": [p.to_json() for p in pools],
        "months": plan_months,
        "locked_assets": locked,
        "medical_events": medical_log,
        "employment_end": employment_end,
        "deaths": {k: v["month"] for k, v in deaths.items()},
        "notes": notes,
    }
