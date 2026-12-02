"""merge the audit-log and is_owner migration heads

Revision ID: a9b8c7d6e5f4
Revises: e3f4051602a1, f4051602a1b2
Create Date: 2026-12-02

The audit-log branch and the roles branch both started from
d2e3f4051602, leaving two heads. This empty revision joins them so
`alembic upgrade head` has a single target again.
"""

from typing import Sequence, Union

revision: str = "a9b8c7d6e5f4"
down_revision: Union[str, Sequence[str], None] = (
    "e3f4051602a1",
    "f4051602a1b2",
)
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    pass


def downgrade() -> None:
    pass
