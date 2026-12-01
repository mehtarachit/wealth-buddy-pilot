"""API security and contract tests (M1-10 subset for the pilot)."""
import pytest
from fastapi.testclient import TestClient

from wb_api.main import create_app
from wb_api.security import demo_key

RAO = "re02-rao-bengaluru"
KEY_RAO = demo_key("tenant-re02-rao-bengaluru")
KEY_SEN = demo_key("tenant-sen-kolkata")


@pytest.fixture
def client():
    return TestClient(create_app())


def h(key, idem=None):
    d = {"X-API-Key": key}
    if idem:
        d["Idempotency-Key"] = idem
    return d


def test_health_and_headers(client):
    r = client.get("/health")
    assert r.status_code == 200 and r.json()["ok"]
    assert r.headers["X-Frame-Options"] == "DENY"
    assert "default-src 'self'" in r.headers["Content-Security-Policy"]


def test_requires_api_key(client):
    assert client.get("/v1/households").status_code == 401
    assert client.get("/v1/households", headers=h("wrong")).status_code == 401


def test_tenant_sees_only_own_households(client):
    r = client.get("/v1/households", headers=h(KEY_RAO))
    assert [x["id"] for x in r.json()["households"]] == [RAO]


def test_cross_tenant_is_404_everywhere(client):
    assert client.get(f"/v1/households/{RAO}", headers=h(KEY_SEN)).status_code == 404
    assert client.get(f"/v1/households/{RAO}/snapshot", headers=h(KEY_SEN)).status_code == 404
    body = {"scenarios": [{"template": "unemployment", "case": "base"}]}
    assert client.post(f"/v1/households/{RAO}/survival-tests", json=body, headers=h(KEY_SEN, "x1")).status_code == 404
    assert client.get(f"/v1/households/{RAO}/survival-matrix", headers=h(KEY_SEN)).status_code == 404
    assert client.get(f"/v1/households/{RAO}/money-check", headers=h(KEY_SEN)).status_code == 404
    run = client.post(f"/v1/households/{RAO}/survival-tests", json=body, headers=h(KEY_RAO, "k1")).json()
    assert client.get(f"/v1/calc-runs/{run['calc_run_id']}", headers=h(KEY_SEN)).status_code == 404
    assert client.post(f"/v1/calc-runs/{run['calc_run_id']}/replay", headers=h(KEY_SEN)).status_code == 404


def test_survival_test_needs_idempotency_key_and_replays(client):
    body = {"scenarios": [{"template": "ai_correction", "case": "severe"}], "horizon_months": 24}
    assert client.post(f"/v1/households/{RAO}/survival-tests", json=body, headers=h(KEY_RAO)).status_code == 400
    a = client.post(f"/v1/households/{RAO}/survival-tests", json=body, headers=h(KEY_RAO, "abc"))
    b = client.post(f"/v1/households/{RAO}/survival-tests", json=body, headers=h(KEY_RAO, "abc"))
    assert a.status_code == 200 and b.headers.get("Idempotent-Replay") == "true"
    assert a.json() == b.json()
    other = dict(body, horizon_months=12)
    assert client.post(f"/v1/households/{RAO}/survival-tests", json=other, headers=h(KEY_RAO, "abc")).status_code == 409


def test_replay_is_byte_identical_and_audited(client):
    body = {"scenarios": [{"template": "pandemic", "case": "extreme"}]}
    run = client.post(f"/v1/households/{RAO}/survival-tests", json=body, headers=h(KEY_RAO, "r1")).json()
    rep = client.post(f"/v1/calc-runs/{run['calc_run_id']}/replay", headers=h(KEY_RAO)).json()
    assert rep["byte_identical"] is True
    actions = [e["action"] for e in client.get("/v1/audit", headers=h(KEY_RAO)).json()["events"]]
    assert "survival_test.run" in actions and "calc_run.replay" in actions
    assert client.get("/v1/audit/verify", headers=h(KEY_RAO)).json()["ok"] is True


def test_audit_tamper_detected(client):
    client.get(f"/v1/households/{RAO}", headers=h(KEY_RAO))
    client.get(f"/v1/households/{RAO}", headers=h(KEY_RAO))
    client.app.state.audit._events[0]["action"] = "edited"
    assert client.get("/v1/audit/verify", headers=h(KEY_RAO)).json() == {"ok": False, "broken_at_seq": 1, "events": 2}


def test_create_household_validation_and_tenant_binding(client):
    hh = client.get(f"/v1/households/{RAO}", headers=h(KEY_RAO)).json()
    hh["id"] = "new-one"
    hh["tenant_id"] = "tenant-sen-kolkata"      # attempt to write into another tenant
    r = client.post("/v1/households", json={"household": hh}, headers=h(KEY_RAO, "c1"))
    assert r.status_code == 201
    assert client.get("/v1/households/new-one", headers=h(KEY_SEN)).status_code == 404
    assert client.get("/v1/households/new-one", headers=h(KEY_RAO)).json()["tenant_id"] == "tenant-re02-rao-bengaluru"
    bad = dict(hh, id="bad")
    bad["income_sources"] = [dict(bad["income_sources"][0], provenance="ai_inferred")]
    r = client.post("/v1/households", json={"household": bad}, headers=h(KEY_RAO, "c2"))
    assert r.status_code == 422 and any(e["code"] == "unaccepted_ai_value" for e in r.json()["errors"])


def test_bad_scenario_and_bounds(client):
    r = client.post(f"/v1/households/{RAO}/survival-tests", json={"scenarios": [{"template": "nope"}]},
                    headers=h(KEY_RAO, "b1"))
    assert r.status_code == 422
    r = client.post(f"/v1/households/{RAO}/survival-tests",
                    json={"scenarios": [{"template": "recession"}], "horizon_months": 99}, headers=h(KEY_RAO, "b2"))
    assert r.status_code == 422


def test_money_check_for_persona(client):
    pid = "p1-kapoor-south-mumbai"
    r = client.get(f"/v1/households/{pid}/money-check", headers=h(demo_key(f"tenant-{pid}")))
    assert r.status_code == 200
    body = r.json()
    assert body["risk"]["profile"] and body["crypto"]["holdings"] and "Not investment" in body["disclaimer"]
