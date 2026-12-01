# Wealth Buddy: pilot

> **Demo only.** Synthetic Indian households, no real financial data. Every result is a stress test,
> not a prediction, and nothing here is investment, tax or insurance advice.

**Live app:** https://mehtarachit.github.io/wealth-buddy-pilot/ (GitHub Pages; the Python engine runs in your browser)

The pilot answers the blueprint's Milestone 1 question:

> *Can a whole family get through a prolonged financial crisis without sacrificing essential
> healthcare, education, housing and long-term financial security?*

On top of that it now has a **Money Check**: why a family's money doesn't stay, whether it has enough cash to
reach, whether its savings are spread well (including Bitcoin, Ethereum and Dogecoin), how much risk it can carry
and what matters for each member from age 0 to 100+. See [docs/MONEY_CHECK.md](docs/MONEY_CHECK.md).

It is built foundations-first, as the blueprint asks. There is one schema, one household dependency
model and one deterministic engine with tests. A Rust implementation checks that engine
independently, and an API with security defaults sits on top. The web app comes last and uses the
same engine.

| Part | Where | What it is |
|---|---|---|
| **wb_calc** (Python) | `engine/` | The single engine. It contains the data model and dependency graph, a scenario compiler, the monthly simulator, `family_survival`, the finance functions (EMI, TVM, SIP, XIRR, retirement, HLV) and a CLI |
| **Money Check** (Python) | `engine/wb_calc/money_check.py` | Liquidity, diversification over 13 asset classes (crypto by coin, employer stock, hometown land), risk capacity and tolerance, savings pressures, protection gaps and life stages. Same schema and engine |
| **wb-verify** (Rust) | `verify-rs/` | An independent simulator, the core finance maths and the Money Check portfolio risk maths. CI fails if it disagrees with wb_calc by more than ₹1 on any month or on any verdict (M1-12). It verifies only and never serves results |
| **API** (FastAPI) | `api/` | Tenant isolation, SHA-256-hashed API keys, required idempotency keys, a hash-chained audit log, byte-identical replay and security headers |
| **Web app** | `web/` | Survival test with a timeline, an essentials strip and a 17 × 3 matrix; Money Check form and results; household editor with JSON import and export; planning tools. It runs wb_calc in the browser through Pyodide |
| **Demo data** | `engine/wb_calc/data/households/`, `data/personas/` | 12 synthetic families covering the M1-03 shapes, plus 5 Money Check personas (South Mumbai top-firm couple, Maharatna PSU family, steel trading business, startup engineer with crypto, retirees with a 96-year-old) |
| **Scenarios** | `engine/wb_calc/data/scenarios.json` | 17 scenarios × Base, Severe and Extreme: 9 shocks, 4 life events and 4 compounds besides the pandemic. They are data, not code |
| **Assumptions** | `engine/wb_calc/data/assumptions.json` | Every default (haircuts, tiers, EPF rule, EF multiplier, funding order), each labelled and sourced |

## Run it locally

**Step-by-step guide with a one-command dry run (Windows, macOS, Linux, VS Code, Codespaces): [docs/RUN_LOCALLY.md](docs/RUN_LOCALLY.md)**

