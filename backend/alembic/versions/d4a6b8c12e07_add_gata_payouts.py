"""add gata_payouts: how each round's pot was handed to the winner

Revision ID: d4a6b8c12e07
Revises: c9f5e7a03d42
Create Date: 2026-11-30 18:50:00.000000

"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa
from sqlalchemy.dialects import postgresql


# revision identifiers, used by Alembic.
revision: str = 'd4a6b8c12e07'
down_revision: Union[str, Sequence[str], None] = 'c9f5e7a03d42'
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    """Upgrade schema."""
    op.create_table(
        'gata_payouts',
        sa.Column('id', sa.Integer(), nullable=False),
        sa.Column('group_id', sa.Integer(), nullable=False),
        sa.Column('round_number', sa.Integer(), nullable=False),
        sa.Column('winner_member_id', sa.Integer(), nullable=False),
        sa.Column('amount', sa.Numeric(precision=12, scale=2), nullable=False),
        sa.Column(
            'payment_method',
            sa.String(length=10),
            server_default='cash',
            nullable=False,
        ),
        sa.Column('transaction_id', sa.String(length=64), nullable=True),
        sa.Column('receiver_number', sa.String(length=20), nullable=True),
        sa.Column(
            'paid_by', postgresql.UUID(as_uuid=True), nullable=True
        ),
        sa.Column('paid_on', sa.Date(), nullable=False),
        sa.Column(
            'created_at',
            sa.DateTime(timezone=True),
            server_default=sa.text('now()'),
            nullable=False,
        ),
        sa.Column(
            'updated_at',
            sa.DateTime(timezone=True),
            server_default=sa.text('now()'),
            nullable=False,
        ),
        sa.CheckConstraint('amount > 0', name='ck_gata_payouts_amount_positive'),
        sa.ForeignKeyConstraint(
            ['group_id'], ['gata_groups.id'], ondelete='CASCADE'
        ),
        sa.ForeignKeyConstraint(['paid_by'], ['users.id']),
        sa.ForeignKeyConstraint(['winner_member_id'], ['members.id']),
        sa.PrimaryKeyConstraint('id'),
        sa.UniqueConstraint(
            'group_id', 'round_number', name='uq_gata_payouts_group_round'
        ),
    )


def downgrade() -> None:
    """Downgrade schema."""
    op.drop_table('gata_payouts')
