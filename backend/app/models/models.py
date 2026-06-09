"""
Модели базы данных ST Expedition.

Таблицы-справочники:
  clients      — юридические лица (заказчики перевозок)
  routes       — маршруты (откуда/куда + расстояние)
  terminals    — терминалы прибытия и сдачи пустых контейнеров
  carriers     — компании-перевозчики
  drivers      — водители (привязаны к перевозчику)
  vehicles     — транспортные средства

Основные таблицы:
  users        — пользователи системы (admin / client)
  shipments    — перевозки (одна строка = один контейнер)
  orders       — счета-фактуры (группируют несколько контейнеров)
  dislocation  — история дислокации контейнера (лог парсинга)
"""

import enum
from datetime import datetime, date
from decimal import Decimal

from sqlalchemy import (
    BigInteger, Boolean, Date, DateTime, Enum, ForeignKey,
    Integer, Numeric, String, Text, UniqueConstraint, func,
)
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.core.database import Base


# ---------------------------------------------------------------------------
# Перечисления
# ---------------------------------------------------------------------------

class UserRole(str, enum.Enum):
    admin = "admin"
    client = "client"


class PaymentStatus(str, enum.Enum):
    pending = "pending"    # ожидает оплаты
    paid = "paid"          # оплачено
    overdue = "overdue"    # задолженность


class ParseStatus(str, enum.Enum):
    pending = "pending"  # парсинг поставлен в очередь
    done = "done"        # успешно
    error = "error"      # ошибка при парсинге


class TerminalType(str, enum.Enum):
    arrival = "arrival"   # терминал прибытия контейнера
    dropoff = "dropoff"   # терминал сдачи пустого контейнера


# ---------------------------------------------------------------------------
# Справочник: clients — юридические лица
# ---------------------------------------------------------------------------

class Client(Base):
    __tablename__ = "clients"

    id: Mapped[int] = mapped_column(BigInteger, primary_key=True, autoincrement=True)
    name: Mapped[str] = mapped_column(String(255), nullable=False)
    short_name: Mapped[str | None] = mapped_column(String(100))

    users: Mapped[list["User"]] = relationship(back_populates="client")
    shipments: Mapped[list["Shipment"]] = relationship(back_populates="client")

    def __repr__(self) -> str:
        return f"<Client id={self.id} name={self.name!r}>"


# ---------------------------------------------------------------------------
# Справочник: routes — маршруты перевозки
# ---------------------------------------------------------------------------

class Route(Base):
    __tablename__ = "routes"

    id: Mapped[int] = mapped_column(BigInteger, primary_key=True, autoincrement=True)
    city_from: Mapped[str] = mapped_column(String(255), nullable=False)
    city_to: Mapped[str] = mapped_column(String(255), nullable=False)
    # Расстояние для расчёта прогноза даты прибытия (~600 км/сутки)
    distance_km: Mapped[int | None] = mapped_column(Integer)

    shipments: Mapped[list["Shipment"]] = relationship(back_populates="route")

    def __repr__(self) -> str:
        return f"<Route {self.city_from!r} → {self.city_to!r}>"


# ---------------------------------------------------------------------------
# Справочник: terminals — терминалы
# ---------------------------------------------------------------------------

class Terminal(Base):
    __tablename__ = "terminals"

    id: Mapped[int] = mapped_column(BigInteger, primary_key=True, autoincrement=True)
    name: Mapped[str] = mapped_column(String(255), nullable=False)
    city: Mapped[str | None] = mapped_column(String(255))
    # Дней бесплатного хранения по умолчанию (обычно 3)
    free_storage_days: Mapped[int] = mapped_column(Integer, default=3, nullable=False)
    # Дней бесплатного хранения для контейнеров ТрансКонтейнера (TKRU/RZDU/DLRU/GQRU)
    free_storage_days_transcontainer: Mapped[int] = mapped_column(Integer, default=10, nullable=False)
    type: Mapped[TerminalType] = mapped_column(
        Enum(TerminalType, name="terminal_type"), nullable=False
    )

    arrival_shipments: Mapped[list["Shipment"]] = relationship(
        back_populates="arrival_terminal",
        foreign_keys="[Shipment.arrival_terminal_id]",
    )
    dropoff_shipments: Mapped[list["Shipment"]] = relationship(
        back_populates="dropoff_terminal",
        foreign_keys="[Shipment.dropoff_terminal_id]",
    )

    def __repr__(self) -> str:
        return f"<Terminal id={self.id} name={self.name!r}>"


# ---------------------------------------------------------------------------
# Справочник: carriers — компании-перевозчики
# ---------------------------------------------------------------------------

