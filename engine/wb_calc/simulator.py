"""Monthly funding simulator (the waterfall). Spec: docs/ENGINE.md.

Runs a compiled monthly plan. Each month:
  1. Cash in = income + conditional inflows (a claim whose policy lapsed is skipped).
  2. Outflows are paid in plan order (class 1 protected essentials, class 2 term
     premiums, class 3 other debt and unprotected costs, class 4 discretionary).
     Each is paid from the month's cash first, then from pools in plan order
     (cash surplus, T0, T1, T2, T3, education corpus [G5], rule-released EPF [G1]),
     skipping pools that do not serve that class, are blocked that month, or are
     not yet available. Selling gross g from a pool with haircut h yields g(1-h).
  3. Leftover cash is added to the household cash pool.

Guards: G1 any draw from a G1 pool; G2 a term-life premium not fully paid (the
policy lapses from that month: later premiums and claims for it are dropped);
G5 a draw from an education corpus for anything other than education.
G3 (no new high-cost borrowing) holds by construction: the engine never borrows,
so a gap is reported as unfunded. G4 (T4 never sold; T3 only after T0-T2) holds
by construction of the pool order; T3 sales are reported as forced-sale exposure.

The independent Rust verifier implements the same rules (verify-rs/src/sim.rs).
"""
from __future__ import annotations

from decimal import Decimal

from .money import EPS, ONE, ZERO, D, money, with_precision

GUARD_TEXT = {
    "G1": "Retirement savings drawn (EPF/NPS/PPF or retirement-earmarked)",
    "G2": "Term life premium unpaid: cover lapses",
    "G3": "New high-cost borrowing needed",
    "G4": "Equity sold before cash and debt were used, or locked assets sold",
    "G5": "Children's education corpus drawn for other needs",
}


@with_precision
def simulate(plan: dict) -> dict:
    pools = [dict(p, value=D(p["value"]), haircut=[D(h) for h in p["haircut"]]) for p in plan["pools"]]
    sink = pools[0]
    lapsed: dict[str, int] = {}
    guards: dict[str, dict] = {}
    first_break = None
    months_out = []

    def breach(g: str, t: int, amount: Decimal):
        if g not in guards:
            guards[g] = {"guard": g, "month": t, "amount": ZERO, "total": ZERO}
        if guards[g]["month"] == t:
            guards[g]["amount"] += amount
        guards[g]["total"] += amount

    for m in plan["months"]:
        t = m["t"]
        cash = ZERO
        skipped_in = []
        for c in m["cash_in"]:
            rp = c.get("requires_policy")
            if rp and rp in lapsed:
                skipped_in.append(c["id"])
                continue
            cash += D(c["amount"])
        cash_in_total = cash
        rows, draws = [], []
        for o in m["outflows"]:
            pid = o.get("policy_id")
            due = D(o["amount"])
            if pid and pid in lapsed:
                rows.append({"id": o["id"], "class": o["class"], "category": o["category"], "due": due,
                             "paid_cash": ZERO, "paid_pools": ZERO, "unfunded": ZERO, "skipped": True})
                continue
            need = due
            from_cash = min(cash, need)
            cash -= from_cash
            need -= from_cash
            from_pools = ZERO
            for p in pools:
                if need <= ZERO:
                    break
                if o["class"] not in p["classes"] or t < p["available_from"] or t in p["blocked"] \
                        or p["value"] <= ZERO:
                    continue
                h = p["haircut"][t - 1]
                net_avail = p["value"] * (ONE - h)
                if net_avail <= need:
                    gross, net = p["value"], net_avail
                else:
                    net, gross = need, need / (ONE - h)
                p["value"] -= gross
                need -= net
                from_pools += net
                draws.append({"pool": p["id"], "tier": p["tier"], "outflow": o["id"], "gross": gross,
                              "net": net, "haircut_cost": gross - net})
                g = p.get("guard")
                if g == "G1" or (g == "G5" and o["category"] != "education"):
                    breach(g, t, net)
            unfunded = need if need > EPS else ZERO
            rows.append({"id": o["id"], "class": o["class"], "category": o["category"], "due": due,
                         "paid_cash": from_cash, "paid_pools": from_pools, "unfunded": unfunded,
                         "skipped": False})
            if unfunded > ZERO:
                if o["class"] == 1 and first_break is None:
                    first_break = {"month": t, "label": m["label"], "outflow_id": o["id"],
                                   "outflow_label": o.get("label", o["id"]), "category": o["category"],
                                   "members": o.get("members", []), "shortfall": unfunded}
                if o["class"] == 2:
                    breach("G2", t, unfunded)
                    if pid:
                        lapsed[pid] = t
        if cash > ZERO:
            sink["value"] += cash
        months_out.append({"t": t, "label": m["label"], "cash_in": cash_in_total, "skipped_inflows": skipped_in,
                           "outflows": rows, "draws": draws, "surplus_to_cash": cash,
                           "balances": {p["id"]: p["value"] for p in pools}})

    if first_break is not None:
        verdict = "does_not_survive"
    elif guards:
        verdict = "survives_with_sacrifices"
    else:
        verdict = "survives"
    return {"verdict": verdict, "first_break": first_break,
            "guards": sorted(guards.values(), key=lambda g: (g["month"], g["guard"])),
            "lapsed_policies": lapsed, "months": months_out}


def core_view(sim: dict) -> dict:
    """The fields the Rust verifier must reproduce, rounded for comparison."""
    return {
        "verdict": sim["verdict"],
        "first_break": None if not sim["first_break"] else {
            "month": sim["first_break"]["month"], "outflow_id": sim["first_break"]["outflow_id"],
            "shortfall": money(sim["first_break"]["shortfall"])},
        "guards": [{"guard": g["guard"], "month": g["month"], "amount": money(g["amount"]),
                    "total": money(g["total"])} for g in sim["guards"]],
        "balances": [{k: money(v) for k, v in m["balances"].items()} for m in sim["months"]],
        "unfunded": [[money(r["unfunded"]) for r in m["outflows"]] for m in sim["months"]],
    }
