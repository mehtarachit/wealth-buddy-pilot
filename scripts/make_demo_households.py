"""Generate the 12 seeded demo households (synthetic, India).

The shapes follow blueprint Milestone 1 criterion M1-03. All names, numbers and
banks are invented. Nothing here is real user data.

Run: python scripts/make_demo_households.py   (rewrites engine/wb_calc/data/households/*.json)
"""
from __future__ import annotations

import json
from pathlib import Path

OUT = Path(__file__).resolve().parents[1] / "engine" / "wb_calc" / "data" / "households"
AS_OF = "2026-12"


def hh(id, label, city, shape, notes, members, rels, incomes, assets, liabilities, policies,
       obligations, deps=(), disc="0", goals=()):
    return {
        "schema_version": "1.0", "id": id, "tenant_id": f"tenant-{id}", "label": label, "city": city,
        "shape": shape, "as_of": AS_OF, "currency": "INR", "demo": True, "notes": notes,
        "members": members, "relationships": rels, "income_sources": incomes, "assets": assets,
        "liabilities": liabilities, "policies": policies, "obligations": obligations,
        "dependencies": list(deps), "discretionary_monthly": disc, "goals": list(goals),
    }


def m(id, name, age, role="member", **k):
    d = {"id": id, "name": name, "age": age, "role": role, "is_adult": age >= 18, "shares_data": True}
    d.update(k)
    return d


def inc(id, member, kind, amt, sector=None, var="0"):
    return {"id": id, "member_id": member, "kind": kind, "monthly_net": amt, "sector": sector,
            "variable_share": var, "provenance": "demo_synthetic"}


def a(id, owner, kind, label, value, bank=None, earmark=None, theme=None):
    d = {"id": id, "owner_id": owner, "kind": kind, "label": label, "value": value, "provenance": "demo_synthetic"}
    if bank:
        d["bank"] = bank
    if earmark:
        d["earmark"] = earmark
    if theme:
        d["theme"] = theme
    return d


def loan(id, kind, label, emi, outstanding, parties, home=False, business=False):
    return {"id": id, "kind": kind, "label": label, "emi": emi, "outstanding": outstanding,
            "parties": [{"member_id": p, "role": r} for p, r in parties],
            "secures_primary_home": home, "paid_by_business": business}


def pol(id, kind, label, insured, si, employer=None):
    d = {"id": id, "kind": kind, "label": label, "insured": insured, "sum_insured": si}
    if employer:
        d["employer_income_source_id"] = employer
        d["end_condition"] = "employment_end"
    return d


def ob(id, cat, label, monthly, beneficiary=None, liability=None, policy=None, annual=(), funders=(), protected=None,
       reason=None):
    d = {"id": id, "category": cat, "label": label, "monthly": monthly, "beneficiary_id": beneficiary}
    if liability:
        d["linked_liability_id"] = liability
    if policy:
        d["linked_policy_id"] = policy
    if annual:
        d["annual"] = [{"month": mo, "amount": amt} for mo, amt in annual]
    if funders:
        d["funders"] = [{"payer_id": p, "share": s} for p, s in funders]
    if protected is not None:
        d["protected"] = protected
    if reason:
        d["unprotect_reason"] = reason
    return d


def dep(p, d, kind, share="1", until=None):
    return {"provider_id": p, "dependant_id": d, "kind": kind, "share": share, "until_rule": until}


def rel(f, t, kind):
    return {"from": f, "to": t, "kind": kind}


H = []

