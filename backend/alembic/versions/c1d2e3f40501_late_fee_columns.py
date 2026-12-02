"""stored late fee on installments

Revision ID: c1d2e3f40501
Revises: b8c9d0e1f702
Create Date: 2026-12-02

The late fee used to be computed on the fly and vanished once an
installment was paid, so it could be shown but never collected. Now
it is assessed once, stored in late_fee_charged (NULL until then),
and paid down through late_fee_paid.
"""

from typing import Sequence, Union

import sqlalchemy as sa
from alembic import op

revision: str = "c1d2e3f40501"
down_revision: Union[str, None] = "b8c9d0e1f702"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.add_column(
        "installments",
        sa.Column("late_fee_charged", sa.Numeric(12, 2), nullable=True),
    )
    op.add_column(
        "installments",
        sa.Column(
            "late_fee_paid",
            sa.Numeric(12, 2),
            nullable=False,
            server_default="0",
        ),
    )


def downgrade() -> None:
    op.drop_column("installments", "late_fee_paid")
    op.drop_column("installments", "late_fee_charged")
