"""API rules from the review: roles, areas, gata payout, portal
separation and token revocation — exercised over real HTTP against
the seeded database."""

import os

import pytest

from conftest import (
    ADMIN_EMAIL,
    ADMIN_PASSWORD,
    COLLECTOR_EMAIL,
    COLLECTOR_PASSWORD,
    OWNER_EMAIL,
    OWNER_PASSWORD,
    auth,
    login,
    unique,
)


@pytest.fixture()
async def admin_token(client):
    return await login(client, ADMIN_EMAIL, ADMIN_PASSWORD)


@pytest.fixture()
async def owner_token(client):
    return await login(client, OWNER_EMAIL, OWNER_PASSWORD)


async def make_member(client, token, area_id, account_type="both"):
    from conftest import unique_phone

    phone = unique_phone()
    response = await client.post(
        "/members",
        headers=auth(token),
        json={
            "full_name": f"Test {unique('member')}",
            "phone": phone,
            "nid_last4": "4321",
            "area_id": area_id,
            "account_type": account_type,
            "joined_on": "2026-01-05",
        },
    )
    assert response.status_code == 201, response.text
    return response.json()


# --- role rules -----------------------------------------------------


async def test_staff_login_rate_limited(client):
    email = f"{unique('brute')}@example.com"
    for _ in range(5):
        r = await client.post(
            "/auth/login", data={"username": email, "password": "wrong-pass"}
        )
        assert r.status_code == 401
    r = await client.post(
        "/auth/login", data={"username": email, "password": "wrong-pass"}
    )
    assert r.status_code == 429


async def test_set_password_rate_limited(client, admin_token):
    areas = await _area_ids(client, admin_token)
    member = await make_member(client, admin_token, areas[0], "both")
    for _ in range(5):
        r = await client.post(
            "/portal/set-password",
            json={
                "phone": member["phone"],
                "nid_last4": "0000",
                "new_password": "whatever123",
            },
        )
        assert r.status_code == 401
    r = await client.post(
        "/portal/set-password",
        json={
            "phone": member["phone"],
            "nid_last4": "0000",
            "new_password": "whatever123",
        },
    )
    assert r.status_code == 429


async def test_public_register_is_removed(client):
    r = await client.post(
        "/auth/register",
        json={
            "email": "newperson@example.com",
            "password": "password123",
            "full_name": "New Person",
        },
    )
    assert r.status_code in (404, 405)


async def test_collector_cannot_create_user(client):
    token = await login(client, COLLECTOR_EMAIL, COLLECTOR_PASSWORD)
    response = await client.post(
        "/users",
        headers=auth(token),
        json={
            "email": f"{unique('x')}@example.com",
            "password": "password123",
            "full_name": "Nope",
            "role": "collector",
            "area_ids": [1],
        },
    )
    assert response.status_code == 403


async def test_non_owner_admin_cannot_create_admin(client, admin_token):
    response = await client.post(
        "/users",
        headers=auth(admin_token),
        json={
            "email": f"{unique('boss')}@example.com",
            "password": "password123",
            "full_name": "Second Admin",
            "role": "admin",
        },
    )
    assert response.status_code == 403


async def test_owner_can_create_admin(client, owner_token):
    response = await client.post(
        "/users",
        headers=auth(owner_token),
        json={
            "email": f"{unique('boss')}@example.com",
            "password": "password123",
            "full_name": "Second Admin",
            "role": "admin",
        },
    )
    assert response.status_code == 201, response.text


# --- area rules (issue 5) -------------------------------------------


async def _area_ids(client, token):
    response = await client.get("/areas", headers=auth(token))
    assert response.status_code == 200
    return [row["id"] for row in response.json()]


