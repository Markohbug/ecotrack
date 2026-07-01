"""add_subscribers_table

Revision ID: e5f8a1b2c3d4
Revises: b4d7fcfa1087
Create Date: 2026-07-01 10:00:00.000000

"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa
from sqlalchemy.dialects import postgresql

# revision identifiers, used by Alembic.
revision: str = 'e5f8a1b2c3d4'
down_revision: Union[str, Sequence[str], None] = 'b4d7fcfa1087'
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.create_table('subscribers',
        sa.Column('id', sa.UUID(), nullable=False),
        sa.Column('name', sa.String(255), nullable=False),
        sa.Column('email', sa.String(255), nullable=False),
        sa.Column('is_active', sa.Boolean(), nullable=False, server_default=sa.text('true')),
        sa.Column('created_at', sa.DateTime(timezone=True), server_default=sa.text('now()'), nullable=False),
        sa.PrimaryKeyConstraint('id'),
    )
    op.create_index('idx_subscribers_email', 'subscribers', ['email'], unique=True)


def downgrade() -> None:
    op.drop_index('idx_subscribers_email', table_name='subscribers')
    op.drop_table('subscribers')
