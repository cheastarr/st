"""
Роутер справочников.

/api/clients   — юридические лица
/api/routes    — маршруты
/api/terminals — терминалы
/api/carriers  — перевозчики
/api/drivers   — водители (+ поиск для автодополнения)
/api/vehicles  — транспортные средства

Все справочники: GET (список), POST (создать), PUT (изменить), DELETE (удалить).
Водители дополнительно: GET /api/drivers?search=Иванов — поиск для автодополнения.

При вводе нового водителя в таблице перевозок — он автоматически создаётся
через POST /api/drivers. Поиск работает по первым введённым символам и
возвращает совпадения — фронтенд подставляет когда совпадение становится единственным.
"""

from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.database import get_db
from app.core.dependencies import get_current_admin, get_current_user
from app.models.models import Carrier, Client, Driver, Route, Terminal, User, Vehicle
from app.schemas.reference import (
    CarrierCreate, CarrierResponse,
    ClientCreate, ClientResponse,
    DriverCreate, DriverResponse,
    RouteCreate, RouteResponse,
    TerminalCreate, TerminalResponse,
    VehicleCreate, VehicleResponse,
)

clients_router = APIRouter()
routes_router = APIRouter()
terminals_router = APIRouter()
carriers_router = APIRouter()
drivers_router = APIRouter()
vehicles_router = APIRouter()


# ---------------------------------------------------------------------------
# CLIENTS
# ---------------------------------------------------------------------------

@clients_router.get("", response_model=list[ClientResponse])
async def get_clients(
    db: AsyncSession = Depends(get_db),
    _: User = Depends(get_current_user),
):
    result = await db.execute(select(Client).order_by(Client.name))
    return result.scalars().all()


@clients_router.post("", response_model=ClientResponse, status_code=201)
async def create_client(
    data: ClientCreate,
    db: AsyncSession = Depends(get_db),
    _: User = Depends(get_current_admin),
):
    client = Client(**data.model_dump())
    db.add(client)
    await db.flush()
    await db.refresh(client)
    return client


@clients_router.put("/{client_id}", response_model=ClientResponse)
async def update_client(
    client_id: int,
    data: ClientCreate,
    db: AsyncSession = Depends(get_db),
    _: User = Depends(get_current_admin),
):
    result = await db.execute(select(Client).where(Client.id == client_id))
    client = result.scalar_one_or_none()
    if not client:
        raise HTTPException(status_code=404, detail="Клиент не найден")
    for field, value in data.model_dump().items():
        setattr(client, field, value)
    await db.flush()
    await db.refresh(client)
    return client


@clients_router.delete("/{client_id}", status_code=204)
async def delete_client(
    client_id: int,
    db: AsyncSession = Depends(get_db),
    _: User = Depends(get_current_admin),
):
    result = await db.execute(select(Client).where(Client.id == client_id))
    client = result.scalar_one_or_none()
    if not client:
        raise HTTPException(status_code=404, detail="Клиент не найден")
    try:
        await db.delete(client)
        await db.flush()
    except Exception:
        raise HTTPException(status_code=400, detail="Невозможно удалить: есть связанные данные")


# ---------------------------------------------------------------------------
# ROUTES
# ---------------------------------------------------------------------------

@routes_router.get("", response_model=list[RouteResponse])
async def get_routes(
    db: AsyncSession = Depends(get_db),
    _: User = Depends(get_current_user),
):
    result = await db.execute(select(Route).order_by(Route.city_from, Route.city_to))
    return result.scalars().all()


@routes_router.post("", response_model=RouteResponse, status_code=201)
async def create_route(
    data: RouteCreate,
    db: AsyncSession = Depends(get_db),
    _: User = Depends(get_current_admin),
):
    route = Route(**data.model_dump())
    db.add(route)
    await db.flush()
    await db.refresh(route)
    return route


@routes_router.put("/{route_id}", response_model=RouteResponse)
async def update_route(
    route_id: int,
    data: RouteCreate,
    db: AsyncSession = Depends(get_db),
    _: User = Depends(get_current_admin),
):
    result = await db.execute(select(Route).where(Route.id == route_id))
    route = result.scalar_one_or_none()
    if not route:
        raise HTTPException(status_code=404, detail="Маршрут не найден")
    for field, value in data.model_dump().items():
        setattr(route, field, value)
    await db.flush()
    await db.refresh(route)
    return route