# 1. RE-02 golden example (blueprint 5.6)
H.append(hh("re02-rao-bengaluru", "Rao family (RE-02 golden example)", "Bengaluru", "Blueprint RE-02: couple, one child, one dependent parent",
    "Mirrors the blueprint's golden example: E_ess 85,000; EMI 45,000; premiums 6,000; discretionary cut to zero.",
    [m("m1", "Ananya Rao (demo)", 38, "owner"), m("m2", "Vikram Rao (demo)", 37, "co_manager"),
     m("m3", "Ira Rao (demo)", 6, "dependant_minor"), m("m4", "Sharada Rao (demo)", 68, "care_recipient")],
    [rel("m1", "m2", "spouse"), rel("m3", "m1", "child"), rel("m4", "m1", "parent")],
    [inc("i1", "m1", "salary", "180000", "it_services", "0.15"), inc("i2", "m2", "salary", "60000", "education")],
    [a("a1", "m1", "savings", "Savings account", "300000", "Demo Bank A"), a("a2", "m1", "fd", "Fixed deposit", "400000", "Demo Bank B"),
     a("a3", "m2", "liquid_fund", "Liquid fund", "200000"), a("a4", "m1", "equity_fund", "Equity mutual funds", "1500000", theme="tech"),
     a("a5", "m1", "epf", "EPF", "1200000")],
    [loan("l1", "home_loan", "Home loan", "45000", "4800000", [("m1", "borrower"), ("m2", "co_borrower")], home=True)],
    [pol("p1", "group_term_life", "Employer group term (A)", ["m1"], "3000000", "i1"),
     pol("p2", "health", "Employer group health", ["m1", "m2", "m3", "m4"], "500000", "i1"),
     pol("p3", "health", "Family floater", ["m1", "m2", "m3"], "1000000"),
     pol("p4", "term_life", "Term life (A)", ["m1"], "20000000")],
    [ob("o1", "basic_living", "Food, utilities, transport, medicines", "70000", funders=[("m1", "0.75"), ("m2", "0.25")]),
     ob("o2", "education", "Ira's school fees", "15000", "m3"),
     ob("o3", "housing", "Home loan EMI", "45000", liability="l1"),
     ob("o4", "healthcare_premium", "Family floater premium", "2500", policy="p3"),
     ob("o5", "term_life_premium", "Term life premium", "3500", policy="p4")],
    [dep("m1", "m3", "education", "1"), dep("m1", "m4", "healthcare", "1"), dep("m1", "m4", "income", "1")],
    "0",
    [{"id": "g1", "kind": "education", "label": "Ira's degree", "beneficiary_id": "m3", "cost_today": "2500000", "due_in_months": 144, "inflation": "0.08"}]))

# 2. Single-earner salaried
H.append(hh("kulkarni-pune", "Kulkarni family", "Pune", "Single-earner salaried",
    "One salary, a homemaker spouse and two school-age children, renting.",
    [m("m1", "Rohan Kulkarni (demo)", 41, "owner"), m("m2", "Meera Kulkarni (demo)", 39, "co_manager"),
     m("m3", "Aarav (demo)", 12, "dependant_minor"), m("m4", "Diya (demo)", 8, "dependant_minor")],
    [rel("m1", "m2", "spouse"), rel("m3", "m1", "child"), rel("m4", "m1", "child")],
    [inc("i1", "m1", "salary", "95000", "manufacturing")],
    [a("a1", "m1", "savings", "Savings account", "150000", "Demo Bank A"), a("a2", "m1", "fd", "FD", "250000", "Demo Bank A"),
     a("a3", "m1", "equity_fund", "Equity SIP corpus", "400000"), a("a4", "m1", "epf", "EPF", "900000"),
     a("a5", "m2", "debt_fund", "Kids' education fund", "300000", earmark="education")],
    [loan("l1", "vehicle_loan", "Car loan", "9000", "250000", [("m1", "borrower")])],
    [pol("p1", "health", "Employer group health", ["m1", "m2", "m3", "m4"], "300000", "i1"),
     pol("p2", "term_life", "Term life", ["m1"], "10000000")],
    [ob("o1", "basic_living", "Household essentials", "38000"), ob("o2", "housing", "Rent", "22000"),
     ob("o3", "education", "School fees", "6000", annual=[(6, "60000")]),
     ob("o4", "debt_service", "Car loan EMI", "9000", liability="l1"),
     ob("o5", "term_life_premium", "Term premium", "1500", policy="p2")],
    [dep("m1", "m2", "income"), dep("m1", "m3", "education"), dep("m1", "m4", "education")], "8000",
    [{"id": "g1", "kind": "education", "label": "Aarav's engineering degree", "beneficiary_id": "m3", "cost_today": "1500000", "due_in_months": 72, "inflation": "0.08", "corpus_asset_id": "a5"}]))

