import json
from importlib import resources

import pytest


def load_demo(hid: str) -> dict:
    return json.loads(resources.files("wb_calc").joinpath("data", "households", f"{hid}.json").read_text())


def demo_ids() -> list[str]:
    idx = json.loads(resources.files("wb_calc").joinpath("data", "households", "index.json").read_text())
    return [h["id"] for h in idx]


@pytest.fixture
def re02():
    return load_demo("re02-rao-bengaluru")


def tiny(**over) -> dict:
    """A hand-checkable household: one earner on Rs 50,000, essentials Rs 30,000,
    rent Rs 10,000, savings Rs 1,00,000, nothing else."""
    h = {
        "schema_version": "1.0", "id": "tiny", "tenant_id": "t-tiny", "label": "Tiny", "city": "Test",
        "as_of": "2026-12", "currency": "INR", "demo": True,
        "members": [{"id": "m1", "name": "Earner", "age": 35}],
        "relationships": [],
        "income_sources": [{"id": "i1", "member_id": "m1", "kind": "salary", "monthly_net": "50000"}],
        "assets": [{"id": "a1", "owner_id": "m1", "kind": "savings", "label": "Savings", "value": "100000"}],
        "liabilities": [], "policies": [],
        "obligations": [{"id": "o1", "category": "basic_living", "label": "Essentials", "monthly": "30000"},
                        {"id": "o2", "category": "housing", "label": "Rent", "monthly": "10000"}],
        "dependencies": [], "discretionary_monthly": "0", "goals": [],
    }
    h.update(over)
    return h
