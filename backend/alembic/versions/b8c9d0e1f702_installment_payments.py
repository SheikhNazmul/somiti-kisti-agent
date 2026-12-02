"""per-payment ledger for installments, plus amount_paid <= amount_due

Revision ID: b8c9d0e1f702
Revises: a7b8c9d0e601
Create Date: 2026-12-02

Existing payments are backfilled from the installments table: one
ledger row per installment that has money on it, dated with the
installment's paid_on (its due date when a partial payment left
paid_on empty — the best date the old data has).
"""
from typing import Sequence, Union

import sqlalchemy as sa
from alembic import op

revision: str = "b8c9d0e1f702"
down_revision: Union[str, None] = "a7b8c9d0e601"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.create_table(
        "installment_payments",
        sa.Column("id", sa.Integer(), nullable=False),
        sa.Column("installment_id", sa.Integer(), nullable=False),
        sa.Column("amount", sa.Numeric(precision=12, scale=2), nullable=False),
        sa.Column("paid_on", sa.Date(), nullable=False),
        sa.Column("collected_by", sa.UUID(), nullable=True),
        sa.Column(
            "payment_method",
            sa.String(length=10),
            server_default="cash",
            nullable=False,
        ),
        sa.Column("transaction_id", sa.String(length=64), nullable=True),
        sa.Column("sender_number", sa.String(length=20), nullable=True),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.Column(
            "updated_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.CheckConstraint(
            "amount > 0", name="ck_installment_payments_amount_positive"
        ),
        sa.ForeignKeyConstraint(
            ["collected_by"], ["users.id"]
        ),
        sa.ForeignKeyConstraint(
            ["installment_id"], ["installments.id"], ondelete="CASCADE"
        ),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index(
        "ix_installment_payments_installment_id",
        "installment_payments",
        ["installment_id"],
    )
    op.create_index(
        "ix_installment_payments_paid_on",
        "installment_payments",
        ["paid_on"],
    )
    op.create_check_constraint(
        "ck_installments_amount_paid_not_over_due",
        "installments",
        "amount_paid <= amount_due",
    )
    op.execute(
        """
        INSERT INTO installment_payments
            (installment_id, amount, paid_on, collected_by,
             payment_method, transaction_id, sender_number)
        SELECT id, amount_paid, COALESCE(paid_on, due_date), collected_by,
               payment_method, transaction_id, sender_number
        FROM installments
        WHERE amount_paid > 0
        """
    )


def downgrade() -> None:
    op.drop_constraint(
        "ck_installments_amount_paid_not_over_due",
        "installments",
        type_="check",
    )
    op.drop_index(
        "ix_installment_payments_paid_on", table_name="installment_payments"
    )
    op.drop_index(
        "ix_installment_payments_installment_id",
        table_name="installment_payments",
    )
    op.drop_table("installment_payments")
