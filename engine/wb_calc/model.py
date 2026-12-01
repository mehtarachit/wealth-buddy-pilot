"""The one schema: financial data model + household dependency model.

Mirrors blueprint sections 8.4 and 8.8 (core.person, relationship, dependency,
essential_obligation, obligation_funder, insurance_policy with employer link,
liability_party). The JSON Schema in schema/household.schema.json describes the
same shape for other languages; this module is the authoritative validator.

Rules carried from the blueprint:
- Money is a decimal string, never a float.
- Healthcare premiums, education, housing and basic living are protected by
  default; unprotecting one needs a written reason (8.8 rule 2).
- Dependency and funder shares sum to <= 1 per (dependant, kind) / obligation;
  the uncovered remainder is reported, never assumed (8.8, 9.3).
- Values with provenance "ai_inferred" are rejected as calc inputs (9.3).
"""
from __future__ import annotations

from dataclasses import dataclass, field
from decimal import Decimal, InvalidOperation
from typing import Any

from .money import ONE, ZERO, D

SCHEMA_VERSION = "1.0"

RELATIONSHIP_KINDS = {"spouse", "partner", "child", "parent", "sibling", "in_law",
                      "grandparent", "grandchild", "other"}
DEPENDENCY_KINDS = {"income", "housing", "healthcare", "education", "care", "debt_guarantee"}
OBLIGATION_CATEGORIES = {"healthcare_premium", "healthcare_care", "education", "housing",
                         "basic_living", "debt_service", "term_life_premium", "other"}
DEFAULT_PROTECTED = {"healthcare_premium", "healthcare_care", "education", "housing", "basic_living"}
INCOME_KINDS = {"salary", "business", "gig", "pension", "rental", "investment_income", "other"}
ASSET_KINDS = {"savings", "current", "fd", "liquid_fund", "debt_fund", "arbitrage_fund",
               "gold_etf", "equity_fund", "stocks", "hybrid_fund", "epf", "ppf", "nps",
               "real_estate", "ulip", "other_locked", "crypto", "employer_stock", "land"}
COINS = {None, "BTC", "ETH", "DOGE", "other"}
EARMARKS = {None, "retirement", "education", "emergency"}
LIABILITY_KINDS = {"home_loan", "education_loan", "personal_loan", "vehicle_loan",
                   "credit_card", "business_loan", "gold_loan", "other"}
POLICY_KINDS = {"health", "super_top_up", "term_life", "group_term_life",
                "personal_accident", "critical_illness"}
ROLES = {"owner", "co_manager", "member", "viewer", "dependant_minor", "care_recipient",
         "trusted_helper", "advisor", "emergency_nominee"}
# Money Check profile (optional; never used by the survival test)
OCCUPATIONS = {"central_govt", "state_govt", "defence", "psu_maharatna", "psu_navratna", "psu_miniratna",
               "psu_other", "top_global", "mnc_large", "indian_large", "sme", "startup", "own_business",
               "professional_practice", "gig", "farmer", "retired", "homemaker", "student", "unemployed"}
GENDERS = {None, "female", "male", "other", "prefer_not_to_say"}
MARITAL = {None, "single", "married", "divorced", "widowed", "separated"}
EDUCATION = {None, "none", "school", "graduate", "postgraduate", "professional", "doctorate"}
SCHOOL_TIERS = {None, "government", "private_budget", "private_mid", "private_premium", "international"}
LIVES = {None, "with_household", "hometown", "elsewhere"}
HOME_KINDS = {None, "owned", "owned_with_loan", "rented", "family_home", "employer_provided"}
LIFESTYLE_KEYS = {"dining_out", "travel", "shopping", "gadgets", "social_events", "domestic_help",
                  "vehicles", "clubs", "subscriptions", "other"}
RISK_QUESTIONS = ("fall_reaction", "experience", "goal", "horizon", "trade_off", "speculation")
PROVENANCE = {"user_entered", "document_extracted", "demo_synthetic", "aa_fetched",
              "ai_inferred"}


class ValidationError(Exception):
    def __init__(self, errors: list[dict]):
        super().__init__("; ".join(f"{e['path']}: {e['code']}" for e in errors))
        self.errors = errors


