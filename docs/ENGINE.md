# wb_calc engine specification (pilot)

This is the contract both implementations follow: the Python engine (`engine/wb_calc`) and the
independent Rust verifier (`verify-rs`). Blueprint references are to *Wealth Buddy blueprint v1.2*.

## 1. Rules

- `Decimal` only, never float. Money in JSON is a decimal string. Rounding only at output:
  generic money half-even to 2 dp; EMI display half-up to 2 dp (blueprint 11.1).
- No network, LLM or randomness imports inside the engine path (CI static check, M1-11).
- Every run has `calc_run_id = "run_" + sha256(household, request, versions)[:24]`. The result is
  canonical JSON; replaying the same input is byte-identical (M1-09).

## 2. Pipeline

```
household JSON ──parse_household()──► Household (validated, one schema)
                                         │
scenario packs (data/scenarios.json) ──► compile_plan() ──► monthly plan (plain JSON)
assumption set (data/assumptions.json) ┘                      │
                                                 ┌────────────┴────────────┐
                                           simulate() (Python)     wb-verify simulate (Rust)
                                                 │                         │
                                           family_survival() ◄── compared ±₹1 in CI (M1-12)
                                           (verdict, margin, timeline, trace)
```

## 3. Snapshot formulas (blueprint 5.3)

| Metric | Definition |
|---|---|
| Crisis need | `N = E_ess + O + P + E_disc × (1 − c)`, c = 0.8 |
| Core liquidity | `L_core = Σ over T0..T2 of value × (1 − normal haircut)` (education- and retirement-earmarked assets excluded) |
| Static runway | `L_core / (N − I_residual)`; residual = income of everyone except the main earner |
| EF target | `M × (E_ess + O + P)`, `M = clamp(6 + adjustments, 6, 24)` (D-10 provisional) |

Golden vectors: blueprint 11.3 T1–T10, T16–T20 and RE-02 (`engine/tests/test_finance_golden.py`, `test_re02.py`).

## 4. Monthly plan (the contract between compiler and simulator)

```json
{
  "horizon": 24,
  "pools": [{"id": "household_cash", "tier": "T0", "value": "0", "guard": null,
             "classes": [1,2,3,4], "haircut": ["0", ...one per month], "blocked": [], "available_from": 1}, ...],
  "months": [{"t": 1, "label": "2027-01",
              "cash_in":  [{"id": "i1", "kind": "income|conditional", "amount": "180000", "requires_policy": null}],
              "outflows": [{"id": "o1", "class": 1, "category": "basic_living", "amount": "70000",
                            "members": ["m1"], "policy_id": null}]}]
}
```

**Pool order** (the funding order, blueprint 5.8): `household_cash` (surplus sink), T0, T1, T2, T3
(equity at the month's haircut, crash haircut while a market shock is active), education corpus
(guard G5), rule-released EPF (guard G1, only after the rule's waiting period for an unemployed member).
T4 and retirement-earmarked assets are never pools; they are listed as "shown, never counted".

**Outflow classes**: 1 protected essentials (ordered basic living, hospital, care, health premiums,
housing, education: D-15 provisional); 2 term-life premiums; 3 other debt and unprotected costs;
4 discretionary (cut 80% from the scenario start). Classes 1–2 may draw any pool; class 3 T0–T3;
class 4 T0–T2 only.

## 5. Simulator (both implementations)

For each month `t`:

1. `cash = Σ cash_in` (skip an entry whose `requires_policy` has lapsed).
2. For each outflow in plan order: skip it if its `policy_id` has lapsed. Pay from `cash`. Then for
   each pool in order that serves this class, is not blocked in `t`, has `t ≥ available_from` and
   value > 0: with haircut `h`, net available = `value × (1 − h)`. If that is ≤ need, sell it all;
   otherwise sell gross `need / (1 − h)`. Remaining need > ₹0.005 is **unfunded**.
3. A draw from a `G1` pool breaches G1; a draw from a `G5` pool for a non-education outflow breaches G5.
   An unfunded class-2 outflow breaches G2 and lapses that policy from this month.
4. Leftover cash is added to `household_cash`.

**Verdict**: any class-1 unfunded amount → `does_not_survive` (first break = first such outflow);
else any guard breach → `survives_with_sacrifices`; else `survives`. An adult who has not shared data
gives `incomplete` before anything is simulated.

**Margin** (Python only): the smallest extra opening cash, to the next ₹1,000, that turns the verdict
into `survives` (bisection; cash has no haircut so the verdict is monotone in it, property-tested).

## 6. Composition (blueprint 5.5)

Several scenarios (or a compound) are expanded into primitive shocks, shifted to their start month,
and merged: lowest income factor wins, highest haircut and inflation win, lumps add.

Primitive shock types: `income`, `severance`, `expense`, `lump`, `new_obligation`, `medical_event`,
`market`, `friction`, `death`, `care_cost`, `guarantee_called`, `support_withdrawn`. They cover the
blueprint's eight shock families (income, expense, lump, market, liquidity friction, cover change,
conditional inflow, household structure).

## 7. Known simplifications (all labelled [A] in the assumption set)

- Assets earn nothing during the stress test; baseline inflation is 0 unless a scenario adds a shock.
- Health sum insured is tracked per horizon, not per policy year; deductibles and room-rent limits are
  folded into the non-payable share.
- The T2 "capped" share of core runway is not applied.
- Personal accident and critical-illness payouts are not modelled yet.
- Old-age care (scenario 14) is Phase 2.


## Money Check

The Money Check (liquidity, diversification, risk profile, savings pressures, protection and life stages) reads the same household schema and assumption set. Its formulas are in [MONEY_CHECK.md](MONEY_CHECK.md).
