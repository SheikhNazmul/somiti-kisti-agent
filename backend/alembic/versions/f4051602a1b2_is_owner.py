"""users.is_owner

Revision ID: f4051602a1b2
Revises: d2e3f4051602
Create Date: 2026-12-02

Ownership becomes a column instead of an email match: the seed
stamps it on the OWNER_EMAIL account at every start. The owner's
role cannot be changed and the account cannot be deactivated
through the API.
"""

from typing import Sequence, Union

import sqlalchemy as sa
from alembic import op

revision: str = "f4051602a1b2"
down_revision: Union[str, None] = "d2e3f4051602"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.add_column(
        "users",
        sa.Column(
            "is_owner",
            sa.Boolean(),
            nullable=False,
            server_default="false",
        ),
    )


def downgrade() -> None:
    op.drop_column("users", "is_owner")