@dataclass
class Member:
    id: str
    name: str
    age: int
    role: str = "member"
    is_adult: bool = True
    shares_data: bool = True
    external: bool = False             # lives in another household (cross-household support)
    household_ref: str | None = None   # that household's id, when external
    chronic_illness: bool = False
    lifelong_dependency: bool = False


@dataclass
class Relationship:
    from_id: str
    to_id: str
    kind: str


@dataclass
class IncomeSource:
    id: str
    member_id: str
    kind: str
    monthly_net: Decimal
    sector: str | None = None
    variable_share: Decimal = ZERO
    provenance: str = "demo_synthetic"


@dataclass
class Asset:
    id: str
    owner_id: str
    kind: str
    label: str
    value: Decimal
    bank: str | None = None
    earmark: str | None = None
    theme: str | None = None           # e.g. "tech" for thematic exposure
    provenance: str = "demo_synthetic"
    coin: str | None = None            # crypto only: BTC, ETH, DOGE or other
    co_owned: bool = False             # e.g. ancestral land shared with siblings


@dataclass
class LiabilityParty:
    member_id: str
    role: str


@dataclass
class Liability:
    id: str
    kind: str
    label: str
    emi: Decimal
    outstanding: Decimal
    parties: list[LiabilityParty]
    secures_primary_home: bool = False
    paid_by_business: bool = False      # e.g. guaranteed business loan serviced by the company


@dataclass
class Policy:
    id: str
    kind: str
    label: str
    insured: list[str]
    sum_insured: Decimal
    employer_income_source_id: str | None = None
    end_condition: str | None = None


@dataclass
class Funder:
    payer_id: str
    share: Decimal


@dataclass
class Obligation:
    id: str
    category: str
    label: str
    monthly: Decimal
    protected: bool
    beneficiary_id: str | None = None
    unprotect_reason: str | None = None
    annual: list[dict] = field(default_factory=list)   # [{"month": 1-12, "amount": Decimal}]
    linked_liability_id: str | None = None
    linked_policy_id: str | None = None
    funders: list[Funder] = field(default_factory=list)


@dataclass
class Dependency:
    provider_id: str
    dependant_id: str
    kind: str
    share: Decimal
    until_rule: str | None = None


@dataclass
class Goal:
    id: str
    kind: str
    label: str
    beneficiary_id: str | None
    cost_today: Decimal
    due_in_months: int
    inflation: Decimal
    corpus_asset_id: str | None = None


@dataclass
class Household:
    id: str
    tenant_id: str
    label: str
    city: str
    as_of: str                       # "YYYY-MM"; simulation month 1 is the month after
    currency: str
    demo: bool
    shape: str
    members: list[Member]
    relationships: list[Relationship]
    income_sources: list[IncomeSource]
    assets: list[Asset]
    liabilities: list[Liability]
    policies: list[Policy]
    obligations: list[Obligation]
    dependencies: list[Dependency]
    discretionary_monthly: Decimal
    goals: list[Goal]
    notes: str = ""
    raw: dict = field(default_factory=dict, repr=False)

    # ---- lookups -------------------------------------------------------
    def member(self, mid: str) -> Member | None:
        return next((m for m in self.members if m.id == mid), None)

    @property
    def internal_members(self) -> list[Member]:
        return [m for m in self.members if not m.external]

    def income_of(self, mid: str) -> Decimal:
        return sum((s.monthly_net for s in self.income_sources if s.member_id == mid), ZERO)

    @property
    def earners(self) -> list[Member]:
        """In-household members with income, highest income first (stable on ties)."""
        ms = [m for m in self.internal_members if self.income_of(m.id) > ZERO]
        return sorted(ms, key=lambda m: -self.income_of(m.id))


# ---------------------------------------------------------------------------
# Parsing and validation
# ---------------------------------------------------------------------------

