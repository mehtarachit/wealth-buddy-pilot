"""Security defaults for the pilot API.

- Tenant isolation: every request is bound to one tenant by its API key; every
  read and write is filtered by that tenant id; another tenant's resource is a
  404, never a 403, so ids cannot be probed (blueprint 8.5 RLS pattern, in app code).
- API keys are stored only as SHA-256 hashes and compared in constant time.
- Append-only, hash-chained audit log: each event stores the previous event's
  hash, so any edit or deletion breaks verification (blueprint SEC-01..04).
- Security headers on every response.
"""
from __future__ import annotations

import hashlib
import hmac
import json
import os
import threading
import time
from dataclasses import dataclass

from fastapi import Header, HTTPException, Request


def sha256(s: str) -> str:
    return hashlib.sha256(s.encode("utf-8")).hexdigest()


@dataclass(frozen=True)
class Principal:
    tenant_id: str
    key_id: str
    role: str = "owner"


class KeyRing:
    """API key -> tenant. Keys come from WB_API_KEYS (JSON {"key": "tenant"}) or,
    in demo mode, one demo key per seeded household."""

    def __init__(self):
        self._by_hash: dict[str, Principal] = {}

    def add(self, raw_key: str, tenant_id: str, role: str = "owner"):
        h = sha256(raw_key)
        self._by_hash[h] = Principal(tenant_id=tenant_id, key_id=h[:12], role=role)

    def resolve(self, raw_key: str | None) -> Principal | None:
        if not raw_key:
            return None
        h = sha256(raw_key)
        for known, p in self._by_hash.items():
            if hmac.compare_digest(known, h):
                return p
        return None

    @classmethod
    def from_env(cls, demo_tenants: list[str]) -> "KeyRing":
        ring = cls()
        raw = os.environ.get("WB_API_KEYS")
        if raw:
            for k, tenant in json.loads(raw).items():
                ring.add(k, tenant)
        if os.environ.get("WB_DEMO_MODE", "1") == "1":
            for t in demo_tenants:
                ring.add(demo_key(t), t)
        return ring


def demo_key(tenant_id: str) -> str:
    """Published demo keys. Demo mode only; turn off with WB_DEMO_MODE=0."""
    return "wbdemo_" + tenant_id.removeprefix("tenant-")


class AuditLog:
    GENESIS = "0" * 64

    def __init__(self):
        self._events: list[dict] = []
        self._lock = threading.Lock()

    def append(self, tenant_id: str, actor: str, action: str, resource: str, detail: dict | None = None) -> dict:
        with self._lock:
            prev = self._events[-1]["hash"] if self._events else self.GENESIS
            body = {"seq": len(self._events) + 1, "ts": int(time.time()), "tenant_id": tenant_id,
                    "actor": actor, "action": action, "resource": resource, "detail": detail or {},
                    "prev_hash": prev}
            body["hash"] = sha256(json.dumps(body, sort_keys=True, separators=(",", ":")))
            self._events.append(body)
            return body

    def for_tenant(self, tenant_id: str) -> list[dict]:
        return [e for e in self._events if e["tenant_id"] == tenant_id]

    def verify(self) -> dict:
        prev = self.GENESIS
        for e in self._events:
            body = {k: v for k, v in e.items() if k != "hash"}
            if body["prev_hash"] != prev or sha256(json.dumps(body, sort_keys=True, separators=(",", ":"))) != e["hash"]:
                return {"ok": False, "broken_at_seq": e["seq"], "events": len(self._events)}
            prev = e["hash"]
        return {"ok": True, "events": len(self._events), "head": prev}


SECURITY_HEADERS = {
    "X-Content-Type-Options": "nosniff",
    "X-Frame-Options": "DENY",
    "Referrer-Policy": "no-referrer",
    "Permissions-Policy": "camera=(), microphone=(), geolocation=()",
    "Cross-Origin-Opener-Policy": "same-origin",
    "Content-Security-Policy": (
        "default-src 'self'; script-src 'self' 'unsafe-eval' 'wasm-unsafe-eval' https://cdn.jsdelivr.net; "
        "connect-src 'self' https://cdn.jsdelivr.net; style-src 'self' 'unsafe-inline' https://fonts.googleapis.com; "
        "font-src https://fonts.gstatic.com; img-src 'self' data:; frame-ancestors 'none'; base-uri 'none'"),
}


def get_principal_factory(ring: KeyRing):
    def get_principal(request: Request, x_api_key: str | None = Header(default=None)) -> Principal:
        p = ring.resolve(x_api_key)
        if p is None:
            raise HTTPException(status_code=401, detail={"code": "unauthenticated",
                                                         "message": "Send a valid X-API-Key header"})
        request.state.principal = p
        return p
    return get_principal
