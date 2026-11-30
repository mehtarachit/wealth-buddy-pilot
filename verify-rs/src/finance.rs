//! Core finance functions (core.tvm, core.loans, core.returns) in rust_decimal.

use rust_decimal::prelude::*;
use rust_decimal::{Decimal, MathematicalOps, RoundingStrategy};

fn d(s: &str) -> Decimal {
    Decimal::from_str(s).expect("decimal literal")
}

/// Monthly rate from a nominal annual rate (loans and SIPs).
fn monthly(annual: Decimal) -> Decimal {
    annual / Decimal::from(12)
}

/// EMI = P r (1+r)^n / ((1+r)^n - 1); display rounding half-up to 2 dp.
pub fn loan_emi(principal: Decimal, annual_rate: Decimal, months: u32) -> Decimal {
    let r = monthly(annual_rate);
    let n = Decimal::from(months);
    let emi = if r.is_zero() {
        principal / n
    } else {
        let f = (Decimal::ONE + r).powi(months as i64);
        principal * r * f / (f - Decimal::ONE)
    };
    let mut e = emi.round_dp_with_strategy(2, RoundingStrategy::MidpointAwayFromZero);
    e.rescale(2);
    e
}

pub fn fv_lump(pv: Decimal, annual_rate: Decimal, years: u32) -> Decimal {
    pv * (Decimal::ONE + annual_rate).powi(years as i64)
}

/// FV of a monthly series; `due` = payments at the start of each month.
pub fn fv_annuity(pmt: Decimal, annual_rate: Decimal, months: u32, due: bool) -> Decimal {
    let r = monthly(annual_rate);
    if r.is_zero() {
        return pmt * Decimal::from(months);
    }
    let fv = pmt * (((Decimal::ONE + r).powi(months as i64) - Decimal::ONE) / r);
    if due { fv * (Decimal::ONE + r) } else { fv }
}

pub fn required_sip(target: Decimal, annual_return: Decimal, months: u32, due: bool) -> Decimal {
    target / fv_annuity(Decimal::ONE, annual_return, months, due)
}

/// Days since 1970-01-01 for a civil date (Howard Hinnant's algorithm).
pub fn days_from_civil(y: i64, m: i64, dd: i64) -> i64 {
    let y = if m <= 2 { y - 1 } else { y };
    let era = if y >= 0 { y } else { y - 399 } / 400;
    let yoe = y - era * 400;
    let mp = (m + 9) % 12;
    let doy = (153 * mp + 2) / 5 + dd - 1;
    let doe = yoe * 365 + yoe / 4 - yoe / 100 + doy;
    era * 146097 + doe - 719468
}

/// XIRR on actual/365 by bisection in f64 (cross-check only; tolerance 1e-6).
pub fn xirr(flows: &[(i64, f64)]) -> f64 {
    let t0 = flows.iter().map(|f| f.0).min().unwrap();
    let npv = |r: f64| -> f64 {
        flows.iter().map(|(dd, a)| a / (1.0 + r).powf((dd - t0) as f64 / 365.0)).sum()
    };
    let (mut lo, mut hi) = (-0.99_f64, 10.0_f64);
    for _ in 0..200 {
        let mid = (lo + hi) / 2.0;
        if npv(lo) * npv(mid) <= 0.0 { hi = mid } else { lo = mid }
    }
    (lo + hi) / 2.0
}

/// Generic money rounding: half-even to exactly 2 dp (scale padded, e.g. "0.00").
pub fn round2_even(x: Decimal) -> Decimal {
    let mut r = x.round_dp_with_strategy(2, RoundingStrategy::MidpointNearestEven);
    r.rescale(2);
    r
}

pub fn golden_report() -> Vec<(&'static str, String, &'static str)> {
    vec![
        ("T1 loan.emi 50L 8.5% 240m", loan_emi(d("5000000"), d("0.085"), 240).to_string(), "43391.16"),
        ("T2 loan.emi 10L 0% 12m", loan_emi(d("1000000"), d("0"), 12).to_string(), "83333.33"),
        ("T3 loan.emi 7.5L 10.5% 60m", loan_emi(d("750000"), d("0.105"), 60).to_string(), "16120.43"),
        ("T4 tvm.fv_lump", round2_even(fv_lump(d("100000"), d("0.07"), 10)).to_string(), "196715.14"),
        ("T5 tvm.fv_annuity due", round2_even(fv_annuity(d("10000"), d("0.12"), 120, true)).to_string(), "2323390.76"),
        ("T6 goal SIP", round2_even(required_sip(fv_lump(d("2000000"), d("0.08"), 15), d("0.10"), 180, true)).to_string(), "15180.59"),
    ]
}