class _V:
    def __init__(self):
        self.errors: list[dict] = []
        self.warnings: list[dict] = []

    def err(self, path, code, msg=""):
        self.errors.append({"path": path, "code": code, "message": msg})

    def warn(self, path, code, msg=""):
        self.warnings.append({"path": path, "code": code, "message": msg})

    def money(self, obj, key, path, required=True, allow_negative=False) -> Decimal:
        if key not in obj or obj[key] is None:
            if required:
                self.err(f"{path}.{key}", "required")
            return ZERO
        v = obj[key]
        if isinstance(v, float):
            self.err(f"{path}.{key}", "invalid_money", "money must be a decimal string, not a float")
            return ZERO
        try:
            d = D(v)
        except (InvalidOperation, TypeError, ValueError):
            self.err(f"{path}.{key}", "invalid_money")
            return ZERO
        if d != d.quantize(Decimal("0.0001")):
            self.err(f"{path}.{key}", "invalid_money", "at most 4 decimal places")
        if d < ZERO and not allow_negative:
            self.err(f"{path}.{key}", "negative_not_allowed")
        return d

    def frac(self, obj, key, path, default=None) -> Decimal:
        if key not in obj:
            if default is None:
                self.err(f"{path}.{key}", "required")
                return ZERO
            return D(default)
        try:
            d = D(obj[key]) if not isinstance(obj[key], float) else None
        except (InvalidOperation, TypeError, ValueError):
            d = None
        if d is None or d < ZERO or d > ONE:
            self.err(f"{path}.{key}", "invalid_fraction", "must be a decimal string in [0, 1]")
            return ZERO
        return d

    def enum(self, value, allowed, path):
        if value not in allowed:
            self.err(path, "invalid_enum", f"{value!r} not in {sorted(a for a in allowed if a)}")

    def provenance(self, obj, path):
        p = obj.get("provenance", "demo_synthetic")
        self.enum(p, PROVENANCE, f"{path}.provenance")
        if p == "ai_inferred":
            self.err(f"{path}.provenance", "unaccepted_ai_value",
                     "AI-inferred values cannot be calc inputs until a person confirms them")
        return p