@routes_router.delete("/{route_id}", status_code=204)
async def delete_route(
    route_id: int,
    db: AsyncSession = Depends(get_db),
    _: User = Depends(get_current_admin),
):
    result = await db.execute(select(Route).where(Route.id == route_id))
    route = result.scalar_one_or_none()
    if not route:
        raise HTTPException(status_code=404, detail="Маршрут не найден")
    try:
        await db.delete(route)
        await db.flush()
    except Exception:
        raise HTTPException(status_code=400, detail="Невозможно удалить: есть связанные перевозки")


# ---------------------------------------------------------------------------
# TERMINALS
# ---------------------------------------------------------------------------

@terminals_router.get("", response_model=list[TerminalResponse])
async def get_terminals(
    db: AsyncSession = Depends(get_db),
    _: User = Depends(get_current_user),
):
    result = await db.execute(select(Terminal).order_by(Terminal.name))
    return result.scalars().all()


@terminals_router.post("", response_model=TerminalResponse, status_code=201)
async def create_terminal(
    data: TerminalCreate,
    db: AsyncSession = Depends(get_db),
    _: User = Depends(get_current_admin),
):
    terminal = Terminal(**data.model_dump())
    db.add(terminal)
    await db.flush()
    await db.refresh(terminal)
    return terminal


@terminals_router.put("/{terminal_id}", response_model=TerminalResponse)
async def update_terminal(
    terminal_id: int,
    data: TerminalCreate,
    db: AsyncSession = Depends(get_db),
    _: User = Depends(get_current_admin),
):
    result = await db.execute(select(Terminal).where(Terminal.id == terminal_id))
    terminal = result.scalar_one_or_none()
    if not terminal:
        raise HTTPException(status_code=404, detail="Терминал не найден")
    for field, value in data.model_dump().items():
        setattr(terminal, field, value)
    await db.flush()
    await db.refresh(terminal)
    return terminal


@terminals_router.delete("/{terminal_id}", status_code=204)
async def delete_terminal(
    terminal_id: int,
    db: AsyncSession = Depends(get_db),
    _: User = Depends(get_current_admin),
):
    result = await db.execute(select(Terminal).where(Terminal.id == terminal_id))
    terminal = result.scalar_one_or_none()
    if not terminal:
        raise HTTPException(status_code=404, detail="Терминал не найден")
    try:
        await db.delete(terminal)
        await db.flush()
    except Exception:
        raise HTTPException(status_code=400, detail="Невозможно удалить: есть связанные перевозки")


# ---------------------------------------------------------------------------
# CARRIERS
# ---------------------------------------------------------------------------

@carriers_router.get("", response_model=list[CarrierResponse])
async def get_carriers(
    db: AsyncSession = Depends(get_db),
    _: User = Depends(get_current_user),
):
    result = await db.execute(select(Carrier).order_by(Carrier.name))
    return result.scalars().all()


@carriers_router.post("", response_model=CarrierResponse, status_code=201)
async def create_carrier(
    data: CarrierCreate,
    db: AsyncSession = Depends(get_db),
    _: User = Depends(get_current_admin),
):
    carrier = Carrier(**data.model_dump())
    db.add(carrier)
    await db.flush()
    await db.refresh(carrier)
    return carrier


@carriers_router.put("/{carrier_id}", response_model=CarrierResponse)
async def update_carrier(
    carrier_id: int,
    data: CarrierCreate,
    db: AsyncSession = Depends(get_db),
    _: User = Depends(get_current_admin),
):
    result = await db.execute(select(Carrier).where(Carrier.id == carrier_id))
    carrier = result.scalar_one_or_none()
    if not carrier:
        raise HTTPException(status_code=404, detail="Перевозчик не найден")
    for field, value in data.model_dump().items():
        setattr(carrier, field, value)
    await db.flush()
    await db.refresh(carrier)
    return carrier


@carriers_router.delete("/{carrier_id}", status_code=204)
async def delete_carrier(
    carrier_id: int,
    db: AsyncSession = Depends(get_db),
    _: User = Depends(get_current_admin),
):
    result = await db.execute(select(Carrier).where(Carrier.id == carrier_id))
    carrier = result.scalar_one_or_none()
    if not carrier:
        raise HTTPException(status_code=404, detail="Перевозчик не найден")
    try:
        await db.delete(carrier)
        await db.flush()
    except Exception:
        raise HTTPException(status_code=400, detail="Невозможно удалить: есть связанные данные")


# ---------------------------------------------------------------------------
# DRIVERS — с поиском для автодополнения
# ---------------------------------------------------------------------------

