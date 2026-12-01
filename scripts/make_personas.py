"""Generate the Money Check demo personas (synthetic, India).

Same household schema as the 12 survival-test households, plus the optional
``profile`` block. Every name and number is invented; employer names are only
examples of employer type. Nothing here is real user data.

Run: python scripts/make_personas.py   (rewrites engine/wb_calc/data/personas/*.json)
"""
from __future__ import annotations

import json
from pathlib import Path

from make_demo_households import a, hh, inc, loan, m, pol

OUT = Path(__file__).resolve().parents[1] / "engine" / "wb_calc" / "data" / "personas"


def ob(id, cat, label, monthly, ben=None, **k):
    d = {"id": id, "category": cat, "label": label, "monthly": monthly, "beneficiary_id": ben}
    d.update(k)
    return d


def coin(id, owner, c, label, value):
    d = a(id, owner, "crypto", label, value)
    d["coin"] = c
    return d


def prof(**k):
    return {"profile": k}


def P(base, profile):
    base["profile"] = profile
    return base


personas = []

# 1. South Mumbai, two top-global-firm careers, international school, crypto and RSUs
x = hh("p1-kapoor-south-mumbai", "Kapoor family, Nariman Point (persona)", "Mumbai",
       "Money Check persona: high income, high status costs",
       "Two senior careers at top global firms, rented flat in South Bombay, two children at an international school. "
       "Big income, thin savings.",
       [m("m1", "Rohan Kapoor (demo)", 41, "owner", **prof(gender="male", marital_status="married", education="postgraduate",
                                                            occupation="top_global", employer="Goldman Sachs")),
        m("m2", "Meera Kapoor (demo)", 39, "co_manager", **prof(gender="female", marital_status="married",
                                                                 education="postgraduate", occupation="top_global", employer="McKinsey & Company")),
        m("m3", "Aarav Kapoor (demo)", 10, "dependant_minor", **prof(school_tier="international")),
        m("m4", "Kiara Kapoor (demo)", 6, "dependant_minor", **prof(school_tier="international")),
        m("m5", "Sudha Kapoor (demo)", 70, "care_recipient", **prof(lives="hometown", marital_status="widowed"))],
       [{"from": "m1", "to": "m2", "kind": "spouse"}, {"from": "m3", "to": "m1", "kind": "child"},
        {"from": "m4", "to": "m1", "kind": "child"}, {"from": "m5", "to": "m1", "kind": "parent"}],
       [inc("i1", "m1", "salary", "650000", "finance", "0.40"), inc("i2", "m2", "salary", "380000", "consulting", "0.25")],
       [a("a1", "m1", "savings", "Savings account", "900000", bank="Demo Bank A"),
        a("a2", "m2", "fd", "Fixed deposit", "1500000", bank="Demo Bank B"),
        a("a3", "m1", "equity_fund", "Equity mutual funds", "4500000"),
        a("a4", "m1", "employer_stock", "Employer RSUs (vested)", "8000000"),
        a("a5", "m1", "stocks", "Direct stocks", "2500000", theme="tech"),
        a("a6", "m1", "epf", "EPF", "3200000", earmark="retirement"),
        coin("a7", "m1", "BTC", "Bitcoin", "1200000"), coin("a8", "m1", "ETH", "Ethereum", "600000"),
        coin("a9", "m2", "DOGE", "Dogecoin", "300000"),
        dict(a("a10", "m5", "land", "Ancestral land near Lucknow", "12000000"), co_owned=True)],
       [loan("l1", "vehicle_loan", "Car loan (2 cars)", "95000", "2600000", [("m1", "borrower")])],
       [pol("p1", "group_term_life", "Employer group term", ["m1"], "15000000", "i1"),
        pol("p2", "health", "Employer group health", ["m1", "m2", "m3", "m4"], "1000000", "i1"),
        pol("p3", "term_life", "Term life", ["m1"], "30000000")],
       [ob("o1", "basic_living", "Food, utilities, transport", "180000"),
        ob("o2", "housing", "Rent, Nariman Point", "350000"),
        ob("o3", "education", "International school fees (two children)", "170000", "m3"),
        ob("o4", "debt_service", "Car loan EMI", "95000", linked_liability_id="l1"),
        ob("o5", "basic_living", "Support for mother in Lucknow", "40000", "m5"),
        ob("o6", "term_life_premium", "Term premium", "4500", linked_policy_id="p3")],
       [{"provider_id": "m1", "dependant_id": "m3", "kind": "education", "share": "1", "until_rule": None},
        {"provider_id": "m1", "dependant_id": "m5", "kind": "income", "share": "1", "until_rule": None}],
       disc="260000")