def parse_household(data: dict[str, Any]) -> tuple[Household, list[dict]]:
    """Parse and validate. Raises ValidationError; returns (household, warnings)."""
    v = _V()
    if data.get("schema_version") != SCHEMA_VERSION:
        v.err("schema_version", "unsupported_schema_version", f"expected {SCHEMA_VERSION}")
    if data.get("currency", "INR") != "INR":
        v.err("currency", "unsupported_currency", "the pilot supports INR only")
    as_of = str(data.get("as_of", ""))
    if len(as_of) != 7 or as_of[4] != "-" or not (as_of[:4].isdigit() and as_of[5:].isdigit()) \
            or not 1 <= int(as_of[5:] or 0) <= 12:
        v.err("as_of", "invalid_month", "use YYYY-MM")

    members = []
    ids = set()
    for i, m in enumerate(data.get("members", [])):
        p = f"members[{i}]"
        if m.get("id") in ids:
            v.err(f"{p}.id", "duplicate_id")
        ids.add(m.get("id"))
        role = m.get("role", "member")
        v.enum(role, ROLES, f"{p}.role")
        members.append(Member(id=m["id"], name=m.get("name", m["id"]), age=int(m.get("age", 0)),
                              role=role, is_adult=bool(m.get("is_adult", int(m.get("age", 0)) >= 18)),
                              shares_data=bool(m.get("shares_data", True)),
                              external=bool(m.get("external", False)),
                              household_ref=m.get("household_ref"),
                              chronic_illness=bool(m.get("chronic_illness", False)),
                              lifelong_dependency=bool(m.get("lifelong_dependency", False))))
    if not members:
        v.err("members", "required", "at least one member")
    member_ids = {m.id for m in members}

    def ref(mid, path, allow_none=False):
        if mid is None and allow_none:
            return
        if mid not in member_ids:
            v.err(path, "unknown_member", f"{mid!r}")

    rels = []
    for i, r in enumerate(data.get("relationships", [])):
        p = f"relationships[{i}]"
        v.enum(r.get("kind"), RELATIONSHIP_KINDS, f"{p}.kind")
        ref(r.get("from"), f"{p}.from")
        ref(r.get("to"), f"{p}.to")
        if r.get("from") == r.get("to"):
            v.err(p, "self_relationship")
        rels.append(Relationship(r.get("from"), r.get("to"), r.get("kind")))

    incomes = []
    for i, s in enumerate(data.get("income_sources", [])):
        p = f"income_sources[{i}]"
        v.enum(s.get("kind"), INCOME_KINDS, f"{p}.kind")
        ref(s.get("member_id"), f"{p}.member_id")
        incomes.append(IncomeSource(id=s["id"], member_id=s.get("member_id"), kind=s.get("kind"),
                                    monthly_net=v.money(s, "monthly_net", p), sector=s.get("sector"),
                                    variable_share=v.frac(s, "variable_share", p, default="0"),
                                    provenance=v.provenance(s, p)))
    income_ids = {s.id for s in incomes}

    assets = []
    for i, a in enumerate(data.get("assets", [])):
        p = f"assets[{i}]"
        v.enum(a.get("kind"), ASSET_KINDS, f"{p}.kind")
        v.enum(a.get("earmark"), EARMARKS, f"{p}.earmark")
        v.enum(a.get("coin"), COINS, f"{p}.coin")
        if a.get("kind") == "crypto" and not a.get("coin"):
            v.err(f"{p}.coin", "required", "crypto holdings need a coin: BTC, ETH, DOGE or other")
        ref(a.get("owner_id"), f"{p}.owner_id")
        assets.append(Asset(id=a["id"], owner_id=a.get("owner_id"), kind=a.get("kind"),
                            label=a.get("label", a.get("kind", "")), value=v.money(a, "value", p),
                            bank=a.get("bank"), earmark=a.get("earmark"), theme=a.get("theme"),
                            provenance=v.provenance(a, p), coin=a.get("coin"),
                            co_owned=bool(a.get("co_owned", False))))
    asset_ids = {a.id for a in assets}

    liabilities = []
    for i, l in enumerate(data.get("liabilities", [])):
        p = f"liabilities[{i}]"
        v.enum(l.get("kind"), LIABILITY_KINDS, f"{p}.kind")
        parties = []
        for j, pt in enumerate(l.get("parties", [])):
            v.enum(pt.get("role"), {"borrower", "co_borrower", "guarantor"}, f"{p}.parties[{j}].role")
            ref(pt.get("member_id"), f"{p}.parties[{j}].member_id")
            parties.append(LiabilityParty(pt.get("member_id"), pt.get("role")))
        if not parties:
            v.err(f"{p}.parties", "required", "every liability needs a borrower or guarantor")
        liabilities.append(Liability(id=l["id"], kind=l.get("kind"), label=l.get("label", l.get("kind")),
                                     emi=v.money(l, "emi", p), outstanding=v.money(l, "outstanding", p),
                                     parties=parties,
                                     secures_primary_home=bool(l.get("secures_primary_home", False)),
                                     paid_by_business=bool(l.get("paid_by_business", False))))
    liability_ids = {l.id for l in liabilities}

    policies = []
    for i, pol in enumerate(data.get("policies", [])):
        p = f"policies[{i}]"
        v.enum(pol.get("kind"), POLICY_KINDS, f"{p}.kind")
        for j, mid in enumerate(pol.get("insured", [])):
            ref(mid, f"{p}.insured[{j}]")
        emp = pol.get("employer_income_source_id")
        if emp is not None and emp not in income_ids:
            v.err(f"{p}.employer_income_source_id", "unknown_income_source")
        policies.append(Policy(id=pol["id"], kind=pol.get("kind"), label=pol.get("label", pol.get("kind")),
                               insured=list(pol.get("insured", [])),
                               sum_insured=v.money(pol, "sum_insured", p),
                               employer_income_source_id=emp, end_condition=pol.get("end_condition")))
    policy_ids = {p.id for p in policies}

    obligations = []
    for i, o in enumerate(data.get("obligations", [])):
        p = f"obligations[{i}]"
        cat = o.get("category")
        v.enum(cat, OBLIGATION_CATEGORIES, f"{p}.category")
        ref(o.get("beneficiary_id"), f"{p}.beneficiary_id", allow_none=True)
        protected = o.get("protected", cat in DEFAULT_PROTECTED)
        if cat in DEFAULT_PROTECTED and not protected and not (o.get("unprotect_reason") or "").strip():
            v.err(f"{p}.unprotect_reason", "unprotect_reason_required",
                  f"{cat} is protected by default; a written reason is needed to unprotect it")
        annual = []
        for j, lump in enumerate(o.get("annual", [])):
            mo = int(lump.get("month", 0))
            if not 1 <= mo <= 12:
                v.err(f"{p}.annual[{j}].month", "invalid_month")
            annual.append({"month": mo, "amount": v.money(lump, "amount", f"{p}.annual[{j}]")})
        if o.get("linked_liability_id") and o["linked_liability_id"] not in liability_ids:
            v.err(f"{p}.linked_liability_id", "unknown_liability")
        if o.get("linked_policy_id") and o["linked_policy_id"] not in policy_ids:
            v.err(f"{p}.linked_policy_id", "unknown_policy")
        funders = []
        for j, f in enumerate(o.get("funders", [])):
            ref(f.get("payer_id"), f"{p}.funders[{j}].payer_id")
            share = v.frac(f, "share", f"{p}.funders[{j}]")
            if share == ZERO:
                v.err(f"{p}.funders[{j}].share", "invalid_fraction", "share must be > 0")
            funders.append(Funder(f.get("payer_id"), share))
        total = sum((f.share for f in funders), ZERO)
        if total > ONE:
            v.err(f"{p}.funders", "share_exceeds_100", f"funder shares sum to {total}")
        elif funders and total < ONE:
            v.warn(f"{p}.funders", "unfunded_dependency",
                   f"{(ONE - total) * 100:.0f}% of '{o.get('label', o.get('id'))}' has no recorded "
                   "funder; the engine charges it to this household rather than assume someone pays")
        obligations.append(Obligation(id=o["id"], category=cat, label=o.get("label", cat),
                                      monthly=v.money(o, "monthly", p), protected=bool(protected),
                                      beneficiary_id=o.get("beneficiary_id"),
                                      unprotect_reason=o.get("unprotect_reason"), annual=annual,
                                      linked_liability_id=o.get("linked_liability_id"),
                                      linked_policy_id=o.get("linked_policy_id"), funders=funders))

    # Every serviced liability must have exactly one obligation carrying its EMI.
    for l in liabilities:
        n = sum(1 for o in obligations if o.linked_liability_id == l.id)
        if l.paid_by_business:
            if n:
                v.err(f"liabilities[{l.id}]", "business_paid_liability_has_household_obligation")
        elif l.emi > ZERO and n != 1:
            v.err(f"liabilities[{l.id}]", "liability_needs_one_obligation",
                  "link exactly one debt_service/housing obligation to carry the EMI")

    deps = []
    sums: dict[tuple[str, str], Decimal] = {}
    for i, d in enumerate(data.get("dependencies", [])):
        p = f"dependencies[{i}]"
        v.enum(d.get("kind"), DEPENDENCY_KINDS, f"{p}.kind")
        ref(d.get("provider_id"), f"{p}.provider_id")
        ref(d.get("dependant_id"), f"{p}.dependant_id")
        if d.get("provider_id") == d.get("dependant_id"):
            v.err(p, "self_dependency")
        share = v.frac(d, "share", p)
        key = (d.get("dependant_id"), d.get("kind"))
        sums[key] = sums.get(key, ZERO) + share
        deps.append(Dependency(d.get("provider_id"), d.get("dependant_id"), d.get("kind"), share,
                               d.get("until_rule")))
    for (dep, kind), total in sums.items():
        if total > ONE:
            v.err(f"dependencies[{dep}:{kind}]", "share_exceeds_100", f"shares sum to {total}")
        elif total < ONE:
            v.warn(f"dependencies[{dep}:{kind}]", "unfunded_dependency",
                   f"{(ONE - total) * 100:.0f}% of {dep}'s {kind} has no recorded provider")

    goals = []
    for i, g in enumerate(data.get("goals", [])):
        p = f"goals[{i}]"
        ref(g.get("beneficiary_id"), f"{p}.beneficiary_id", allow_none=True)
        if g.get("corpus_asset_id") and g["corpus_asset_id"] not in asset_ids:
            v.err(f"{p}.corpus_asset_id", "unknown_asset")
        goals.append(Goal(id=g["id"], kind=g.get("kind", "education"), label=g.get("label", g["id"]),
                          beneficiary_id=g.get("beneficiary_id"),
                          cost_today=v.money(g, "cost_today", p), due_in_months=int(g.get("due_in_months", 0)),
                          inflation=v.frac(g, "inflation", p, default="0.08"),
                          corpus_asset_id=g.get("corpus_asset_id")))

    disc = v.money(data, "discretionary_monthly", "$", required=False)

    _validate_profile(v, data, member_ids)
    if v.errors:
        raise ValidationError(v.errors)

    hh = Household(id=data["id"], tenant_id=data.get("tenant_id", "tenant-" + data["id"]),
                   label=data.get("label", data["id"]), city=data.get("city", ""), as_of=as_of,
                   currency="INR", demo=bool(data.get("demo", False)), shape=data.get("shape", ""),
                   members=members, relationships=rels, income_sources=incomes, assets=assets,
                   liabilities=liabilities, policies=policies, obligations=obligations,
                   dependencies=deps, discretionary_monthly=disc, goals=goals,
                   notes=data.get("notes", ""), raw=data)
    return hh, v.warnings


