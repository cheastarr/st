"""actual_arrival_date: Date → String (время прибытия HH:MM)

Revision ID: d4e5f6a7b8c9
Revises: c2d3e4f5a6b7
Create Date: 2026-06-06
"""
from alembic import op
import sqlalchemy as sa

revision = 'd4e5f6a7b8c9'
down_revision = 'c2d3e4f5a6b7'
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.alter_column(
        'shipments', 'actual_arrival_date',
        type_=sa.String(10),
        postgresql_using='actual_arrival_date::text',
        existing_nullable=True,
    )


def downgrade() -> None:
    op.alter_column(
        'shipments', 'actual_arrival_date',
        type_=sa.Date(),
        postgresql_using='actual_arrival_date::date',
        existing_nullable=True,
    )
