"""add the user_areas table for multi-area staff

A manager may work in up to 5 areas and a collector in up to 2, so a
user's areas move from the single users.area_id column into this
join table. users.area_id stays as the primary (first) area; existing
assignments are copied over.

Revision ID: e5b3a72c9d14
Revises: d8e2f47a1c93
Create Date: 2026-11-30 17:35:00.000000

"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa
from sqlalchemy.dialects import postgresql


# revision identifiers, used by Alembic.
revision: str = 'e5b3a72c9d14'
down_revision: Union[str, Sequence[str], None] = 'd8e2f47a1c93'
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    """Upgrade schema."""
    op.create_table(
        'user_areas',
        sa.Column('user_id', postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column('area_id', sa.Integer(), nullable=False),
        sa.ForeignKeyConstraint(['area_id'], ['areas.id'], ondelete='CASCADE'),
        sa.ForeignKeyConstraint(['user_id'], ['users.id'], ondelete='CASCADE'),
        sa.PrimaryKeyConstraint('user_id', 'area_id'),
    )
    op.execute(
        'INSERT INTO user_areas (user_id, area_id) '
        'SELECT id, area_id FROM users WHERE area_id IS NOT NULL'
    )


def downgrade() -> None:
    """Downgrade schema."""
    op.drop_table('user_areas')
