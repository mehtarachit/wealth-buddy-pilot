"""Browser bridge: the web app calls these through Pyodide. Same wb_calc engine
as the API and the tests; nothing here computes money itself."""
import json

from wb_calc import finance as F
from wb_calc.model import ValidationError, parse_household
from wb_calc.money import money
from wb_calc.money_check import money_check
from wb_calc.survival import family_survival, list_scenarios, snapshot, survival_matrix, versions


def _ok(v):
    return json.dumps({"ok": True, "value": v})


def _err(e):
    if isinstance(e, ValidationError):
        return json.dumps({"ok": False, "code": "validation_failed", "errors": e.errors})
    return json.dumps({"ok": False, "code": type(e).__name__, "message": str(e)})


def call(name, payload):
    try:
        a = json.loads(payload)
        if name == "scenarios":
            return _ok({"scenarios": list_scenarios(), **versions()})
        if name == "validate":
            hh, warnings = parse_household(a["household"])
            return _ok({"warnings": warnings, "snapshot": snapshot(hh)})
        if name == "run":
            return _ok(family_survival(a["household"], a["scenarios"], int(a.get("horizon", 24))))
        if name == "matrix":
            return _ok(survival_matrix(a["household"], int(a.get("horizon", 24))))
        if name == "money_check":
            return _ok(money_check(a["household"]))
        if name == "tool":
            return _ok(tool(a["tool"], a["args"]))
        raise ValueError(f"unknown call {name}")
    except Exception as e:  # reported to the page as data
        return _err(e)


def pct(v):
    return str(F.D(str(v)) / 100)


def tool(t, x):
    if t == "emi":
        emi = F.loan_emi(x["principal"], pct(x["rate"]), int(x["months"]))
        total = emi * int(x["months"])
        return {"emi": money(emi), "total_paid": money(total), "interest": money(total - F.D(x["principal"]))}
    if t == "goal":
        fv = F.goal_future_cost(x["cost_today"], pct(x["inflation"]), int(x["years"]))
        lo = F.required_sip(fv, pct(x["return_low"]), int(x["years"]) * 12)
        hi = F.required_sip(fv, pct(x["return_high"]), int(x["years"]) * 12)
        return {"future_cost": money(fv), "sip_low_return": money(lo), "sip_high_return": money(hi)}
    if t == "retirement":
        c = F.retirement_corpus(x["monthly_expense"], int(x["years_to_retirement"]), pct(x["inflation"]),
                                int(x["years_in_retirement"]), pct(x["return"]))
        return {"corpus": money(c)}
    if t == "hlv":
        v = F.hlv_life_need(x["annual_income"], int(x["years"]), pct(x["discount"]),
                            pct(x["growth"]), x["liabilities"], x["assets"])
        return {"life_cover_need": money(v)}
    if t == "ef":
        need = F.D(x["monthly_need"])
        target = need * int(x["months"])
        cov = F.D(x["liquid"]) / need if need > 0 else F.D(0)
        return {"target": money(target), "coverage_months": str(cov.quantize(F.D("0.1"))),
                "gap": money(max(F.D(0), target - F.D(x["liquid"])))}
    raise ValueError(f"unknown tool {t}")
