"""add payment method and transaction id to payments

Payments can be received in cash or by a manual bKash / Nagad
transfer; the method, the transfer's transaction id and the sender's
number are recorded on both installment and gata payments.

Revision ID: b7d4e91a2c58
Revises: a41f7c2e9b03
Create Date: 2026-11-30 16:35:00.000000

"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa


# revision identifiers, used by Alembic.
revision: str = 'b7d4e91a2c58'
down_revision: Union[str, Sequence[str], None] = 'a41f7c2e9b03'
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    """Upgrade schema."""
    for table in ('installments', 'gata_payments'):
        op.add_column(
            table,
            sa.Column(
                'payment_method',
                sa.String(length=10),
                server_default='cash',
                nullable=False,
            ),
        )
        op.add_column(
            table,
            sa.Column('transaction_id', sa.String(length=64), nullable=True),
        )
        op.add_column(
            table,
            sa.Column('sender_number', sa.String(length=20), nullable=True),
        )


def downgrade() -> None:
    """Downgrade schema."""
    for table in ('installments', 'gata_payments'):
        op.drop_column(table, 'sender_number')
        op.drop_column(table, 'transaction_id')
        op.drop_column(table, 'payment_method')
