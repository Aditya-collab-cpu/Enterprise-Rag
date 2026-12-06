"""Dependency health checks used by /health.

Traces: NFR availability (99.9%); a node that cannot reach its dependencies must
report unhealthy so the load balancer stops routing to it.
"""

import asyncio

import psycopg
import redis.asyncio as aioredis

from app.core.config import Settings


def _check_postgres_sync(settings: Settings) -> bool:
    with psycopg.connect(
        settings.postgres_dsn, connect_timeout=max(1, int(settings.health_check_timeout_s))
    ) as conn:
        row = conn.execute("SELECT 1 FROM pg_extension WHERE extname = 'vector'").fetchone()
        return row is not None


async def check_postgres(settings: Settings) -> bool:
    """True if Postgres answers and the pgvector extension is installed.

    Uses sync psycopg in a worker thread: psycopg's async mode does not work with
    Windows' default event loop, and this keeps dev (Windows) and prod (Linux) identical.
    """
    try:
        return await asyncio.to_thread(_check_postgres_sync, settings)
    except Exception:  # any failure means unhealthy (fail closed)
        return False


async def check_redis(settings: Settings) -> bool:
    """True if Redis answers PING."""
    client = aioredis.from_url(
        settings.redis_url,
        socket_timeout=settings.health_check_timeout_s,
        socket_connect_timeout=settings.health_check_timeout_s,
    )
    try:
        return bool(await client.ping())
    except Exception:  # any failure means unhealthy (fail closed)
        return False
    finally:
        await client.aclose()
