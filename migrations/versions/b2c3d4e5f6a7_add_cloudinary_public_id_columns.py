"""add_cloudinary_public_id_columns

Revision ID: b2c3d4e5f6a7
Revises: a1b2c3d4e5f6
Create Date: 2026-12-27 17:30:00.000000

"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa


# revision identifiers, used by Alembic.
revision: str = 'b2c3d4e5f6a7'
down_revision: Union[str, None] = 'a1b2c3d4e5f6'
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.add_column('products', sa.Column('main_image_public_id', sa.String(length=255), nullable=True))
    op.add_column('products', sa.Column('additional_images_public_ids', sa.JSON(), nullable=True))
    op.add_column('product_images', sa.Column('public_id', sa.String(length=255), nullable=True))


def downgrade() -> None:
    op.drop_column('product_images', 'public_id')
    op.drop_column('products', 'additional_images_public_ids')
    op.drop_column('products', 'main_image_public_id')

