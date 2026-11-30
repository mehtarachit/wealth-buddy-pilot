"""One schema + household dependency model validation (blueprint 8.8, 9.3)."""
import copy

import pytest

from wb_calc.model import ValidationError, completeness, parse_household

from conftest import demo_ids, load_demo, tiny


def codes(exc):
    return {e["code"] for e in exc.value.errors}


@pytest.mark.parametrize("hid", demo_ids())
def test_all_demo_households_valid(hid):
    hh, _ = parse_household(load_demo(hid))
    assert hh.demo is True


def test_float_money_rejected():
    h = tiny()
    h["assets"][0]["value"] = 100000.0
    with pytest.raises(ValidationError) as e:
        parse_household(h)
    assert "invalid_money" in codes(e)


def test_ai_inferred_rejected():
    h = tiny()
    h["income_sources"][0]["provenance"] = "ai_inferred"
    with pytest.raises(ValidationError) as e:
        parse_household(h)
    assert "unaccepted_ai_value" in codes(e)


def test_unprotecting_essential_needs_reason():
    h = tiny()
    h["obligations"][1]["protected"] = False
    with pytest.raises(ValidationError) as e:
        parse_household(h)
    assert "unprotect_reason_required" in codes(e)
    h["obligations"][1]["unprotect_reason"] = "We can move in with family"
    parse_household(h)


def test_dependency_shares_over_100_rejected():
    h = tiny(members=[{"id": "m1", "name": "A", "age": 40}, {"id": "m2", "name": "B", "age": 38},
                      {"id": "m3", "name": "C", "age": 70}])
    h["dependencies"] = [{"provider_id": "m1", "dependant_id": "m3", "kind": "care", "share": "0.7"},
                         {"provider_id": "m2", "dependant_id": "m3", "kind": "care", "share": "0.4"}]
    with pytest.raises(ValidationError) as e:
        parse_household(h)
    assert "share_exceeds_100" in codes(e)


def test_unfunded_dependency_reported_not_assumed():
    h = tiny(members=[{"id": "m1", "name": "A", "age": 40}, {"id": "m3", "name": "C", "age": 70}])
    h["dependencies"] = [{"provider_id": "m1", "dependant_id": "m3", "kind": "care", "share": "0.6"}]
    _, warnings = parse_household(h)
    assert any(w["code"] == "unfunded_dependency" for w in warnings)


def test_funder_shares_over_100_rejected():
    h = tiny()
    h["obligations"][0]["funders"] = [{"payer_id": "m1", "share": "0.8"}, {"payer_id": "m1", "share": "0.3"}]
    with pytest.raises(ValidationError) as e:
        parse_household(h)
    assert "share_exceeds_100" in codes(e)


def test_liability_must_carry_one_obligation():
    h = tiny()
    h["liabilities"] = [{"id": "l1", "kind": "personal_loan", "label": "PL", "emi": "5000", "outstanding": "100000",
                         "parties": [{"member_id": "m1", "role": "borrower"}]}]
    with pytest.raises(ValidationError) as e:
        parse_household(h)
    assert "liability_needs_one_obligation" in codes(e)


def test_unknown_member_reference():
    h = tiny()
    h["assets"][0]["owner_id"] = "nobody"
    with pytest.raises(ValidationError) as e:
        parse_household(h)
    assert "unknown_member" in codes(e)


def test_unshared_adult_makes_incomplete():
    h = tiny(members=[{"id": "m1", "name": "A", "age": 40}, {"id": "m2", "name": "B", "age": 38, "shares_data": False}])
    hh, _ = parse_household(h)
    comp, missing = completeness(hh)
    assert str(comp) == "0.50" and missing