async def test_collector_sees_only_own_area_members(client, owner_token, admin_token):
    areas = await _area_ids(client, admin_token)
    assert len(areas) >= 2
    mine, other = areas[0], areas[1]
    member = await make_member(client, admin_token, other)
    response = await client.post(
        "/users",
        headers=auth(owner_token),
        json={
            "email": f"{unique('col')}@example.com",
            "password": "password123",
            "full_name": "One Area Collector",
            "role": "collector",
            "area_ids": [mine],
        },
    )
    assert response.status_code == 201, response.text
    token = await login(
        client, response.json()["email"], "password123"
    )
    listing = await client.get("/members", headers=auth(token))
    assert listing.status_code == 200
    assert all(row["id"] != member["id"] for row in listing.json())
    detail = await client.get(f"/members/{member['id']}", headers=auth(token))
    assert detail.status_code == 403


async def test_collector_cannot_pay_other_area_installment(
    client, owner_token, admin_token
):
    areas = await _area_ids(client, admin_token)
    mine, other = areas[0], areas[1]
    member = await make_member(client, admin_token, other)
    loan = await client.post(
        "/loans",
        headers=auth(admin_token),
        json={
            "member_id": member["id"],
            "principal": 2000,
            "service_charge_pct": 10,
            "num_installments": 2,
            "start_date": "2026-09-01",
        },
    )
    assert loan.status_code == 201, loan.text
    due = await client.get("/installments/due", headers=auth(admin_token))
    row = next(r for r in due.json() if r["loan_id"] == loan.json()["id"])
    response = await client.post(
        "/users",
        headers=auth(owner_token),
        json={
            "email": f"{unique('col')}@example.com",
            "password": "password123",
            "full_name": "One Area Collector",
            "role": "collector",
            "area_ids": [mine],
        },
    )
    token = await login(client, response.json()["email"], "password123")
    pay = await client.post(
        f"/installments/{row['id']}/pay",
        headers=auth(token),
        json={"amount": 100},
    )
    assert pay.status_code == 403, pay.text


# --- gata rules -------------------------------------------------------


async def test_gata_payout_blocked_until_everyone_paid(
    client, admin_token
):
    members = [
        await make_member(client, admin_token, 1, account_type="gata")
        for _ in range(2)
    ]
    group = await client.post(
        "/gata/groups",
        headers=auth(admin_token),
        json={
            "name": unique("Circle"),
            "amount": 1000,
            "frequency": "weekly",
            "total_slots": 2,
            "start_date": "2026-11-02",
        },
    )
    assert group.status_code == 201, group.text
    gid = group.json()["id"]
    for member in members:
        added = await client.post(
            f"/gata/groups/{gid}/members",
            headers=auth(admin_token),
            json={"member_id": member["id"]},
        )
        assert added.status_code in (200, 201), added.text
    started = await client.post(
        f"/gata/groups/{gid}/start", headers=auth(admin_token)
    )
    assert started.status_code == 200, started.text
    payout = await client.post(
        f"/gata/groups/{gid}/payout",
        headers=auth(admin_token),
        json={"payment_method": "cash"},
    )
    assert payout.status_code == 409, payout.text
    for member in members:
        paid = await client.post(
            f"/gata/groups/{gid}/payments",
            headers=auth(admin_token),
            json={"member_id": member["id"], "round_number": 1},
        )
        assert paid.status_code in (200, 201), paid.text
    payout = await client.post(
        f"/gata/groups/{gid}/payout",
        headers=auth(admin_token),
        json={"payment_method": "cash"},
    )
    assert payout.status_code == 200, payout.text
    history = await client.get(
        f"/gata/groups/{gid}/payouts", headers=auth(admin_token)
    )
    assert history.status_code == 200
    row = history.json()[0]
    # The draw is on record: who was in it, and when it happened.
    assert sorted(row["candidate_ids"]) == sorted(
        m["id"] for m in members
    )
    assert row["drawn_at"] is not None


