"""Shared fixtures: one seeded database, one HTTP client for the app.

The suite runs against a real PostgreSQL (in CI the workflow's
service container; the schema comes from the Alembic migrations,
exactly like production). The seed runs once per test session, the
same seed a local run uses.
"""

import asyncio
import os
import uuid

import httpx
import pytest

from app.main import app


def _seed_once() -> None:
    async def _run() -> None:
        from app.db.session import engine
        from scripts.seed import main

        await main()
        await engine.dispose()

    asyncio.run(_run())


@pytest.fixture(scope="session", autouse=True)
def seeded_db():
    _seed_once()
    yield


@pytest.fixture(autouse=True)
def _clear_rate_limiters():
    from app.core.rate_limit import clear_all_limiters

    clear_all_limiters()
    yield


@pytest.fixture()
async def client():
    transport = httpx.ASGITransport(app=app)
    async with httpx.AsyncClient(
        transport=transport, base_url="http://test/api/v1"
    ) as ac:
        yield ac


def unique(prefix: str) -> str:
    return f"{prefix}-{uuid.uuid4().hex[:8]}"


def unique_phone() -> str:
    return "017" + str(uuid.uuid4().int)[:8]


async def login(client: httpx.AsyncClient, email: str, password: str) -> str:
    response = await client.post(
        "/auth/login", data={"username": email, "password": password}
    )
    assert response.status_code == 200, response.text
    return response.json()["access_token"]


def auth(token: str) -> dict:
    return {"Authorization": f"Bearer {token}"}


OWNER_EMAIL = "sheikhnazmulislamnir@gmail.com"
OWNER_PASSWORD = os.environ.get("OWNER_PASSWORD", "")
ADMIN_EMAIL = "admin@somiti.local"
ADMIN_PASSWORD = "manager123"
MANAGER_EMAIL = "supervisor@somiti.local"
MANAGER_PASSWORD = "supervisor123"
COLLECTOR_EMAIL = "rahim@somiti.local"
COLLECTOR_PASSWORD = "collector123"
