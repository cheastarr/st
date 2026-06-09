"""
Парсер дислокации контейнеров с cont.eurosib.biz.

Алгоритм:
  1. GET /ru/dislocation  — получаем CSRF-токен и куки сессии
  2. POST /ru/dislocation — отправляем номер контейнера
  3. Парсим div.search-result: card-header → текущая станция,
     card-body → маршрут, прибытие, км
"""

from datetime import datetime
import httpx
from bs4 import BeautifulSoup

_URL = "https://cont.eurosib.biz/ru/dislocation"
_HEADERS = {
    "User-Agent": (
        "Mozilla/5.0 (Windows NT 10.0; Win64; x64) "
        "AppleWebKit/537.36 (KHTML, like Gecko) "
        "Chrome/124.0.0.0 Safari/537.36"
    )
}


from app.services import ContainerNotFound


class EurosibNotFound(ContainerNotFound):
    """Контейнер не найден в системе Евросиб."""


async def parse_eurosib(container_number: str) -> dict:
    """
    Возвращает dict с данными дислокации.
    Бросает EurosibNotFound если контейнер не найден.
    Бросает httpx.HTTPError при сетевых ошибках.

    Ключи результата:
      container_number, container_type, current_location,
      last_updated (datetime | None), origin_station,
      destination_station, km_remaining, arrival, invoice,
      location_text (читаемая строка для сохранения в БД)
    """
    async with httpx.AsyncClient(
        headers=_HEADERS, follow_redirects=True, timeout=20
    ) as client:
        # Шаг 1: получаем CSRF-токен
        r1 = await client.get(_URL)
        r1.raise_for_status()
        soup1 = BeautifulSoup(r1.text, "lxml")
        token_el = soup1.find("input", {"name": "_token"})
        if not token_el:
            raise RuntimeError("Не удалось получить CSRF-токен с cont.eurosib.biz")
        token = token_el["value"]

        # Шаг 2: POST с номером контейнера
        r2 = await client.post(_URL, data={
            "_token": token,
            "contNum[]": container_number.upper().strip(),
        })
        r2.raise_for_status()

    soup2 = BeautifulSoup(r2.text, "lxml")
    result_div = soup2.find("div", class_="search-result")

    if not result_div or "не найдены" in result_div.get_text():
        raise EurosibNotFound(
            f"Контейнер {container_number} не найден в системе Евросиб"
        )

    card = result_div.find("div", class_="card")
    if not card:
        raise EurosibNotFound(f"Пустой ответ для контейнера {container_number}")

    # --- Заголовок карточки ---
    header = card.find("div", class_="card-header")
    primary = [s.get_text(strip=True) for s in header.find_all("span") if "btn-primary" in s.get("class", [])]
    info    = [s.get_text(strip=True) for s in header.find_all("span") if "btn-info"    in s.get("class", [])]

    container_type    = info[0]    if len(info)    > 0 else ""
    current_location  = primary[1] if len(primary) > 1 else ""
    last_updated_raw  = info[1]    if len(info)    > 1 else ""

    # --- Тело карточки: label → value ---
    fields: dict[str, str] = {}
    body = card.find("div", class_="card-body")
    if body:
        for group in body.find_all("div", class_="input-group"):
            label_el = group.find("div", class_="input-group-text")
            value_el = group.find("div", class_="form-control")
            if label_el and value_el:
                label = label_el.get_text(strip=True)
                value = value_el.get_text(strip=True)
                if label and value and value not in ("---", "-\\-", ""):
                    fields[label] = value

    # --- Парсим дату последнего обновления ---
    last_updated: datetime | None = None
    if last_updated_raw:
        for fmt in ("%d.%m.%y %H:%M", "%d.%m.%Y %H:%M"):
            try:
                last_updated = datetime.strptime(last_updated_raw, fmt)
                break
            except ValueError:
                continue

    # --- Формируем читаемую строку для БД ---
    lines = [
        f"Станция: {current_location}" if current_location else None,
        f"Обновлено: {last_updated_raw}" if last_updated_raw else None,
        f"Тип контейнера: {container_type}ft" if container_type else None,
        f"Откуда: {fields['Станция отправления']}" if fields.get("Станция отправления") else None,
        f"Куда: {fields['Станция назначения']}" if fields.get("Станция назначения") else None,
        f"Прибытие: {fields['Прибытие']}" if fields.get("Прибытие") else None,
        f"Осталось: {fields['Осталось, км']} км" if fields.get("Осталось, км") else None,
        f"Накладная: {fields['Накладная']}" if fields.get("Накладная") else None,
    ]
    location_text = " | ".join(l for l in lines if l)

    return {
        "container_number": container_number.upper().strip(),
        "container_type": container_type,
        "current_location": current_location,
        "last_updated": last_updated,
        "origin_station": fields.get("Станция отправления", ""),
        "destination_station": fields.get("Станция назначения", ""),
        "km_remaining": fields.get("Осталось, км", ""),
        "arrival": fields.get("Прибытие", ""),
        "invoice": fields.get("Накладная", ""),
        "location_text": location_text,
        "raw_fields": fields,
    }