async def test_manager_cannot_run_gata_payout(client, admin_token):
    members = [
        await make_member(client, admin_token, 1, account_type="gata")
        for _ in range(2)
    ]
    group = await client.post(
        "/gata/groups",
        headers=auth(admin_token),
        json={
            "name": unique("Circle"),
            "amount": 1000,
            "frequency": "weekly",
            "total_slots": 2,
            "start_date": "2026-11-02",
        },
    )
    assert group.status_code == 201, group.text
    gid = group.json()["id"]
    for member in members:
        added = await client.post(
            f"/gata/groups/{gid}/members",
            headers=auth(admin_token),
            json={"member_id": member["id"]},
        )
        assert added.status_code in (200, 201), added.text
    started = await client.post(
        f"/gata/groups/{gid}/start", headers=auth(admin_token)
    )
    assert started.status_code == 200, started.text
    for member in members:
        paid = await client.post(
            f"/gata/groups/{gid}/payments",
            headers=auth(admin_token),
            json={"member_id": member["id"], "round_number": 1},
        )
        assert paid.status_code in (200, 201), paid.text
    manager = await login(client, "supervisor@somiti.local", "supervisor123")
    payout = await client.post(
        f"/gata/groups/{gid}/payout",
        headers=auth(manager),
        json={"payment_method": "cash"},
    )
    assert payout.status_code == 403, payout.text
    payout = await client.post(
        f"/gata/groups/{gid}/payout",
        headers=auth(admin_token),
        json={"payment_method": "cash"},
    )
    assert payout.status_code == 200, payout.text


async def test_manager_cannot_propose_member_outside_own_areas(
    client, owner_token, admin_token
):
    from conftest import unique_phone

    areas = await _area_ids(client, admin_token)
    # Put the manager on whichever area is still manager-free (the
    # seed and other tests may already have taken the first ones).
    token = None
    mine = None
    for candidate in areas:
        response = await client.post(
            "/users",
            headers=auth(owner_token),
            json={
                "email": f"{unique('mgr')}@example.com",
                "password": "password123",
                "full_name": "One Area Manager",
                "role": "manager",
                "area_ids": [candidate],
            },
        )
        if response.status_code == 201:
            mine = candidate
            manager_id = response.json()["id"]
            token = await login(
                client, response.json()["email"], "password123"
            )
            break
    assert mine is not None and token is not None
    other = next(area_id for area_id in areas if area_id != mine)
    body = {
        "full_name": "Proposed Member",
        "phone": unique_phone(),
        "nid_last4": "4321",
        "account_type": "both",
        "joined_on": "2026-01-05",
    }
    outside = await client.post(
        "/members", headers=auth(token), json={**body, "area_id": other}
    )
    assert outside.status_code == 403, outside.text
    inside = await client.post(
        "/members",
        headers=auth(token),
        json={**body, "phone": unique_phone(), "area_id": mine},
    )
    assert inside.status_code == 201, inside.text
    assert inside.json()["status"] == "pending"
    # Free the area's manager slot again for later runs of the suite.
    await client.patch(
        f"/users/{manager_id}",
        headers=auth(owner_token),
        json={"is_active": False},
    )


async def test_reminders_only_cover_the_managers_areas(
    client, owner_token, admin_token, monkeypatch
):
    from pydantic import SecretStr

    from app.core.config import get_settings
    import app.integrations.sms.client as sms_client

    settings = get_settings()
    monkeypatch.setattr(settings, "SMS_API_KEY", SecretStr("test-key"))
    monkeypatch.setattr(settings, "SMS_SENDER_ID", "TEST")
    sent_to: list[str] = []

    async def fake_send(phone: str, message: str) -> str:
        sent_to.append(phone)
        return "ok"

    monkeypatch.setattr(sms_client, "send_sms", fake_send)
    areas = await _area_ids(client, admin_token)
    # First find an area with no manager yet and put our manager there.
    manager_token = None
    mine = None
    for candidate in areas:
        response = await client.post(
            "/users",
            headers=auth(owner_token),
            json={
                "email": f"{unique('rmgr')}@example.com",
                "password": "password123",
                "full_name": "Reminder Manager",
                "role": "manager",
                "area_ids": [candidate],
            },
        )
        if response.status_code == 201:
            mine = candidate
            manager_id = response.json()["id"]
            manager_token = await login(
                client, response.json()["email"], "password123"
            )
            break
    assert mine is not None and manager_token is not None
    other = next(area_id for area_id in areas if area_id != mine)
    members = {}
    for label, area_id in (("mine", mine), ("other", other)):
        member = await make_member(client, admin_token, area_id)
        loan = await client.post(
            "/loans",
            headers=auth(admin_token),
            json={
                "member_id": member["id"],
                "principal": 2000,
                "service_charge_pct": 10,
                "num_installments": 2,
                "start_date": "2026-09-01",
            },
        )
        assert loan.status_code == 201, loan.text
        members[label] = member
    result = await client.post("/reminders/due", headers=auth(manager_token))
    assert result.status_code == 200, result.text
    assert members["mine"]["phone"] in sent_to
    assert members["other"]["phone"] not in sent_to
    # Free the area's manager slot again for later runs of the suite.
    await client.patch(
        f"/users/{manager_id}",
        headers=auth(owner_token),
        json={"is_active": False},
    )