# 3. Dual earners, same sector
H.append(hh("reddy-hyderabad", "Reddy couple", "Hyderabad", "Dual earners in the same sector (IT)",
    "Both partners work in IT services, so one sector shock hits both incomes.",
    [m("m1", "Karthik Reddy (demo)", 34, "owner"), m("m2", "Sneha Reddy (demo)", 33, "co_manager"), m("m3", "Arjun (demo)", 3, "dependant_minor")],
    [rel("m1", "m2", "spouse"), rel("m3", "m1", "child")],
    [inc("i1", "m1", "salary", "140000", "it_services", "0.2"), inc("i2", "m2", "salary", "110000", "it_services", "0.2")],
    [a("a1", "m1", "savings", "Savings", "250000", "Demo Bank C"), a("a2", "m2", "liquid_fund", "Liquid fund", "300000"),
     a("a3", "m1", "stocks", "Employer RSUs", "900000", theme="tech"), a("a4", "m2", "equity_fund", "Equity funds", "700000"),
     a("a5", "m1", "epf", "EPF (Karthik)", "800000"), a("a6", "m2", "epf", "EPF (Sneha)", "600000")],
    [loan("l1", "home_loan", "Home loan", "60000", "7000000", [("m1", "borrower"), ("m2", "co_borrower")], home=True)],
    [pol("p1", "health", "Group health (Karthik)", ["m1", "m2", "m3"], "500000", "i1"),
     pol("p2", "health", "Group health (Sneha)", ["m1", "m2", "m3"], "500000", "i2"),
     pol("p3", "term_life", "Term life (Karthik)", ["m1"], "15000000"), pol("p4", "term_life", "Term life (Sneha)", ["m2"], "10000000")],
    [ob("o1", "basic_living", "Household essentials", "55000"), ob("o2", "housing", "Home loan EMI", "60000", liability="l1"),
     ob("o3", "healthcare_care", "Daycare and paediatric care", "12000", "m3"),
     ob("o4", "term_life_premium", "Term premium (Karthik)", "1800", policy="p3"),
     ob("o5", "term_life_premium", "Term premium (Sneha)", "1200", policy="p4")],
    [], "40000"))

# 4. Joint family with dependent parents
H.append(hh("mishra-lucknow", "Mishra joint family", "Lucknow", "Joint family with dependent parents",
    "Two brothers share a home with their parents; the father has a chronic heart condition.",
    [m("m1", "Alok Mishra (demo)", 44, "owner"), m("m2", "Nitin Mishra (demo)", 39, "co_manager"),
     m("m3", "Rekha Mishra (demo)", 42), m("m4", "Shankar Mishra (demo)", 72, "care_recipient", chronic_illness=True),
     m("m5", "Kamla Mishra (demo)", 67, "care_recipient"), m("m6", "Pihu (demo)", 10, "dependant_minor")],
    [rel("m1", "m2", "sibling"), rel("m1", "m3", "spouse"), rel("m4", "m1", "parent"), rel("m5", "m1", "parent"), rel("m6", "m1", "child")],
    [inc("i1", "m1", "salary", "85000", "government"), inc("i2", "m2", "business", "70000", "retail", "0.5"),
     inc("i3", "m4", "pension", "18000")],
    [a("a1", "m1", "savings", "Savings", "200000", "Demo Bank D"), a("a2", "m1", "fd", "FDs", "800000", "Demo Bank D"),
     a("a3", "m2", "current", "Shop current account", "150000", "Demo Bank E"), a("a4", "m2", "gold_etf", "Gold ETF", "250000"),
     a("a5", "m1", "ppf", "PPF", "600000"), a("a6", "m4", "real_estate", "Ancestral plot", "4500000")],
    [],
    [pol("p1", "health", "Family floater", ["m1", "m3", "m6"], "500000"), pol("p2", "health", "Senior citizen policy", ["m4", "m5"], "500000"),
     pol("p3", "term_life", "Term life (Alok)", ["m1"], "7500000")],
    [ob("o1", "basic_living", "Household essentials", "52000", funders=[("m1", "0.6"), ("m2", "0.4")]),
     ob("o2", "healthcare_care", "Father's cardiac medicines and check-ups", "9000", "m4"),
     ob("o3", "healthcare_premium", "Senior policy premium", "4500", policy="p2"),
     ob("o4", "healthcare_premium", "Floater premium", "1800", policy="p1"),
     ob("o5", "education", "Pihu's school", "5000", "m6"),
     ob("o6", "term_life_premium", "Term premium", "900", policy="p3")],
    [dep("m1", "m4", "healthcare", "0.5"), dep("m2", "m4", "healthcare", "0.5"), dep("m1", "m6", "education")], "10000"))

