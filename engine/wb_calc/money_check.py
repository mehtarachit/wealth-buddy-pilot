"""Money Check: liquidity, diversification, risk capacity and tolerance, savings
pressures, protection and life stages for one household.

Education only. It reads the same household schema as the survival test (plus the
optional ``profile`` block) and the same assumption set. It never names a product
and never recommends a trade. Gender, marital status and education are recorded for
context and are not used in any score.
"""
from __future__ import annotations

from decimal import Decimal

from . import finance as F
from .model import Household, parse_household
from .money import D, money, with_precision
from .survival import A, snapshot, versions

ZERO, ONE, HUNDRED = Decimal(0), Decimal(1), Decimal(100)

CLASS_OF_KIND = {
    "savings": "cash", "current": "cash", "fd": "cash", "liquid_fund": "cash",
    "debt_fund": "debt", "arbitrage_fund": "debt",
    "epf": "retirement", "ppf": "retirement", "nps": "retirement", "ulip": "retirement",
    "other_locked": "retirement",
    "gold_etf": "gold",
    "equity_fund": "equity_diversified", "hybrid_fund": "equity_diversified",
    "stocks": "stocks", "employer_stock": "employer_stock",
    "real_estate": "real_estate", "land": "land",
}
CRYPTO_CLASS = {"BTC": "crypto_btc", "ETH": "crypto_eth", "DOGE": "crypto_doge"}
FINANCIAL_EXCLUDED = {"real_estate", "land"}

LIFE_STAGES = [
    (5, "Early childhood", "Health cover from birth and vaccinations; start an education fund early."),
    (17, "School years", "School fees rise faster than prices; ring-fence them as a protected essential."),
    (24, "Higher education and first job", "College costs or an education loan; build the first emergency fund."),
    (34, "Early career", "Emergency fund, term cover once anyone depends on you, start long-term investing."),
    (49, "Peak responsibility", "Children's education, home loan and parents' care all at once; protect income first."),
    (59, "Pre-retirement", "Close the retirement gap and reduce how much a market fall can hurt."),
    (74, "Early retirement", "Turn savings into steady income; keep health cover in force."),
    (89, "Late retirement", "Care costs and easy access to money matter more than growth."),
    (200, "Ninety and beyond", "Care, nominations and a clear will, so the family is not stuck later."),
]


def _mc():
    return A("money_check")


def _q(x, places="0.01"):
    return str(D(x).quantize(Decimal(places)))


def _pct(x):
    return str((D(x) * HUNDRED).quantize(Decimal("0.1")))


def asset_class(a) -> str:
    if a.kind == "crypto":
        return CRYPTO_CLASS.get(a.coin or "", "crypto_other")
    return CLASS_OF_KIND[a.kind]


# ---------------------------------------------------------------------------
# Portfolio risk maths (independently re-implemented in verify-rs/src/portfolio.rs)
# ---------------------------------------------------------------------------

@with_precision
def portfolio_risk(values: dict, params: dict) -> dict:
    """Single-factor model. For weights w_i, betas b_i, specific vols e_i and market
    vol s: variance = (sum w_i b_i)^2 s^2 + sum w_i^2 e_i^2. HHI = sum w_i^2.
    Diversification score = (1 - HHI) / (1 - 1/K) x 100 over K model classes."""
    classes = params["classes"]
    s = D(params["market_vol"])
    z = D(params["bad_year_z"])
    vals = {k: D(v) for k, v in values.items() if D(v) > ZERO}
    total = sum(vals.values(), ZERO)
    k = len(classes)
    if total == ZERO:
        return {"total": money(ZERO), "weights": {}, "hhi": "0", "diversification_score": "0",
                "volatility": "0", "bad_year_loss": money(ZERO)}
    w = {c: v / total for c, v in vals.items()}
    beta = sum((w[c] * D(classes[c]["beta"]) for c in w), ZERO)
    var = beta * beta * s * s + sum((w[c] * w[c] * D(classes[c]["idio"]) ** 2 for c in w), ZERO)
    vol = var.sqrt()
    hhi = sum((x * x for x in w.values()), ZERO)
    score = (ONE - hhi) / (ONE - ONE / k) * HUNDRED
    return {"total": money(total),
            "weights": {c: _q(w[c], "0.0001") for c in sorted(w)},
            "hhi": _q(hhi, "0.0001"),
            "diversification_score": _q(score, "0.1"),
            "volatility": _q(vol, "0.0001"),
            "bad_year_loss": money(total * z * vol)}


