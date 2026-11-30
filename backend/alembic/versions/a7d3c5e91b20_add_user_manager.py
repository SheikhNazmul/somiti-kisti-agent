"""add users.manager_id: a collector's supervisor

Every collector works under one supervisor (a manager). The column
is nullable: collectors created before this rule, or whose
supervisor has not been chosen yet, simply have none.

Revision ID: a7d3c5e91b20
Revises: f2c4b81d9e05
Create Date: 2026-11-30 17:52:00.000000

"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa
from sqlalchemy.dialects import postgresql


# revision identifiers, used by Alembic.
revision: str = 'a7d3c5e91b20'
down_revision: Union[str, Sequence[str], None] = 'f2c4b81d9e05'
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    """Upgrade schema."""
    op.add_column(
        'users',
        sa.Column(
            'manager_id', postgresql.UUID(as_uuid=True), nullable=True
        ),
    )
    op.create_foreign_key(
        'fk_users_manager_id', 'users', 'users', ['manager_id'], ['id']
    )


def downgrade() -> None:
    """Downgrade schema."""
    op.drop_constraint('fk_users_manager_id', 'users', type_='foreignkey')
    op.drop_column('users', 'manager_id')
