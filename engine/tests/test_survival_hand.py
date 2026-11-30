"""Hand-computed survival cases. Every expected number below was worked out by
hand from the rules in docs/ENGINE.md, not copied from engine output."""
from decimal import Decimal

from wb_calc.compiler import compile_plan
from wb_calc.model import parse_household
from wb_calc.simulator import simulate
from wb_calc.survival import family_survival

from conftest import tiny

UNEMP = lambda case: [{"template": "unemployment", "case": case}]  # noqa: E731


def bal(r, t):
    return r["timeline"][t - 1]["liquid_core_net"]


def test_unemployment_base_survives_month_by_month():
    # Month 1: no salary, severance 2 x 50,000 = 1,00,000; pays 40,000; 60,000 surplus kept as cash.
    # Months 2-4: 40,000 a month from cash then savings. Month 5 on: salary back, 10,000 surplus a month.
    r = family_survival(tiny(), UNEMP("base"), 6)
    assert r["verdict"] == "survives"
    assert [bal(r, t) for t in range(1, 7)] == ["160000.00", "120000.00", "80000.00", "40000.00",
                                                "50000.00", "60000.00"]
    assert r["minimum_cash"] == {"amount": "40000.00", "month": "2027-04"}
    assert r["margin"]["additional_capital_required"] == "0.00"


def test_unemployment_extreme_breaks_basic_living_in_month_3():
    # No severance. Savings 1,00,000 cover months 1-2 (80,000); month 3 has 20,000 left:
    # basic living (30,000, funded first) gets 20,000 -> 10,000 short; rent 10,000 unfunded.
    r = family_survival(tiny(), UNEMP("extreme"), 6)
    assert r["verdict"] == "does_not_survive"
    fb = r["first_break"]
    assert (fb["month"], fb["essential"], fb["shortfall"]) == ("2027-03", "basic_living", "10000.00")
    # Six months x 40,000 = 2,40,000 needed; 1,00,000 held -> 1,40,000 more.
    assert r["margin"]["additional_capital_required"] == "140000.00"
    assert r["reserve_exhaustion"] == "2027-03"


def test_epf_release_is_a_g1_sacrifice():
    # EPF 1,00,000; rule releases 75% (75,000) from month 2 (one month after job loss).
    # Month 3: savings 20,000 + EPF 20,000 -> G1 breached in 2027-03 for 20,000.
    # Month 4: EPF 40,000 (75,000 - 20,000 - 40,000 = 15,000 left).
    # Month 5: basic living (30,000) gets the last 15,000 -> 15,000 short; rent unfunded too.
    h = tiny()
    h["assets"].append({"id": "a2", "owner_id": "m1", "kind": "epf", "label": "EPF", "value": "100000"})
    r = family_survival(h, UNEMP("extreme"), 6)
    g1 = r["guard_breaches"][0]
    assert (g1["guard"], g1["month"], g1["amount"], g1["total_over_horizon"]) == ("G1", "2027-03", "20000.00", "75000.00")
    assert r["verdict"] == "does_not_survive"
    assert r["first_break"]["month"] == "2027-05"
    assert r["first_break"]["shortfall"] == "15000.00"
    assert r["first_break"]["essential"] == "basic_living"


def test_epf_only_survival_is_reported_as_sacrifice():
    # Enough EPF to bridge the gap: survives only by drawing EPF -> "survives with sacrifices (G1)" (M1-07).
    h = tiny()
    h["assets"].append({"id": "a2", "owner_id": "m1", "kind": "epf", "label": "EPF", "value": "400000"})
    r = family_survival(h, UNEMP("extreme"), 6)
    assert r["verdict"] == "survives_with_sacrifices"
    assert [g["guard"] for g in r["guard_breaches"]] == ["G1"]


def test_death_pays_only_from_covers_in_force_and_removes_own_costs():
    # Death in month 1: salary stops; essentials fall 15% to 25,500; final expenses 1,00,000 (base);
    # personal term cover 20,00,000 pays in month 3 (2-month delay); the deceased's premium stops.
    h = tiny()
    h["policies"] = [{"id": "p1", "kind": "term_life", "label": "Term", "insured": ["m1"], "sum_insured": "2000000"}]
    h["obligations"].append({"id": "o3", "category": "term_life_premium", "label": "Premium", "monthly": "1000",
                             "linked_policy_id": "p1"})
    h["members"].append({"id": "m2", "name": "Spouse", "age": 33})
    hh, _ = parse_household(h)
    plan = compile_plan(hh, [{"template": "death_of_earner", "case": "base", "start": 1}], 4)
    m1 = plan["months"][0]
    amounts = {o["id"]: Decimal(o["amount"]) for o in m1["outflows"]}
    assert amounts["o1"] == Decimal("25500") and amounts["final_expenses:m1"] == Decimal("100000")
    assert "o3" not in amounts
    claims = [c for m in plan["months"] for c in m["cash_in"] if c["id"] == "claim:p1"]
    assert len(claims) == 1 and plan["months"][2]["cash_in"][0]["id"] == "claim:p1"
    # Savings 1,00,000 vs month 1 need 1,35,500 -> 35,500 short on basic living? No: basic living
    # (25,500) and final expenses (1,00,000) come first -> 1,00,000 covers basic living + 74,500 of
    # final expenses -> 25,500 short in month 1.
    r = family_survival(h, [{"template": "death_of_earner", "case": "base"}], 4)
    assert r["first_break"]["month"] == "2027-01"
    assert r["first_break"]["shortfall"] == "25500.00"