class Carrier(Base):
    __tablename__ = "carriers"

    id: Mapped[int] = mapped_column(BigInteger, primary_key=True, autoincrement=True)
    name: Mapped[str] = mapped_column(String(255), nullable=False)
    contact_info: Mapped[str | None] = mapped_column(String(500))

    drivers: Mapped[list["Driver"]] = relationship(back_populates="carrier")
    shipments: Mapped[list["Shipment"]] = relationship(back_populates="carrier")

    def __repr__(self) -> str:
        return f"<Carrier id={self.id} name={self.name!r}>"


# ---------------------------------------------------------------------------
# Справочник: drivers — водители
# ---------------------------------------------------------------------------

class Driver(Base):
    __tablename__ = "drivers"

    id: Mapped[int] = mapped_column(BigInteger, primary_key=True, autoincrement=True)
    carrier_id: Mapped[int | None] = mapped_column(
        ForeignKey("carriers.id", ondelete="SET NULL"), nullable=True, index=True
    )
    full_name: Mapped[str] = mapped_column(String(255), nullable=False)
    phone: Mapped[str | None] = mapped_column(String(50))

    carrier: Mapped["Carrier | None"] = relationship(back_populates="drivers")
    shipments: Mapped[list["Shipment"]] = relationship(back_populates="driver")

    def __repr__(self) -> str:
        return f"<Driver id={self.id} full_name={self.full_name!r}>"


# ---------------------------------------------------------------------------
# Справочник: vehicles — транспортные средства
# ---------------------------------------------------------------------------

class Vehicle(Base):
    __tablename__ = "vehicles"

    id: Mapped[int] = mapped_column(BigInteger, primary_key=True, autoincrement=True)
    plate_number: Mapped[str] = mapped_column(String(30), nullable=False)
    trailer_number: Mapped[str | None] = mapped_column(String(30))
    type: Mapped[str | None] = mapped_column(String(50))  # truck, van и т.д.

    shipments: Mapped[list["Shipment"]] = relationship(back_populates="vehicle")

    def __repr__(self) -> str:
        return f"<Vehicle id={self.id} plate={self.plate_number!r}>"


# ---------------------------------------------------------------------------
# Таблица users — пользователи системы
# ---------------------------------------------------------------------------

class User(Base):
    __tablename__ = "users"

    id: Mapped[int] = mapped_column(BigInteger, primary_key=True, autoincrement=True)
    username: Mapped[str] = mapped_column(String(100), unique=True, nullable=False, index=True)
    email: Mapped[str] = mapped_column(String(255), unique=True, nullable=False)
    hashed_password: Mapped[str] = mapped_column(String(255), nullable=False)
    full_name: Mapped[str | None] = mapped_column(String(255))
    phone: Mapped[str | None] = mapped_column(String(50))
    # Название компании — заполняется при регистрации, admin потом привязывает client_id
    company_name: Mapped[str | None] = mapped_column(String(255))
    # FK на юрлицо — admin назначает после активации
    client_id: Mapped[int | None] = mapped_column(
        ForeignKey("clients.id", ondelete="SET NULL"), nullable=True, index=True
    )

    role: Mapped[UserRole] = mapped_column(
        Enum(UserRole, name="user_role"),
        default=UserRole.client,
        nullable=False,
    )
    is_active: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)

    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now()
    )
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), onupdate=func.now()
    )

    client: Mapped["Client | None"] = relationship(back_populates="users")
    created_orders: Mapped[list["Order"]] = relationship(back_populates="created_by")

    def __repr__(self) -> str:
        return f"<User id={self.id} username={self.username!r} role={self.role}>"


# ---------------------------------------------------------------------------
# Таблица orders — счета-фактуры
# Один заказ = один № счёт-фактуры, может включать несколько контейнеров
# ---------------------------------------------------------------------------

class Order(Base):
    __tablename__ = "orders"
    # Уникальна пара (номер + дата): один и тот же номер может встречаться в разных периодах
    __table_args__ = (
        UniqueConstraint('invoice_number', 'invoice_date', name='uq_order_number_date'),
    )

    id: Mapped[int] = mapped_column(BigInteger, primary_key=True, autoincrement=True)
    # Кто выставил счёт (менеджер/admin)
    user_id: Mapped[int] = mapped_column(
        ForeignKey("users.id", ondelete="RESTRICT"), nullable=False, index=True
    )
    # Номер счёт-фактуры — не уникален сам по себе, уникален вместе с датой
    invoice_number: Mapped[str] = mapped_column(String(100), nullable=False, index=True)
    invoice_date: Mapped[date | None] = mapped_column(Date)
    # Кэш названия клиента на момент выставления счёта
    client_name: Mapped[str | None] = mapped_column(String(255))
    # Итого по заказу = сумма client_rate всех привязанных контейнеров
    total_amount: Mapped[Decimal] = mapped_column(Numeric(12, 2), default=0, nullable=False)
    payment_status: Mapped[PaymentStatus] = mapped_column(
        Enum(PaymentStatus, name="payment_status"),
        default=PaymentStatus.pending,
        nullable=False,
    )

    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now()
    )
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), onupdate=func.now()
    )

    created_by: Mapped["User"] = relationship(back_populates="created_orders")
    shipments: Mapped[list["Shipment"]] = relationship(back_populates="order")

    def __repr__(self) -> str:
        return f"<Order id={self.id} invoice={self.invoice_number!r}>"