# 5. Single parent
H.append(hh("sen-kolkata", "Sen household", "Kolkata", "Single parent",
    "A single mother, her 10-year-old son and her own mother.",
    [m("m1", "Paromita Sen (demo)", 40, "owner"), m("m2", "Rishi Sen (demo)", 10, "dependant_minor"), m("m3", "Gita Sen (demo)", 70, "care_recipient")],
    [rel("m2", "m1", "child"), rel("m3", "m1", "parent")],
    [inc("i1", "m1", "salary", "75000", "banking")],
    [a("a1", "m1", "savings", "Savings", "120000", "Demo Bank F"), a("a2", "m1", "fd", "FD", "300000", "Demo Bank F"),
     a("a3", "m1", "hybrid_fund", "Hybrid fund", "250000"), a("a4", "m1", "epf", "EPF", "700000")],
    [],
    [pol("p1", "health", "Group health", ["m1", "m2"], "400000", "i1"), pol("p2", "health", "Senior policy for mother", ["m3"], "300000"),
     pol("p3", "term_life", "Term life", ["m1"], "5000000")],
    [ob("o1", "basic_living", "Essentials", "30000"), ob("o2", "housing", "Rent", "16000"),
     ob("o3", "education", "School and tuition", "7000", "m2"), ob("o4", "healthcare_premium", "Mother's premium", "3000", policy="p2"),
     ob("o5", "healthcare_care", "Mother's medicines", "3000", "m3"), ob("o6", "term_life_premium", "Term premium", "800", policy="p3")],
    [dep("m1", "m2", "education"), dep("m1", "m3", "healthcare")], "6000"))

# 6. Founder with personal guarantee
H.append(hh("malhotra-gurugram", "Malhotra household", "Gurugram", "Founder with a personal guarantee",
    "A founder draws a variable salary from their startup and has personally guaranteed its working-capital loan.",
    [m("m1", "Kabir Malhotra (demo)", 36, "owner"), m("m2", "Tara Malhotra (demo)", 35, "co_manager"), m("m3", "Zoya (demo)", 2, "dependant_minor")],
    [rel("m1", "m2", "spouse"), rel("m3", "m1", "child")],
    [inc("i1", "m1", "business", "200000", "saas", "0.5"), inc("i2", "m2", "salary", "90000", "consulting")],
    [a("a1", "m1", "savings", "Savings", "400000", "Demo Bank G"), a("a2", "m2", "fd", "FD", "600000", "Demo Bank G"),
     a("a3", "m1", "stocks", "Listed shares", "800000", theme="tech"), a("a4", "m2", "epf", "EPF (Tara)", "500000"),
     a("a5", "m1", "other_locked", "Startup equity (illiquid)", "5000000")],
    [loan("l1", "business_loan", "Startup working-capital loan (guaranteed)", "110000", "5000000", [("m1", "guarantor")], business=True),
     loan("l2", "home_loan", "Home loan", "55000", "6000000", [("m1", "borrower"), ("m2", "co_borrower")], home=True)],
    [pol("p1", "health", "Group health (Tara)", ["m1", "m2", "m3"], "500000", "i2"), pol("p2", "term_life", "Term life (Kabir)", ["m1"], "20000000")],
    [ob("o1", "basic_living", "Essentials", "60000"), ob("o2", "housing", "Home loan EMI", "55000", liability="l2"),
     ob("o3", "healthcare_care", "Childcare", "15000", "m3"), ob("o4", "term_life_premium", "Term premium", "2500", policy="p2")],
    [dep("m1", "m3", "care", "0.5"), dep("m2", "m3", "care", "0.5")], "50000"))

