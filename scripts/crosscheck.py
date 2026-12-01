"""M1-12 cross-check: the Python engine and the independent Rust verifier must
agree on every verdict exactly and on every monthly balance to +/- Rs 1.

Runs all 12 demo households and the Money Check personas x 17 scenarios x 3 cases,
plus N random households with a random scenario and case each. Then checks the
Money Check portfolio risk maths (weights, HHI, diversification score, volatility,
bad-year loss) for every one of those households against the Rust version.

Usage: python scripts/crosscheck.py [--random 1000] [--bin verify-rs/target/release/wb-verify]
"""
from __future__ import annotations

import argparse
import json
import os
import random
import subprocess
import sys
from decimal import Decimal
from importlib import resources
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "engine"))

from wb_calc.compiler import compile_plan, packs  # noqa: E402
from wb_calc.model import parse_household  # noqa: E402
from wb_calc.money_check import FINANCIAL_EXCLUDED, asset_class, portfolio_risk  # noqa: E402
from wb_calc.survival import A  # noqa: E402
from wb_calc.simulator import core_view, simulate  # noqa: E402
from wb_calc.synthetic import random_household  # noqa: E402

TOL = Decimal("1")


def seeded():
    for folder in ("households", "personas"):
        idx = json.loads(resources.files("wb_calc").joinpath("data", folder, "index.json").read_text())
        for h in idx:
            yield h["id"], json.loads(resources.files("wb_calc").joinpath("data", folder, f"{h['id']}.json").read_text())


def cases(n_random: int):
    p = packs()
    for hid, data in seeded():
        h = {"id": hid}
        for tmpl in p["order"]:
            for case in p["cases"]:
                yield f"{h['id']}/{tmpl}/{case}", data, [{"template": tmpl, "case": case, "start": 1}], 24
    rng = random.Random(20261130)
    for i in range(n_random):
        tmpl = rng.choice(p["order"])
        case = rng.choice(p["cases"])
        yield f"random-{i}/{tmpl}/{case}", random_household(i), [{"template": tmpl, "case": case, "start": 1}], rng.randint(6, 36)


def close(a: str, b: str) -> bool:
    return abs(Decimal(a) - Decimal(b)) <= TOL


def compare(py: dict, rs: dict) -> list[str]:
    errs = []
    if py["verdict"] != rs["verdict"]:
        errs.append(f"verdict {py['verdict']} != {rs['verdict']}")
    fp, fr = py["first_break"], rs["first_break"]
    if (fp is None) != (fr is None):
        errs.append(f"first_break {fp} != {fr}")
    elif fp:
        if fp["month"] != fr["month"] or fp["outflow_id"] != fr["outflow_id"] or not close(fp["shortfall"], fr["shortfall"]):
            errs.append(f"first_break {fp} != {fr}")
    gp = [(g["guard"], g["month"]) for g in py["guards"]]
    gr = [(g["guard"], g["month"]) for g in rs["guards"]]
    if gp != gr:
        errs.append(f"guards {gp} != {gr}")
    else:
        for a, b in zip(py["guards"], rs["guards"]):
            if not (close(a["amount"], b["amount"]) and close(a["total"], b["total"])):
                errs.append(f"guard amounts {a} != {b}")
    for t, (bp, br) in enumerate(zip(py["balances"], rs["balances"]), start=1):
        for k, v in bp.items():
            if not close(v, br.get(k, "NaN") if br.get(k) else "999999999"):
                errs.append(f"month {t} pool {k}: {v} != {br.get(k)}")
                break
    for t, (up, ur) in enumerate(zip(py["unfunded"], rs["unfunded"]), start=1):
        if len(up) != len(ur) or any(not close(a, b) for a, b in zip(up, ur)):
            errs.append(f"month {t} unfunded {up} != {ur}")
    return errs


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--random", type=int, default=1000)
    exe = "wb-verify.exe" if os.name == "nt" else "wb-verify"
    ap.add_argument("--bin", default=str(ROOT / "verify-rs" / "target" / "release" / exe))
    args = ap.parse_args()

    names, plans, expected = [], [], []
    for name, data, scen, horizon in cases(args.random):
        hh, _ = parse_household(data)
        plan = compile_plan(hh, scen, horizon)
        names.append(name)
        plans.append(json.dumps(plan))
        expected.append(core_view(simulate(plan)))
    proc = subprocess.run([args.bin, "simulate"], input="\n".join(plans) + "\n", capture_output=True,
                          text=True, check=True)
    got = [json.loads(line) for line in proc.stdout.splitlines() if line.strip()]
    assert len(got) == len(expected), f"rust returned {len(got)} results for {len(expected)} plans"
    failures = 0
    verdicts: dict[str, int] = {}
    for name, py, rs in zip(names, expected, got):
        verdicts[py["verdict"]] = verdicts.get(py["verdict"], 0) + 1
        errs = compare(py, rs)
        if errs:
            failures += 1
            if failures <= 10:
                print(f"MISMATCH {name}: " + "; ".join(errs[:3]))
    print(f"cross-checked {len(names)} runs ({args.random} random households): {failures} mismatches; verdicts {verdicts}")
    pf = portfolio_check(args.bin, args.random)
    sys.exit(1 if failures or pf else 0)


def portfolio_check(binary: str, n_random: int) -> int:
    params = A("money_check")["factor_model"]
    households = [d for _, d in seeded()] + [random_household(i) for i in range(n_random)]
    inputs, expected = [], []
    for data in households:
        hh, _ = parse_household(data)
        ids = {m.id for m in hh.internal_members}
        allv: dict[str, Decimal] = {}
        for a in hh.assets:
            if a.owner_id in ids:
                allv[asset_class(a)] = allv.get(asset_class(a), Decimal(0)) + a.value
        for vals in (allv, {c: v for c, v in allv.items() if c not in FINANCIAL_EXCLUDED}):
            v = {c: str(x) for c, x in vals.items()}
            inputs.append(json.dumps({"values": v, "params": params}))
            expected.append(portfolio_risk(v, params))
    proc = subprocess.run([binary, "portfolio"], input="\n".join(inputs) + "\n", capture_output=True,
                          text=True, check=True)
    got = [json.loads(line) for line in proc.stdout.splitlines() if line.strip()]
    assert len(got) == len(expected)
    tol = {"total": "0.01", "hhi": "0.0001", "diversification_score": "0.1", "volatility": "0.0001",
           "bad_year_loss": "1"}
    bad = 0
    for i, (py, rs) in enumerate(zip(expected, got)):
        errs = [f"{k} {py[k]} != {rs[k]}" for k, t in tol.items() if abs(Decimal(py[k]) - Decimal(rs[k])) > Decimal(t)]
        if errs:
            bad += 1
            if bad <= 10:
                print(f"PORTFOLIO MISMATCH #{i}: " + "; ".join(errs))
    print(f"cross-checked {len(expected)} Money Check portfolio risk calculations: {bad} mismatches")
    return bad


if __name__ == "__main__":
    main()
