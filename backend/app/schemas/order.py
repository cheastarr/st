"""Схемы для заказов."""

from datetime import datetime, date
from decimal import Decimal
from pydantic import BaseModel
from app.models.models import OrderStatus, PaymentStatus


class OrderCreateRequest(BaseModel):
    """Создание нового заказа."""
    status: OrderStatus = OrderStatus.draft
    row_number: int | None = None
    period: date | None = None
    client_id: int | None = None
    client_name: str | None = None
    client_order_number: str | None = None
    is_container: bool = True

    loading_date: date | None = None
    unloading_date: date | None = None

    pallet_count: int | None = None
    box_count: int | None = None
    volume: Decimal | None = None
    weight: Decimal | None = None

    customer: str | None = None
    sender: str | None = None
    receiver: str | None = None

    route: str | None = None
    contract_number: str | None = None
    carrier_name: str | None = None
    origin_station: str | None = None
    destination_station: str | None = None

    container_number: str | None = None
    container_type: str | None = None
    storage_days: int | None = None

    vehicle_number: str | None = None
    trailer_number: str | None = None
    vehicle_brand: str | None = None
    vehicle_type: str | None = None
    driver: str | None = None

    work_start: str | None = None
    work_end: str | None = None
    work_hours: Decimal | None = None

    cost_hourly: Decimal | None = None
    cost_carrier: Decimal | None = None
    cost_return_obligations: Decimal | None = None
    cost_other: Decimal | None = None
    cost_carrier_total: Decimal | None = None

    storage_start: str | None = None
    storage_end: str | None = None
    storage_hours: Decimal | None = None

    cost_carrier_chebur: Decimal | None = None
    cost_carrier_vat: Decimal | None = None
    cost_transcont: Decimal | None = None
    cost_eurosib_fesco: Decimal | None = None
    cost_guard_no_vat: Decimal | None = None
    cost_vat: Decimal | None = None
    cost_subtotal: Decimal | None = None
    cost_total: Decimal | None = None

    rate_client: Decimal | None = None
    rate_client_no_vat: Decimal | None = None

    invoice_number_dt: str | None = None
    invoice_date_dt: date | None = None
    invoice_number_carrier: str | None = None
    invoice_date_carrier: date | None = None

    payment_status: PaymentStatus = PaymentStatus.pending

    note_1: str | None = None
    note_2: str | None = None
    note_3: str | None = None
    notes: str | None = None


class OrderUpdateRequest(OrderCreateRequest):
    """Обновление заказа — все поля опциональны."""
    client_id: int | None = None
    status: OrderStatus | None = None
    payment_status: PaymentStatus | None = None


class OrderResponse(BaseModel):
    """Заказ в ответе API."""
    id: int
    row_number: int | None
    period: date | None
    client_id: int
    client_name: str | None
    client_order_number: str | None
    is_container: bool

    loading_date: date | None
    unloading_date: date | None

    pallet_count: int | None
    box_count: int | None
    volume: Decimal | None
    weight: Decimal | None

    customer: str | None
    sender: str | None
    receiver: str | None

    route: str | None
    contract_number: str | None
    carrier_name: str | None
    origin_station: str | None
    destination_station: str | None

    container_number: str | None
    container_type: str | None
    storage_days: int | None
    last_location: str | None
    last_parsed_at: datetime | None

    vehicle_number: str | None
    trailer_number: str | None
    vehicle_brand: str | None
    vehicle_type: str | None
    driver: str | None

    work_start: str | None
    work_end: str | None
    work_hours: Decimal | None

    cost_hourly: Decimal | None
    cost_carrier: Decimal | None
    cost_return_obligations: Decimal | None
    cost_other: Decimal | None
    cost_carrier_total: Decimal | None

    storage_start: str | None
    storage_end: str | None
    storage_hours: Decimal | None

    cost_carrier_chebur: Decimal | None
    cost_carrier_vat: Decimal | None
    cost_transcont: Decimal | None
    cost_eurosib_fesco: Decimal | None
    cost_guard_no_vat: Decimal | None
    cost_vat: Decimal | None
    cost_subtotal: Decimal | None
    cost_total: Decimal | None

    rate_client: Decimal | None
    rate_client_no_vat: Decimal | None
    income: Decimal | None
    margin_percent: Decimal | None

    invoice_number_dt: str | None
    invoice_date_dt: date | None
    invoice_number_carrier: str | None
    invoice_date_carrier: date | None

    status: OrderStatus
    payment_status: PaymentStatus

    note_1: str | None
    note_2: str | None
    note_3: str | None
    notes: str | None

    created_at: datetime
    updated_at: datetime

    model_config = {"from_attributes": True}


class OrderCalculateRequest(BaseModel):
    """Запрос на расчёт стоимости заказа."""
    base_rate: Decimal
    storage_days: int
    storage_rate_per_day: Decimal
    extra_fees: Decimal = Decimal("0")


class OrderCalculateResponse(BaseModel):
    """Результат расчёта стоимости."""
    base_rate: Decimal
    storage_cost: Decimal
    extra_fees: Decimal
    total: Decimal
