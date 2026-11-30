"""Command line: run the Family Crisis Survival Test without any UI (M1-11).

  python -m wb_calc.cli households
  python -m wb_calc.cli scenarios
  python -m wb_calc.cli run re02-rao-bengaluru ai_correction severe [--horizon 24] [--json]
  python -m wb_calc.cli matrix kulkarni-pune [--horizon 24]
  python -m wb_calc.cli run path/to/my-household.json unemployment extreme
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
    f = resources.files("wb_calc").joinpath("data", "households", f"{ref}.json")
    return json.loads(f.read_text(encoding="utf-8"))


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
    a = ap.parse_args(argv)

    if a.cmd == "households":
        idx = json.loads(resources.files("wb_calc").joinpath("data", "households", "index.json").read_text())
        for h in idx:
            print(f"{h['id']:<24} {h['label']} ({h['city']}): {h['shape']}")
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
