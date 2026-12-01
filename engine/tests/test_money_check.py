"""Money Check: hand vectors, fairness, monotonicity, crypto in the survival test,
validation and the output contract."""
import copy
import json
from decimal import Decimal
from importlib import resources

import pytest
from conftest import demo_ids, load_demo, tiny

from wb_calc.compiler import compile_plan
from wb_calc.model import ValidationError, parse_household
from wb_calc.money_check import money_check, portfolio_risk
from wb_calc.survival import A, family_survival


def persona_ids():
    idx = json.loads(resources.files("wb_calc").joinpath("data", "personas", "index.json").read_text())
    return [p["id"] for p in idx]


def load_persona(pid):
    return json.loads(resources.files("wb_calc").joinpath("data", "personas", f"{pid}.json").read_text())


PARAMS2 = {"market_vol": "0.2", "bad_year_z": "2",
           "classes": {"cash": {"beta": "0", "idio": "0"}, "equity": {"beta": "1", "idio": "0"}}}


def test_portfolio_risk_hand_vector():
    # w = 0.5/0.5, beta 0.5 -> vol 0.1; HHI 0.5; K = 2 -> score 100; loss 1000 x 2 x 0.1 = 200
    r = portfolio_risk({"cash": "500", "equity": "500"}, PARAMS2)
    assert (r["volatility"], r["hhi"], r["diversification_score"], r["bad_year_loss"]) == \
        ("0.1000", "0.5000", "100.0", "200.00")


def test_portfolio_risk_single_class_is_undiversified():
    r = portfolio_risk({"equity": "1000"}, PARAMS2)
    assert r["hhi"] == "1.0000" and r["diversification_score"] == "0.0" and r["volatility"] == "0.2000"


def test_idiosyncratic_risk():
    p = {"market_vol": "0", "bad_year_z": "1", "classes": {"x": {"beta": "0", "idio": "0.3"},
                                                           "y": {"beta": "0", "idio": "0.4"}}}
    # 0.5^2 x 0.09 + 0.5^2 x 0.16 = 0.0625 -> vol 0.25
    assert portfolio_risk({"x": "1", "y": "1"}, p)["volatility"] == "0.2500"


@pytest.mark.parametrize("pid", persona_ids())
def test_personas_run_and_survival_accepts_them(pid):
    data = load_persona(pid)
    r = money_check(data)
    for k in ("liquidity", "diversification", "risk", "allocation", "savings", "pressures", "protection",
              "life_stages", "headline", "disclaimer", "versions"):
        assert k in r
    assert family_survival(data, [{"template": "market_crash", "case": "severe"}], 24)["verdict"]


@pytest.mark.parametrize("hid", demo_ids())
def test_demo_households_run_without_a_profile(hid):
    r = money_check(load_demo(hid))
    assert r["risk"]["tolerance_score"] is None and r["risk"]["profile"] == r["risk"]["capacity_band"]


def test_life_stages_span_0_to_100_plus():
    ages = {s["age"] for pid in persona_ids() for s in money_check(load_persona(pid))["life_stages"]}
    assert min(ages) <= 1 and max(ages) >= 90
    h = tiny(members=[{"id": "m1", "name": "Earner", "age": 35}, {"id": "m2", "name": "Elder", "age": 104},
                      {"id": "m3", "name": "Newborn", "age": 0}])
    stages = {s["age"]: s["stage"] for s in money_check(h)["life_stages"]}
    assert stages[0] == "Early childhood" and stages[104] == "Ninety and beyond"


@pytest.mark.parametrize("field,values", [
    ("gender", ["female", "male", "other", "prefer_not_to_say"]),
    ("marital_status", ["single", "married", "divorced", "widowed"]),
    ("education", ["none", "school", "graduate", "doctorate"]),
])
def test_fairness_personal_attributes_change_nothing(field, values):
    base = load_persona("p1-kapoor-south-mumbai")
    outs = []
    for v in values:
        d = copy.deepcopy(base)
        for m in d["members"]:
            m.setdefault("profile", {})[field] = v
        r = money_check(d)
        outs.append(json.dumps({k: r[k] for k in ("risk", "liquidity", "diversification", "allocation",
                                                   "pressures", "savings", "protection")}, sort_keys=True))
    assert len(set(outs)) == 1


