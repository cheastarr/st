"""
Роутер трекинга контейнеров.

POST /api/track                       — запустить парсинг по номеру контейнера
GET  /api/track/{shipment_id}/history — история дислокации по перевозке

Алгоритм поиска (каскадный):
  1. По BIC-коду определяем предполагаемого перевозчика
  2. Пробуем его сайт первым
  3. Если не найден — перебираем остальные реализованные парсеры
  4. Если никто не нашёл — возвращаем 404
"""

from datetime import datetime, timezone
from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.database import get_db
from app.core.dependencies import get_current_user
from app.models.models import Dislocation, Shipment, User
from app.services import ContainerNotFound
from app.services.eurosib_parser import parse_eurosib
# from app.services.fesco_parser import parse_fesco    # TODO: доделать
# from app.services.trcont_parser import parse_trcont  # TODO: доделать

router = APIRouter()

PARSERS: dict[str, object] = {
    "eurosib": parse_eurosib,
    # "fesco":   parse_fesco,
    # "rzd":     parse_trcont,
}

SOURCE_LABELS = {
    "eurosib": "Евросиб",
    "rzd":     "РЖД / Трансконтейнер",
    "fesco":   "Fesco",
}


class TrackRequest(BaseModel):
    container_number: str
    shipment_id: int | None = None


class TrackResponse(BaseModel):
    container_number: str
    source: str
    source_label: str
    location: str
    raw_data: str | None = None
    parsed_at: datetime


class DislocationResponse(BaseModel):
    id: int
    shipment_id: int
    event_time: datetime | None
    location: str
    source: str | None
    parsed_at: datetime

    model_config = {"from_attributes": True}


@router.post("", response_model=TrackResponse)
async def track_container(
    data: TrackRequest,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    """
    Каскадный поиск контейнера:
    1. Определяем перевозчика по BIC-коду → пробуем его сайт первым
    2. Если не найден — пробуем остальные реализованные парсеры
    3. Если нигде не найден → 404
    """
    container_number = data.container_number.upper().strip()
    primary_source = _detect_carrier(container_number)

    parsed, actual_source = await _cascade_search(container_number, primary_source)

    location = parsed["location_text"]
    raw_data = str(parsed["raw_fields"])
    parsed_at = datetime.now(timezone.utc)

    # Сохраняем в БД если указан shipment_id
    if data.shipment_id:
        result = await db.execute(select(Shipment).where(Shipment.id == data.shipment_id))
        shipment = result.scalar_one_or_none()
        if shipment:
            # Проверяем доступ клиента
            if current_user.role != "admin":
                if not current_user.client_id or shipment.client_id != current_user.client_id:
                    raise HTTPException(status_code=403, detail="Нет доступа")
            shipment.last_location = location
            shipment.last_parsed_at = parsed_at
            db.add(Dislocation(
                shipment_id=shipment.id,
                location=location,
                raw_data=raw_data,
                source=actual_source,
                parsed_at=parsed_at,
            ))
            await db.flush()

    return TrackResponse(
        container_number=container_number,
        source=actual_source,
        source_label=SOURCE_LABELS.get(actual_source, actual_source),
        location=location,
        raw_data=raw_data,
        parsed_at=parsed_at,
    )


CARRIER_FALLBACKS: dict[str, list[str]] = {
    "rzd":     ["rzd", "eurosib"],
    "fesco":   ["fesco", "eurosib"],
    "eurosib": ["eurosib"],
    "unknown": ["eurosib", "fesco"],
}


async def _cascade_search(container_number: str, primary_source: str) -> tuple[dict, str]:
    order = CARRIER_FALLBACKS.get(primary_source, ["eurosib"])
    tried: list[str] = []
    network_errors: list[str] = []

    for source in order:
        if source not in PARSERS:
            continue
        tried.append(SOURCE_LABELS.get(source, source))
        try:
            result = await PARSERS[source](container_number)
            return result, source
        except ContainerNotFound:
            continue
        except Exception as e:
            network_errors.append(f"{SOURCE_LABELS.get(source, source)}: {e}")
            continue

    if network_errors and not tried:
        raise HTTPException(
            status_code=502,
            detail="Ошибки при обращении к сайтам перевозчиков: " + "; ".join(network_errors),
        )

    sites = ", ".join(tried) if tried else "ни одного доступного сайта"
    raise HTTPException(
        status_code=404,
        detail=f"Контейнер {container_number} не найден. Проверены: {sites}.",
    )


@router.get("/{shipment_id}/history", response_model=list[DislocationResponse])
async def get_dislocation_history(
    shipment_id: int,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    """История перемещений контейнера по перевозке."""
    if current_user.role != "admin":
        result = await db.execute(select(Shipment).where(Shipment.id == shipment_id))
        shipment = result.scalar_one_or_none()
        if not shipment or not current_user.client_id or shipment.client_id != current_user.client_id:
            raise HTTPException(status_code=403, detail="Нет доступа")

    result = await db.execute(
        select(Dislocation)
        .where(Dislocation.shipment_id == shipment_id)
        .order_by(Dislocation.parsed_at.desc())
    )
    return result.scalars().all()


def _detect_carrier(container_number: str) -> str:
    prefix = container_number[:4].upper()
    carrier_map = {
        "TKRU": "rzd", "RZDU": "rzd", "DLRU": "rzd", "GQRU": "rzd",
        "FESU": "fesco", "FSCU": "fesco",
        "ESFU": "eurosib", "ESFJ": "eurosib",
    }
    return carrier_map.get(prefix, "unknown")
