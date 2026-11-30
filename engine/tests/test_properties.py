"""Property tests over random synthetic households (M1-04, M1-05)."""
import copy
from decimal import Decimal

from hypothesis import HealthCheck, given, settings
from hypothesis import strategies as st

from wb_calc.compiler import compile_plan, packs
from wb_calc.model import parse_household
from wb_calc.simulator import simulate
from wb_calc.survival import family_survival
from wb_calc.synthetic import random_household

RANK = {"does_not_survive": 0, "survives_with_sacrifices": 1, "survives": 2}
SETTINGS = settings(max_examples=60, deadline=None, suppress_health_check=[HealthCheck.too_slow])
seeds = st.integers(min_value=0, max_value=10**6)
templates = st.sampled_from(packs()["order"])
cases = st.sampled_from(["base", "severe", "extreme"])


def verdict(h, tmpl, case, horizon=24):
    return family_survival(h, [{"template": tmpl, "case": case}], horizon, include_margin=False,
                           include_timeline=False)["verdict"]


@SETTINGS
@given(seeds, templates, cases, st.integers(min_value=1, max_value=50) )
def test_more_liquid_cash_never_worsens(seed, tmpl, case, lakh):
    h = random_household(seed)
    before = verdict(h, tmpl, case)
    h2 = copy.deepcopy(h)
    h2["assets"].append({"id": "extra", "owner_id": "m1", "kind": "savings", "label": "Extra", "value": str(lakh * 100000)})
    assert RANK[verdict(h2, tmpl, case)] >= RANK[before]


SEVERITY_MONOTONE = ["unemployment", "mass_layoffs", "recession", "market_crash", "ai_correction",
                     "medical_emergency", "death_of_earner", "marriage", "education_fees"]


@SETTINGS
@given(seeds, st.sampled_from(SEVERITY_MONOTONE))
def test_higher_severity_never_improves(seed, tmpl):
    h = random_household(seed)
    v = [RANK[verdict(h, tmpl, c)] for c in ("base", "severe", "extreme")]
    assert v[0] >= v[1] >= v[2]


@SETTINGS
@given(seeds, templates, cases, st.integers(min_value=1, max_value=35))
def test_longer_horizon_never_improves(seed, tmpl, case, h1):
    h = random_household(seed)
    assert RANK[verdict(h, tmpl, case, h1)] >= RANK[verdict(h, tmpl, case, h1 + 1)]


@SETTINGS
@given(seeds, st.sampled_from(["medical_emergency", "pandemic", "layoff_then_illness", "parents_healthcare"]), cases)
def test_adding_cover_never_worsens(seed, tmpl, case):
    h = random_household(seed)
    before = verdict(h, tmpl, case)
    h2 = copy.deepcopy(h)
    h2["policies"].append({"id": "extra_cover", "kind": "super_top_up", "label": "Top-up",
                           "insured": [m["id"] for m in h2["members"]], "sum_insured": "5000000"})
    assert RANK[verdict(h2, tmpl, case)] >= RANK[before]


@SETTINGS
@given(seeds, templates, cases)
def test_removing_a_protected_obligation_never_worsens(seed, tmpl, case):
    h = random_household(seed)
    before = verdict(h, tmpl, case)
    h2 = copy.deepcopy(h)
    removable = [o for o in h2["obligations"] if o["category"] in ("basic_living", "education", "healthcare_care")
                 and not o.get("linked_liability_id")]
    if not removable:
        return
    h2["obligations"].remove(removable[-1])
    assert RANK[verdict(h2, tmpl, case)] >= RANK[before]


@SETTINGS
@given(seeds, templates, cases)
def test_priority_order_holds(seed, tmpl, case):
    """Essentials go unfunded only when every pool that may serve them is empty or
    unavailable; locked (T4) assets are never pools; T3 is drawn only when T0-T2 are empty."""
    hh, _ = parse_household(random_household(seed))
    plan = compile_plan(hh, [{"template": tmpl, "case": case, "start": 1}], 24)
    assert all(p["tier"] in ("T0", "T1", "T2", "T3", "COND") for p in plan["pools"])
    sim = simulate(plan)
    pools = plan["pools"]
    prev = {p["id"]: Decimal(p["value"]) for p in pools}
    for pm, sm in zip(plan["months"], sim["months"]):
        t = pm["t"]
        for row in sm["outflows"]:
            if row["class"] == 1 and row["unfunded"] > 0:
                for p in pools:
                    usable = 1 in p["classes"] and t >= p["available_from"] and t not in p["blocked"]
                    if usable:
                        assert sm["balances"][p["id"]] <= Decimal("0.01"), (p["id"], t)
        for d in sm["draws"]:
            if d["tier"] == "T3":
                for p in pools:
                    if p["tier"] in ("T0", "T1", "T2") and not p["guard"] and t not in p["blocked"]:
                        assert sm["balances"][p["id"]] <= Decimal("0.01")
        prev = sm["balances"]


@settings(max_examples=25, deadline=None)
@given(seeds, templates, cases)
def test_additional_capital_turns_verdict_into_survives(seed, tmpl, case):
    h = random_household(seed)
    r = family_survival(h, [{"template": tmpl, "case": case}], 24, include_timeline=False)
    if r["verdict"] == "survives":
        return
    extra = r["margin"]["additional_capital_required"]
    h2 = copy.deepcopy(h)
    h2["assets"].insert(0, {"id": "margin", "owner_id": "m1", "kind": "savings", "label": "Margin", "value": extra})
    assert verdict(h2, tmpl, case) == "survives"
