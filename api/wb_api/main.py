"""Wealth Buddy pilot API.

Run:  uvicorn wb_api.main:app --reload --app-dir api     (from the repo root)
Docs: http://127.0.0.1:8000/docs   App: http://127.0.0.1:8000/
"""
import copy
import json
import threading
from importlib import resources
from pathlib import Path

from fastapi import Depends, FastAPI, Header, HTTPException, Request
from fastapi.responses import JSONResponse, RedirectResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, Field

from wb_calc import ENGINE_VERSION
from wb_calc.compiler import ScenarioError
from wb_calc.model import ValidationError, parse_household
from wb_calc.money_check import money_check
from wb_calc.survival import family_survival, list_scenarios, run_json, snapshot, survival_matrix, versions

from .security import SECURITY_HEADERS, AuditLog, KeyRing, Principal, demo_key, get_principal_factory

DISCLAIMER = "Demo pilot. Synthetic data only. Stress tests, not predictions. Not financial advice."


def load_demo_households() -> list[dict]:
    """The 12 survival-test households plus the Money Check personas (same schema)."""
    out = []
    for folder in ("households", "personas"):
        base = resources.files("wb_calc").joinpath("data", folder)
        idx = json.loads(base.joinpath("index.json").read_text())
        out += [json.loads(base.joinpath(f"{h['id']}.json").read_text()) for h in idx]
    return out


class Store:
    """In-memory, tenant-partitioned store (pilot). Postgres with FORCE RLS is the target (blueprint 8.5)."""

    def __init__(self):
        self.households: dict[str, dict[str, dict]] = {}
        self.runs: dict[str, dict[str, str]] = {}
        self.run_inputs: dict[str, dict[str, dict]] = {}
        self.idem: dict[tuple[str, str], tuple[str, int, dict]] = {}
        self.lock = threading.Lock()

    def put_household(self, tenant: str, h: dict):
        self.households.setdefault(tenant, {})[h["id"]] = h

    def get_household(self, tenant: str, hid: str) -> dict:
        h = self.households.get(tenant, {}).get(hid)
        if h is None:
            raise HTTPException(404, {"code": "not_found", "message": "No such household for this tenant"})
        return h


class HouseholdIn(BaseModel):
    household: dict


class ScenarioIn(BaseModel):
    template: str
    case: str = "severe"
    start: int = Field(default=1, ge=1, le=36)


class SurvivalIn(BaseModel):
    scenarios: list[ScenarioIn] = Field(min_length=1, max_length=4)
    horizon_months: int = Field(default=24, ge=1, le=36)