# 7. Retired couple
H.append(hh("iyer-chennai", "Iyer couple (retired)", "Chennai", "Retired couple drawing on investments",
    "Lives on a pension plus a monthly withdrawal from investments.",
    [m("m1", "Venkat Iyer (demo)", 67, "owner"), m("m2", "Lalitha Iyer (demo)", 64, "co_manager")],
    [rel("m1", "m2", "spouse")],
    [inc("i1", "m1", "pension", "32000"), inc("i2", "m1", "investment_income", "40000")],
    [a("a1", "m1", "savings", "Savings", "300000", "Demo Bank H"), a("a2", "m1", "fd", "FD ladder", "1800000", "Demo Bank H"),
     a("a3", "m2", "fd", "FD (Lalitha)", "600000", "Demo Bank I"), a("a4", "m1", "debt_fund", "Debt funds", "1500000"),
     a("a5", "m1", "equity_fund", "Equity funds", "2500000"), a("a6", "m1", "real_estate", "Home", "9000000")],
    [],
    [pol("p1", "health", "Senior floater", ["m1", "m2"], "1000000"), pol("p2", "super_top_up", "Super top-up", ["m1", "m2"], "2000000")],
    [ob("o1", "basic_living", "Essentials", "45000"), ob("o2", "healthcare_premium", "Health premiums", "7500", policy="p1"),
     ob("o3", "healthcare_care", "Medicines", "6000")],
    [], "15000"))

# 8. Gig / self-employed
H.append(hh("shaikh-mumbai", "Shaikh household", "Mumbai", "Gig and self-employed",
    "A freelance video editor and a delivery partner; income is irregular and there is no group cover.",
    [m("m1", "Imran Shaikh (demo)", 31, "owner"), m("m2", "Rubina Shaikh (demo)", 29, "co_manager"), m("m3", "Ayaan (demo)", 4, "dependant_minor")],
    [rel("m1", "m2", "spouse"), rel("m3", "m1", "child")],
    [inc("i1", "m1", "gig", "35000", "logistics", "1"), inc("i2", "m2", "gig", "28000", "media", "1")],
    [a("a1", "m1", "savings", "Savings", "60000", "Demo Bank J"), a("a2", "m2", "savings", "Savings (Rubina)", "40000", "Demo Bank K"),
     a("a3", "m1", "gold_etf", "Gold", "80000")],
    [loan("l1", "personal_loan", "Two-wheeler loan", "3500", "70000", [("m1", "borrower")])],
    [pol("p1", "health", "Family floater (basic)", ["m1", "m2", "m3"], "300000"), pol("p2", "term_life", "Term life", ["m1"], "5000000")],
    [ob("o1", "basic_living", "Essentials", "30000"), ob("o2", "housing", "Rent", "15000"), ob("o3", "education", "Pre-school", "3000", "m3"),
     ob("o4", "healthcare_premium", "Floater premium", "1200", policy="p1"), ob("o5", "debt_service", "Two-wheeler EMI", "3500", liability="l1"),
     ob("o6", "term_life_premium", "Term premium", "700", policy="p2")],
    [], "4000"))