@drivers_router.get("", response_model=list[DriverResponse])
async def get_drivers(
    search: str | None = Query(None, description="Поиск по ФИО для автодополнения"),
    carrier_id: int | None = Query(None),
    db: AsyncSession = Depends(get_db),
    _: User = Depends(get_current_user),
):
    """
    Список водителей.
    При передаче search возвращает водителей, ФИО которых начинается с этих символов.
    Используется фронтендом для автодополнения: когда введённые символы
    становятся уникальными для одного водителя — фронтенд подставляет его данные.
    """
    query = select(Driver).order_by(Driver.full_name)
    if search:
        query = query.where(Driver.full_name.ilike(f"{search}%"))
    if carrier_id:
        query = query.where(Driver.carrier_id == carrier_id)
    result = await db.execute(query)
    return result.scalars().all()


@drivers_router.post("", response_model=DriverResponse, status_code=201)
async def create_driver(
    data: DriverCreate,
    db: AsyncSession = Depends(get_db),
    _: User = Depends(get_current_admin),
):
    """
    Создать водителя. Вызывается автоматически когда менеджер вводит
    нового водителя в таблице перевозок и его нет в базе.
    """
    # Проверяем нет ли уже такого водителя
    existing = await db.execute(
        select(Driver).where(Driver.full_name == data.full_name)
    )
    if existing.scalar_one_or_none():
        raise HTTPException(
            status_code=400,
            detail=f"Водитель '{data.full_name}' уже существует в базе",
        )
    driver = Driver(**data.model_dump())
    db.add(driver)
    await db.flush()
    await db.refresh(driver)
    return driver


@drivers_router.put("/{driver_id}", response_model=DriverResponse)
async def update_driver(
    driver_id: int,
    data: DriverCreate,
    db: AsyncSession = Depends(get_db),
    _: User = Depends(get_current_admin),
):
    result = await db.execute(select(Driver).where(Driver.id == driver_id))
    driver = result.scalar_one_or_none()
    if not driver:
        raise HTTPException(status_code=404, detail="Водитель не найден")
    for field, value in data.model_dump().items():
        setattr(driver, field, value)
    await db.flush()
    await db.refresh(driver)
    return driver


@drivers_router.delete("/{driver_id}", status_code=204)
async def delete_driver(
    driver_id: int,
    db: AsyncSession = Depends(get_db),
    _: User = Depends(get_current_admin),
):
    result = await db.execute(select(Driver).where(Driver.id == driver_id))
    driver = result.scalar_one_or_none()
    if not driver:
        raise HTTPException(status_code=404, detail="Водитель не найден")
    try:
        await db.delete(driver)
        await db.flush()
    except Exception:
        raise HTTPException(status_code=400, detail="Невозможно удалить: есть связанные перевозки")


# ---------------------------------------------------------------------------
# VEHICLES
# ---------------------------------------------------------------------------

@vehicles_router.get("", response_model=list[VehicleResponse])
async def get_vehicles(
    search: str | None = Query(None, description="Поиск по номеру машины"),
    db: AsyncSession = Depends(get_db),
    _: User = Depends(get_current_user),
):
    query = select(Vehicle).order_by(Vehicle.plate_number)
    if search:
        query = query.where(Vehicle.plate_number.ilike(f"%{search}%"))
    result = await db.execute(query)
    return result.scalars().all()


@vehicles_router.post("", response_model=VehicleResponse, status_code=201)
async def create_vehicle(
    data: VehicleCreate,
    db: AsyncSession = Depends(get_db),
    _: User = Depends(get_current_admin),
):
    vehicle = Vehicle(**data.model_dump())
    db.add(vehicle)
    await db.flush()
    await db.refresh(vehicle)
    return vehicle


@vehicles_router.put("/{vehicle_id}", response_model=VehicleResponse)
async def update_vehicle(
    vehicle_id: int,
    data: VehicleCreate,
    db: AsyncSession = Depends(get_db),
    _: User = Depends(get_current_admin),
):
    result = await db.execute(select(Vehicle).where(Vehicle.id == vehicle_id))
    vehicle = result.scalar_one_or_none()
    if not vehicle:
        raise HTTPException(status_code=404, detail="Машина не найдена")
    for field, value in data.model_dump().items():
        setattr(vehicle, field, value)
    await db.flush()
    await db.refresh(vehicle)
    return vehicle


@vehicles_router.delete("/{vehicle_id}", status_code=204)
async def delete_vehicle(
    vehicle_id: int,
    db: AsyncSession = Depends(get_db),
    _: User = Depends(get_current_admin),
):
    result = await db.execute(select(Vehicle).where(Vehicle.id == vehicle_id))
    vehicle = result.scalar_one_or_none()
    if not vehicle:
        raise HTTPException(status_code=404, detail="Машина не найдена")
    try:
        await db.delete(vehicle)
        await db.flush()
    except Exception:
        raise HTTPException(status_code=400, detail="Невозможно удалить: есть связанные перевозки")