# --- portal separation ------------------------------------------------


async def test_portal_and_staff_tokens_are_separate(client, admin_token):
    member = await make_member(client, admin_token, 1)
    set_pw = await client.post(
        "/portal/set-password",
        json={
            "phone": member["phone"],
            "nid_last4": "4321",
            "new_password": "memberpass1",
        },
    )
    assert set_pw.status_code == 204, set_pw.text
    member_login = await client.post(
        "/portal/login",
        json={"phone": member["phone"], "password": "memberpass1"},
    )
    assert member_login.status_code == 200
    member_token = member_login.json()["access_token"]
    staff_side = await client.get("/members", headers=auth(member_token))
    assert staff_side.status_code == 401
    portal_side = await client.get("/portal/me", headers=auth(admin_token))
    assert portal_side.status_code == 401
    own = await client.get("/portal/me", headers=auth(member_token))
    assert own.status_code == 200
    # The member's own payment history rides along (empty for him).
    assert own.json()["payments"] == []


# --- token revocation (issue 12) ---------------------------------------


async def test_mcp_tool_blocked_without_a_user(client):
    from app.mcp.dependencies import run_tool

    result = await run_tool("find_member", {"search": "anyone"})
    assert result == {"error": "Not authenticated"}


async def test_mcp_tool_scoped_to_the_callers_areas(
    client, owner_token, admin_token
):
    import uuid

    from app.mcp.dependencies import current_mcp_user_id, run_tool

    areas = await _area_ids(client, admin_token)
    mine, other = areas[0], areas[1]
    member = await make_member(client, admin_token, other)
    response = await client.post(
        "/users",
        headers=auth(owner_token),
        json={
            "email": f"{unique('mcpcol')}@example.com",
            "password": "password123",
            "full_name": "MCP Collector",
            "role": "collector",
            "area_ids": [mine],
        },
    )
    assert response.status_code == 201, response.text
    token = await login(client, response.json()["email"], "password123")
    me = await client.get("/auth/me", headers=auth(token))
    reset = current_mcp_user_id.set(uuid.UUID(me.json()["id"]))
    try:
        result = await run_tool(
            "find_member", {"search": member["full_name"]}
        )
    finally:
        current_mcp_user_id.reset(reset)
    assert all(
        row["id"] != member["id"] for row in result.get("members", [])
    )


async def test_nid_last4_only_admins_see_it(client, owner_token, admin_token):
    areas = await _area_ids(client, admin_token)
    member = await make_member(client, admin_token, areas[0])
    as_admin = await client.get(
        f"/members/{member['id']}", headers=auth(admin_token)
    )
    assert as_admin.status_code == 200
    assert as_admin.json()["nid_last4"] == member["nid_last4"]
    response = await client.post(
        "/users",
        headers=auth(owner_token),
        json={
            "email": f"{unique('nidcol')}@example.com",
            "password": "password123",
            "full_name": "NID Check Collector",
            "role": "collector",
            "area_ids": [areas[0]],
        },
    )
    assert response.status_code == 201, response.text
    token = await login(client, response.json()["email"], "password123")
    as_collector = await client.get(
        f"/members/{member['id']}", headers=auth(token)
    )
    assert as_collector.status_code == 200
    assert "nid_last4" not in as_collector.json()
    listing = await client.get("/members", headers=auth(token))
    assert all("nid_last4" not in row for row in listing.json())