# ---------------------------------------------------------------------------
# Money Check
# ---------------------------------------------------------------------------

def _bucket(table, x):
    for lim, pts in table:
        if D(x) <= D(lim):
            return D(pts)
    return D(table[-1][1])


def _member_profile(hh: Household, mid: str) -> dict:
    for m in hh.raw.get("members", []):
        if m.get("id") == mid:
            return m.get("profile") or {}
    return {}


def _monthly(o) -> Decimal:
    return o.monthly + sum((x["amount"] for x in o.annual), ZERO) / 12


@with_precision
def money_check(household: dict) -> dict:
    hh, warnings = parse_household(household)
    mc = _mc()
    th = {k: D(v) for k, v in mc["thresholds"].items()}
    prof = hh.raw.get("profile") or {}
    snap = snapshot(hh)
    tiers = A("asset_tiers")

    internal_ids = {m.id for m in hh.internal_members}
    assets = [a for a in hh.assets if a.owner_id in internal_ids]
    income = sum((s.monthly_net for s in hh.income_sources if s.member_id in internal_ids), ZERO)
    primary_id = prof.get("primary_member_id") or (hh.earners[0].id if hh.earners else hh.members[0].id)
    primary = hh.member(primary_id)

    # ---- balance sheet ----------------------------------------------------
    by_class: dict[str, Decimal] = {}
    for a in assets:
        c = asset_class(a)
        by_class[c] = by_class.get(c, ZERO) + a.value
    gross = sum(by_class.values(), ZERO)
    debt_out = sum((l.outstanding for l in hh.liabilities), ZERO)
    financial = {c: v for c, v in by_class.items() if c not in FINANCIAL_EXCLUDED}
    fin_total = sum(financial.values(), ZERO)
    property_total = by_class.get("real_estate", ZERO) + by_class.get("land", ZERO)

    # ---- liquidity --------------------------------------------------------
    ess = D(snap["E_ess"]) + D(snap["O"]) + D(snap["P"])
    l_core = D(snap["L_core"])
    m_target = D(snap["ef_target"]["M"])
    cover = (l_core / ess) if ess > ZERO else None
    sellable_crash = ZERO
    for a in assets:
        if tiers[a.kind]["tier"] == "T3" and a.earmark is None:
            sellable_crash += a.value * (ONE - D(tiers[a.kind]["crash"]))
    if cover is None:
        liq_level = "strong"
    elif cover >= m_target:
        liq_level = "strong"
    elif cover >= m_target / 2:
        liq_level = "building"
    elif cover >= ONE:
        liq_level = "thin"
    else:
        liq_level = "critical"
    liq_words = {"strong": "Strong: the emergency fund target is met",
                 "building": "Building: at least half the emergency fund target",
                 "thin": "Thin: less than half the target",
                 "critical": "Critical: less than one month of essentials in easy reach"}
    liquidity = {
        "level": liq_level, "headline": liq_words[liq_level],
        "liquid_now": money(l_core), "monthly_essentials": money(ess),
        "months_covered": None if cover is None else _q(cover, "0.1"),
        "target_months": int(m_target), "target_amount": snap["ef_target"]["amount"],
        "gap": money(max(ZERO, D(snap["ef_target"]["amount"]) - l_core)),
        "target_reasons": snap["ef_target"]["adjustments"],
        "market_assets_at_crash_prices": money(sellable_crash),
        "illiquid": money(property_total + by_class.get("retirement", ZERO)),
        "liquid_share_of_assets": None if gross == ZERO else _pct(l_core / gross),
    }

    # ---- diversification and risk maths ----------------------------------
    fm = mc["factor_model"]
    risk_fin = portfolio_risk({c: str(v) for c, v in financial.items()}, fm)
    risk_all = portfolio_risk({c: str(v) for c, v in by_class.items()}, fm)
    flags = []

    def flag(level, title, detail):
        flags.append({"level": level, "title": title, "detail": detail})

    crypto_total = sum((v for c, v in by_class.items() if c.startswith("crypto")), ZERO)
    if fin_total > ZERO:
        cs = crypto_total / fin_total
        if cs > th["crypto_share_high"]:
            flag("high", f"Crypto is {_pct(cs)}% of financial assets",
                 "Crypto can fall 60 to 80% in a bad year. Most guidance keeps it to a small slice you could lose entirely.")
        elif cs > th["crypto_share_watch"]:
            flag("watch", f"Crypto is {_pct(cs)}% of financial assets",
                 "Above 5%, a crypto crash starts to move the whole family's plan.")
        es = by_class.get("employer_stock", ZERO) / fin_total
        if es > th["employer_stock_high"]:
            flag("high", f"Employer stock is {_pct(es)}% of financial assets",
                 "Your salary and these shares depend on the same company. A bad year for it can cut both at once.")
        for c, v in financial.items():
            if v / fin_total > th["single_class_high"] and c not in ("cash",):
                flag("watch", f"{fm['classes'][c]['label']} are {_pct(v / fin_total)}% of financial assets",
                     "One asset type carries most of the family's money.")
        cash_share = financial.get("cash", ZERO) / fin_total
        if cash_share > th["cash_drag"] and liq_level == "strong" and primary and primary.age < 50:
            flag("watch", f"Cash and deposits are {_pct(cash_share)}% of financial assets",
                 "The emergency fund is already covered. Money beyond it in deposits may not keep up with inflation over 10+ years.")
    if gross > ZERO and property_total / gross > th["property_share_high"]:
        flag("watch", f"Property and land are {_pct(property_total / gross)}% of everything the family owns",
             "Wealth on paper, but it cannot pay a hospital bill next month.")
    if any(a.kind == "land" and a.co_owned for a in assets):
        flag("watch", "Hometown land is shared with relatives",
             "Co-owned family land usually needs everyone's agreement to sell, so treat it as locked.")
    tech_income = any(s.sector in ("it_services", "tech", "technology") for s in hh.income_sources)
    tech_assets = sum((a.value for a in assets if a.theme == "tech"), ZERO)
    if tech_income and fin_total > ZERO and tech_assets / fin_total > Decimal("0.25"):
        flag("watch", "Job and investments ride on the same sector",
             f"{_pct(tech_assets / fin_total)}% of financial assets are tech-themed while the main income is from tech. A sector downturn hits both.")

    diversification = {
        "score": risk_fin["diversification_score"], "classes": {
            c: {"label": fm["classes"][c]["label"], "value": money(v),
                "share": _pct(v / gross) if gross else "0"} for c, v in sorted(by_class.items(), key=lambda x: -x[1])},
        "financial_risk": risk_fin, "all_assets_risk": risk_all, "flags": flags,
    }

    # ---- risk capacity ----------------------------------------------------
    cp = mc["capacity_points"]
    parts = []
    age = primary.age if primary else 40
    parts.append(("Years ahead (age of main earner)", _bucket(cp["horizon_by_age"], age), D(cp["horizon_by_age"][0][1])))
    stab_tab = {k: D(v) for k, v in mc["occupation_stability"].items()}
    weighted = ZERO
    if income > ZERO:
        for s in hh.income_sources:
            if s.member_id not in internal_ids:
                continue
            occ = _member_profile(hh, s.member_id).get("occupation")
            if occ is None:
                occ = {"salary": "indian_large", "business": "own_business", "gig": "gig",
                       "pension": "retired"}.get(s.kind, "sme")
            st = stab_tab.get(occ, D(5))
            if s.kind in ("rental", "investment_income", "pension"):
                st = max(st, D(7))
            st = st * (ONE - s.variable_share / 2)
            weighted += st * s.monthly_net / income
    parts.append(("Income stability", weighted / 10 * D(cp["stability_max"]), D(cp["stability_max"])))
    if cover is None or cover >= m_target:
        ef_pts = D(cp["ef_full"])
    elif cover >= m_target / 2:
        ef_pts = D(cp["ef_half"])
    else:
        ef_pts = D(cp["ef_low"])
    parts.append(("Emergency fund", ef_pts, D(cp["ef_full"])))
    dsr = D(snap["dsr"]) if snap["dsr"] is not None else ONE
    parts.append(("Loan EMIs as a share of income", _bucket(cp["dsr"], dsr), D(cp["dsr"][0][1])))
    earners = hh.earners
    dependants = [m for m in hh.internal_members if hh.income_of(m.id) == ZERO]
    ratio = D(len(dependants)) / D(max(1, len(earners)))
    parts.append(("Dependants per earner", _bucket(cp["dependants_per_earner"], ratio), D(cp["dependants_per_earner"][0][1])))

    # protection
    hl = mc["hlv"]
    liquid_fin = l_core + sum((a.value for a in assets if CLASS_OF_KIND.get(a.kind) in
                               ("equity_diversified", "stocks", "gold", "debt")), ZERO)
    protection = []
    for m in earners:
        annual = hh.income_of(m.id) * 12
        years = max(0, int(hl["retire_age"]) - m.age)
        share = hh.income_of(m.id) / income if income else ZERO
        need = F.hlv_life_need(annual, years, hl["discount"], hl["growth"], debt_out * share, liquid_fin * share) \
            if years > 0 else ZERO
        need = max(ZERO, need)
        cover_amt = sum((p.sum_insured for p in hh.policies if p.kind in ("term_life", "group_term_life")
                         and m.id in p.insured), ZERO)
        employer_only = cover_amt > ZERO and all(p.employer_income_source_id for p in hh.policies
                                                 if p.kind in ("term_life", "group_term_life") and m.id in p.insured)
        protection.append({"member": m.name, "life_cover_need": money(need), "life_cover_has": money(cover_amt),
                           "covered_share": None if need == ZERO else _pct(min(ONE, cover_amt / need)),
                           "employer_cover_only": employer_only})
    p_main = next((p for p in protection if primary and p["member"] == primary.name), protection[0] if protection else None)
    if p_main and p_main["covered_share"] is not None:
        cs = D(p_main["covered_share"]) / HUNDRED
        lc_pts = D(cp["life_cover_good"]) if cs >= Decimal("0.8") else D(cp["life_cover_part"]) if cs >= Decimal("0.4") else ZERO
    else:
        lc_pts = D(cp["life_cover_good"])
    parts.append(("Life cover for the main earner", lc_pts, D(cp["life_cover_good"])))
    tier = str(prof.get("city_tier", 2))
    health_target = D(mc["health_cover_target_by_tier"][tier])
    health = sum((p.sum_insured for p in hh.policies if p.kind in ("health", "super_top_up")), ZERO)
    h_pts = D(cp["health_good"]) if health >= health_target else D(cp["health_part"]) if health >= health_target / 2 else ZERO
    parts.append(("Family health cover", h_pts, D(cp["health_good"])))
    capacity = sum((p[1] for p in parts), ZERO)

    # ---- risk tolerance ---------------------------------------------------
    ans = prof.get("risk_answers") or {}
    tolerance = None
    if ans:
        n = len(ans)
        tolerance = (D(sum(ans.values())) - n) / (D(4) * n) * HUNDRED
    bands = mc["risk_bands"]

    def band(x):
        for lim, b in bands:
            if D(x) < D(lim):
                return b
        return bands[-1][1]

    cap_band = band(capacity)
    tol_band = band(tolerance) if tolerance is not None else None
    order = [b for _, b in bands]
    final = cap_band if tol_band is None else order[min(order.index(cap_band), order.index(tol_band))]
    why = ("Your answers and your finances agree." if tol_band == cap_band else
           "No questionnaire answers yet, so this uses your finances only." if tol_band is None else
           "You are comfortable with more risk than your finances can carry. The lower of the two is used."
           if order.index(tol_band) > order.index(cap_band) else
           "Your finances could carry more risk than you are comfortable with. The lower of the two is used.")
    risk = {"capacity_score": _q(capacity, "0.1"), "capacity_band": cap_band,
            "capacity_parts": [{"factor": f, "points": _q(p, "0.1"), "max": _q(mx, "0.1")} for f, p, mx in parts],
            "tolerance_score": None if tolerance is None else _q(tolerance, "0.1"), "tolerance_band": tol_band,
            "profile": final, "profile_label": mc["band_label"][final], "why": why,
            "not_used": "Gender, marital status and education are recorded for context only and are not used in any score."}

    # ---- allocation vs education band ------------------------------------
    eq_share = {k: D(v) for k, v in mc["equity_share_of"].items()}
    eq = fi = gold = cr = ZERO
    for a in assets:
        if a.kind in ("real_estate", "land"):
            continue
        if a.kind == "crypto":
            cr += a.value
        elif a.kind == "gold_etf":
            gold += a.value
        else:
            e = eq_share.get(a.kind, ZERO)
            eq += a.value * e
            fi += a.value * (ONE - e)
    now = {"equity": eq, "fixed_income": fi, "gold": gold, "crypto": cr}
    band_spec = mc["allocation_bands"][final]
    alloc = []
    for k, v in now.items():
        share = v / fin_total * HUNDRED if fin_total else ZERO
        lo, hi = D(band_spec[k][0]), D(band_spec[k][1])
        alloc.append({"class": k, "now_pct": _q(share, "0.1"), "band_low": str(lo), "band_high": str(hi),
                      "position": "within" if lo <= share <= hi else "below" if share < lo else "above"})

    # ---- savings and pressures -------------------------------------------
    disc = hh.discretionary_monthly
    spend = ess + disc
    surplus = income - spend
    srate = surplus / income if income > ZERO else None
    pressures = []

    def pressure(level, key, title, metric, detail, helps):
        pressures.append({"level": level, "key": key, "title": title, "metric": metric, "detail": detail,
                          "what_helps": helps})

    def share(x):
        return x / income if income > ZERO else ZERO

    o_debt = D(snap["O"])
    if share(o_debt) > th["emi_high"] or share(o_debt) > th["emi_watch"]:
        pressure("high" if share(o_debt) > th["emi_high"] else "watch", "emi", "Loan EMIs take a big bite",
                 f"{_pct(share(o_debt))}% of take-home pay",
                 "Above 30 to 40%, one bad month can mean a missed EMI.",
                 "Clear the costliest loans first (credit cards, personal loans), and avoid new EMIs for lifestyle items.")
    housing = sum((_monthly(o) for o in hh.obligations if o.category == "housing"), ZERO)
    if share(housing) > th["housing_high"]:
        pressure("high", "housing", "Housing costs more than 30% of income",
                 f"{_pct(share(housing))}% of take-home pay",
                 "Rent or home EMI in a premium area fixes a high cost that does not fall in a crisis.",
                 "Compare the cost of the address with the commute and school it buys; size the home to one income if you can.")
    school = sum((_monthly(o) for o in hh.obligations if o.category == "education"), ZERO)
    tiers_kids = {(_member_profile(hh, m.id).get("school_tier")) for m in hh.internal_members}
    premium_school = bool(tiers_kids & {"private_premium", "international"})
    if share(school) > th["school_watch"]:
        pressure("high" if share(school) > th["school_high"] else "watch", "school",
                 "School and education fees", f"{_pct(share(school))}% of take-home pay",
                 "School fees in India often rise 10 to 12% a year, faster than salaries."
                 + (" Premium and international schools also bring trips, tuition and peer spending." if premium_school else ""),
                 "Plan fees as a protected essential with their own fund, and price the full 12 years before choosing a school.")
    life = prof.get("lifestyle") or {}
    life_total = sum((D(v) for v in life.values()), ZERO) or disc
    if share(life_total) > th["lifestyle_watch"]:
        top = max(life.items(), key=lambda kv: D(kv[1]))[0] if life else None
        pressure("high" if share(life_total) > th["lifestyle_high"] else "watch", "lifestyle", "Lifestyle spending",
                 f"{_pct(share(life_total))}% of take-home pay" + (f"; largest: {top.replace('_', ' ')}" if top else ""),
                 "Spending that grows with every raise (lifestyle creep) is the most common reason a good salary does not turn into savings.",
                 "Pay yourself first: move a fixed saving out on salary day, and spend what is left.")
    def _supported(mid):
        m = hh.member(mid) if mid else None
        return bool(m) and (m.role == "care_recipient" or m.age >= 60 and hh.income_of(m.id) == ZERO
                            or _member_profile(hh, mid).get("lives") == "hometown")
    support = sum((_monthly(o) for o in hh.obligations
                   if o.category in ("healthcare_care", "basic_living", "healthcare_premium")
                   and _supported(o.beneficiary_id)), ZERO)
    if share(support) > th["family_support_high"] / 2:
        pressure("high" if share(support) > th["family_support_high"] else "watch", "family", "Supporting parents and family",
                 f"{_pct(share(support))}% of take-home pay",
                 "Care for parents, often in the hometown, is a real and growing cost that rarely appears in budgets.",
                 "Put parents' health cover in place early, and share the cost openly with siblings.")
    active = sum((s.monthly_net for s in hh.income_sources if s.member_id == (earners[0].id if earners else None)
                  and s.kind in ("salary", "business", "gig", "other")), ZERO)
    if income > ZERO and earners and active / income >= th["sole_earner_share"]:
        pressure("high", "sole", "One person earns almost everything",
                 f"{_pct(hh.income_of(earners[0].id) / income)}% of income from {earners[0].name}",
                 "If that income stops, the whole family's plan stops with it.",
                 "Term cover, an emergency fund sized for one income, and a second income source if possible.")
    var_inc = sum((s.monthly_net * s.variable_share for s in hh.income_sources if s.member_id in internal_ids), ZERO)
    if share(var_inc) > th["variable_pay_watch"] or (income > ZERO and spend > income - var_inc and var_inc > ZERO):
        pressure("watch", "bonus", "Spending relies on bonus or variable pay",
                 f"{_pct(share(var_inc))}% of income is variable",
                 "When monthly spending needs the bonus, a weak year turns into debt.",
                 "Run the household on fixed pay; treat bonuses as savings or goals.")
    if prof.get("credit_card_revolving"):
        pressure("high", "card", "Credit card balance rolled over",
                 "Interest commonly 36 to 45% a year",
                 "Rolling over a card balance costs more than almost any investment can earn.",
                 "Clear revolving card balances before investing anywhere else.")
    status = []
    if prof.get("premium_locality"):
        status.append(f"premium locality ({prof.get('locality') or 'high-cost area'})")
    if any(_member_profile(hh, m.id).get("occupation") == "top_global" for m in hh.internal_members):
        status.append("peer group at top global firms")
    if premium_school:
        status.append("premium or international school")
    if any(k in life for k in ("clubs", "vehicles")) and (D(life.get("clubs", 0)) + D(life.get("vehicles", 0))) > 0:
        status.append("clubs and cars")
    if len(status) >= 2:
        pressure("high" if len(status) >= 3 else "watch", "status", "Peer and status pressure",
                 ", ".join(status),
                 "When neighbours, colleagues and school parents set the spending, costs follow the peer group instead of the family's own plan.",
                 "Decide the family's own targets first (savings rate, goals), then spend from what remains.")
    if (prof.get("city_tier") == 1) and srate is not None and srate < th["savings_target"]:
        pressure("watch", "city", "High cost of living in a Tier 1 city", f"Savings rate {_pct(srate)}%",
                 "Rent, commute, help at home and schools cost much more in Tier 1 cities, so the same salary saves less.",
                 "Track the three biggest lines for one month; that is where the room is.")
    biz = prof.get("business")
    business = None
    if biz:
        to = D(biz["annual_turnover"])
        mt = D(biz["volume_mt_per_year"]) if biz.get("volume_mt_per_year") else None
        margin = D(biz["net_margin"]) if biz.get("net_margin") is not None else None
        business = {"product": biz.get("product"), "sector": biz.get("sector"), "annual_turnover": money(to),
                    "volume_mt_per_year": None if mt is None else _q(mt, "0.01"),
                    "realisation_per_mt": None if not mt else money(to / mt),
                    "net_margin_pct": None if margin is None else _pct(margin),
                    "annual_profit": None if margin is None else money(to * margin),
                    "personal_guarantee": bool(biz.get("personal_guarantee"))}
        biz_loans = any(l.paid_by_business or l.kind == "business_loan" for l in hh.liabilities)
        if biz.get("personal_guarantee") or biz_loans:
            pressure("high", "business", "Business and family money are tied together",
                     "Personal guarantee or business loans on the family's books",
                     "If the business has a bad year, the family's home and savings can be on the line.",
                     "Keep a separate family emergency fund the business cannot draw on, and pay yourself a fixed salary.")
    if srate is not None and srate < th["savings_low"]:
        pressure("high", "rate", "Little or nothing left to save",
                 f"Savings rate {_pct(srate)}% (a common target is 20% or more)",
                 "The family is living close to its full income, so any shock goes straight to debt.",
                 "Start with a small automatic saving, then raise it with every increment.")
    order_lv = {"high": 0, "watch": 1}
    pressures.sort(key=lambda p: order_lv[p["level"]])

    savings = {"income": money(income), "essentials": money(ess), "lifestyle": money(disc),
               "surplus": money(surplus), "rate_pct": None if srate is None else _pct(srate),
               "target_pct": _pct(th["savings_target"]),
               "lifestyle_breakdown": {k: money(D(v)) for k, v in life.items()}}

    # ---- crypto -----------------------------------------------------------
    crypto = None
    if crypto_total > ZERO:
        hold = []
        for a in assets:
            if a.kind == "crypto":
                c = asset_class(a)
                hold.append({"coin": a.coin, "label": a.label, "value": money(a.value),
                             "assumed_yearly_swing_pct": _pct((D(fm["classes"][c]["beta"]) ** 2 * D(fm["market_vol"]) ** 2
                                                               + D(fm["classes"][c]["idio"]) ** 2).sqrt())})
        crash = D(tiers["crypto"]["crash"])
        crypto = {"total": money(crypto_total), "holdings": hold,
                  "share_of_financial_pct": _pct(crypto_total / fin_total) if fin_total else None,
                  "loss_in_crash": money(crypto_total * crash), "crash_assumption_pct": _pct(crash),
                  "note": mc["crypto_note"]}

    # ---- life stages ------------------------------------------------------
    stages = []
    for m in hh.members:
        for lim, name, need in LIFE_STAGES:
            if m.age <= lim:
                mp = _member_profile(hh, m.id)
                stages.append({"member": m.name, "age": m.age, "stage": name, "focus": need,
                               "occupation": mc["occupation_label"].get(mp.get("occupation", ""), None),
                               "external": m.external})
                break

    # ---- headline ---------------------------------------------------------
    highs = [p for p in pressures if p["level"] == "high"] + [f for f in flags if f["level"] == "high"]
    headline = (f"{mc['band_label'][final]} risk profile, {liq_words[liq_level].split(':')[0].lower()} liquidity, "
                f"diversification {risk_fin['diversification_score']} out of 100")
    return {
        "household_id": hh.id, "label": hh.label, "headline": headline,
        "top_issues": [p["title"] for p in highs][:3],
        "net_worth": money(gross - debt_out), "gross_assets": money(gross), "loans_outstanding": money(debt_out),
        "financial_assets": money(fin_total), "property": money(property_total),
        "liquidity": liquidity, "diversification": diversification, "risk": risk,
        "allocation": {"profile": final, "rows": alloc,
                       "note": "Education bands by asset type, not a recommendation of any product."},
        "savings": savings, "pressures": pressures, "protection": {
            "life": protection, "health_cover": money(health), "health_target": money(health_target),
            "city_tier": int(tier)},
        "crypto": crypto, "business": business, "life_stages": stages,
        "warnings": warnings, "versions": versions(),
        "disclaimer": "Education only, from synthetic or self-entered data. Not investment, tax or insurance advice.",
    }
