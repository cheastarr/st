"""Схемы для справочников (clients, routes, terminals, carriers, drivers, vehicles)."""

from pydantic import BaseModel
from app.models.models import TerminalType


# ---------------------------------------------------------------------------
# Client
# ---------------------------------------------------------------------------

class ClientCreate(BaseModel):
    name: str
    short_name: str | None = None


class ClientResponse(BaseModel):
    id: int
    name: str
    short_name: str | None

    model_config = {"from_attributes": True}


# ---------------------------------------------------------------------------
# Route
# ---------------------------------------------------------------------------

class RouteCreate(BaseModel):
    city_from: str
    city_to: str
    distance_km: int | None = None


class RouteResponse(BaseModel):
    id: int
    city_from: str
    city_to: str
    distance_km: int | None

    model_config = {"from_attributes": True}


# ---------------------------------------------------------------------------
# Terminal
# ---------------------------------------------------------------------------

class TerminalCreate(BaseModel):
    name: str
    city: str | None = None
    free_storage_days: int = 3
    free_storage_days_transcontainer: int = 10
    type: TerminalType


class TerminalResponse(BaseModel):
    id: int
    name: str
    city: str | None
    free_storage_days: int
    free_storage_days_transcontainer: int
    type: TerminalType

    model_config = {"from_attributes": True}


# ---------------------------------------------------------------------------
# Carrier
# ---------------------------------------------------------------------------

class CarrierCreate(BaseModel):
    name: str
    contact_info: str | None = None


class CarrierResponse(BaseModel):
    id: int
    name: str
    contact_info: str | None

    model_config = {"from_attributes": True}


# ---------------------------------------------------------------------------
# Driver
# ---------------------------------------------------------------------------

class DriverCreate(BaseModel):
    full_name: str
    phone: str | None = None
    carrier_id: int | None = None


class DriverResponse(BaseModel):
    id: int
    full_name: str
    phone: str | None
    carrier_id: int | None

    model_config = {"from_attributes": True}


# ---------------------------------------------------------------------------
# Vehicle
# ---------------------------------------------------------------------------

class VehicleCreate(BaseModel):
    plate_number: str
    trailer_number: str | None = None
    type: str | None = None


class VehicleResponse(BaseModel):
    id: int
    plate_number: str
    trailer_number: str | None
    type: str | None

    model_config = {"from_attributes": True}
