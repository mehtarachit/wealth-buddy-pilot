"""Random synthetic households for property tests and the Rust cross-check
(M1-05, M1-12). Seeded and deterministic. Never real data."""
from __future__ import annotations

import random

SECTORS = ["it_services", "banking", "government", "manufacturing", "retail", "healthcare", "media"]


def random_household(seed: int) -> dict:
    r = random.Random(seed)
    n_adults = r.choice([1, 2, 2, 3])
    n_kids = r.choice([0, 1, 2])
    parent = r.random() < 0.4
    members, incomes, assets, obligations, policies, liabilities = [], [], [], [], [], []
    for i in range(n_adults):
        mid = f"m{i + 1}"
        members.append({"id": mid, "name": f"Adult {i + 1}", "age": r.randint(25, 60), "is_adult": True,
                        "role": "owner" if i == 0 else "member", "chronic_illness": r.random() < 0.1})
        if i == 0 or r.random() < 0.6:
            kind = r.choice(["salary", "salary", "salary", "business", "gig"])
            incomes.append({"id": f"i{i + 1}", "member_id": mid, "kind": kind,
                            "monthly_net": str(r.randrange(20, 250) * 1000), "sector": r.choice(SECTORS),
                            "variable_share": r.choice(["0", "0.1", "0.3"])})
    for k in range(n_kids):
        members.append({"id": f"k{k + 1}", "name": f"Child {k + 1}", "age": r.randint(1, 17), "is_adult": False,
                        "role": "dependant_minor"})
    if parent:
        members.append({"id": "p1", "name": "Parent", "age": r.randint(62, 85), "is_adult": True,
                        "role": "care_recipient", "chronic_illness": r.random() < 0.3})
    kinds = ["savings", "fd", "liquid_fund", "debt_fund", "gold_etf", "equity_fund", "stocks", "hybrid_fund", "epf", "ppf", "crypto", "employer_stock", "land"]
    for j in range(r.randint(1, 6)):
        kind = r.choice(kinds)
        a = {"id": f"a{j + 1}", "owner_id": "m1", "kind": kind, "label": kind,
             "value": str(r.randrange(0, 3000) * 1000)}
        if kind == "debt_fund" and n_kids and r.random() < 0.3:
            a["earmark"] = "education"
        if kind in ("equity_fund", "stocks") and r.random() < 0.3:
            a["theme"] = "tech"
        if kind == "crypto":
            a["coin"] = r.choice(["BTC", "ETH", "DOGE"])
        if kind == "employer_stock" and r.random() < 0.5:
            a["theme"] = "tech"
        assets.append(a)
    total_income = sum(int(i["monthly_net"]) for i in incomes)
    obligations.append({"id": "o1", "category": "basic_living", "label": "Essentials",
                        "monthly": str(int(total_income * r.uniform(0.2, 0.6)) // 100 * 100)})
    if r.random() < 0.5:
        liabilities.append({"id": "l1", "kind": "home_loan", "label": "Home loan", "emi": str(r.randrange(10, 80) * 1000),
                            "outstanding": "3000000", "parties": [{"member_id": "m1", "role": "borrower"}],
                            "secures_primary_home": True})
        obligations.append({"id": "o2", "category": "housing", "label": "Home loan EMI",
                            "monthly": liabilities[-1]["emi"], "linked_liability_id": "l1"})
    else:
        obligations.append({"id": "o2", "category": "housing", "label": "Rent", "monthly": str(r.randrange(5, 40) * 1000)})
    if n_kids:
        obligations.append({"id": "o3", "category": "education", "label": "School", "beneficiary_id": "k1",
                            "monthly": str(r.randrange(2, 20) * 1000),
                            "annual": [{"month": r.randint(1, 12), "amount": str(r.randrange(0, 100) * 1000)}]})
    if r.random() < 0.4:
        liabilities.append({"id": "l2", "kind": "personal_loan", "label": "Personal loan", "emi": str(r.randrange(2, 20) * 1000),
                            "outstanding": "300000", "parties": [{"member_id": "m1", "role": "borrower"}]})
        obligations.append({"id": "o4", "category": "debt_service", "label": "Personal loan EMI",
                            "monthly": liabilities[-1]["emi"], "linked_liability_id": "l2"})
    everyone = [m["id"] for m in members]
    if r.random() < 0.7:
        emp = incomes[0]["id"] if incomes and incomes[0]["kind"] == "salary" and r.random() < 0.5 else None
        p = {"id": "pol1", "kind": "health", "label": "Health cover", "insured": everyone,
             "sum_insured": str(r.choice([3, 5, 10, 20]) * 100000)}
        if emp:
            p["employer_income_source_id"] = emp
        else:
            obligations.append({"id": "o5", "category": "healthcare_premium", "label": "Health premium",
                                "monthly": str(r.randrange(1, 6) * 1000), "linked_policy_id": "pol1"})
        policies.append(p)
    if r.random() < 0.6:
        policies.append({"id": "pol2", "kind": "term_life", "label": "Term life", "insured": ["m1"],
                         "sum_insured": str(r.choice([50, 100, 200]) * 100000)})
        obligations.append({"id": "o6", "category": "term_life_premium", "label": "Term premium",
                            "monthly": str(r.randrange(5, 40) * 100), "linked_policy_id": "pol2"})
    if parent:
        obligations.append({"id": "o7", "category": "healthcare_care", "label": "Parent's care", "beneficiary_id": "p1",
                            "monthly": str(r.randrange(2, 30) * 1000)})
    return {"schema_version": "1.0", "id": f"rand-{seed}", "tenant_id": f"tenant-rand-{seed}", "label": f"Random {seed}",
            "city": "Synthetic", "as_of": "2026-12", "currency": "INR", "demo": True, "members": members,
            "relationships": [], "income_sources": incomes, "assets": assets, "liabilities": liabilities,
            "policies": policies, "obligations": obligations, "dependencies": [],
            "discretionary_monthly": str(r.randrange(0, 50) * 1000), "goals": []}
