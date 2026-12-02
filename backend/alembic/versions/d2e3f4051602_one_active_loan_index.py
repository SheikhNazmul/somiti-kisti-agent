"""one active loan per member (partial unique index)

Revision ID: d2e3f4051602
Revises: c1d2e3f40501
Create Date: 2026-12-02

The service checks for an active loan before creating a new one,
but two requests arriving together can both pass the check. The
database now enforces it: a partial unique index over active loans.
"""

from typing import Sequence, Union

import sqlalchemy as sa
from alembic import op

revision: str = "d2e3f4051602"
down_revision: Union[str, None] = "c1d2e3f40501"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.create_index(
        "uq_one_active_loan",
        "loans",
        ["member_id"],
        unique=True,
        postgresql_where=sa.text("status = 'active'"),
    )


def downgrade() -> None:
    op.drop_index("uq_one_active_loan", table_name="loans")