# ---------------------------------------------------------------------------
# Таблица shipments — перевозки
# Одна строка = один контейнер со всеми данными
# ---------------------------------------------------------------------------

class Shipment(Base):
    __tablename__ = "shipments"

    id: Mapped[int] = mapped_column(BigInteger, primary_key=True, autoincrement=True)

    # --- Внешние ключи на справочники ---
    client_id: Mapped[int | None] = mapped_column(
        ForeignKey("clients.id", ondelete="SET NULL"), nullable=True, index=True
    )
    route_id: Mapped[int | None] = mapped_column(
        ForeignKey("routes.id", ondelete="SET NULL"), nullable=True
    )
    arrival_terminal_id: Mapped[int | None] = mapped_column(
        ForeignKey("terminals.id", ondelete="SET NULL"), nullable=True
    )
    dropoff_terminal_id: Mapped[int | None] = mapped_column(
        ForeignKey("terminals.id", ondelete="SET NULL"), nullable=True
    )
    carrier_id: Mapped[int | None] = mapped_column(
        ForeignKey("carriers.id", ondelete="SET NULL"), nullable=True
    )
    driver_id: Mapped[int | None] = mapped_column(
        ForeignKey("drivers.id", ondelete="SET NULL"), nullable=True
    )
    vehicle_id: Mapped[int | None] = mapped_column(
        ForeignKey("vehicles.id", ondelete="SET NULL"), nullable=True
    )
    # Ссылка на счёт-фактуру — NULL пока не заполнено поле invoice_number_dt
    order_id: Mapped[int | None] = mapped_column(
        ForeignKey("orders.id", ondelete="SET NULL"), nullable=True, index=True
    )

    # --- Контейнер ---
    container_number: Mapped[str | None] = mapped_column(String(20), index=True)
    container_type: Mapped[str | None] = mapped_column(String(20))  # 40HC, 20DC и т.д.
    # True если префикс TKRU/RZDU/DLRU/GQRU — влияет на расчёт бесплатного хранения
    is_transcontainer: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    parse_status: Mapped[ParseStatus | None] = mapped_column(
        Enum(ParseStatus, name="parse_status"), nullable=True
    )
    last_location: Mapped[str | None] = mapped_column(String(500))
    last_parsed_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))

    # --- Маршрут (свободный текст, не FK) ---
    origin_city: Mapped[str | None] = mapped_column(String(255))          # Откуда
    destination_city: Mapped[str | None] = mapped_column(String(255))     # Куда
    sender: Mapped[str | None] = mapped_column(String(255))               # Отправитель (ДжТИ / ДжТИ-р)
    receiver: Mapped[str | None] = mapped_column(String(255))             # Получатель
    unloading_warehouse: Mapped[str | None] = mapped_column(String(255))  # Склад выгрузки

    # --- Данные из таблицы «Дислокация» ---
    waybill_number: Mapped[str | None] = mapped_column(String(100))       # № ЖД накладной
    seals: Mapped[str | None] = mapped_column(String(255))                 # Пломбы
    invoices: Mapped[str | None] = mapped_column(String(500))             # Накладные через запятую
    box_count: Mapped[str | None] = mapped_column(String(50))             # Кол-во коробок (может быть "1290+150")
    loading_date: Mapped[date | None] = mapped_column(Date)                 # Дата погрузки
    departure_date: Mapped[date | None] = mapped_column(Date)              # Дата отправления — отпр
    planned_arrival_date: Mapped[date | None] = mapped_column(Date)        # Плановая дата прибытия на ст. назн.
    actual_arrival_date: Mapped[str | None] = mapped_column(String(10))    # Время прибытия на склад (HH:MM)
    unloading_date: Mapped[date | None] = mapped_column(Date)              # Плановая доставка на склад разгрузки
    decrediting_date: Mapped[date | None] = mapped_column(Date)            # Дата раскредитования контейнера
    free_storage_until: Mapped[date | None] = mapped_column(Date)          # Конец бесплатного хранения
    storage_days: Mapped[int | None] = mapped_column(Integer)             # Дни хранения: <0 = бесплатно, >0 = платно
    decrediting_order: Mapped[str | None] = mapped_column(String(100))    # Номер заказа раскредитования у Алеши
    instructions_from: Mapped[str | None] = mapped_column(String(255))    # У кого запрашивать инструкции для сдачи пустого
    notes: Mapped[str | None] = mapped_column(Text)

    # Прицеп и марка авто — хранятся на перевозке отдельно, т.к. прицепы меняются
    trailer_number: Mapped[str | None] = mapped_column(String(30))
    vehicle_brand: Mapped[str | None] = mapped_column(String(100))

    # --- Данные из таблицы «СТ 2025» ---
    service_type: Mapped[str | None] = mapped_column(String(50))           # перевозка / экспедирование
    route_description: Mapped[str | None] = mapped_column(Text)            # Маршрут текстом
    carrier_price_with_vat: Mapped[Decimal | None] = mapped_column(Numeric(12, 2))   # Цена перевозки с НДС
    transcont_cost: Mapped[Decimal | None] = mapped_column(Numeric(12, 2))            # Затраты ТрансКонтейнер
    eurosib_fesco_cost: Mapped[Decimal | None] = mapped_column(Numeric(12, 2))        # Затраты Евросиб / Феско
    security_cost: Mapped[Decimal | None] = mapped_column(Numeric(12, 2))             # Охрана без НДС
    vat_amount: Mapped[Decimal | None] = mapped_column(Numeric(12, 2))               # Сумма НДС
    total_cost: Mapped[Decimal | None] = mapped_column(Numeric(12, 2))               # Итого затрат
    client_rate: Mapped[Decimal | None] = mapped_column(Numeric(12, 2))              # Ставка клиенту
    income: Mapped[Decimal | None] = mapped_column(Numeric(12, 2))                   # Доход = client_rate - total_cost
    # Ключевое поле: при заполнении автоматически создаёт/обновляет запись в orders
    invoice_number_dt: Mapped[str | None] = mapped_column(String(100), index=True)
    invoice_dt_date: Mapped[date | None] = mapped_column(Date)             # Дата выставления счёта ДТ
    carrier_invoice_number: Mapped[str | None] = mapped_column(String(100))
    carrier_invoice_date: Mapped[date | None] = mapped_column(Date)
    payment_date: Mapped[date | None] = mapped_column(Date)

    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now()
    )
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), onupdate=func.now()
    )

    # --- Связи ---
    client: Mapped["Client | None"] = relationship(back_populates="shipments")
    route: Mapped["Route | None"] = relationship(back_populates="shipments")
    arrival_terminal: Mapped["Terminal | None"] = relationship(
        back_populates="arrival_shipments",
        foreign_keys=[arrival_terminal_id],
    )
    dropoff_terminal: Mapped["Terminal | None"] = relationship(
        back_populates="dropoff_shipments",
        foreign_keys=[dropoff_terminal_id],
    )
    carrier: Mapped["Carrier | None"] = relationship(back_populates="shipments")
    driver: Mapped["Driver | None"] = relationship(back_populates="shipments")
    vehicle: Mapped["Vehicle | None"] = relationship(back_populates="shipments")
    order: Mapped["Order | None"] = relationship(back_populates="shipments")
    dislocations: Mapped[list["Dislocation"]] = relationship(
        back_populates="shipment",
        cascade="all, delete-orphan",
        order_by="Dislocation.event_time.desc()",
        lazy="selectin",
    )

    def __repr__(self) -> str:
        return f"<Shipment id={self.id} container={self.container_number!r}>"


# ---------------------------------------------------------------------------
# Таблица dislocation — история перемещений контейнера
# ---------------------------------------------------------------------------

class Dislocation(Base):
    __tablename__ = "dislocation"

    id: Mapped[int] = mapped_column(BigInteger, primary_key=True, autoincrement=True)
    shipment_id: Mapped[int] = mapped_column(
        ForeignKey("shipments.id", ondelete="CASCADE"), nullable=False, index=True
    )

    event_time: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    location: Mapped[str] = mapped_column(String(500), nullable=False)
    raw_data: Mapped[str | None] = mapped_column(Text)
    source: Mapped[str | None] = mapped_column(String(50))  # rzd / eurosib / fesco

    parsed_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now()
    )

    shipment: Mapped["Shipment"] = relationship(back_populates="dislocations")

    def __repr__(self) -> str:
        return f"<Dislocation shipment_id={self.shipment_id} location={self.location!r}>"