def test_employer_cover_ends_at_job_loss():
    h = tiny()
    h["policies"] = [{"id": "g", "kind": "health", "label": "Group", "insured": ["m1"], "sum_insured": "500000",
                      "employer_income_source_id": "i1"}]
    r = family_survival(h, [{"template": "layoff_then_illness", "case": "base"}], 6)
    ev = r["medical_events"][0]
    assert ev["month"] == 3 and ev["covers_in_force"] == [] and ev["employer_covers_ended"] == ["g"]
    assert ev["covered_by_insurance"] == "0.00"


def test_cover_in_force_pays_cashless():
    # Base medical: cost 3,00,000, 10% non-payable -> 2,70,000 payable, cover 5L -> pays 2,70,000; OOP 30,000.
    h = tiny()
    h["policies"] = [{"id": "f", "kind": "health", "label": "Floater", "insured": ["m1"], "sum_insured": "500000"}]
    r = family_survival(h, [{"template": "medical_emergency", "case": "base"}], 3)
    assert r["medical_events"][0]["covered_by_insurance"] == "270000.00"


def test_cross_household_share_applied():
    # A parent's care costs 30,000; siblings in other households pay 35% + 25%: this household pays 40% = 12,000.
    h = tiny(members=[{"id": "m1", "name": "A", "age": 40}, {"id": "p", "name": "Parent", "age": 75},
                      {"id": "x1", "name": "Sib 1", "age": 38, "external": True},
                      {"id": "x2", "name": "Sib 2", "age": 36, "external": True}])
    h["obligations"].append({"id": "care", "category": "healthcare_care", "label": "Parent care", "monthly": "30000",
                             "beneficiary_id": "p", "funders": [{"payer_id": "m1", "share": "0.40"},
                                                                {"payer_id": "x1", "share": "0.35"},
                                                                {"payer_id": "x2", "share": "0.25"}]})
    hh, _ = parse_household(h)
    plan = compile_plan(hh, [{"template": "unemployment", "case": "base", "start": 1}], 1)
    care = next(o for o in plan["months"][0]["outflows"] if o["id"] == "care")
    assert Decimal(care["amount"]) == Decimal("12000")


def test_term_premium_lapse_drops_later_claim():
    # Direct simulator test of G2: no money for the premium in month 1 -> policy lapses;
    # the claim in month 2 that requires it is skipped.
    plan = {"horizon": 2, "pools": [{"id": "household_cash", "tier": "T0", "value": "0", "guard": None,
                                     "classes": [1, 2, 3, 4], "haircut": ["0", "0"], "blocked": [], "available_from": 1}],
            "months": [{"t": 1, "label": "m1", "cash_in": [],
                        "outflows": [{"id": "prem", "class": 2, "category": "term_life_premium", "amount": "1000",
                                      "policy_id": "p"}]},
                       {"t": 2, "label": "m2", "cash_in": [{"id": "claim", "kind": "conditional", "amount": "500000",
                                                            "requires_policy": "p"}],
                        "outflows": [{"id": "prem", "class": 2, "category": "term_life_premium", "amount": "1000",
                                      "policy_id": "p"}]}]}
    s = simulate(plan)
    assert s["lapsed_policies"] == {"p": 1}
    assert s["months"][1]["skipped_inflows"] == ["claim"]
    assert s["months"][1]["outflows"][0]["skipped"] is True
    assert s["verdict"] == "survives_with_sacrifices"


def test_t3_sold_at_crash_haircut_only_after_t0_t2():
    # Gross needed from T3 at a 40% crash haircut to raise 60,000 net = 1,00,000.
    plan = {"horizon": 1, "pools": [
        {"id": "household_cash", "tier": "T0", "value": "0", "guard": None, "classes": [1, 2, 3, 4], "haircut": ["0"], "blocked": [], "available_from": 1},
        {"id": "fd", "tier": "T1", "value": "40000", "guard": None, "classes": [1, 2, 3, 4], "haircut": ["0"], "blocked": [], "available_from": 1},
        {"id": "eq", "tier": "T3", "value": "500000", "guard": None, "classes": [1, 2, 3], "haircut": ["0.4"], "blocked": [], "available_from": 1}],
        "months": [{"t": 1, "label": "m1", "cash_in": [], "outflows": [{"id": "o", "class": 1, "category": "basic_living", "amount": "100000"}]}]}
    s = simulate(plan)
    d = s["months"][0]["draws"]
    assert [x["pool"] for x in d] == ["fd", "eq"]
    assert d[1]["gross"] == Decimal("100000") and d[1]["haircut_cost"] == Decimal("40000")