async def test_password_reset_kills_old_tokens(client, owner_token):
    created = await client.post(
        "/users",
        headers=auth(owner_token),
        json={
            "email": f"{unique('rev')}@example.com",
            "password": "password123",
            "full_name": "Revoke Me",
            "role": "collector",
            "area_ids": [1],
        },
    )
    assert created.status_code == 201, created.text
    user_id = created.json()["id"]
    old_token = await login(client, created.json()["email"], "password123")
    ok = await client.get("/areas", headers=auth(old_token))
    assert ok.status_code == 200
    reset = await client.post(
        f"/users/{user_id}/reset-password",
        headers=auth(owner_token),
        json={"new_password": "newpassword1"},
    )
    assert reset.status_code == 200, reset.text
    stale = await client.get("/areas", headers=auth(old_token))
    assert stale.status_code == 401


# --- late fee, delete guards, status rules, one-active-loan index ---


async def _make_loan(client, token, member_id, principal=2000, n=2):
    response = await client.post(
        "/loans",
        headers=auth(token),
        json={
            "member_id": member_id,
            "principal": principal,
            "service_charge_pct": 10,
            "num_installments": n,
            "start_date": "2026-09-01",
        },
    )
    assert response.status_code == 201, response.text
    return response.json()


async def _due_row(client, token, loan_id, number=1):
    due = await client.get("/installments/due", headers=auth(token))
    assert due.status_code == 200
    rows = [
        r
        for r in due.json()
        if r["loan_id"] == loan_id and r["number"] == number
    ]
    assert rows, "installment not in the due list"
    return rows[0]


async def test_late_fee_is_stored_collected_first_and_never_vanishes(
    client, admin_token
):
    areas = await _area_ids(client, admin_token)
    member = await make_member(client, admin_token, areas[0])
    loan = await _make_loan(client, admin_token, member["id"])
    settings = await client.put(
        "/settings",
        headers=auth(admin_token),
        json={
            "late_fee_type": "flat",
            "late_fee_value": 100,
            "late_fee_after_days": 0,
        },
    )
    assert settings.status_code == 200, settings.text
    try:
        row = await _due_row(client, admin_token, loan["id"])
        # A read shows the fee but stores nothing...
        assert float(row["late_fee"]) == 100.0
        assert row["late_fee_charged"] is None
        # ...so after a settings change the read follows the new rule.
        await client.put(
            "/settings",
            headers=auth(admin_token),
            json={"late_fee_value": 500},
        )
        row = await _due_row(client, admin_token, loan["id"])
        assert float(row["late_fee"]) == 500.0
        assert row["late_fee_charged"] is None
        await client.put(
            "/settings",
            headers=auth(admin_token),
            json={"late_fee_value": 100},
        )
        # Paying 150 freezes the fee at 100 and collects it first:
        # 100 clears the fee, 50 pays principal.
        row = await _due_row(client, admin_token, loan["id"])
        pay = await client.post(
            f"/installments/{row['id']}/pay",
            headers=auth(admin_token),
            json={"amount": 150},
        )
        assert pay.status_code == 200, pay.text
        assert float(pay.json()["late_fee_charged"]) == 100.0
        assert float(pay.json()["late_fee_paid"]) == 100.0
        assert float(pay.json()["amount_paid"]) == 50.0
        # The frozen fee ignores later settings changes...
        await client.put(
            "/settings",
            headers=auth(admin_token),
            json={"late_fee_value": 500},
        )
        row = await _due_row(client, admin_token, loan["id"])
        assert float(row["late_fee_charged"]) == 100.0
        # ...while installment 2 is still unassessed, so the balance
        # shows its fee at the current rule (500), and #1's is paid.
        balance = await client.get(
            f"/members/{member['id']}/balance", headers=auth(admin_token)
        )
        assert float(balance.json()["late_fee_total"]) == 500.0
        # Overpaying beyond principal + fee is still refused.
        over = await client.post(
            f"/installments/{row['id']}/pay",
            headers=auth(admin_token),
            json={"amount": 99999},
        )
        assert over.status_code == 409, over.text
    finally:
        await client.put(
            "/settings",
            headers=auth(admin_token),
            json={
                "late_fee_type": "none",
                "late_fee_value": 0,
                "late_fee_after_days": 7,
            },
        )