def create_app() -> FastAPI:
    app = FastAPI(title="Wealth Buddy pilot API", version=ENGINE_VERSION, description=DISCLAIMER)
    store = Store()
    audit = AuditLog()
    demos = load_demo_households()
    for h in demos:
        store.put_household(h["tenant_id"], h)
    ring = KeyRing.from_env([h["tenant_id"] for h in demos])
    principal = Depends(get_principal_factory(ring))
    app.state.store, app.state.audit = store, audit

    @app.middleware("http")
    async def headers(request: Request, call_next):
        resp = await call_next(request)
        for k, v in SECURITY_HEADERS.items():
            resp.headers.setdefault(k, v)
        if request.url.path.startswith("/v1"):
            resp.headers["Cache-Control"] = "no-store"
        return resp

    @app.exception_handler(ValidationError)
    async def _val(_, exc: ValidationError):
        return JSONResponse(status_code=422, content={"code": "validation_failed", "errors": exc.errors})

    @app.exception_handler(ScenarioError)
    async def _scen(_, exc: ScenarioError):
        return JSONResponse(status_code=422, content={"code": "invalid_scenario", "message": str(exc)})

    def idempotent(p: Principal, key: str | None, payload: dict, fn):
        if not key or len(key) > 128:
            raise HTTPException(400, {"code": "idempotency_key_required",
                                      "message": "POST needs an Idempotency-Key header (max 128 chars)"})
        fp = json.dumps(payload, sort_keys=True)
        with store.lock:
            hit = store.idem.get((p.tenant_id, key))
        if hit:
            if hit[0] != fp:
                raise HTTPException(409, {"code": "idempotency_key_reused",
                                          "message": "This key was used with a different request body"})
            return JSONResponse(status_code=hit[1], content=hit[2], headers={"Idempotent-Replay": "true"})
        status, body = fn()
        with store.lock:
            store.idem[(p.tenant_id, key)] = (fp, status, body)
        return JSONResponse(status_code=status, content=body)

    @app.get("/health")
    def health():
        return {"ok": True, **versions(), "disclaimer": DISCLAIMER}

    @app.get("/v1/scenarios")
    def scenarios():
        return {"scenarios": list_scenarios(), **versions()}

    @app.get("/v1/demo-keys")
    def demo_keys():
        """Demo mode only: the published keys for the seeded synthetic households."""
        return {"note": "Synthetic demo tenants only. Disable with WB_DEMO_MODE=0.",
                "keys": [{"household_id": h["id"], "label": h["label"], "api_key": demo_key(h["tenant_id"])}
                         for h in demos]}

    @app.get("/v1/households")
    def list_households(p: Principal = principal):
        hs = store.households.get(p.tenant_id, {}).values()
        return {"households": [{"id": h["id"], "label": h["label"], "city": h.get("city"),
                                "shape": h.get("shape"), "demo": h.get("demo", False)} for h in hs]}

    @app.get("/v1/households/{hid}")
    def get_household(hid: str, p: Principal = principal):
        h = store.get_household(p.tenant_id, hid)
        audit.append(p.tenant_id, p.key_id, "household.read", hid)
        return h

    @app.post("/v1/households", status_code=201)
    def create_household(body: HouseholdIn, p: Principal = principal,
                         idempotency_key: str | None = Header(default=None)):
        def do():
            h = copy.deepcopy(body.household)
            h["tenant_id"] = p.tenant_id          # the caller can never pick another tenant
            _, warnings = parse_household(h)
            if h["id"] in store.households.get(p.tenant_id, {}):
                raise HTTPException(409, {"code": "exists", "message": "Use PUT to replace"})
            store.put_household(p.tenant_id, h)
            audit.append(p.tenant_id, p.key_id, "household.create", h["id"])
            return 201, {"id": h["id"], "warnings": warnings}
        return idempotent(p, idempotency_key, body.household, do)

    @app.put("/v1/households/{hid}")
    def replace_household(hid: str, body: HouseholdIn, p: Principal = principal):
        store.get_household(p.tenant_id, hid)
        h = copy.deepcopy(body.household)
        h["id"], h["tenant_id"] = hid, p.tenant_id
        _, warnings = parse_household(h)
        store.put_household(p.tenant_id, h)
        audit.append(p.tenant_id, p.key_id, "household.replace", hid)
        return {"id": hid, "warnings": warnings}

    @app.get("/v1/households/{hid}/snapshot")
    def get_snapshot(hid: str, p: Principal = principal):
        hh, warnings = parse_household(store.get_household(p.tenant_id, hid))
        return {"snapshot": snapshot(hh), "warnings": warnings, **versions()}

    @app.get("/v1/households/{hid}/money-check")
    def get_money_check(hid: str, p: Principal = principal):
        """Liquidity, diversification, risk profile, savings pressures. Education only."""
        result = money_check(store.get_household(p.tenant_id, hid))
        audit.append(p.tenant_id, p.key_id, "money_check.run", hid)
        return result

    @app.post("/v1/households/{hid}/survival-tests")
    def survival_test(hid: str, body: SurvivalIn, p: Principal = principal,
                      idempotency_key: str | None = Header(default=None)):
        h = store.get_household(p.tenant_id, hid)
        payload = {"hid": hid, **body.model_dump()}

        def do():
            scen = [s.model_dump() for s in body.scenarios]
            raw = run_json(h, scen, body.horizon_months)
            result = json.loads(raw)
            store.runs.setdefault(p.tenant_id, {})[result["calc_run_id"]] = raw
            store.run_inputs.setdefault(p.tenant_id, {})[result["calc_run_id"]] = {
                "household": copy.deepcopy(h), "scenarios": scen, "horizon_months": body.horizon_months}
            audit.append(p.tenant_id, p.key_id, "survival_test.run", hid,
                         {"calc_run_id": result["calc_run_id"], "verdict": result["verdict"],
                          "input_hash": result["input_hash"]})
            return 200, result
        return idempotent(p, idempotency_key, payload, do)

    @app.get("/v1/households/{hid}/survival-matrix")
    def matrix(hid: str, horizon_months: int = 24, p: Principal = principal):
        if not 1 <= horizon_months <= 36:
            raise HTTPException(422, {"code": "invalid_horizon"})
        h = store.get_household(p.tenant_id, hid)
        audit.append(p.tenant_id, p.key_id, "survival_matrix.run", hid)
        return survival_matrix(h, horizon_months)

    @app.get("/v1/calc-runs/{run_id}")
    def get_run(run_id: str, p: Principal = principal):
        raw = store.runs.get(p.tenant_id, {}).get(run_id)
        if raw is None:
            raise HTTPException(404, {"code": "not_found"})
        return json.loads(raw)

    @app.post("/v1/calc-runs/{run_id}/replay")
    def replay(run_id: str, p: Principal = principal):
        raw = store.runs.get(p.tenant_id, {}).get(run_id)
        if raw is None:
            raise HTTPException(404, {"code": "not_found"})
        inp = store.run_inputs[p.tenant_id][run_id]
        again = run_json(inp["household"], inp["scenarios"], inp["horizon_months"])
        audit.append(p.tenant_id, p.key_id, "calc_run.replay", run_id, {"identical": again == raw})
        return {"calc_run_id": run_id, "byte_identical": again == raw}

    @app.get("/v1/audit")
    def audit_events(p: Principal = principal):
        return {"events": audit.for_tenant(p.tenant_id)}

    @app.get("/v1/audit/verify")
    def audit_verify(p: Principal = principal):
        return audit.verify()

    # Serve the built web app (python scripts/build_web.py writes dist/).
    web = Path(__file__).resolve().parents[2] / "dist"
    if web.is_dir():
        app.mount("/app", StaticFiles(directory=web, html=True), name="web")

        @app.get("/", include_in_schema=False)
        def root():
            return RedirectResponse("/app/")

    return app


app = create_app()
