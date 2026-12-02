"""The shared loan math: installments must always sum to the total,
with the last one absorbing the rounding difference."""

from datetime import date
from decimal import Decimal

from app.modules.loans.calculations import build_installments, loan_totals


def test_totals_round_to_cents():
    total, installment = loan_totals(Decimal("10000"), Decimal("10"), 3)
    assert total == Decimal("11000.00")
    assert installment == Decimal("3666.67")


def test_installments_sum_to_total():
    rows = build_installments(
        loan_id=1,
        principal=Decimal("10000"),
        service_charge_pct=Decimal("10"),
        num_installments=3,
        start_date=date(2026, 1, 1),
        grace_days=15,
    )
    assert sum(r.amount_due for r in rows) == Decimal("11000.00")
    assert rows[-1].amount_due == Decimal("3666.66")


def test_installments_sum_to_total_even_split():
    rows = build_installments(
        loan_id=1,
        principal=Decimal("20000"),
        service_charge_pct=Decimal("10"),
        num_installments=10,
        start_date=date(2026, 1, 1),
        grace_days=15,
    )
    assert len(rows) == 10
    assert sum(r.amount_due for r in rows) == Decimal("22000.00")
    assert all(r.amount_due == Decimal("2200.00") for r in rows)


def test_first_due_after_grace_then_weekly():
    rows = build_installments(
        loan_id=1,
        principal=Decimal("5000"),
        service_charge_pct=Decimal("10"),
        num_installments=2,
        start_date=date(2026, 1, 1),
        grace_days=15,
    )
    assert rows[0].due_date == date(2026, 1, 16)
    assert rows[1].due_date == date(2026, 1, 23)
