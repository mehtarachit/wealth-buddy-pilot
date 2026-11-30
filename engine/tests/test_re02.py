"""RE-02 golden household (blueprint 5.6): snapshot formulas and static runway."""
from decimal import Decimal

from wb_calc.model import parse_household
from wb_calc.survival import l_core, snapshot, static_runway


def test_crisis_need_and_l_core(re02):
    hh, _ = parse_household(re02)
    s = snapshot(hh)
    assert s["crisis_need_N"] == "136000.00"
    assert s["L_core"] == "895000.00"


def test_ef_target_v12(re02):
    hh, _ = parse_household(re02)
    s = snapshot(hh)
    assert s["ef_target"]["M"] == 10            # 6 + 4 single dominant earner (D-10 provisional)
    assert s["ef_target"]["amount"] == "1360000.00"


def test_static_runway_vectors():
    lc = l_core([("savings", "300000"), ("fd", "400000"), ("liquid_fund", "200000")])
    assert lc == Decimal("895000")
    # A loses job, B intact: burn 76,000
    assert static_runway(lc, "136000", "60000").quantize(Decimal("0.1")) == Decimal("11.8")
    assert static_runway(lc, "136000", "60000", "360000").quantize(Decimal("0.1")) == Decimal("16.5")
    # AI correction: B -30% -> burn 94,000; severance kept; extended adds equity at -45%
    assert static_runway(lc, "136000", "42000", "360000").quantize(Decimal("0.1")) == Decimal("13.4")
    ext = Decimal("1500000") * Decimal("0.55")
    assert static_runway(lc, "136000", "42000", Decimal("360000") + ext).quantize(Decimal("0.1")) == Decimal("22.1")


def test_snapshot_static_runway_matches(re02):
    hh, _ = parse_household(re02)
    s = snapshot(hh)["static_runway_primary_job_loss"]
    assert s["monthly_burn"] == "76000.00"
    assert s["core_months"] == "11.8"