personas.append(P(x, {"city_tier": 1, "locality": "Nariman Point, South Bombay", "premium_locality": True, "home": "rented",
                      "primary_member_id": "m1", "credit_card_revolving": False,
                      "lifestyle": {"dining_out": "60000", "travel": "70000", "shopping": "45000", "clubs": "25000",
                                    "domestic_help": "35000", "gadgets": "10000", "social_events": "15000"},
                      "risk_answers": {"fall_reaction": 4, "experience": 4, "goal": 5, "horizon": 4, "trade_off": 5, "speculation": 5}}))

# 2. Maharatna PSU engineer, Tier 2, steady and conservative
x = hh("p2-nair-ntpc-tier2", "Nair family, PSU engineer (persona)", "Bhopal",
       "Money Check persona: very stable income, conservative saver",
       "Maharatna PSU engineer and a state-government teacher. Own home, EPF, PPF, gold and deposits.",
       [m("m1", "Suresh Nair (demo)", 48, "owner", **prof(gender="male", marital_status="married", education="graduate",
                                                          occupation="psu_maharatna", employer="NTPC")),
        m("m2", "Latha Nair (demo)", 45, "co_manager", **prof(gender="female", marital_status="married",
                                                               education="postgraduate", occupation="state_govt")),
        m("m3", "Arjun Nair (demo)", 17, "dependant_minor", **prof(school_tier="private_mid")),
        m("m4", "Devika Nair (demo)", 13, "dependant_minor", **prof(school_tier="private_mid"))],
       [{"from": "m1", "to": "m2", "kind": "spouse"}, {"from": "m3", "to": "m1", "kind": "child"},
        {"from": "m4", "to": "m1", "kind": "child"}],
       [inc("i1", "m1", "salary", "155000", "energy", "0.05"), inc("i2", "m2", "salary", "70000", "education")],
       [a("a1", "m1", "savings", "Savings account", "400000", bank="Demo Bank C"),
        a("a2", "m1", "fd", "Fixed deposits", "1800000", bank="Demo Bank C"),
        a("a3", "m1", "epf", "EPF", "4200000", earmark="retirement"),
        a("a4", "m2", "ppf", "PPF", "1500000", earmark="retirement"),
        a("a5", "m2", "gold_etf", "Gold", "900000"),
        a("a6", "m1", "equity_fund", "Equity mutual fund SIP", "600000"),
        a("a7", "m1", "debt_fund", "Arjun's college fund", "1200000", earmark="education"),
        a("a8", "m1", "real_estate", "Own flat", "6500000")],
       [loan("l1", "home_loan", "Home loan", "22000", "900000", [("m1", "borrower")], home=True)],
       [pol("p1", "group_term_life", "Employer group term", ["m1"], "5000000", "i1"),
        pol("p2", "health", "Employer medical scheme", ["m1", "m2", "m3", "m4"], "1000000", "i1"),
        pol("p3", "term_life", "Term life", ["m1"], "10000000")],
       [ob("o1", "basic_living", "Household running costs", "70000"),
        ob("o2", "housing", "Home loan EMI", "22000", linked_liability_id="l1"),
        ob("o3", "education", "School fees and coaching", "18000", "m3"),
        ob("o4", "term_life_premium", "Term premium", "2000", linked_policy_id="p3")],
       disc="20000")
personas.append(P(x, {"city_tier": 2, "home": "owned_with_loan", "primary_member_id": "m1",
                      "lifestyle": {"dining_out": "5000", "travel": "6000", "shopping": "6000", "social_events": "3000"},
                      "risk_answers": {"fall_reaction": 2, "experience": 2, "goal": 2, "horizon": 3, "trade_off": 2, "speculation": 1}}))

