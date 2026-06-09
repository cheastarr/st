"""shipment: trailer_number и vehicle_brand как собственные поля

Revision ID: e5f6a7b8c9d0
Revises: d4e5f6a7b8c9
Create Date: 2026-06-06

Прицеп и марка авто теперь хранятся прямо на перевозке,
чтобы можно было менять независимо от справочника ТС.
"""
from alembic import op
import sqlalchemy as sa

revision = 'e5f6a7b8c9d0'
down_revision = 'd4e5f6a7b8c9'
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.add_column('shipments', sa.Column('trailer_number', sa.String(30),  nullable=True))
    op.add_column('shipments', sa.Column('vehicle_brand',  sa.String(100), nullable=True))


def downgrade() -> None:
    op.drop_column('shipments', 'vehicle_brand')
    op.drop_column('shipments', 'trailer_number')
