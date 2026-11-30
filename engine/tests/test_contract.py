"""Output contract (M1-02), coverage (M1-01), reproducibility (M1-09), no-LLM (M1-11)."""
import ast
import json
from importlib import resources
from pathlib import Path

import pytest

from wb_calc.compiler import packs
from wb_calc.survival import family_survival, run_json, survival_matrix

from conftest import demo_ids, load_demo, tiny

REQUIRED = {"calc_run_id", "verdict", "verdict_text", "horizon_months", "first_break", "guard_breaches",
            "margin", "reserve_exhaustion", "minimum_cash", "forced_sale_exposure", "unfunded_liabilities",
            "goals_at_risk", "recovery_path", "essentials_status", "timeline", "labels", "disclaimer_code",
            "engine_version", "assumption_set", "scenario_pack", "data_completeness"}


@pytest.mark.parametrize("hid", demo_ids())
def test_matrix_every_cell_returns_a_verdict(hid):
    mx = survival_matrix(load_demo(hid), 24)
    assert len(mx["rows"]) == len(packs()["order"]) == 17
    for row in mx["rows"]:
        for case in ("base", "severe", "extreme"):
            assert row["cases"][case]["verdict"] in {"survives", "survives_with_sacrifices", "does_not_survive"}


@pytest.mark.parametrize("tmpl", packs()["order"])
def test_output_contract(tmpl):
    r = family_survival(load_demo("re02-rao-bengaluru"), [{"template": tmpl, "case": "severe"}], 24)
    assert REQUIRED <= set(r)
    assert len(r["timeline"]) == 24 and len(r["essentials_status"]) == 24
    json.dumps(r)  # serialisable, no Decimals or floats left
    assert "float" not in {type(v).__name__ for v in r.values()}


def test_replay_is_byte_identical():
    h = load_demo("joshi-jaipur")
    sc = [{"template": "sandwich_squeeze", "case": "extreme"}]
    assert run_json(h, sc, 24) == run_json(h, sc, 24)


def test_input_change_changes_run_id():
    h = tiny()
    a = family_survival(h, [{"template": "unemployment", "case": "base"}], 6)["calc_run_id"]
    h["assets"][0]["value"] = "100001"
    b = family_survival(h, [{"template": "unemployment", "case": "base"}], 6)["calc_run_id"]
    assert a != b


def test_incomplete_never_guesses():
    h = tiny(members=[{"id": "m1", "name": "A", "age": 40}, {"id": "m2", "name": "B", "age": 38, "shares_data": False}])
    r = family_survival(h, [{"template": "unemployment", "case": "base"}], 6)
    assert r["verdict"] == "incomplete" and r["missing"] and "timeline" not in r


def test_compound_two_shocks():
    r = family_survival(load_demo("reddy-hyderabad"),
                        [{"template": "unemployment", "case": "severe"}, {"template": "medical_emergency", "case": "base", "start": 4}], 24)
    assert len(r["scenarios"]) == 2 and r["verdict"]


FORBIDDEN = {"socket", "http", "urllib", "requests", "httpx", "aiohttp", "openai", "anthropic", "langchain",
             "subprocess", "random"}


def test_engine_imports_no_network_or_llm():
    root = Path(resources.files("wb_calc"))
    for py in root.rglob("*.py"):
        if py.name == "synthetic.py":   # test-data generator, never used by the engine path
            continue
        tree = ast.parse(py.read_text())
        for node in ast.walk(tree):
            names = []
            if isinstance(node, ast.Import):
                names = [a.name.split(".")[0] for a in node.names]
            elif isinstance(node, ast.ImportFrom) and node.module and node.level == 0:
                names = [node.module.split(".")[0]]
            assert not (set(names) & FORBIDDEN), f"{py.name} imports {names}"
