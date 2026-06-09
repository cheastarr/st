"""
Роутер перевозок (shipments).

GET    /api/shipments          — список перевозок
POST   /api/shipments          — создать перевозку
GET    /api/shipments/{id}     — одна перевозка
PUT    /api/shipments/{id}     — обновить перевозку
DELETE /api/shipments/{id}     — удалить перевозку

GET    /api/orders             — список счетов-фактур
GET    /api/orders/{id}        — один счёт-фактура
PATCH  /api/orders/{id}        — изменить статус оплаты / дату

Логика авто-создания счёта-фактуры:
  Когда в перевозке заполняется поле invoice_number_dt:
    1. Ищем существующий Order с таким invoice_number
    2. Если не найден — создаём новый, total_amount = client_rate (или 0)
    3. Если найден — увеличиваем total_amount на client_rate
    4. Прописываем shipment.order_id и автоматически ставим invoice_dt_date = сегодня

  Когда invoice_number_dt очищается:
    1. Отвязываем перевозку от заказа (order_id = None)
    2. Пересчитываем total_amount заказа по оставшимся перевозкам
"""

from datetime import date, datetime, timezone
from decimal import Decimal

from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy import select, func as sa_func
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.database import get_db
from app.core.dependencies import get_current_admin, get_current_user
from app.models.models import Client, Dislocation, Order, PaymentStatus, Shipment, User
from app.schemas.shipment import (
    OrderResponse, OrderUpdateRequest,
    ShipmentCreateRequest, ShipmentResponse, ShipmentUpdateRequest,
)

router = APIRouter()
orders_router = APIRouter()


# ---------------------------------------------------------------------------
# Вспомогательная функция — логика авто-создания / обновления счёта-фактуры
# ---------------------------------------------------------------------------

async def _sync_order(
    shipment: Shipment,
    old_invoice_number: str | None,
    new_invoice_number: str | None,
    current_user: User,
    db: AsyncSession,
) -> None:
    """
    Синхронизирует привязку контейнера к счёту-фактуре при изменении
    поля invoice_number_dt.

    Вызывается после того как поля shipment уже обновлены, но до flush/commit.
    """
    # Номер не изменился — ничего не делаем
    if old_invoice_number == new_invoice_number:
        return

    # --- Шаг 1: Отвязываем от старого заказа ---
    if old_invoice_number and shipment.order_id:
        old_order_result = await db.execute(
            select(Order).where(Order.id == shipment.order_id)
        )
        old_order = old_order_result.scalar_one_or_none()
        if old_order:
            shipment.order_id = None
            await db.flush()  # нужно чтобы пересчёт не включал эту перевозку
            # Пересчитываем сумму старого заказа по оставшимся перевозкам
            total_result = await db.execute(
                select(sa_func.coalesce(sa_func.sum(Shipment.client_rate), 0))
                .where(Shipment.order_id == old_order.id)
            )
            old_order.total_amount = total_result.scalar() or Decimal("0")

    # --- Шаг 2: Привязываем к новому заказу ---
    if new_invoice_number:
        # Дата счёта: берём из перевозки, иначе сегодня
        invoice_date = shipment.invoice_dt_date or date.today()

        # Ищем заказ по паре (номер + дата) — оба поля вместе уникальны
        existing_result = await db.execute(
            select(Order).where(
                Order.invoice_number == new_invoice_number,
                Order.invoice_date == invoice_date,
            )
        )
        order = existing_result.scalar_one_or_none()

        if not order:
            # Пытаемся получить имя клиента
            client_name = None
            if shipment.client_id:
                client_result = await db.execute(
                    select(Client).where(Client.id == shipment.client_id)
                )
                client = client_result.scalar_one_or_none()
                client_name = client.short_name or client.name if client else None

            order = Order(
                user_id=current_user.id,
                invoice_number=new_invoice_number,
                invoice_date=invoice_date,
                client_name=client_name,
                total_amount=shipment.client_rate or Decimal("0"),
                payment_status=PaymentStatus.pending,
            )
            db.add(order)
            await db.flush()  # получаем order.id
        else:
            order.total_amount = (order.total_amount or Decimal("0")) + (shipment.client_rate or Decimal("0"))

        shipment.order_id = order.id
        # Ставим дату счёта только если она ещё не была заполнена
        if not shipment.invoice_dt_date:
            shipment.invoice_dt_date = invoice_date


