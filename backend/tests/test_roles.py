"""Owner protection, area delete guard and supervisor cleanup
(PR #6) — exercised over real HTTP against the seeded database."""

import pytest

from conftest import (
    ADMIN_EMAIL,
    ADMIN_PASSWORD,
    OWNER_EMAIL,
    OWNER_PASSWORD,
    auth,
    login,
    unique,
)


@pytest.fixture()
async def owner_token(client):
    return await login(client, OWNER_EMAIL, OWNER_PASSWORD)


@pytest.fixture()
async def admin_token(client):
    return await login(client, ADMIN_EMAIL, ADMIN_PASSWORD)


async def _make_area(client, token):
    response = await client.post(
        "/areas",
        headers=auth(token),
        json={"name": f"Area {unique('area')}", "collection_day": "sat"},
    )
    assert response.status_code == 201, response.text
    return response.json()["id"]


async def _make_user(client, token, role, area_ids, manager_id=None):
    body = {
        "email": f"{unique('u')}@example.com",
        "password": "password123",
        "full_name": f"Test {role}",
        "role": role,
        "area_ids": area_ids,
    }
    if manager_id is not None:
        body["manager_id"] = manager_id
    response = await client.post("/users", headers=auth(token), json=body)
    assert response.status_code == 201, response.text
    return response.json()


async def _get_user(client, token, user_id):
    response = await client.get("/users", headers=auth(token))
    assert response.status_code == 200
    rows = [u for u in response.json() if u["id"] == user_id]
    assert rows, "user not in the list"
    return rows[0]


async def test_owner_role_and_account_are_protected(
    client, owner_token
):
    response = await client.get("/users", headers=auth(owner_token))
    owner = next(u for u in response.json() if u["email"] == OWNER_EMAIL)
    assert owner["is_owner"] is True
    response = await client.patch(
        f"/users/{owner['id']}",
        headers=auth(owner_token),
        json={"role": "manager"},
    )
    assert response.status_code == 403, response.text
    response = await client.patch(
        f"/users/{owner['id']}",
        headers=auth(owner_token),
        json={"is_active": False},
    )
    assert response.status_code == 403, response.text


async def test_area_with_active_users_cannot_be_deleted(
    client, owner_token, admin_token
):
    area_id = await _make_area(client, admin_token)
    user = await _make_user(client, owner_token, "collector", [area_id])
    response = await client.delete(
        f"/areas/{area_id}", headers=auth(admin_token)
    )
    assert response.status_code == 409, response.text
    # Once the only active user is deactivated, the area deletes.
    response = await client.patch(
        f"/users/{user['id']}",
        headers=auth(owner_token),
        json={"is_active": False},
    )
    assert response.status_code == 200, response.text
    response = await client.delete(
        f"/areas/{area_id}", headers=auth(admin_token)
    )
    assert response.status_code == 204, response.text


async def test_collectors_lose_a_supervisor_who_cannot_supervise(
    client, owner_token
):
    area_x = await _make_area(client, owner_token)
    area_y = await _make_area(client, owner_token)
    manager = await _make_user(client, owner_token, "manager", [area_x])
    collector = await _make_user(
        client, owner_token, "collector", [area_x], manager_id=manager["id"]
    )
    assert collector["manager_id"] == manager["id"]
    # Moving the manager off the collector's area clears the pointer.
    response = await client.patch(
        f"/users/{manager['id']}",
        headers=auth(owner_token),
        json={"area_ids": [area_y]},
    )
    assert response.status_code == 200, response.text
    collector = await _get_user(client, owner_token, collector["id"])
    assert collector["manager_id"] is None
    # A new collector under the manager on area Y...
    collector2 = await _make_user(
        client, owner_token, "collector", [area_y], manager_id=manager["id"]
    )
    assert collector2["manager_id"] == manager["id"]
    # ...loses the supervisor when the manager is deactivated.
    response = await client.patch(
        f"/users/{manager['id']}",
        headers=auth(owner_token),
        json={"is_active": False},
    )
    assert response.status_code == 200, response.text
    collector2 = await _get_user(client, owner_token, collector2["id"])
    assert collector2["manager_id"] is None
