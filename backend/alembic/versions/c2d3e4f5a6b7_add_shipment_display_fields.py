"""add shipment display fields

Revision ID: c2d3e4f5a6b7
Revises: b1f2c3d4e5f6
Create Date: 2026-06-06

Добавляет поля свободного текста для рабочей таблицы:
  origin_city, destination_city, sender, receiver,
  unloading_warehouse, loading_date
"""
from alembic import op
import sqlalchemy as sa

revision = 'c2d3e4f5a6b7'
down_revision = 'b1f2c3d4e5f6'
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.add_column('shipments', sa.Column('origin_city',         sa.String(255), nullable=True))
    op.add_column('shipments', sa.Column('destination_city',    sa.String(255), nullable=True))
    op.add_column('shipments', sa.Column('sender',              sa.String(255), nullable=True))
    op.add_column('shipments', sa.Column('receiver',            sa.String(255), nullable=True))
    op.add_column('shipments', sa.Column('unloading_warehouse', sa.String(255), nullable=True))
    op.add_column('shipments', sa.Column('loading_date',        sa.Date(),      nullable=True))


def downgrade() -> None:
    op.drop_column('shipments', 'loading_date')
    op.drop_column('shipments', 'unloading_warehouse')
    op.drop_column('shipments', 'receiver')
    op.drop_column('shipments', 'sender')
    op.drop_column('shipments', 'destination_city')
    op.drop_column('shipments', 'origin_city')
