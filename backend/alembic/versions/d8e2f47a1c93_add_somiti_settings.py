"""add the somiti settings table

One row holds the somiti's own loan rules (grace period, maximum
term, service charges, late fee) that an admin edits on the settings
page; new loans are created under them.

Revision ID: d8e2f47a1c93
Revises: b7d4e91a2c58
Create Date: 2026-11-30 17:15:00.000000

"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa


# revision identifiers, used by Alembic.
revision: str = 'd8e2f47a1c93'
down_revision: Union[str, Sequence[str], None] = 'b7d4e91a2c58'
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    """Upgrade schema."""
    op.create_table(
        'somiti_settings',
        sa.Column('id', sa.Integer(), nullable=False),
        sa.Column(
            'installment_frequency',
            sa.String(length=10),
            server_default='weekly',
            nullable=False,
        ),
        sa.Column(
            'grace_days', sa.Integer(), server_default='15', nullable=False
        ),
        sa.Column(
            'max_term_installments',
            sa.Integer(),
            server_default='46',
            nullable=False,
        ),
        sa.Column(
            'default_service_charge_pct',
            sa.Numeric(precision=5, scale=2),
            server_default='10',
            nullable=False,
        ),
        sa.Column(
            'max_service_charge_pct',
            sa.Numeric(precision=5, scale=2),
            server_default='24',
            nullable=False,
        ),
        sa.Column(
            'late_fee_type',
            sa.String(length=10),
            server_default='none',
            nullable=False,
        ),
        sa.Column(
            'late_fee_value',
            sa.Numeric(precision=10, scale=2),
            server_default='0',
            nullable=False,
        ),
        sa.Column(
            'late_fee_after_days',
            sa.Integer(),
            server_default='7',
            nullable=False,
        ),
        sa.Column(
            'created_at',
            sa.DateTime(timezone=True),
            server_default=sa.func.now(),
            nullable=False,
        ),
        sa.Column(
            'updated_at',
            sa.DateTime(timezone=True),
            server_default=sa.func.now(),
            nullable=False,
        ),
        sa.PrimaryKeyConstraint('id'),
    )


def downgrade() -> None:
    """Downgrade schema."""
    op.drop_table('somiti_settings')
