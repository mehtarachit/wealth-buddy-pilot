use std::str::FromStr;
use rust_decimal::Decimal;
use serde_json::json;
use wb_verify::finance::*;
use wb_verify::sim::simulate;

fn d(s: &str) -> Decimal { Decimal::from_str(s).unwrap() }

#[test]
fn finance_golden_vectors() {
    for (name, got, want) in golden_report() {
        assert_eq!(got, want, "{name}");
    }
}

#[test]
fn emi_zero_rate() {
    assert_eq!(loan_emi(d("1000000"), d("0"), 12), d("83333.33"));
}

#[test]
fn xirr_t9() {
    let f = vec![
        (days_from_civil(2024, 1, 1), -100000.0),
        (days_from_civil(2024, 7, 1), -50000.0),
        (days_from_civil(2025, 1, 1), -50000.0),
        (days_from_civil(2026, 1, 1), 230000.0),
    ];
    assert!((xirr(&f) - 0.089256).abs() < 1e-6);
}

#[test]
fn t3_sold_at_crash_haircut_after_t1() {
    let plan = json!({"pools": [
        {"id": "household_cash", "tier": "T0", "value": "0", "guard": null, "classes": [1,2,3,4], "haircut": ["0"], "blocked": [], "available_from": 1},
        {"id": "fd", "tier": "T1", "value": "40000", "guard": null, "classes": [1,2,3,4], "haircut": ["0"], "blocked": [], "available_from": 1},
        {"id": "eq", "tier": "T3", "value": "500000", "guard": null, "classes": [1,2,3], "haircut": ["0.4"], "blocked": [], "available_from": 1}],
        "months": [{"t": 1, "cash_in": [], "outflows": [{"id": "o", "class": 1, "category": "basic_living", "amount": "100000", "policy_id": null}]}]});
    let r = simulate(&plan);
    assert_eq!(r["verdict"], "survives");
    assert_eq!(r["balances"][0]["eq"], "400000.00");
    assert_eq!(r["balances"][0]["fd"], "0.00");
}

#[test]
fn term_premium_lapse_skips_claim() {
    let plan = json!({"pools": [{"id": "household_cash", "tier": "T0", "value": "0", "guard": null, "classes": [1,2,3,4], "haircut": ["0","0"], "blocked": [], "available_from": 1}],
        "months": [
          {"t": 1, "cash_in": [], "outflows": [{"id": "prem", "class": 2, "category": "term_life_premium", "amount": "1000", "policy_id": "p"}]},
          {"t": 2, "cash_in": [{"id": "claim", "amount": "500000", "requires_policy": "p"}], "outflows": [{"id": "prem", "class": 2, "category": "term_life_premium", "amount": "1000", "policy_id": "p"}]}]});
    let r = simulate(&plan);
    assert_eq!(r["verdict"], "survives_with_sacrifices");
    assert_eq!(r["guards"][0]["guard"], "G2");
    assert_eq!(r["balances"][1]["household_cash"], "0.00");
}
