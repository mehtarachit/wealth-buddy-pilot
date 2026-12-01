"""Build the static web app into dist/ (GitHub Pages, any static host).

dist/ = web/* + wb_calc_bundle.json (the engine's Python source and data, loaded
into Pyodide in the browser) + precomputed.json (a first result so the page shows
real numbers before the engine finishes loading).

Usage: python scripts/build_web.py [--out dist]
"""
from __future__ import annotations

import argparse
import json
import shutil
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "engine"))

DEFAULT_HH = "re02-rao-bengaluru"
DEFAULT_SCEN = [{"template": "ai_correction", "case": "severe", "start": 1}]


def bundle() -> dict:
    pkg = ROOT / "engine" / "wb_calc"
    files = {}
    for p in sorted(pkg.rglob("*")):
        if p.is_file() and p.suffix in (".py", ".json") and "__pycache__" not in p.parts:
            files["wb_calc/" + p.relative_to(pkg).as_posix()] = p.read_text(encoding="utf-8")
    files["bridge.py"] = (ROOT / "web" / "bridge.py").read_text(encoding="utf-8")
    return {"files": files}


def precomputed() -> dict:
    from wb_calc.money_check import money_check
    from wb_calc.survival import family_survival, list_scenarios, survival_matrix, versions

    def load(folder):
        base = ROOT / "engine" / "wb_calc" / "data" / folder
        idx = json.loads((base / "index.json").read_text())
        return [json.loads((base / f"{h['id']}.json").read_text()) for h in idx]
    hhs, personas = load("households"), load("personas")
    default = next(h for h in hhs if h["id"] == DEFAULT_HH)
    return {"households": hhs, "personas": personas, "scenarios": list_scenarios(), "versions": versions(),
            "money_checks": {h["id"]: money_check(h) for h in personas + hhs},
            "default": {"household_id": DEFAULT_HH, "scenarios": DEFAULT_SCEN, "horizon": 24,
                        "run": family_survival(default, DEFAULT_SCEN, 24),
                        "matrix": survival_matrix(default, 24)}}


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--out", default=str(ROOT / "dist"))
    ap.add_argument("--env", default="local", choices=["local", "dev", "prod"])
    args = ap.parse_args()
    out = Path(args.out)
    if out.exists():
        shutil.rmtree(out)
    shutil.copytree(ROOT / "web", out, ignore=shutil.ignore_patterns("__pycache__"))
    (out / "wb_calc_bundle.json").write_text(json.dumps(bundle()), encoding="utf-8")
    pre = precomputed()
    pre["environment"] = args.env
    (out / "precomputed.json").write_text(json.dumps(pre), encoding="utf-8")
    (out / ".nojekyll").write_text("")
    print(f"built {out}")


if __name__ == "__main__":
    main()
