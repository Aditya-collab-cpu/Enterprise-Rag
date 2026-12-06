"""Unit tests for /health (no real Postgres/Redis). Traces: NFR availability, BR-8."""

import pytest
from fastapi.testclient import TestClient

from app.api import main

pytestmark = pytest.mark.unit


def _patch(monkeypatch, pg: bool, rd: bool) -> TestClient:
    async def fake_pg(_s):
        return pg

    async def fake_rd(_s):
        return rd

    monkeypatch.setattr(main, "check_postgres", fake_pg)
    monkeypatch.setattr(main, "check_redis", fake_rd)
    return TestClient(main.app)


def test_health_ok_when_all_dependencies_up(monkeypatch):
    r = _patch(monkeypatch, True, True).get("/health")
    assert r.status_code == 200
    assert r.json() == {"status": "ok", "checks": {"postgres": "ok", "redis": "ok"}}


@pytest.mark.parametrize(("pg", "rd"), [(False, True), (True, False), (False, False)])
def test_health_fails_closed_when_any_dependency_down(monkeypatch, pg, rd):
    r = _patch(monkeypatch, pg, rd).get("/health")
    assert r.status_code == 503
    assert r.json()["status"] == "degraded"
