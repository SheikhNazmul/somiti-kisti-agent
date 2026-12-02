"""record who was in the gata draw and when it happened

Revision ID: a7b8c9d0e601
Revises: f1a2b3c4d501
Create Date: 2026-12-02

"""
from typing import Sequence, Union

import sqlalchemy as sa
from alembic import op

revision: str = "a7b8c9d0e601"
down_revision: Union[str, None] = "f1a2b3c4d501"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.add_column(
        "gata_payouts",
        sa.Column("candidate_ids", sa.JSON(), nullable=True),
    )
    op.add_column(
        "gata_payouts",
        sa.Column(
            "drawn_at", sa.DateTime(timezone=True), nullable=True
        ),
    )


def downgrade() -> None:
    op.drop_column("gata_payouts", "drawn_at")
    op.drop_column("gata_payouts", "candidate_ids")