# 9. Parents supported by siblings across three households
H.append(hh("joshi-jaipur", "Joshi household (sibling support)", "Jaipur", "Parents supported by siblings across three households",
    "Parents live with this household. Their care is shared: this household 40%, a sibling in Dubai 35% and a sibling in Delhi 25%.",
    [m("m1", "Neha Joshi (demo)", 45, "owner"), m("m2", "Sanjay Joshi (demo)", 47, "co_manager"),
     m("m3", "Mohan Joshi (demo)", 76, "care_recipient", chronic_illness=True), m("m4", "Usha Joshi (demo)", 73, "care_recipient"),
     m("x1", "Rahul Joshi (demo, Dubai)", 42, external=True, household_ref="joshi-dubai"),
     m("x2", "Pooja Joshi (demo, Delhi)", 40, external=True, household_ref="joshi-delhi")],
    [rel("m1", "m2", "spouse"), rel("m3", "m1", "parent"), rel("m4", "m1", "parent"), rel("x1", "m1", "sibling"), rel("x2", "m1", "sibling")],
    [inc("i1", "m1", "salary", "90000", "pharma"), inc("i2", "m2", "salary", "70000", "government")],
    [a("a1", "m1", "savings", "Savings", "250000", "Demo Bank L"), a("a2", "m1", "fd", "FD", "500000", "Demo Bank L"),
     a("a3", "m2", "equity_fund", "Equity funds", "600000"), a("a4", "m1", "epf", "EPF", "1100000")],
    [],
    [pol("p1", "health", "Couple floater", ["m1", "m2"], "500000"), pol("p2", "health", "Parents' senior policy", ["m3", "m4"], "500000")],
    [ob("o1", "basic_living", "Household essentials", "40000"), ob("o2", "housing", "Rent", "20000"),
     ob("o3", "healthcare_care", "Parents' care and attendant", "30000", "m3", funders=[("m1", "0.40"), ("x1", "0.35"), ("x2", "0.25")]),
     ob("o4", "healthcare_premium", "Parents' premium", "6000", policy="p2", funders=[("m1", "0.40"), ("x1", "0.35"), ("x2", "0.25")]),
     ob("o5", "healthcare_premium", "Couple floater premium", "1500", policy="p1")],
    [dep("m1", "m3", "care", "0.40"), dep("x1", "m3", "care", "0.35"), dep("x2", "m3", "care", "0.25")], "12000"))

# 10. Chronic illness member
H.append(hh("menon-kochi", "Menon family", "Kochi", "A member with chronic illness",
    "The younger partner manages Type 1 diabetes and needs regular specialist care.",
    [m("m1", "Arun Menon (demo)", 42, "owner"), m("m2", "Divya Menon (demo)", 38, "co_manager", chronic_illness=True), m("m3", "Nila (demo)", 9, "dependant_minor")],
    [rel("m1", "m2", "spouse"), rel("m3", "m1", "child")],
    [inc("i1", "m1", "salary", "110000", "shipping"), inc("i2", "m2", "salary", "45000", "education")],
    [a("a1", "m1", "savings", "Savings", "200000", "Demo Bank M"), a("a2", "m1", "fd", "FD", "600000", "Demo Bank M"),
     a("a3", "m1", "equity_fund", "Equity funds", "500000"), a("a4", "m1", "epf", "EPF", "900000")],
    [loan("l1", "home_loan", "Home loan", "32000", "3500000", [("m1", "borrower")], home=True)],
    [pol("p1", "health", "Group health", ["m1", "m2", "m3"], "300000", "i1"), pol("p2", "health", "Family floater", ["m1", "m2", "m3"], "500000"),
     pol("p3", "term_life", "Term life", ["m1"], "12000000")],
    [ob("o1", "basic_living", "Essentials", "45000"), ob("o2", "housing", "Home loan EMI", "32000", liability="l1"),
     ob("o3", "healthcare_care", "Insulin, CGM and specialist care", "9000", "m2"), ob("o4", "education", "School", "6000", "m3"),
     ob("o5", "healthcare_premium", "Floater premium", "2200", policy="p2"), ob("o6", "term_life_premium", "Term premium", "1400", policy="p3")],
    [], "15000"))

