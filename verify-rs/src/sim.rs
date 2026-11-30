//! Independent monthly survival simulator. Rules: docs/ENGINE.md, "Simulator".

use std::collections::{BTreeMap, HashMap};
use std::str::FromStr;

use rust_decimal::Decimal;
use serde_json::{json, Value};

use crate::finance::round2_even;

fn dec(v: &Value) -> Decimal {
    match v {
        Value::String(s) => Decimal::from_str(s).or_else(|_| Decimal::from_scientific(s)).expect("money string"),
        Value::Number(n) => Decimal::from_str(&n.to_string()).expect("number"),
        _ => Decimal::ZERO,
    }
}

struct Pool {
    id: String,
    value: Decimal,
    guard: Option<String>,
    classes: Vec<i64>,
    haircut: Vec<Decimal>,
    blocked: Vec<i64>,
    available_from: i64,
}

#[derive(Default, Clone)]
struct Guard {
    month: i64,
    amount: Decimal,
    total: Decimal,
}

/// Runs a plan and returns the comparison view (same shape as Python's `core_view`).
pub fn simulate(plan: &Value) -> Value {
    let eps = Decimal::from_str("0.005").unwrap();
    let mut pools: Vec<Pool> = plan["pools"].as_array().unwrap().iter().map(|p| Pool {
        id: p["id"].as_str().unwrap().to_string(),
        value: dec(&p["value"]),
        guard: p["guard"].as_str().map(|s| s.to_string()),
        classes: p["classes"].as_array().unwrap().iter().map(|c| c.as_i64().unwrap()).collect(),
        haircut: p["haircut"].as_array().unwrap().iter().map(dec).collect(),
        blocked: p["blocked"].as_array().map(|b| b.iter().map(|x| x.as_i64().unwrap()).collect()).unwrap_or_default(),
        available_from: p["available_from"].as_i64().unwrap_or(1),
    }).collect();

    let mut lapsed: HashMap<String, i64> = HashMap::new();
    let mut guards: BTreeMap<String, Guard> = BTreeMap::new();
    let mut first_break: Option<Value> = None;
    let mut balances_out = Vec::new();
    let mut unfunded_out = Vec::new();

    for m in plan["months"].as_array().unwrap() {
        let t = m["t"].as_i64().unwrap();
        let mut cash = Decimal::ZERO;
        for c in m["cash_in"].as_array().unwrap() {
            if let Some(rp) = c["requires_policy"].as_str() {
                if lapsed.contains_key(rp) {
                    continue;
                }
            }
            cash += dec(&c["amount"]);
        }
        let mut month_unfunded = Vec::new();
        for o in m["outflows"].as_array().unwrap() {
            let class = o["class"].as_i64().unwrap();
            let category = o["category"].as_str().unwrap_or("");
            let pid = o["policy_id"].as_str();
            if let Some(p) = pid {
                if lapsed.contains_key(p) {
                    month_unfunded.push(Decimal::ZERO);
                    continue;
                }
            }
            let mut need = dec(&o["amount"]);
            let from_cash = if cash < need { cash } else { need };
            cash -= from_cash;
            need -= from_cash;
            for p in pools.iter_mut() {
                if need <= Decimal::ZERO {
                    break;
                }
                if !p.classes.contains(&class) || t < p.available_from || p.blocked.contains(&t)
                    || p.value <= Decimal::ZERO {
                    continue;
                }
                let h = p.haircut[(t - 1) as usize];
                let keep = Decimal::ONE - h;
                let net_avail = p.value * keep;
                let (gross, net) = if net_avail <= need { (p.value, net_avail) } else { (need / keep, need) };
                p.value -= gross;
                need -= net;
                let breach = match p.guard.as_deref() {
                    Some("G1") => true,
                    Some("G5") => category != "education",
                    _ => false,
                };
                if breach {
                    let g = guards.entry(p.guard.clone().unwrap()).or_insert(Guard { month: t, ..Default::default() });
                    if g.month == t { g.amount += net; }
                    g.total += net;
                }
            }
            let unfunded = if need > eps { need } else { Decimal::ZERO };
            if unfunded > Decimal::ZERO {
                if class == 1 && first_break.is_none() {
                    first_break = Some(json!({"month": t, "outflow_id": o["id"],
                                              "shortfall": round2_even(unfunded).to_string()}));
                }
                if class == 2 {
                    let g = guards.entry("G2".into()).or_insert(Guard { month: t, ..Default::default() });
                    if g.month == t { g.amount += unfunded; }
                    g.total += unfunded;
                    if let Some(p) = pid { lapsed.insert(p.to_string(), t); }
                }
            }
            month_unfunded.push(unfunded);
        }
        if cash > Decimal::ZERO {
            pools[0].value += cash;
        }
        let mut b = serde_json::Map::new();
        for p in &pools {
            b.insert(p.id.clone(), json!(round2_even(p.value).to_string()));
        }
        balances_out.push(Value::Object(b));
        unfunded_out.push(json!(month_unfunded.iter().map(|u| round2_even(*u).to_string()).collect::<Vec<_>>()));
    }

    let verdict = if first_break.is_some() { "does_not_survive" }
                  else if !guards.is_empty() { "survives_with_sacrifices" } else { "survives" };
    let mut gl: Vec<(i64, String, Guard)> = guards.into_iter().map(|(k, g)| (g.month, k, g)).collect();
    gl.sort_by(|a, b| (a.0, &a.1).cmp(&(b.0, &b.1)));
    json!({
        "verdict": verdict,
        "first_break": first_break,
        "guards": gl.iter().map(|(m, k, g)| json!({"guard": k, "month": m,
            "amount": round2_even(g.amount).to_string(), "total": round2_even(g.total).to_string()})).collect::<Vec<_>>(),
        "balances": balances_out,
        "unfunded": unfunded_out,
    })
}
