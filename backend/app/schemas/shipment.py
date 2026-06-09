"""Схемы для перевозок (shipments) и счетов-фактур (orders)."""

from datetime import datetime, date
from decimal import Decimal
from pydantic import BaseModel
from app.models.models import PaymentStatus, ParseStatus


# ---------------------------------------------------------------------------
# Shipment (перевозка / контейнер)
# ---------------------------------------------------------------------------

class ShipmentCreateRequest(BaseModel):
    """Создание новой записи о перевозке."""
    client_id: int | None = None
    route_id: int | None = None
    arrival_terminal_id: int | None = None
    dropoff_terminal_id: int | None = None
    carrier_id: int | None = None
    driver_id: int | None = None
    vehicle_id: int | None = None

    container_number: str | None = None
    container_type: str | None = None
    is_transcontainer: bool = False

    origin_city: str | None = None
    destination_city: str | None = None
    sender: str | None = None
    receiver: str | None = None
    unloading_warehouse: str | None = None
    loading_date: date | None = None

    waybill_number: str | None = None
    seals: str | None = None
    invoices: str | None = None
    box_count: str | None = None
    departure_date: date | None = None
    planned_arrival_date: date | None = None
    actual_arrival_date: str | None = None
    unloading_date: date | None = None
    decrediting_date: date | None = None
    free_storage_until: date | None = None
    storage_days: int | None = None
    trailer_number: str | None = None
    vehicle_brand: str | None = None
    decrediting_order: str | None = None
    instructions_from: str | None = None
    notes: str | None = None

    service_type: str | None = None
    route_description: str | None = None
    carrier_price_with_vat: Decimal | None = None
    transcont_cost: Decimal | None = None
    eurosib_fesco_cost: Decimal | None = None
    security_cost: Decimal | None = None
    vat_amount: Decimal | None = None
    total_cost: Decimal | None = None
    client_rate: Decimal | None = None
    income: Decimal | None = None
    invoice_number_dt: str | None = None
    invoice_dt_date: date | None = None
    carrier_invoice_number: str | None = None
    carrier_invoice_date: date | None = None
    payment_date: date | None = None


class ShipmentUpdateRequest(BaseModel):
    """Обновление перевозки — все поля опциональны."""
    client_id: int | None = None
    route_id: int | None = None
    arrival_terminal_id: int | None = None
    dropoff_terminal_id: int | None = None
    carrier_id: int | None = None
    driver_id: int | None = None
    vehicle_id: int | None = None

    container_number: str | None = None
    container_type: str | None = None
    is_transcontainer: bool | None = None

    origin_city: str | None = None
    destination_city: str | None = None
    sender: str | None = None
    receiver: str | None = None
    unloading_warehouse: str | None = None
    loading_date: date | None = None

    waybill_number: str | None = None
    seals: str | None = None
    invoices: str | None = None
    box_count: str | None = None
    departure_date: date | None = None
    planned_arrival_date: date | None = None
    actual_arrival_date: str | None = None
    unloading_date: date | None = None
    decrediting_date: date | None = None
    free_storage_until: date | None = None
    storage_days: int | None = None
    trailer_number: str | None = None
    vehicle_brand: str | None = None
    decrediting_order: str | None = None
    instructions_from: str | None = None
    notes: str | None = None

    service_type: str | None = None
    route_description: str | None = None
    carrier_price_with_vat: Decimal | None = None
    transcont_cost: Decimal | None = None
    eurosib_fesco_cost: Decimal | None = None
    security_cost: Decimal | None = None
    vat_amount: Decimal | None = None
    total_cost: Decimal | None = None
    client_rate: Decimal | None = None
    income: Decimal | None = None
    invoice_number_dt: str | None = None
    invoice_dt_date: date | None = None
    carrier_invoice_number: str | None = None
    carrier_invoice_date: date | None = None
    payment_date: date | None = None


class ShipmentResponse(BaseModel):
    """Перевозка в ответе API."""
    id: int
    client_id: int | None
    route_id: int | None
    arrival_terminal_id: int | None
    dropoff_terminal_id: int | None
    carrier_id: int | None
    driver_id: int | None
    vehicle_id: int | None
    order_id: int | None

    container_number: str | None
    container_type: str | None
    is_transcontainer: bool
    parse_status: ParseStatus | None
    last_location: str | None
    last_parsed_at: datetime | None

    origin_city: str | None
    destination_city: str | None
    sender: str | None
    receiver: str | None
    unloading_warehouse: str | None
    loading_date: date | None

    waybill_number: str | None
    seals: str | None
    invoices: str | None
    box_count: str | None
    departure_date: date | None
    planned_arrival_date: date | None
    actual_arrival_date: str | None
    unloading_date: date | None
    decrediting_date: date | None
    free_storage_until: date | None
    storage_days: int | None
    trailer_number: str | None
    vehicle_brand: str | None
    decrediting_order: str | None
    instructions_from: str | None
    notes: str | None

    service_type: str | None
    route_description: str | None
    carrier_price_with_vat: Decimal | None
    transcont_cost: Decimal | None
    eurosib_fesco_cost: Decimal | None
    security_cost: Decimal | None
    vat_amount: Decimal | None
    total_cost: Decimal | None
    client_rate: Decimal | None
    income: Decimal | None
    invoice_number_dt: str | None
    invoice_dt_date: date | None
    carrier_invoice_number: str | None
    carrier_invoice_date: date | None
    payment_date: date | None

    created_at: datetime
    updated_at: datetime

    model_config = {"from_attributes": True}


# ---------------------------------------------------------------------------
# Order (счёт-фактура)
# ---------------------------------------------------------------------------

class OrderResponse(BaseModel):
    """Счёт-фактура в ответе API."""
    id: int
    user_id: int
    invoice_number: str
    invoice_date: date | None
    client_name: str | None
    total_amount: Decimal
    payment_status: PaymentStatus
    created_at: datetime
    updated_at: datetime

    model_config = {"from_attributes": True}


class OrderUpdateRequest(BaseModel):
    """Обновление счёта-фактуры — только статус оплаты доступен вручную."""
    payment_status: PaymentStatus | None = None
    invoice_date: date | None = None
    client_name: str | None = None