# ---------------------------------------------------------------------------
# SHIPMENTS
# ---------------------------------------------------------------------------

@router.get("", response_model=list[ShipmentResponse])
async def get_shipments(
    client_id: int | None = Query(None),
    container_number: str | None = Query(None),
    invoice_number_dt: str | None = Query(None),
    has_order: bool | None = Query(None, description="True = привязан к счёту, False = нет"),
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    """
    Список перевозок.
    Клиент видит только перевозки своего юрлица.
    """
    query = select(Shipment)

    if current_user.role != "admin":
        if not current_user.client_id:
            return []
        query = query.where(Shipment.client_id == current_user.client_id)
    elif client_id:
        query = query.where(Shipment.client_id == client_id)

    if container_number:
        query = query.where(Shipment.container_number.ilike(f"%{container_number}%"))
    if invoice_number_dt:
        query = query.where(Shipment.invoice_number_dt.ilike(f"%{invoice_number_dt}%"))
    if has_order is True:
        query = query.where(Shipment.order_id.is_not(None))
    elif has_order is False:
        query = query.where(Shipment.order_id.is_(None))

    query = query.order_by(Shipment.created_at.desc())
    result = await db.execute(query)
    return result.scalars().all()


@router.post("", response_model=ShipmentResponse, status_code=201)
async def create_shipment(
    data: ShipmentCreateRequest,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_admin),
):
    """Создать новую запись о перевозке — только администратор."""
    shipment_data = data.model_dump()

    # Авто-определяем is_transcontainer по BIC-коду
    container_number = shipment_data.get("container_number")
    if container_number:
        prefix = container_number[:4].upper()
        shipment_data["is_transcontainer"] = prefix in {"TKRU", "RZDU", "DLRU", "GQRU"}

    invoice_number = shipment_data.pop("invoice_number_dt", None)
    shipment_data["invoice_number_dt"] = invoice_number

    shipment = Shipment(**shipment_data)
    db.add(shipment)
    await db.flush()

    # Обрабатываем привязку к счёту-фактуре
    await _sync_order(
        shipment=shipment,
        old_invoice_number=None,
        new_invoice_number=invoice_number,
        current_user=current_user,
        db=db,
    )

    await db.flush()
    await db.refresh(shipment)
    return shipment


@router.get("/{shipment_id}", response_model=ShipmentResponse)
async def get_shipment(
    shipment_id: int,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    """Получить одну перевозку по ID."""
    result = await db.execute(select(Shipment).where(Shipment.id == shipment_id))
    shipment = result.scalar_one_or_none()

    if not shipment:
        raise HTTPException(status_code=404, detail="Перевозка не найдена")

    if current_user.role != "admin":
        if not current_user.client_id or shipment.client_id != current_user.client_id:
            raise HTTPException(status_code=403, detail="Нет доступа к этой перевозке")

    return shipment


@router.put("/{shipment_id}", response_model=ShipmentResponse)
async def update_shipment(
    shipment_id: int,
    data: ShipmentUpdateRequest,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_admin),
):
    """Обновить перевозку — только администратор."""
    result = await db.execute(select(Shipment).where(Shipment.id == shipment_id))
    shipment = result.scalar_one_or_none()

    if not shipment:
        raise HTTPException(status_code=404, detail="Перевозка не найдена")

    update_data = data.model_dump(exclude_unset=True)

    # Запоминаем старый номер счёта до обновления
    old_invoice_number = shipment.invoice_number_dt
    new_invoice_number = update_data.get("invoice_number_dt", old_invoice_number)

    # Авто-определяем is_transcontainer если обновляется номер контейнера
    if "container_number" in update_data and update_data["container_number"]:
        prefix = update_data["container_number"][:4].upper()
        update_data["is_transcontainer"] = prefix in {"TKRU", "RZDU", "DLRU", "GQRU"}

    for field, value in update_data.items():
        setattr(shipment, field, value)

    # Синхронизируем счёт-фактуру если номер изменился
    if "invoice_number_dt" in update_data:
        await _sync_order(
            shipment=shipment,
            old_invoice_number=old_invoice_number,
            new_invoice_number=new_invoice_number,
            current_user=current_user,
            db=db,
        )

    await db.flush()
    await db.refresh(shipment)
    return shipment