async def test_loan_and_member_with_payments_cannot_be_deleted(
    client, admin_token
):
    areas = await _area_ids(client, admin_token)
    member = await make_member(client, admin_token, areas[0])
    loan = await _make_loan(client, admin_token, member["id"])
    row = await _due_row(client, admin_token, loan["id"])
    pay = await client.post(
        f"/installments/{row['id']}/pay",
        headers=auth(admin_token),
        json={"amount": 100},
    )
    assert pay.status_code == 200, pay.text
    response = await client.delete(
        f"/loans/{loan['id']}", headers=auth(admin_token)
    )
    assert response.status_code == 409, response.text
    response = await client.delete(
        f"/members/{member['id']}", headers=auth(admin_token)
    )
    assert response.status_code == 409, response.text
    # A loan with no payments and a member with no history delete fine.
    member2 = await make_member(client, admin_token, areas[0])
    loan2 = await _make_loan(client, admin_token, member2["id"])
    response = await client.delete(
        f"/loans/{loan2['id']}", headers=auth(admin_token)
    )
    assert response.status_code == 204, response.text
    response = await client.delete(
        f"/members/{member2['id']}", headers=auth(admin_token)
    )
    assert response.status_code == 204, response.text


async def test_loan_status_transitions_follow_the_rules(
    client, admin_token
):
    areas = await _area_ids(client, admin_token)
    member = await make_member(client, admin_token, areas[0])
    loan = await _make_loan(client, admin_token, member["id"])

    async def set_status(status):
        return await client.patch(
            f"/loans/{loan['id']}/status",
            headers=auth(admin_token),
            json={"status": status},
        )

    # Unpaid loan cannot close.
    assert (await set_status("closed")).status_code == 409
    # Active -> defaulted is always allowed.
    response = await set_status("defaulted")
    assert response.status_code == 200, response.text
    # Defaulted cannot go back to active.
    assert (await set_status("active")).status_code == 409
    # Pay everything, then defaulted -> closed works.
    for number in (1, 2):
        row = await _due_row(client, admin_token, loan["id"], number)
        pay = await client.post(
            f"/installments/{row['id']}/pay",
            headers=auth(admin_token),
            json={"amount": float(row["amount_due"]) - float(row["amount_paid"])},
        )
        assert pay.status_code == 200, pay.text
    response = await set_status("closed")
    assert response.status_code == 200, response.text
    # A closed loan never reopens.
    assert (await set_status("active")).status_code == 409
    assert (await set_status("defaulted")).status_code == 409


async def test_database_allows_only_one_active_loan_per_member(
    client, admin_token
):
    from datetime import date as date_type

    from sqlalchemy.exc import IntegrityError

    from app.db.session import SessionLocal
    from app.modules.loans.models import Loan, LoanStatus

    areas = await _area_ids(client, admin_token)
    member = await make_member(client, admin_token, areas[0])
    await _make_loan(client, admin_token, member["id"])
    # Bypass the service check with a direct insert: the partial
    # unique index itself must refuse a second active loan.
    async with SessionLocal() as session:
        session.add(
            Loan(
                member_id=member["id"],
                principal=1000,
                service_charge_pct=10,
                total_payable=1100,
                num_installments=1,
                installment_amount=1100,
                start_date=date_type(2026, 9, 1),
                status=LoanStatus.active,
            )
        )
        try:
            await session.flush()
            raised = False
        except IntegrityError:
            raised = True
            await session.rollback()
    assert raised, "the one-active-loan index did not fire"


