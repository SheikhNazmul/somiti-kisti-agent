"""Audit log (PR #5) — every money- or state-changing action lands
in the audit trail, readable by admins only."""

import pytest

from conftest import ADMIN_EMAIL, ADMIN_PASSWORD, auth, login, unique


@pytest.fixture()
async def admin_token(client):
    return await login(client, ADMIN_EMAIL, ADMIN_PASSWORD)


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


async def _area_ids(client, token):
    response = await client.get("/areas", headers=auth(token))
    assert response.status_code == 200
    return [row["id"] for row in response.json()]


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
