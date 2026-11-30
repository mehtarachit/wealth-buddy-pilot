"""Core finance functions: core.tvm, core.loans, planning.goals, core.returns,
planning.retirement, planning.insurance_need (HLV cross-check) and venture.burn.

All inputs and outputs are Decimal. Rates are annual fractions ("0.085" for 8.5%).
Golden vectors live in tests/test_finance_golden.py (blueprint section 11.3).
"""
from __future__ import annotations

from datetime import date
from decimal import Decimal

from .money import ONE, ZERO, D, round_half_up, with_precision

TWELVE = Decimal(12)


@with_precision
def monthly_rate_nominal(annual_rate) -> Decimal:
    """Nominal annual rate compounded monthly -> monthly rate (loans, SIPs)."""
    return D(annual_rate) / TWELVE


@with_precision
def monthly_rate_effective(annual_rate) -> Decimal:
    """Effective annual rate -> equivalent monthly rate: (1+r)^(1/12) - 1."""
    return (ONE + D(annual_rate)) ** (ONE / TWELVE) - ONE


@with_precision
def loan_emi(principal, annual_rate, months: int) -> Decimal:
    """EMI for a reducing-balance loan. Display rounding HALF_UP to 2 dp.

    EMI = P r (1+r)^n / ((1+r)^n - 1), r = annual_rate / 12. With r = 0, EMI = P / n.
    """
    p, n = D(principal), int(months)
    if n <= 0:
        raise ValueError("months must be positive")
    r = monthly_rate_nominal(annual_rate)
    if r == ZERO:
        return round_half_up(p / n)
    f = (ONE + r) ** n
    return round_half_up(p * r * f / (f - ONE))


@with_precision
def amortisation_schedule(principal, annual_rate, months: int) -> list[dict]:
    """Schedule with the rounded EMI; the last instalment absorbs the residual so
    principal repaid sums exactly to the loan amount."""
    p = D(principal)
    r = monthly_rate_nominal(annual_rate)
    emi = loan_emi(principal, annual_rate, months)
    bal = p
    rows = []
    for k in range(1, months + 1):
        interest = round_half_up(bal * r)
        principal_part = emi - interest
        if k == months:
            principal_part = bal
        bal = bal - principal_part
        rows.append({"n": k, "interest": interest, "principal": principal_part,
                     "payment": interest + principal_part, "balance": bal})
    return rows


@with_precision
def fv_lump(present_value, annual_rate, years) -> Decimal:
    return D(present_value) * (ONE + D(annual_rate)) ** int(years)


@with_precision
def fv_annuity(payment, annual_rate, months: int, due: bool = True) -> Decimal:
    """FV of a monthly series at nominal annual_rate / 12. due=True means each
    payment is made at the start of the month (SIP default, CR-25)."""
    pmt, n = D(payment), int(months)
    r = monthly_rate_nominal(annual_rate)
    if r == ZERO:
        return pmt * n
    fv = pmt * (((ONE + r) ** n - ONE) / r)
    return fv * (ONE + r) if due else fv


@with_precision
def required_sip(target_fv, annual_return, months: int, due: bool = True) -> Decimal:
    """Monthly SIP that grows to target_fv (inverse of fv_annuity)."""
    unit = fv_annuity(ONE, annual_return, months, due=due)
    return D(target_fv) / unit


@with_precision
def goal_future_cost(cost_today, inflation, years) -> Decimal:
    return fv_lump(cost_today, inflation, years)


@with_precision
def real_rate(nominal, inflation) -> Decimal:
    return (ONE + D(nominal)) / (ONE + D(inflation)) - ONE


@with_precision
def cagr(start_value, end_value, years) -> Decimal:
    return (D(end_value) / D(start_value)) ** (ONE / D(years)) - ONE


@with_precision
def xirr(cashflows: list[tuple[date, Decimal]], guess=Decimal("0.1")) -> Decimal:
    """XIRR on actual/365. Newton's method with bisection fallback."""
    flows = [(d, D(a)) for d, a in cashflows]
    if not (any(a < 0 for _, a in flows) and any(a > 0 for _, a in flows)):
        raise ValueError("XIRR needs at least one negative and one positive flow")
    t0 = min(d for d, _ in flows)
    days = [(Decimal((d - t0).days) / Decimal(365), a) for d, a in flows]

    def npv(rate: Decimal) -> Decimal:
        return sum((a / (ONE + rate) ** t for t, a in days), ZERO)

    def dnpv(rate: Decimal) -> Decimal:
        return sum((-t * a / (ONE + rate) ** (t + ONE) for t, a in days), ZERO)

    rate = D(guess)
    for _ in range(100):
        f = npv(rate)
        df = dnpv(rate)
        if df == ZERO:
            break
        nxt = rate - f / df
        if nxt <= Decimal("-0.999999"):
            break
        if abs(nxt - rate) < Decimal("1e-14"):
            return nxt
        rate = nxt
    lo, hi = Decimal("-0.99"), Decimal("10")
    for _ in range(300):
        mid = (lo + hi) / 2
        if npv(lo) * npv(mid) <= 0:
            hi = mid
        else:
            lo = mid
    return (lo + hi) / 2


@with_precision
def retirement_corpus(monthly_expense_today, years_to_retirement, inflation,
                      years_in_retirement, return_in_retirement) -> Decimal:
    """Deterministic corpus needed at retirement (planning.retirement, MVP).

    Convention locked by golden vector T16: annual withdrawals taken at the start
    of each retirement year (annuity due), first year's withdrawal = 12 x the
    monthly expense inflated to retirement, rising each year with inflation,
    while the corpus earns return_in_retirement.
    """
    infl, ret = D(inflation), D(return_in_retirement)
    first = D(monthly_expense_today) * TWELVE * (ONE + infl) ** int(years_to_retirement)
    n = int(years_in_retirement)
    if ret == infl:
        return first * n
    q = (ONE + infl) / (ONE + ret)
    return first * (ONE - q ** n) / (ONE - q)


@with_precision
def hlv_life_need(annual_income, years, discount_rate, growth_rate,
                  liabilities, liquid_assets) -> Decimal:
    """Human-life-value cross-check (convention locked by golden vector T17):
    PV at the start of each year (annuity due) of income growing at growth_rate,
    discounted at discount_rate, plus liabilities, minus liquid and investable assets."""
    inc, d, g = D(annual_income), D(discount_rate), D(growth_rate)
    n = int(years)
    if d == g:
        pv = inc * n
    else:
        q = (ONE + g) / (ONE + d)
        pv = inc * (ONE - q ** n) / (ONE - q)
    return pv + D(liabilities) - D(liquid_assets)


@with_precision
def burn_runway_months(cash, monthly_burn, monthly_revenue) -> Decimal:
    """venture.burn_runway (Founder Runway, MVP)."""
    net = D(monthly_burn) - D(monthly_revenue)
    if net <= ZERO:
        raise ValueError("self-sustaining: revenue covers burn")
    return D(cash) / net


@with_precision
def cap_table_round(pre_money, investment) -> tuple[Decimal, Decimal]:
    post = D(pre_money) + D(investment)
    return post, D(investment) / post
