"""shipment client_id nullable

Revision ID: b1f2c3d4e5f6
Revises: a3cc1bf0bd2a
Create Date: 2026-06-06

"""
from alembic import op
import sqlalchemy as sa

revision = 'b1f2c3d4e5f6'
down_revision = 'a3cc1bf0bd2a'
branch_labels = None
depends_on = None


def upgrade() -> None:
    # Убираем NOT NULL и меняем ondelete с RESTRICT на SET NULL
    op.alter_column('shipments', 'client_id', nullable=True)
    op.drop_constraint('shipments_client_id_fkey', 'shipments', type_='foreignkey')
    op.create_foreign_key(
        'shipments_client_id_fkey',
        'shipments', 'clients',
        ['client_id'], ['id'],
        ondelete='SET NULL',
    )


def downgrade() -> None:
    op.alter_column('shipments', 'client_id', nullable=False)
    op.drop_constraint('shipments_client_id_fkey', 'shipments', type_='foreignkey')
    op.create_foreign_key(
        'shipments_client_id_fkey',
        'shipments', 'clients',
        ['client_id'], ['id'],
        ondelete='RESTRICT',
    )
