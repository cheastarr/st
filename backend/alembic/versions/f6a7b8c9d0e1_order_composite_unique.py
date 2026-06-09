"""orders: составной уникальный индекс (invoice_number + invoice_date)

Revision ID: f6a7b8c9d0e1
Revises: e5f6a7b8c9d0
Create Date: 2026-06-06

Один и тот же номер счёта может встречаться в разных периодах.
Уникальна только пара: номер + дата.
"""
from alembic import op

revision = 'f6a7b8c9d0e1'
down_revision = 'e5f6a7b8c9d0'
branch_labels = None
depends_on = None


def upgrade() -> None:
    # Убираем старый уникальный индекс только по номеру
    op.drop_index('ix_orders_invoice_number', table_name='orders')
    # Не-уникальный индекс для поиска по номеру (производительность)
    op.create_index('ix_orders_invoice_number', 'orders', ['invoice_number'], unique=False)
    # Добавляем уникальность по паре (номер + дата)
    op.create_unique_constraint('uq_order_number_date', 'orders', ['invoice_number', 'invoice_date'])


def downgrade() -> None:
    op.drop_constraint('uq_order_number_date', 'orders', type_='unique')
    op.drop_index('ix_orders_invoice_number', table_name='orders')
    op.create_index('ix_orders_invoice_number', 'orders', ['invoice_number'], unique=True)
