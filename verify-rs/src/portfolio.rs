//! Portfolio risk maths for the Money Check, written independently from the
//! rules in docs/MONEY_CHECK.md (single-factor model).
//!
//!   weight_i  = value_i / total
//!   variance  = (sum w_i beta_i)^2 * market_vol^2 + sum (w_i * idio_i)^2
//!   HHI       = sum w_i^2
//!   score     = (1 - HHI) / (1 - 1/K) * 100, K = number of model classes
//!   bad year  = total * z * sqrt(variance)

use rust_decimal::prelude::*;
use rust_decimal::{Decimal, MathematicalOps, RoundingStrategy};
use serde_json::{json, Value};

fn dec(v: &Value) -> Decimal {
    match v {
        Value::String(s) => Decimal::from_str(s).expect("decimal string"),
        Value::Number(n) => Decimal::from_str(&n.to_string()).expect("number"),
        _ => panic!("expected a decimal, got {v}"),
    }
}

fn fixed(x: Decimal, dp: u32) -> String {
    let mut r = x.round_dp_with_strategy(dp, RoundingStrategy::MidpointNearestEven);
    r.rescale(dp);
    r.to_string()
}

pub fn risk(input: &Value) -> Value {
    let params = &input["params"];
    let classes = params["classes"].as_object().expect("classes");
    let k = Decimal::from(classes.len() as u64);
    let s = dec(&params["market_vol"]);
    let z = dec(&params["bad_year_z"]);
    let mut items: Vec<(String, Decimal)> = input["values"]
        .as_object()
        .expect("values")
        .iter()
        .map(|(c, v)| (c.clone(), dec(v)))
        .filter(|(_, v)| *v > Decimal::ZERO)
        .collect();
    items.sort_by(|a, b| a.0.cmp(&b.0));
    let total: Decimal = items.iter().map(|(_, v)| *v).sum();
    if total.is_zero() {
        return json!({"total": "0.00", "hhi": "0", "diversification_score": "0", "volatility": "0", "bad_year_loss": "0.00"});
    }
    let mut beta_sum = Decimal::ZERO;
    let mut idio_sum = Decimal::ZERO;
    let mut hhi = Decimal::ZERO;
    for (c, v) in &items {
        let w = *v / total;
        let spec = &classes[c.as_str()];
        beta_sum += w * dec(&spec["beta"]);
        let e = w * dec(&spec["idio"]);
        idio_sum += e * e;
        hhi += w * w;
    }
    let var = beta_sum * beta_sum * s * s + idio_sum;
    let vol = var.sqrt().expect("non-negative variance");
    let score = (Decimal::ONE - hhi) / (Decimal::ONE - Decimal::ONE / k) * Decimal::from(100);
    json!({
        "total": fixed(total, 2),
        "hhi": fixed(hhi, 4),
        "diversification_score": fixed(score, 1),
        "volatility": fixed(vol, 4),
        "bad_year_loss": fixed(total * z * vol, 2),
    })
}

#[cfg(test)]
mod tests {
    use super::*;

    #[test]
    fn two_equal_classes() {
        let input = json!({"values": {"cash": "500", "equity": "500"},
            "params": {"market_vol": "0.2", "bad_year_z": "2",
                "classes": {"cash": {"beta": "0", "idio": "0"}, "equity": {"beta": "1", "idio": "0"}}}});
        let r = risk(&input);
        // beta 0.5 -> vol 0.1; HHI 0.5; K=2 -> score 100; loss 1000*2*0.1 = 200
        assert_eq!(r["volatility"], "0.1000");
        assert_eq!(r["hhi"], "0.5000");
        assert_eq!(r["diversification_score"], "100.0");
        assert_eq!(r["bad_year_loss"], "200.00");
    }
}
