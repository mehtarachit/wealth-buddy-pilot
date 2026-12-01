"""Command line: run the Family Crisis Survival Test without any UI (M1-11).

  python -m wb_calc.cli households
  python -m wb_calc.cli scenarios
  python -m wb_calc.cli run re02-rao-bengaluru ai_correction severe [--horizon 24] [--json]
  python -m wb_calc.cli matrix kulkarni-pune [--horizon 24]
  python -m wb_calc.cli run path/to/my-household.json unemployment extreme
  python -m wb_calc.cli personas
  python -m wb_calc.cli money-check p1-kapoor-south-mumbai [--json]
"""
from __future__ import annotations

import argparse
import json
import sys
from importlib import resources
from pathlib import Path

from .survival import family_survival, list_scenarios, survival_matrix

SHORT = {"survives": "Survives", "survives_with_sacrifices": "Sacrifices", "does_not_survive": "FAILS", "incomplete": "Incomplete"}


def load(ref: str) -> dict:
    p = Path(ref)
    if p.suffix == ".json" and p.exists():
        return json.loads(p.read_text(encoding="utf-8"))
    for folder in ("households", "personas"):
        f = resources.files("wb_calc").joinpath("data", folder, f"{ref}.json")
        if f.is_file():
            return json.loads(f.read_text(encoding="utf-8"))
    raise SystemExit(f"unknown household {ref!r}: use an id from 'households' or 'personas', or a .json path")


def main(argv=None):
    ap = argparse.ArgumentParser(prog="wb_calc", description="Wealth Buddy Family Crisis Survival Test (demo)")
    sub = ap.add_subparsers(dest="cmd", required=True)
    sub.add_parser("households")
    sub.add_parser("scenarios")
    r = sub.add_parser("run")
    r.add_argument("household"); r.add_argument("scenario"); r.add_argument("case", choices=["base", "severe", "extreme"])
    r.add_argument("--horizon", type=int, default=24); r.add_argument("--json", action="store_true")
    m = sub.add_parser("matrix")
    m.add_argument("household"); m.add_argument("--horizon", type=int, default=24)
    sub.add_parser("personas")
    mc = sub.add_parser("money-check")
    mc.add_argument("household"); mc.add_argument("--json", action="store_true")
    a = ap.parse_args(argv)

    if a.cmd == "households":
        idx = json.loads(resources.files("wb_calc").joinpath("data", "households", "index.json").read_text())
        for h in idx:
            print(f"{h['id']:<24} {h['label']} ({h['city']}): {h['shape']}")
    elif a.cmd == "personas":
        idx = json.loads(resources.files("wb_calc").joinpath("data", "personas", "index.json").read_text())
        for h in idx:
            print(f"{h['id']:<30} {h['label']}: {h['shape']}")
    elif a.cmd == "money-check":
        from .money_check import money_check
        r = money_check(load(a.household))
        if a.json:
            print(json.dumps(r, indent=1, ensure_ascii=False))
            return
        print(f"{r['label']} | {r['headline']}")
        L, R, Sv = r["liquidity"], r["risk"], r["savings"]
        print(f"  Savings rate {Sv['rate_pct']}% of Rs {Sv['income']} a month (target {Sv['target_pct']}%)")
        print(f"  Liquidity: {L['headline']} ({L['months_covered']} of {L['target_months']} months)")
        print(f"  Risk: capacity {R['capacity_score']}, tolerance {R['tolerance_score']}, profile {R['profile_label']}")
        print(f"  Bad year (1 in 20) on financial assets: Rs {r['diversification']['financial_risk']['bad_year_loss']}")
        for p in r["pressures"]:
            print(f"  [{p['level'].upper():5}] {p['title']}: {p['metric']}")
        for f in r["diversification"]["flags"]:
            print(f"  [{f['level'].upper():5}] {f['title']}")
        print(f"  ({r['disclaimer']})")
    elif a.cmd == "scenarios":
        for s in list_scenarios():
            print(f"{s['template']:<22} {s['kind']:<11} {s['label']}")
    elif a.cmd == "run":
        res = family_survival(load(a.household), [{"template": a.scenario, "case": a.case}], a.horizon)
        if a.json:
            print(json.dumps(res, indent=1, ensure_ascii=False))
            return
        print(f"{res['household_label']} | {res['scenarios'][0]['label']} ({a.case}) | {a.horizon} months")
        print(res["verdict_text"])
        if res.get("first_break"):
            fb = res["first_break"]
            print(f"  First break: {fb['item']} in {fb['month']}, short by Rs {fb['shortfall']} ({', '.join(fb['members_affected'])})")
        for g in res.get("guard_breaches", []):
            print(f"  {g['guard']}: {g['text']} from {g['month']} (Rs {g['amount']})")
        if res.get("margin"):
            print(f"  Extra opening cash needed to fully survive: Rs {res['margin']['additional_capital_required']}")
            print(f"  Lowest cash and deposits: Rs {res['minimum_cash']['amount']} in {res['minimum_cash']['month']}")
        print(f"  calc_run_id {res['calc_run_id']}  ({res['disclaimer']})")
    elif a.cmd == "matrix":
        mx = survival_matrix(load(a.household), a.horizon)
        print(f"{'scenario':<34}" + "".join(f"{c:<14}" for c in mx["cases"]))
        for row in mx["rows"]:
            print(f"{row['label'][:33]:<34}" + "".join(f"{SHORT[row['cases'][c]['verdict']]:<14}" for c in mx["cases"]))


if __name__ == "__main__":
    sys.exit(main())
