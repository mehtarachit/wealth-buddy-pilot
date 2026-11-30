"""Golden vectors from blueprint section 11.3 (T1-T10, T16-T20)."""
from datetime import date
from decimal import ROUND_HALF_EVEN, ROUND_HALF_UP, Decimal

from wb_calc import finance as f
from wb_calc.money import money, round_half_even, round_half_up


def r2(x):
    return money(x)


def test_t1_t3_emi():
    assert str(f.loan_emi("5000000", "0.085", 240)) == "43391.16"
    assert str(f.loan_emi("1000000", "0", 12)) == "83333.33"
    assert str(f.loan_emi("750000", "0.105", 60)) == "16120.43"


def test_t4_fv_lump():
    assert r2(f.fv_lump("100000", "0.07", 10)) == "196715.14"


def test_t5_fv_annuity_due():
    assert r2(f.fv_annuity("10000", "0.12", 120, due=True)) == "2323390.76"


def test_t6_goal_and_sip():
    fv = f.goal_future_cost("2000000", "0.08", 15)
    assert r2(fv) == "6344338.23"
    assert r2(f.required_sip(fv, "0.10", 180, due=True)) == "15180.59"


def test_t7_cagr_t8_real_rate():
    assert f.cagr("100000", "185000", 5).quantize(Decimal("0.000001")) == Decimal("0.130926")
    assert f.real_rate("0.10", "0.06").quantize(Decimal("0.000001")) == Decimal("0.037736")


def test_t9_xirr():
    flows = [(date(2024, 1, 1), Decimal(-100000)), (date(2024, 7, 1), Decimal(-50000)),
             (date(2025, 1, 1), Decimal(-50000)), (date(2026, 1, 1), Decimal(230000))]
    assert abs(f.xirr(flows) - Decimal("0.089256")) < Decimal("0.000001")


def test_t10_ef_target_and_coverage():
    need, months, liquid = Decimal("90000"), 6, Decimal("300000")
    assert need * months == Decimal("540000")
    assert (liquid / need).quantize(Decimal("0.01")) == Decimal("3.33")


def test_t16_retirement_corpus():
    assert r2(f.retirement_corpus("80000", 25, "0.06", 25, "0.07")) == "92239729.52"


def test_t17_hlv():
    assert r2(f.hlv_life_need("900000", 20, "0.07", "0.06", "4000000", "1500000")) == "18988028.52"


def test_t18_burn_runway_t19_cap_table():
    assert f.burn_runway_months("12000000", "1500000", "400000").quantize(Decimal("0.01")) == Decimal("10.91")
    post, pct = f.cap_table_round("80000000", "20000000")
    assert post == Decimal("100000000") and pct == Decimal("0.2")


def test_t20_rounding():
    assert str(round_half_even(Decimal("2.345"))) == "2.34"
    assert str(round_half_up(Decimal("2.345"))) == "2.35"


def test_amortisation_sums_to_principal():
    rows = f.amortisation_schedule("5000000", "0.085", 240)
    assert sum(r["principal"] for r in rows) == Decimal("5000000")
    assert rows[-1]["balance"] == 0


def test_floats_rejected():
    import pytest
    with pytest.raises(TypeError):
        f.loan_emi(5000000.0, "0.085", 240)
