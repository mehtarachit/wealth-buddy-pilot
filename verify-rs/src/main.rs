//! wb-verify CLI.
//!   wb-verify simulate   < plans.jsonl  > results.jsonl   (one compiled plan per line)
//!   wb-verify portfolio  < inputs.jsonl > risk.jsonl       (Money Check risk maths)
//!   wb-verify golden                                       (finance golden vectors)
use std::io::{self, BufRead, Write};

fn main() {
    let cmd = std::env::args().nth(1).unwrap_or_else(|| "help".into());
    match cmd.as_str() {
        "simulate" => {
            let stdin = io::stdin();
            let mut out = io::BufWriter::new(io::stdout());
            for line in stdin.lock().lines() {
                let line = line.expect("read line");
                if line.trim().is_empty() { continue; }
                let plan: serde_json::Value = serde_json::from_str(&line).expect("plan json");
                let res = wb_verify::sim::simulate(&plan);
                writeln!(out, "{}", res).unwrap();
            }
        }
        "portfolio" => {
            let stdin = io::stdin();
            let mut out = io::BufWriter::new(io::stdout());
            for line in stdin.lock().lines() {
                let line = line.expect("read line");
                if line.trim().is_empty() { continue; }
                let input: serde_json::Value = serde_json::from_str(&line).expect("portfolio json");
                writeln!(out, "{}", wb_verify::portfolio::risk(&input)).unwrap();
            }
        }
        "golden" => {
            let mut fail = 0;
            for (name, got, want) in wb_verify::finance::golden_report() {
                let ok = got == want;
                if !ok { fail += 1; }
                println!("{} {:<32} got {:>14} want {:>14}", if ok { "PASS" } else { "FAIL" }, name, got, want);
            }
            std::process::exit(if fail == 0 { 0 } else { 1 });
        }
        _ => {
            eprintln!("usage: wb-verify simulate < plans.jsonl | wb-verify portfolio < inputs.jsonl | wb-verify golden");
            std::process::exit(2);
        }
    }
}
