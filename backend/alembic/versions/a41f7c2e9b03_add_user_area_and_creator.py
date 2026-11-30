"""add area and creator to users for role model v2

Revision ID: a41f7c2e9b03
Revises: c3f5a81d9e42
Create Date: 2026-11-30 14:10:00.000000

"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa


# revision identifiers, used by Alembic.
revision: str = 'a41f7c2e9b03'
down_revision: Union[str, Sequence[str], None] = 'c3f5a81d9e42'
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    """Upgrade schema."""
    op.add_column('users', sa.Column('area_id', sa.Integer(), nullable=True))
    op.add_column('users', sa.Column('created_by', sa.UUID(), nullable=True))
    op.create_foreign_key(
        'fk_users_area_id', 'users', 'areas', ['area_id'], ['id']
    )
    op.create_foreign_key(
        'fk_users_created_by', 'users', 'users', ['created_by'], ['id']
    )


def downgrade() -> None:
    """Downgrade schema."""
    op.drop_constraint('fk_users_created_by', 'users', type_='foreignkey')
    op.drop_constraint('fk_users_area_id', 'users', type_='foreignkey')
    op.drop_column('users', 'created_by')
    op.drop_column('users', 'area_id')
