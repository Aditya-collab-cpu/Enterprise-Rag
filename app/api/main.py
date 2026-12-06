"""FastAPI entry point.

Traces: Phase 0 "/health green"; NFR availability.
"""

import asyncio
from typing import Annotated

from fastapi import Depends, FastAPI, Response, status

from app.core.config import Settings, get_settings
from app.core.health import check_postgres, check_redis

app = FastAPI(title="Enterprise RAG Assistant", version="0.1.0")


@app.get("/health")
async def health(response: Response, settings: Annotated[Settings, Depends(get_settings)]) -> dict:
    """200 only if every dependency is reachable; otherwise 503 (fail closed)."""
    pg_ok, redis_ok = await asyncio.gather(check_postgres(settings), check_redis(settings))
    checks = {"postgres": "ok" if pg_ok else "fail", "redis": "ok" if redis_ok else "fail"}
    healthy = pg_ok and redis_ok
    if not healthy:
        response.status_code = status.HTTP_503_SERVICE_UNAVAILABLE
    return {"status": "ok" if healthy else "degraded", "checks": checks}
