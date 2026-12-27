"""fix_remaining_updated_at_defaults

Revision ID: a1b2c3d4e5f6
Revises: 78f1f3f788aa
Create Date: 2026-12-27 17:10:00.000000

"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa


# revision identifiers, used by Alembic.
revision: str = 'a1b2c3d4e5f6'
down_revision: Union[str, None] = '78f1f3f788aa'
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None

TABLES = [
    'clients',
    'admin_notifications',
    'stock_alerts',
    'document_items',
    'document_history',
    'payments',
    'delivery_notes',
    'delivery_note_items',
]


def upgrade() -> None:
    for table in TABLES:
        op.execute(
            f"UPDATE {table} SET updated_at = COALESCE(updated_at, created_at, now()) WHERE updated_at IS NULL"
        )
        op.alter_column(
            table,
            'updated_at',
            existing_type=sa.DateTime(timezone=True),
            server_default=sa.text('now()'),
            nullable=False,
        )


def downgrade() -> None:
    for table in TABLES:
        op.alter_column(
            table,
            'updated_at',
            existing_type=sa.DateTime(timezone=True),
            server_default=None,
            existing_nullable=False,
        )