def completeness(hh: Household) -> tuple[Decimal, list[str]]:
    """Consent check (blueprint 8.8 rule 1, CR-11): an adult who has not shared
    data the test needs makes the verdict Incomplete. Never guess."""
    adults = [m for m in hh.internal_members if m.is_adult]
    missing = [f"{m.name} has not shared their income and obligations" for m in adults
               if not m.shares_data]
    if not adults:
        return ONE, missing
    shared = len(adults) - len(missing)
    return (Decimal(shared) / Decimal(len(adults))).quantize(Decimal("0.01")), missing


def _validate_profile(v: _V, data: dict, member_ids: set) -> None:
    """Optional Money Check profile. Gender, marital status and education are recorded
    for context only: no score uses them."""
    for i, m in enumerate(data.get("members", [])):
        mp = m.get("profile") or {}
        p = f"members[{i}].profile"
        if "occupation" in mp:
            v.enum(mp["occupation"], OCCUPATIONS, f"{p}.occupation")
        v.enum(mp.get("gender"), GENDERS, f"{p}.gender")
        v.enum(mp.get("marital_status"), MARITAL, f"{p}.marital_status")
        v.enum(mp.get("education"), EDUCATION, f"{p}.education")
        v.enum(mp.get("school_tier"), SCHOOL_TIERS, f"{p}.school_tier")
        v.enum(mp.get("lives"), LIVES, f"{p}.lives")
        v.enum(mp.get("relation"), RELATIONSHIP_KINDS | {None}, f"{p}.relation")
    pr = data.get("profile")
    if pr is None:
        return
    p = "profile"
    if "city_tier" in pr and pr["city_tier"] not in (1, 2, 3, 4):
        v.err(f"{p}.city_tier", "invalid_enum", "1, 2, 3 or 4")
    v.enum(pr.get("home"), HOME_KINDS, f"{p}.home")
    if pr.get("primary_member_id") is not None and pr["primary_member_id"] not in member_ids:
        v.err(f"{p}.primary_member_id", "unknown_member")
    for k in (pr.get("lifestyle") or {}):
        v.enum(k, LIFESTYLE_KEYS, f"{p}.lifestyle")
        v.money(pr["lifestyle"], k, f"{p}.lifestyle")
    b = pr.get("business")
    if b:
        if b.get("member_id") not in member_ids:
            v.err(f"{p}.business.member_id", "unknown_member")
        for k in ("annual_turnover",):
            v.money(b, k, f"{p}.business")
        for k in ("volume_mt_per_year",):
            if k in b:
                v.money(b, k, f"{p}.business")
        if "net_margin" in b:
            v.frac(b, "net_margin", f"{p}.business")
    ra = pr.get("risk_answers") or {}
    for k, val in ra.items():
        if k not in RISK_QUESTIONS:
            v.err(f"{p}.risk_answers.{k}", "invalid_enum", f"one of {list(RISK_QUESTIONS)}")
        elif not isinstance(val, int) or isinstance(val, bool) or not 1 <= val <= 5:
            v.err(f"{p}.risk_answers.{k}", "invalid_answer", "a whole number from 1 to 5")