You need Python 3.14 (recommended; CI tests on 3.14, and 3.11 or later works). Rust is optional and only needed for the cross-check; install it from [rustup.rs](https://rustup.rs).

```bash
git clone https://github.com/mehtarachit/wealth-buddy-pilot && cd wealth-buddy-pilot
bash scripts/dry_run.sh          # checks tools, sets up, runs all tests, starts the app (Windows: scripts\dry_run.ps1)
. .venv/bin/activate
bash scripts/run.sh              # http://127.0.0.1:8000  -> app at /app/, API docs at /docs
bash scripts/test_all.sh         # engine + API + Rust tests + Python-vs-Rust cross-check
```

Without the API, the static app works the same way it does on GitHub Pages:
`python scripts/build_web.py && python -m http.server 8765 --directory dist`

To use the engine from the command line (no UI, no LLM):

```bash
cd engine
python -m wb_calc.cli households
python -m wb_calc.cli run re02-rao-bengaluru ai_correction severe
python -m wb_calc.cli matrix shaikh-mumbai
python -m wb_calc.cli run ../my-household.json unemployment extreme --json
python -m wb_calc.cli personas
python -m wb_calc.cli money-check p1-kapoor-south-mumbai
```

### VS Code and Codespaces

Open the folder in VS Code and accept the recommended extensions. In **Codespaces**, or with
*Reopen in Container*, the `.devcontainer` installs Python 3.12 and Rust and runs the setup for you.

- **Run and Debug**: "API + app (uvicorn, debug)", "Engine tests (debug)", "Survival test CLI" and "Cross-check Python vs Rust".
- **Tasks** (Terminal → Run Task): Setup, Build web app, Run API + app, Serve static app, the tests for each part, the cross-check, and Test: everything (the default test task).
- The Testing panel finds the engine and API pytest suites automatically.

### Calling the API

In demo mode, every seeded household is its own tenant, with a published key (`GET /v1/demo-keys`).
Turn this off with `WB_DEMO_MODE=0`, and supply real keys as `WB_API_KEYS='{"<key>":"<tenant>"}'`.

```bash
curl -s localhost:8000/v1/households -H "X-API-Key: wbdemo_re02-rao-bengaluru"
curl -s -X POST localhost:8000/v1/households/re02-rao-bengaluru/survival-tests \
  -H "X-API-Key: wbdemo_re02-rao-bengaluru" -H "Idempotency-Key: demo-1" -H "Content-Type: application/json" \
  -d '{"scenarios":[{"template":"unemployment","case":"severe"},{"template":"medical_emergency","case":"base","start":4}],"horizon_months":24}'
```

Endpoints: `/health`, `/v1/scenarios`, `/v1/households` (GET, POST), `/v1/households/{id}` (GET, PUT),
`/snapshot`, `/money-check`, `/survival-tests`, `/survival-matrix`, `/v1/calc-runs/{id}`, `/v1/calc-runs/{id}/replay`,
`/v1/audit` and `/v1/audit/verify`. Another tenant's resources return 404.

## What the survival test returns

Each run returns:

- **The verdict:** *Survives*, *Survives with sacrifices* (a long-term guard was breached), *Does not survive* or *Incomplete* (an adult has not shared data, and the engine never guesses).
- **The first essential to break:** the month, the members affected and the shortfall.
- **Guard breaches G1 to G5:** retirement savings drawn, term cover lapsed, new high-cost debt, locked assets sold, and the education fund diverted.
- **Money and timing:** the extra opening cash that would turn the verdict into *Survives*, the lowest cash point and the month the reserve runs out.
- **Damage:** forced equity sales and their haircut cost, missed loan payments, goals at risk and the recovery month.
- **Detail:** month-by-month funding of each protected essential, the full ledger and a trace back to the assumption set, the scenario pack and evidence IDs.

The formulas and the plan and simulator contract are in [docs/ENGINE.md](docs/ENGINE.md).

## Tests

| Suite | Count | What it covers |
|---|---|---|
| `engine/tests` | 125 | Blueprint golden vectors T1–T10 and T16–T20 (to the paisa), RE-02 snapshot and runway vectors, hand-computed survival cases, schema validation, property tests (more cash never worsens, higher severity or longer horizon never improves, more cover never worsens, priority order, margin restores survival), output contract, replay, no-network or LLM imports. Money Check: risk-maths hand vectors, every persona, fairness (gender, marital status and education change nothing), lower-of-capacity-and-tolerance, more cash never lowers liquidity, crypto raises volatility, crypto haircut in market shocks, validation |
| `api/tests` | 10 | Authentication, cross-tenant 404s on every endpoint, idempotency and conflicts, byte-identical replay, audit tamper detection, tenant binding on create, rejection of `ai_inferred` inputs, Money Check endpoint |
| `verify-rs/tests` | 6 | Golden vectors, XIRR, the T3 crash-haircut order, the G2 lapse and a portfolio-risk hand vector |
| `scripts/crosscheck.py` | 1,867 runs + 2,034 risk checks | 12 families and 5 personas × 17 scenarios × 3 severities, plus 1,000 random households (now with crypto, employer stock and land); then the Money Check risk maths on all of them: **0 mismatches** |

## Milestone 1: where the pilot stands

| # | Criterion | Pilot status |
|---|---|---|
| M1-01 | Coverage | **Met.** 17 scenarios × 3 severities. Old-age care is Phase 2, as the blueprint plans |
| M1-02 | Output contract | **Met.** Contract test on every scenario |
| M1-03 | Accuracy on 12 golden households | **Partly met.** The 12 shapes are seeded and the hand-computed cases pass. The independent two-person spreadsheet check (one of them a planner or actuary) is **not done** |
| M1-04 / 05 | Priority order and monotonicity | **Met.** Property tests |
| M1-06 | Dependency correctness | **Met for the tested cases.** Job loss, employer cover ending, death, cross-household shares, shares over 100% rejected and unfunded remainders reported |
| M1-07 | Guards | G1, G2 and G5 are detected with month and amount. G3 and G4 hold by construction |
| M1-08 | Evidence and rules | **Partly met.** Parameters trace to the assumption set or scenario packs with EV IDs. No reviewer sign-off yet, and the rules are not yet re-verified at primary sources |
| M1-09 | Reproducibility | **Met** |
| M1-10 | Consent and security | **Partly met.** Incomplete verdict, tenant isolation, hashed keys, audit chain. Missing: Postgres FORCE RLS, encryption at rest and a penetration test |
| M1-11 | No UI or LLM dependency | **Met.** CLI and API only; static import check |
| M1-12 | Independent verification | **Met for the simulator.** The scenario compiler is checked by hand-computed tests, not by a second implementation |
| M1-13 | Performance | **Met.** One household's full matrix (51 runs) takes about 0.1 s |

## Provisional choices (not approved decisions)

Where the pilot needed one of the blueprint's open decisions, it used the blueprint's recommended
default. **None of these is approved.** Each can be changed in data or config without touching the
engine.

| Decision | Pilot default |
|---|---|
| D-01 Advice model | Education only. The pilot never recommends a product |
| D-02 Account aggregator | Not used. Data is entered by hand or imported as JSON |
| D-03 Insurance | Cover maths only, with no products named |
| D-04 MVP scenario scope | 13 of the 14 charter scenarios plus the GMP compounds. Old-age care is in Phase 2 |
| D-05 Voice and languages | None in the pilot |
| D-06 Venture Studio timing | Not in the pilot. One founder household exercises the founder-failure compound |
| D-07 Platform | Web first: a static app (Pages) and an API |
| D-10 M_base | 6, with the v1.2 adjustments (single income +4, variable income or founder +6, dependants +3, same-sector earners +3, chronic illness +1) |
| D-11 Assumption sign-off and Monte Carlo | Deterministic only. The assumption set is marked *provisional* |
| D-12 LLM residency | No LLM anywhere in the pilot |
| D-15 Protected essentials | As defined in blueprint 5.8. Funding order: basic living, hospital bills, care, health premiums, housing, education |
| D-16 Architecture owner | `engine/wb_calc` is the only engine, and Rust only verifies |
| D-17 Case labels | Base, Severe and Extreme (v1.1) until the decision is made |
| D-18 GMP phases | Not applied to the pilot's structure |

## Not in the pilot

Real data connections, logins, Postgres with RLS, encryption at rest, the AI assistant, voice, tax,
portfolio analytics, Venture Studio, Monte Carlo and multi-currency are all outside the pilot. The
blueprint (`blueprint/wealth-buddy-blueprint.md` in the project files) sequences them after Milestone 1.
