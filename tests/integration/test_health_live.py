"""Live /health against docker-compose Postgres + Redis.

Run with: docker compose up -d postgres redis; pytest -m integration
"""

import pytest
from fastapi.testclient import TestClient

from app.api.main import app

pytestmark = pytest.mark.integration


def test_health_green_against_real_services():
    r = TestClient(app).get("/health")
    assert r.status_code == 200, r.json()
    assert r.json()["checks"] == {"postgres": "ok", "redis": "ok"}