async def test_staff_can_change_their_own_password(client):
    from conftest import ADMIN_EMAIL, ADMIN_PASSWORD, login

    token = await login(client, ADMIN_EMAIL, ADMIN_PASSWORD)
    # A wrong current password is a 400 (not 401: the token is
    # fine, and the frontend reads any 401 as a dead session), and
    # the session survives it.
    response = await client.post(
        "/auth/change-password",
        headers=auth(token),
        json={"old_password": "not-the-password", "new_password": "newpass456"},
    )
    assert response.status_code == 400, response.text
    response = await client.get("/auth/me", headers=auth(token))
    assert response.status_code == 200, response.text
    # The right one works...
    response = await client.post(
        "/auth/change-password",
        headers=auth(token),
        json={"old_password": ADMIN_PASSWORD, "new_password": "newpass456"},
    )
    assert response.status_code == 204, response.text
    # ...the old token dies with the change...
    response = await client.get("/auth/me", headers=auth(token))
    assert response.status_code == 401, response.text
    # ...the old password no longer logs in...
    response = await client.post(
        "/auth/login",
        data={"username": ADMIN_EMAIL, "password": ADMIN_PASSWORD},
    )
    assert response.status_code == 401, response.text
    # ...and the new one does. Then change it back for other runs.
    token = await login(client, ADMIN_EMAIL, "newpass456")
    response = await client.post(
        "/auth/change-password",
        headers=auth(token),
        json={"old_password": "newpass456", "new_password": ADMIN_PASSWORD},
    )
    assert response.status_code == 204, response.text


async def test_member_wrong_old_password_is_400_and_token_survives(
    client, admin_token
):
    areas = await _area_ids(client, admin_token)
    member = await make_member(client, admin_token, areas[0])
    response = await client.post(
        "/portal/set-password",
        json={
            "phone": member["phone"],
            "nid_last4": "4321",
            "new_password": "memberpass1",
        },
    )
    assert response.status_code == 204, response.text
    response = await client.post(
        "/portal/login",
        json={"phone": member["phone"], "password": "memberpass1"},
    )
    assert response.status_code == 200, response.text
    token = response.json()["access_token"]
    # Wrong current password: 400, and the member stays logged in.
    response = await client.post(
        "/portal/change-password",
        headers=auth(token),
        json={"old_password": "not-it", "new_password": "memberpass2"},
    )
    assert response.status_code == 400, response.text
    response = await client.get("/portal/me", headers=auth(token))
    assert response.status_code == 200, response.text
    # The right one works and revokes the old token as before.
    response = await client.post(
        "/portal/change-password",
        headers=auth(token),
        json={"old_password": "memberpass1", "new_password": "memberpass2"},
    )
    assert response.status_code == 204, response.text
    response = await client.get("/portal/me", headers=auth(token))
    assert response.status_code == 401, response.text


async def test_actions_are_written_to_the_audit_log(client, admin_token):
    from conftest import COLLECTOR_EMAIL, COLLECTOR_PASSWORD, login

    areas = await _area_ids(client, admin_token)
    member = await make_member(client, admin_token, areas[0])
    loan = await _make_loan(client, admin_token, member["id"])
    row = await _due_row(client, admin_token, loan["id"])
    pay = await client.post(
        f"/installments/{row['id']}/pay",
        headers=auth(admin_token),
        json={"amount": 100},
    )
    assert pay.status_code == 200, pay.text
    response = await client.get("/audit-logs", headers=auth(admin_token))
    assert response.status_code == 200, response.text
    entries = response.json()
    pay_entries = [e for e in entries if e["action"] == "installment.pay"]
    assert pay_entries, "the payment was not audited"
    entry = pay_entries[0]
    assert entry["actor_email"] == ADMIN_EMAIL
    assert entry["entity_type"] == "installment"
    assert entry["entity_id"] == str(row["id"])
    assert entry["details"]["amount"] == "100"
    actions = {e["action"] for e in entries}
    assert "member.create" in actions
    assert "loan.create" in actions
    # The trail is admin-only.
    collector = await login(client, COLLECTOR_EMAIL, COLLECTOR_PASSWORD)
    response = await client.get("/audit-logs", headers=auth(collector))
    assert response.status_code == 403, response.text


# --- roles: owner protection, area delete guard, supervisor cleanup ---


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