# 3. Steel trading business, Tier 2, turnover and metric tonnes, three generations incl. an infant
x = hh("p3-agarwal-steel-raipur", "Agarwal family, steel trading business (persona)", "Raipur",
       "Money Check persona: business owner, wealth tied to the business",
       "Family steel trading firm: about 6,000 tonnes a year. Personal guarantee on the working-capital loan. "
       "Three generations at home, including a one-year-old.",
       [m("m1", "Rakesh Agarwal (demo)", 47, "owner", **prof(gender="male", marital_status="married", education="graduate",
                                                             occupation="own_business")),
        m("m2", "Sunita Agarwal (demo)", 44, "co_manager", **prof(gender="female", marital_status="married",
                                                                   education="graduate", occupation="homemaker")),
        m("m3", "Nikhil Agarwal (demo)", 24, "member", **prof(gender="male", marital_status="married", education="postgraduate",
                                                              occupation="own_business")),
        m("m4", "Pooja Agarwal (demo)", 23, "member", **prof(gender="female", marital_status="married", education="graduate",
                                                             occupation="homemaker", relation="in_law")),
        m("m5", "Vihaan Agarwal (demo)", 1, "dependant_minor", **prof(relation="grandchild")),
        m("m6", "Kamla Devi Agarwal (demo)", 78, "care_recipient", chronic_illness=True, **prof(marital_status="widowed"))],
       [{"from": "m1", "to": "m2", "kind": "spouse"}, {"from": "m3", "to": "m1", "kind": "child"},
        {"from": "m3", "to": "m4", "kind": "spouse"}, {"from": "m5", "to": "m3", "kind": "child"},
        {"from": "m6", "to": "m1", "kind": "parent"}],
       [inc("i1", "m1", "business", "350000", "metals", "0.50"), inc("i2", "m3", "business", "80000", "metals", "0.50"),
        inc("i3", "m1", "rental", "45000", "real_estate")],
       [a("a1", "m1", "current", "Current account", "1500000", bank="Demo Bank D"),
        a("a2", "m1", "fd", "Fixed deposits", "2500000", bank="Demo Bank D"),
        a("a3", "m1", "stocks", "Direct stocks", "3000000"),
        a("a4", "m2", "gold_etf", "Gold (jewellery value, for planning only)", "4000000"),
        a("a5", "m1", "real_estate", "Family home", "15000000"),
        a("a6", "m1", "real_estate", "Shop let out", "8000000"),
        dict(a("a7", "m6", "land", "Agricultural land in the village", "6000000"), co_owned=True),
        coin("a8", "m3", "DOGE", "Dogecoin", "250000")],
       [loan("l1", "business_loan", "Working-capital limit (personal guarantee)", "180000", "15000000",
             [("m1", "guarantor")], business=True)],
       [pol("p1", "health", "Family floater", ["m1", "m2", "m3", "m4", "m5"], "1000000"),
        pol("p2", "health", "Senior citizen policy", ["m6"], "500000")],
       [ob("o1", "basic_living", "Household running costs", "120000"),
        ob("o2", "healthcare_care", "Mother's treatment and care", "25000", "m6"),
        ob("o3", "healthcare_premium", "Health premiums", "9000", linked_policy_id="p1"),
        ob("o4", "basic_living", "Baby's needs", "15000", "m5")],
       disc="90000")
personas.append(P(x, {"city_tier": 2, "home": "owned", "primary_member_id": "m1",
                      "lifestyle": {"social_events": "35000", "travel": "20000", "vehicles": "20000", "shopping": "15000"},
                      "business": {"member_id": "m1", "sector": "Steel trading", "product": "TMT bars and structural steel",
                                   "annual_turnover": "300000000", "volume_mt_per_year": "6000", "net_margin": "0.025",
                                   "personal_guarantee": True},
                      "risk_answers": {"fall_reaction": 3, "experience": 3, "goal": 3, "horizon": 3, "trade_off": 3, "speculation": 3}}))