@router.delete("/{shipment_id}", status_code=204)
async def delete_shipment(
    shipment_id: int,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_admin),
):
    """Удалить перевозку — только администратор."""
    result = await db.execute(select(Shipment).where(Shipment.id == shipment_id))
    shipment = result.scalar_one_or_none()

    if not shipment:
        raise HTTPException(status_code=404, detail="Перевозка не найдена")

    # Если перевозка привязана к заказу — пересчитываем сумму заказа после удаления
    if shipment.order_id:
        old_invoice_number = shipment.invoice_number_dt
        await _sync_order(
            shipment=shipment,
            old_invoice_number=old_invoice_number,
            new_invoice_number=None,
            current_user=current_user,
            db=db,
        )

    await db.delete(shipment)


# ---------------------------------------------------------------------------
# ORDERS (счета-фактуры) — только чтение + изменение статуса оплаты
# ---------------------------------------------------------------------------

@orders_router.get("", response_model=list[OrderResponse])
async def get_orders(
    payment_status: PaymentStatus | None = Query(None),
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    """
    Список счетов-фактур.
    Клиент видит только счета своего юрлица (через shipments).
    """
    if current_user.role != "admin":
        # Клиент видит заказы, в которых есть хотя бы одна его перевозка
        if not current_user.client_id:
            return []
        subquery = (
            select(Shipment.order_id)
            .where(
                Shipment.client_id == current_user.client_id,
                Shipment.order_id.is_not(None),
            )
            .distinct()
        )
        query = select(Order).where(Order.id.in_(subquery))
    else:
        query = select(Order)

    if payment_status:
        query = query.where(Order.payment_status == payment_status)

    query = query.order_by(Order.created_at.desc())
    result = await db.execute(query)
    return result.scalars().all()


@orders_router.get("/{order_id}", response_model=OrderResponse)
async def get_order(
    order_id: int,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    """Получить один счёт-фактуру по ID."""
    result = await db.execute(select(Order).where(Order.id == order_id))
    order = result.scalar_one_or_none()

    if not order:
        raise HTTPException(status_code=404, detail="Счёт-фактура не найден")

    if current_user.role != "admin":
        # Проверяем что у клиента есть хоть одна перевозка в этом заказе
        if not current_user.client_id:
            raise HTTPException(status_code=403, detail="Нет доступа")
        check = await db.execute(
            select(Shipment).where(
                Shipment.order_id == order_id,
                Shipment.client_id == current_user.client_id,
            )
        )
        if not check.scalar_one_or_none():
            raise HTTPException(status_code=403, detail="Нет доступа к этому счёту")

    return order


@orders_router.patch("/{order_id}", response_model=OrderResponse)
async def update_order(
    order_id: int,
    data: OrderUpdateRequest,
    db: AsyncSession = Depends(get_db),
    _: User = Depends(get_current_admin),
):
    """Изменить статус оплаты или дату счёта — только администратор."""
    result = await db.execute(select(Order).where(Order.id == order_id))
    order = result.scalar_one_or_none()

    if not order:
        raise HTTPException(status_code=404, detail="Счёт-фактура не найден")

    update_data = data.model_dump(exclude_unset=True)
    for field, value in update_data.items():
        setattr(order, field, value)

    await db.flush()
    await db.refresh(order)
    return order
