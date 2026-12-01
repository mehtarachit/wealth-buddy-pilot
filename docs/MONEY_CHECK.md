# Money Check

> Education only. Synthetic or self-entered data. Not investment, tax or insurance advice.
> Every threshold and weight below is a provisional assumption (label **A**) in
> `engine/wb_calc/data/assumptions.json → money_check`, waiting for reviewer sign-off (D-11).

The Money Check answers the questions a family asks before a crisis ever happens:

- **Why does the money not stay?** The pressures that eat a salary: EMIs, rent in a premium area, school fees,
  lifestyle creep, supporting parents in the hometown, one earner carrying everyone, spending that relies on the
  bonus, rolled-over credit cards, peer and status pressure, business money mixed with family money.
- **Is there enough cash to reach?** Liquidity against the same emergency-fund target the survival test uses.
- **Is the money spread well?** Diversification across 13 asset classes, concentration warnings (crypto, employer
  stock, property, same sector as the job) and the size of a 1-in-20 bad year.
- **How much risk can this family take?** Risk *capacity* from the finances, risk *tolerance* from six questions,
  and the lower of the two as the profile, with an education range per asset type.
- **Is the family protected?** Life cover against human-life value per earner; health cover against a city-tier benchmark.
- **What matters at each age?** A life stage and focus for every member from 0 to 100+.

## One schema, one engine

The Money Check reads the **same household JSON** as the survival test (`engine/wb_calc/model.py`), plus an
optional `profile` block. It runs in `wb_calc.money_check` (Python, Decimal), in the browser through Pyodide, in the
API (`GET /v1/households/{id}/money-check`) and on the command line. The survival test ignores the profile.

New asset kinds, usable by both the Money Check and the survival test:

| Kind | Tier | Haircut normal / in a market shock | Notes |
|---|---|---|---|
| `crypto` (`coin`: BTC, ETH, DOGE, other) | T3 | 15% / 65%, or the equity shock if larger | Optional `units` × `unit_price` as entered; no prices are fetched |
| `employer_stock` | T3 | 10% / follows equity (tech shock when `theme` is tech) | RSUs and ESOPs |
| `land` (`co_owned` flag) | T4 | never sold in a crisis | e.g. ancestral land in the hometown |

Profile fields: per member `occupation` (central or state government, defence, PSU Maharatna, Navratna, Miniratna,
other PSU, top global firm, large MNC, large Indian company, SME, startup, own business, own practice, gig, farming,
retired, homemaker, student, between jobs), `employer`, `school_tier`, `lives` (with the family, in the hometown,
elsewhere), `gender`, `marital_status`, `education`; per household `city_tier` (1 to 4), `locality`,
`premium_locality`, `home`, `lifestyle` (ten monthly spending lines), `credit_card_revolving`, `business`
(turnover, tonnes sold a year, net margin, personal guarantee) and `risk_answers` (six questions, 1 to 5).

## Fairness rule

**Gender, marital status and education never change any score.** They are recorded for context only. A test
(`test_fairness_personal_attributes_change_nothing`) changes each of them across every value and checks that every
result is identical. Marital status and children matter only through the actual people and costs in the household.

## Formulas

**Liquidity.** `liquid_now = L_core` (T0 to T2 after normal haircuts). `months = liquid_now / (E_ess + O + P)`.
Target `M` months is the survival test's emergency-fund multiplier (D-10). Levels: Strong (≥ M), Building
(≥ M/2), Thin (≥ 1 month), Critical (< 1 month).

**Risk maths (single-factor model).** For class weights `w_i`, market betas `b_i`, specific volatilities `e_i`
and market volatility `s` (18%):

```
variance  = (Σ w_i b_i)² s² + Σ (w_i e_i)²        volatility = √variance
HHI       = Σ w_i²                               diversification = (1 − HHI) / (1 − 1/K) × 100, K = 13 classes
bad year  = total × 1.645 × volatility          (a 1-in-20 bad year)
```

The Rust verifier (`verify-rs/src/portfolio.rs`) implements this independently, and `scripts/crosscheck.py` compares
both on every seeded household and persona plus 1,000 random households, for all assets and for financial assets only.

**Risk capacity (0 to 100).** Years ahead by the main earner's age (up to 25), income stability weighted by income
(up to 20; government and Maharatna PSU score highest, gig and startup lowest, variable pay halves its share),
emergency fund (up to 15), EMI share of income (up to 10), dependants per earner (up to 10), life cover for the
main earner (up to 10), family health cover (up to 5).

**Risk tolerance (0 to 100).** Six answers on a 1 to 5 scale, rescaled. **Profile** = the lower band of capacity
and tolerance: Conservative (< 25), Moderately conservative (< 45), Balanced (< 65), Growth (< 80), Aggressive.

**Education ranges** per profile for equity, fixed income and cash, gold and crypto (crypto 0% for Conservative, at
most 5% for Aggressive). Equity counts equity funds, stocks and employer stock in full, hybrid funds at 60%, NPS and
ULIPs at 50%.

**Savings pressures.** Each is a share of monthly take-home income, flagged *Watch* or *Act now* against the
thresholds in the assumption set (for example EMIs above 30% or 40%, school fees above 10% or 15%, lifestyle
above 15% or 25%, a savings rate below 10%). Peer and status pressure is flagged when two or more of these appear
together: a premium locality, colleagues at top global firms, a premium or international school, clubs and cars.

**Protection.** Life cover need per earner = human-life value to age 60 (8% discount, 6% income growth; the same
`hlv_life_need` as the planning tools) plus that earner's share of loans, minus their share of liquid and market
assets. Health cover benchmark: ₹25 lakh (Tier 1), ₹15 lakh (Tier 2), ₹10 lakh (Tier 3 and 4).

**Crypto.** Holdings by coin, share of financial assets, the loss at the 65% crash assumption and an assumed yearly
swing per coin. Tax note: virtual digital assets are taxed at a flat 30% with 1% TDS on transfers and no loss
set-off (Finance Act 2022 rules). Re-verify under the Income-tax Act 2025 before relying on them.

## Personas

`engine/wb_calc/data/personas/` (generated by `scripts/make_personas.py`), all synthetic:

| Persona | Shows |
|---|---|
| Kapoor family, Nariman Point, Mumbai | ₹10 lakh a month, investment banking and consulting careers, international school, RSUs and crypto, and still a negative savings rate |
| Nair family, Maharatna PSU engineer, Bhopal | Very stable income, conservative, cash-heavy |
| Agarwal family, steel trading, Raipur | ₹30 crore turnover, 6,000 tonnes a year, personal guarantee, three generations including a one-year-old |
| Priya, startup engineer, Bengaluru | 26 and single, 30% of savings in crypto, ESOPs, supports parents, rolls over a credit card |
| Pillai family, retired, Thrissur | Pension and deposits, and a 96-year-old mother in care |

## Not in the pilot

Live crypto or market prices, portfolio import from a broker or CAS, product names, tax optimisation and any
personalised recommendation. Those need the advice-model decision (D-01) and a regulated route.
