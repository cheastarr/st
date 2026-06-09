"""
Роутер заказов.

GET    /api/orders          — список заказов (admin — все, client — только свои)
POST   /api/orders          — создать заказ (только admin)
GET    /api/orders/{id}     — один заказ
PUT    /api/orders/{id}     — обновить заказ (только admin)
DELETE /api/orders/{id}     — удалить заказ (только admin)
POST   /api/orders/calculate — расчёт стоимости по формуле
PATCH  /api/orders/{id}/payment — изменить статус оплаты (только admin)
"""

from decimal import Decimal
from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.database import get_db
from app.core.dependencies import get_current_admin, get_current_user
from app.models.models import Order, OrderStatus, PaymentStatus, User
from app.schemas.order import (
    OrderCalculateRequest, OrderCalculateResponse,
    OrderCreateRequest, OrderResponse, OrderUpdateRequest,
)

router = APIRouter()


@router.get("", response_model=list[OrderResponse])
async def get_orders(
    is_container: bool | None = Query(None, description="Фильтр: контейнерные/автоперевозки"),
    payment_status: PaymentStatus | None = Query(None),
    status: OrderStatus | None = Query(None),
    carrier_name: str | None = Query(None),
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    """
    Список заказов.
    Администратор видит все заказы.
    Клиент видит только свои заказы.
    """
    query = select(Order)

    # Клиент видит только свои заказы
    if current_user.role != "admin":
        query = query.where(Order.client_id == current_user.id)

    # Фильтры
    if is_container is not None:
        query = query.where(Order.is_container == is_container)
    if payment_status:
        query = query.where(Order.payment_status == payment_status)
    if status:
        query = query.where(Order.status == status)
    if carrier_name:
        query = query.where(Order.carrier_name.ilike(f"%{carrier_name}%"))

    query = query.order_by(Order.created_at.desc())
    result = await db.execute(query)
    return result.scalars().all()


@router.post("", response_model=OrderResponse, status_code=201)
async def create_order(
    data: OrderCreateRequest,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_admin),
):
    """Создать новый заказ — только администратор."""
    order_data = data.model_dump()
    if order_data.get("client_id") is None:
        order_data["client_id"] = current_user.id
    order = Order(**order_data)
    db.add(order)
    await db.flush()
    await db.refresh(order)
    return order


@router.get("/{order_id}", response_model=OrderResponse)
async def get_order(
    order_id: int,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    """Получить один заказ по ID."""
    result = await db.execute(select(Order).where(Order.id == order_id))
    order = result.scalar_one_or_none()

    if not order:
        raise HTTPException(status_code=404, detail="Заказ не найден")

    # Клиент может смотреть только свои заказы
    if current_user.role != "admin" and order.client_id != current_user.id:
        raise HTTPException(status_code=403, detail="Нет доступа к этому заказу")

    return order


@router.put("/{order_id}", response_model=OrderResponse)
async def update_order(
    order_id: int,
    data: OrderUpdateRequest,
    db: AsyncSession = Depends(get_db),
    _: User = Depends(get_current_admin),
):
    """Обновить заказ — только администратор."""
    result = await db.execute(select(Order).where(Order.id == order_id))
    order = result.scalar_one_or_none()

    if not order:
        raise HTTPException(status_code=404, detail="Заказ не найден")

    update_data = data.model_dump(exclude_unset=True)
    for field, value in update_data.items():
        setattr(order, field, value)

    await db.flush()
    await db.refresh(order)
    return order


@router.delete("/{order_id}", status_code=204)
async def delete_order(
    order_id: int,
    db: AsyncSession = Depends(get_db),
    _: User = Depends(get_current_admin),
):
    """Удалить заказ — только администратор."""
    result = await db.execute(select(Order).where(Order.id == order_id))
    order = result.scalar_one_or_none()

    if not order:
        raise HTTPException(status_code=404, detail="Заказ не найден")

    await db.delete(order)


@router.patch("/{order_id}/payment", response_model=OrderResponse)
async def update_payment_status(
    order_id: int,
    payment_status: PaymentStatus,
    db: AsyncSession = Depends(get_db),
    _: User = Depends(get_current_admin),
):
    """Изменить статус оплаты заказа — только администратор."""
    result = await db.execute(select(Order).where(Order.id == order_id))
    order = result.scalar_one_or_none()

    if not order:
        raise HTTPException(status_code=404, detail="Заказ не найден")

    order.payment_status = payment_status
    await db.flush()
    await db.refresh(order)
    return order


@router.post("/calculate", response_model=OrderCalculateResponse)
async def calculate_cost(
    data: OrderCalculateRequest,
    _: User = Depends(get_current_user),
):
    """
    Расчёт стоимости логистического заказа по формуле из диплома:
    S = Tbase + Dstorage × Pday + Eexp

    Tbase  — базовая тарифная ставка
    Dstorage — кол-во суток сверхнормативного хранения
    Pday   — стоимость одних суток хранения
    Eexp   — дополнительные экспедиторские сборы
    """
    storage_cost = Decimal(str(data.storage_days)) * data.storage_rate_per_day
    total = data.base_rate + storage_cost + data.extra_fees

    return OrderCalculateResponse(
        base_rate=data.base_rate,
        storage_cost=storage_cost,
        extra_fees=data.extra_fees,
        total=total,
    )

@router.post("/{order_id}/confirm", response_model=OrderResponse)
async def confirm_order(
    order_id: int,
    db: AsyncSession = Depends(get_db),
    _: User = Depends(get_current_admin),
):
    """
    Конвертация черновика в заказ.
    Меняет status с draft на active.
    """
    result = await db.execute(select(Order).where(Order.id == order_id))
    order = result.scalar_one_or_none()

    if not order:
        raise HTTPException(status_code=404, detail="Заказ не найден")

    if order.status != OrderStatus.draft:
        raise HTTPException(
            status_code=400,
            detail="Только черновики можно подтверждать"
        )

    order.status = OrderStatus.active
    await db.flush()
    await db.refresh(order)
    return order