# 4. Single 26-year-old at a startup in Bengaluru, crypto heavy, supports parents in the hometown
x = hh("p4-priya-startup-bengaluru", "Priya, startup engineer (persona)", "Bengaluru",
       "Money Check persona: young, crypto heavy, no cover",
       "Single, 26, at a funded startup. A third of her savings is in crypto. Sends money home every month.",
       [m("m1", "Priya Sharma (demo)", 26, "owner", **prof(gender="female", marital_status="single", education="graduate",
                                                           occupation="startup")),
        m("m2", "Ramesh Sharma (demo)", 58, "member", **prof(lives="hometown", occupation="farmer")),
        m("m3", "Geeta Sharma (demo)", 54, "member", **prof(lives="hometown", occupation="homemaker"))],
       [{"from": "m2", "to": "m1", "kind": "parent"}, {"from": "m3", "to": "m1", "kind": "parent"}],
       [inc("i1", "m1", "salary", "120000", "tech", "0.10")],
       [a("a1", "m1", "savings", "Savings account", "150000", bank="Demo Bank E"),
        a("a2", "m1", "equity_fund", "Index fund SIP", "350000"),
        a("a3", "m1", "employer_stock", "Startup ESOPs (paper value)", "400000", theme="tech"),
        coin("a4", "m1", "BTC", "Bitcoin", "200000"), coin("a5", "m1", "ETH", "Ethereum", "150000"),
        coin("a6", "m1", "DOGE", "Dogecoin", "100000"),
        a("a7", "m1", "epf", "EPF", "180000", earmark="retirement"),
        dict(a("a8", "m2", "land", "Family farmland (Rajasthan)", "2500000"), co_owned=True)],
       [loan("l1", "personal_loan", "Personal loan (laptop and bike)", "9000", "150000", [("m1", "borrower")])],
       [pol("p1", "health", "Employer group health", ["m1"], "300000", "i1")],
       [ob("o1", "basic_living", "Rent share, food, commute", "38000"),
        ob("o2", "basic_living", "Money sent to parents", "20000", "m2"),
        ob("o3", "debt_service", "Personal loan EMI", "9000", linked_liability_id="l1")],
       disc="35000")
personas.append(P(x, {"city_tier": 1, "home": "rented", "primary_member_id": "m1", "credit_card_revolving": True,
                      "lifestyle": {"dining_out": "12000", "travel": "8000", "gadgets": "6000", "subscriptions": "3000", "shopping": "6000"},
                      "risk_answers": {"fall_reaction": 5, "experience": 2, "goal": 5, "horizon": 5, "trade_off": 5, "speculation": 5}}))

# 5. Retired couple in a Tier 3 town with a 96-year-old mother: pension, deposits, care
x = hh("p5-pillai-retired-thrissur", "Pillai family, retired (persona)", "Thrissur",
       "Money Check persona: retirees, three generations of elders",
       "Retired central-government officer on pension, his wife, and his 96-year-old mother. Mostly deposits.",
       [m("m1", "Gopal Pillai (demo)", 72, "owner", **prof(gender="male", marital_status="married", education="postgraduate",
                                                          occupation="retired")),
        m("m2", "Radha Pillai (demo)", 68, "co_manager", **prof(gender="female", marital_status="married", occupation="homemaker")),
        m("m3", "Janaki Amma (demo)", 96, "care_recipient", chronic_illness=True, **prof(marital_status="widowed"))],
       [{"from": "m1", "to": "m2", "kind": "spouse"}, {"from": "m3", "to": "m1", "kind": "parent"}],
       [inc("i1", "m1", "pension", "65000", "government"), inc("i2", "m1", "investment_income", "30000", "finance")],
       [a("a1", "m1", "savings", "Savings account", "600000", bank="Demo Bank F"),
        a("a2", "m1", "fd", "Senior citizen deposits", "4200000", bank="Demo Bank F"),
        a("a3", "m2", "fd", "Deposits", "1500000", bank="Demo Bank G"),
        a("a4", "m1", "hybrid_fund", "Balanced fund", "800000"),
        a("a5", "m2", "gold_etf", "Gold", "700000"),
        a("a6", "m1", "real_estate", "Family home", "9000000")],
       [],
       [pol("p1", "health", "CGHS and senior policy", ["m1", "m2"], "1000000"),
        pol("p2", "health", "Senior policy", ["m3"], "300000")],
       [ob("o1", "basic_living", "Household running costs", "40000"),
        ob("o2", "healthcare_care", "Home nurse and medicines for mother", "28000", "m3"),
        ob("o3", "healthcare_premium", "Health premiums", "6000", linked_policy_id="p1")],
       disc="8000")
personas.append(P(x, {"city_tier": 3, "home": "owned", "primary_member_id": "m1",
                      "lifestyle": {"social_events": "4000", "travel": "4000"},
                      "risk_answers": {"fall_reaction": 1, "experience": 3, "goal": 1, "horizon": 1, "trade_off": 1, "speculation": 1}}))


def main():
    OUT.mkdir(parents=True, exist_ok=True)
    for p in personas:
        (OUT / f"{p['id']}.json").write_text(json.dumps(p, indent=1, ensure_ascii=False) + "\n")
    (OUT / "index.json").write_text(json.dumps([{"id": p["id"], "label": p["label"], "shape": p["shape"]}
                                                for p in personas], indent=1) + "\n")
    print(f"wrote {len(personas)} personas to {OUT}")


if __name__ == "__main__":
    main()