def test_profile_is_lower_of_capacity_and_tolerance():
    d = load_persona("p4-priya-startup-bengaluru")
    r = money_check(d)["risk"]
    order = [b for _, b in A("money_check")["risk_bands"]]
    assert order.index(r["profile"]) == min(order.index(r["capacity_band"]), order.index(r["tolerance_band"]))
    d["profile"]["risk_answers"] = {k: 1 for k in d["profile"]["risk_answers"]}
    assert money_check(d)["risk"]["profile"] == "conservative"


def test_more_cash_never_reduces_liquidity_or_capacity():
    d = tiny()
    before = money_check(d)
    d["assets"].append({"id": "a9", "owner_id": "m1", "kind": "savings", "label": "More", "value": "500000"})
    after = money_check(d)
    assert Decimal(after["liquidity"]["months_covered"]) >= Decimal(before["liquidity"]["months_covered"])
    assert Decimal(after["risk"]["capacity_score"]) >= Decimal(before["risk"]["capacity_score"])


def test_more_crypto_raises_volatility_and_flags():
    d = tiny()
    d["assets"].append({"id": "a2", "owner_id": "m1", "kind": "equity_fund", "label": "Equity", "value": "900000"})
    v0 = Decimal(money_check(d)["diversification"]["financial_risk"]["volatility"])
    d["assets"].append({"id": "a3", "owner_id": "m1", "kind": "crypto", "coin": "DOGE", "label": "Doge", "value": "300000"})
    r = money_check(d)
    assert Decimal(r["diversification"]["financial_risk"]["volatility"]) > v0
    assert any(f["level"] == "high" and "Crypto" in f["title"] for f in r["diversification"]["flags"])
    assert r["crypto"]["loss_in_crash"] == "195000.00"      # 65% assumed crash loss
    assert "30%" in r["crypto"]["note"]


def test_crypto_haircut_in_market_shock_months():
    d = tiny()
    d["assets"].append({"id": "a2", "owner_id": "m1", "kind": "crypto", "coin": "BTC", "label": "BTC", "value": "100000"})
    hh, _ = parse_household(d)
    plan = compile_plan(hh, [{"template": "market_crash", "case": "severe"}], 12)
    pool = next(p for p in plan["pools"] if p["id"] == "a2")
    hc = [Decimal(h) for h in pool["haircut"]]
    assert max(hc) >= Decimal("0.65") and min(hc) >= Decimal("0.15")


def test_employer_stock_concentration_flag():
    d = tiny()
    d["assets"].append({"id": "a2", "owner_id": "m1", "kind": "employer_stock", "label": "RSU", "value": "400000"})
    assert any("Employer stock" in f["title"] for f in money_check(d)["diversification"]["flags"])


def test_business_realisation_per_tonne():
    r = money_check(load_persona("p3-agarwal-steel-raipur"))["business"]
    assert r["realisation_per_mt"] == "50000.00" and r["annual_profit"] == "7500000.00"


def test_status_pressure_detected_for_south_mumbai_persona():
    keys = {p["key"]: p["level"] for p in money_check(load_persona("p1-kapoor-south-mumbai"))["pressures"]}
    assert keys.get("status") == "high" and keys.get("school") == "high"


@pytest.mark.parametrize("bad,code", [
    ({"assets": [{"id": "a1", "owner_id": "m1", "kind": "crypto", "label": "x", "value": "1"}]}, "required"),
    ({"assets": [{"id": "a1", "owner_id": "m1", "kind": "crypto", "coin": "XYZ", "label": "x", "value": "1"}]},
     "invalid_enum"),
    ({"profile": {"risk_answers": {"fall_reaction": 7}}}, "invalid_answer"),
    ({"profile": {"city_tier": 5}}, "invalid_enum"),
    ({"members": [{"id": "m1", "name": "E", "age": 30, "profile": {"occupation": "astronaut"}}]}, "invalid_enum"),
])
def test_profile_validation(bad, code):
    with pytest.raises(ValidationError) as e:
        parse_household(tiny(**bad))
    assert code in {x["code"] for x in e.value.errors}
