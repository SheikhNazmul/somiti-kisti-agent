"""add members.status and members.created_by

A manager proposes a new member; the member stays pending until an
admin approves, and only then can he borrow or join a circle. Members
who already exist are active, and created_by records who proposed
(or created) the member.

Revision ID: b8e4d6f02c31
Revises: a7d3c5e91b20
Create Date: 2026-11-30 17:58:00.000000

"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa
from sqlalchemy.dialects import postgresql


# revision identifiers, used by Alembic.
revision: str = 'b8e4d6f02c31'
down_revision: Union[str, Sequence[str], None] = 'a7d3c5e91b20'
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    """Upgrade schema."""
    op.add_column(
        'members',
        sa.Column(
            'status',
            sa.String(length=20),
            server_default='active',
            nullable=False,
        ),
    )
    op.add_column(
        'members',
        sa.Column(
            'created_by', postgresql.UUID(as_uuid=True), nullable=True
        ),
    )
    op.create_foreign_key(
        'fk_members_created_by', 'members', 'users', ['created_by'], ['id']
    )


def downgrade() -> None:
    """Downgrade schema."""
    op.drop_constraint('fk_members_created_by', 'members', type_='foreignkey')
    op.drop_column('members', 'created_by')
    op.drop_column('members', 'status')