# 11. Lifelong disability dependant
H.append(hh("patel-ahmedabad", "Patel family", "Ahmedabad", "A member with lifelong disability",
    "Their adult son has cerebral palsy; his dependency is lifelong.",
    [m("m1", "Hitesh Patel (demo)", 52, "owner"), m("m2", "Jyoti Patel (demo)", 49, "co_manager"),
     m("m3", "Dev Patel (demo)", 22, "care_recipient", lifelong_dependency=True)],
    [rel("m1", "m2", "spouse"), rel("m3", "m1", "child")],
    [inc("i1", "m1", "business", "120000", "textiles", "0.4"), inc("i2", "m2", "rental", "25000")],
    [a("a1", "m1", "savings", "Savings", "300000", "Demo Bank N"), a("a2", "m1", "fd", "FD", "1200000", "Demo Bank N"),
     a("a3", "m1", "debt_fund", "Debt fund", "800000"), a("a4", "m1", "equity_fund", "Equity funds", "1500000"),
     a("a5", "m2", "ppf", "PPF", "1100000", earmark="retirement")],
    [],
    [pol("p1", "health", "Family floater", ["m1", "m2", "m3"], "1000000"), pol("p2", "term_life", "Term life", ["m1"], "10000000")],
    [ob("o1", "basic_living", "Essentials", "50000"), ob("o2", "healthcare_care", "Dev's therapy and caregiver", "28000", "m3"),
     ob("o3", "healthcare_premium", "Floater premium", "3500", policy="p1"), ob("o4", "term_life_premium", "Term premium", "2000", policy="p2")],
    [dep("m1", "m3", "care", "0.7", "lifetime"), dep("m2", "m3", "care", "0.3", "lifetime")], "20000"))

# 12. Home loan plus education loan
H.append(hh("verma-indore", "Verma family", "Indore", "Home loan plus education loan",
    "A home loan and an education loan for their daughter's master's degree, with EMIs starting now.",
    [m("m1", "Sunil Verma (demo)", 50, "owner"), m("m2", "Anita Verma (demo)", 47, "co_manager"), m("m3", "Riya Verma (demo)", 23, "member")],
    [rel("m1", "m2", "spouse"), rel("m3", "m1", "child")],
    [inc("i1", "m1", "salary", "105000", "telecom"), inc("i2", "m2", "salary", "50000", "healthcare")],
    [a("a1", "m1", "savings", "Savings", "180000", "Demo Bank O"), a("a2", "m2", "fd", "FD", "350000", "Demo Bank O"),
     a("a3", "m1", "equity_fund", "Equity funds", "450000"), a("a4", "m1", "epf", "EPF", "1400000")],
    [loan("l1", "home_loan", "Home loan", "38000", "3200000", [("m1", "borrower"), ("m2", "co_borrower")], home=True),
     loan("l2", "education_loan", "Riya's education loan", "27000", "2000000", [("m3", "borrower"), ("m1", "co_borrower")])],
    [pol("p1", "health", "Group health", ["m1", "m2", "m3"], "500000", "i1"), pol("p2", "term_life", "Term life (Sunil)", ["m1"], "8000000")],
    [ob("o1", "basic_living", "Essentials", "42000"), ob("o2", "housing", "Home loan EMI", "38000", liability="l1"),
     ob("o3", "education", "Education loan EMI", "27000", "m3", liability="l2"), ob("o4", "term_life_premium", "Term premium", "1300", policy="p2")],
    [], "10000"))

if __name__ == "__main__":
    OUT.mkdir(parents=True, exist_ok=True)
    for old in OUT.glob("*.json"):
        old.unlink()
    index = []
    for h in H:
        (OUT / f"{h['id']}.json").write_text(json.dumps(h, indent=1, ensure_ascii=False) + "\n", encoding="utf-8")
        index.append({"id": h["id"], "label": h["label"], "city": h["city"], "shape": h["shape"]})
    (OUT / "index.json").write_text(json.dumps(index, indent=1, ensure_ascii=False) + "\n", encoding="utf-8")
    print(f"wrote {len(H)} households to {OUT}")
