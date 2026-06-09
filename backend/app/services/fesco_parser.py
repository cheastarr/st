"""
Парсер дислокации контейнеров Fesco.

Алгоритм:
  1. Открываем браузер (Playwright, headless Chromium)
  2. Переходим напрямую на my.fesco.com/tracking?numbers=НОМЕР
     (Vue SPA автоматически делает поиск по параметру из URL)
  3. Перехватываем ВСЕ JSON-ответы от my.fesco.com/api
  4. Ищем в них данные о контейнере
  5. Если JSON не содержит трекинг — парсим HTML BeautifulSoup'ом
"""

import re
from datetime import datetime

from bs4 import BeautifulSoup
from playwright.async_api import async_playwright, TimeoutError as PlaywrightTimeout

from app.services import ContainerNotFound

_TRACKING_URL = "https://my.fesco.com/tracking?numbers={container}"

_BROWSER_ARGS = [
    "--no-sandbox",
    "--disable-dev-shm-usage",
    "--disable-gpu",
    "--disable-setuid-sandbox",
    "--single-process",
]

_USER_AGENT = (
    "Mozilla/5.0 (Windows NT 10.0; Win64; x64) "
    "AppleWebKit/537.36 (KHTML, like Gecko) "
    "Chrome/124.0.0.0 Safari/537.36"
)


class FescoNotFound(ContainerNotFound):
    """Контейнер не найден в системе Fesco."""


async def parse_fesco(container_number: str) -> dict:
    """
    Возвращает dict с данными дислокации.
    Бросает FescoNotFound если контейнер не найден.
    """
    container_number = container_number.upper().strip()
    api_hits: list[dict] = []

    async with async_playwright() as p:
        browser = await p.chromium.launch(headless=True, args=_BROWSER_ARGS)
        context = await browser.new_context(user_agent=_USER_AGENT)
        page = await context.new_page()

        async def on_response(response):
            if response.status != 200:
                return
            if "my.fesco.com/api" not in response.url:
                return
            ct = response.headers.get("content-type", "")
            if "json" not in ct:
                return
            try:
                data = await response.json()
                api_hits.append({"url": response.url, "data": data})
            except Exception:
                pass

        page.on("response", on_response)

        try:
            url = _TRACKING_URL.format(container=container_number)
            await page.goto(url, wait_until="domcontentloaded", timeout=40000)

            # Ждём 15 секунд — Vue SPA обрабатывает ?numbers= и делает API-запрос
            await page.wait_for_timeout(15000)

            html = await page.content()

        except PlaywrightTimeout:
            html = ""
        finally:
            await browser.close()

    # Приоритет: данные из перехваченных API-ответов
    for hit in api_hits:
        result = _try_parse_fesco_json(container_number, hit["data"])
        if result:
            return result

    # Fallback: парсим HTML
    return _parse_fesco_html(container_number, html)


def _try_parse_fesco_json(container_number: str, data) -> dict | None:
    """
    Пробует извлечь данные о контейнере из JSON-ответа API Fesco.
    Fesco может вернуть данные в разных форматах в зависимости от версии API.
    """
    # Разворачиваем стандартные обёртки {data: [...]} и {items: [...]}
    if isinstance(data, dict):
        inner = data.get("data") or data.get("items") or data.get("result")
        if inner is not None:
            data = inner

    items = data if isinstance(data, list) else [data]

    for item in items:
        if not isinstance(item, dict):
            continue

        # Проверяем что это наш контейнер (если есть поле с номером)
        cont_num = (
            item.get("containerNumber") or item.get("containerId")
            or item.get("container") or item.get("number") or ""
        )
        if cont_num and container_number not in str(cont_num).upper():
            continue

        # Ищем текущее местоположение
        location = (
            item.get("currentStation") or item.get("currentLocation")
            or item.get("location") or item.get("lastStation")
            or item.get("stationName") or item.get("station")
            or item.get("port") or item.get("currentPort")
        )
        if not location:
            continue

        status    = item.get("status") or item.get("containerStatus") or ""
        eta       = item.get("eta") or item.get("arrivalDate") or item.get("arrival") or ""
        origin    = (item.get("origin") or item.get("fromStation")
                     or item.get("portOfLoading") or item.get("pol") or "")
        dest      = (item.get("destination") or item.get("toStation")
                     or item.get("portOfDischarge") or item.get("pod") or "")
        cont_type = item.get("containerType") or item.get("type") or item.get("size") or ""
        invoice   = item.get("billNumber") or item.get("bl") or item.get("bol") or ""

        lines = [
            f"Станция/порт: {location}",
            f"Статус: {status}" if status else None,
            f"Откуда: {origin}" if origin else None,
            f"Куда: {dest}" if dest else None,
            f"Прибытие: {eta}" if eta else None,
            f"Накладная/B/L: {invoice}" if invoice else None,
        ]
        location_text = " | ".join(l for l in lines if l)

        return {
            "container_number": container_number,
            "container_type": str(cont_type),
            "current_location": str(location),
            "last_updated": datetime.now(),
            "origin_station": str(origin),
            "destination_station": str(dest),
            "km_remaining": "",
            "arrival": str(eta),
            "invoice": str(invoice),
            "location_text": location_text,
            "raw_fields": item,
        }
    return None


def _parse_fesco_html(container_number: str, html: str) -> dict:
    """
    Fallback-парсер HTML-страницы Fesco.
    Ищет блоки с данными о контейнере.
    """
    if not html:
        raise FescoNotFound(
            f"Контейнер {container_number}: нет ответа от Fesco"
        )

    soup = BeautifulSoup(html, "lxml")
    text_lower = soup.get_text().lower()

    not_found_phrases = [
        "не найден", "not found", "нет данных", "no data",
        "no result", "нет результатов", "информация не найдена",
        "no tracking", "container not found",
    ]
    if any(ph in text_lower for ph in not_found_phrases):
        raise FescoNotFound(
            f"Контейнер {container_number} не найден в системе Fesco"
        )

    # Ищем блоки с CSS-классами, связанными с трекингом
    candidates = []
    tracking_classes = ("tracking", "container", "cargo", "result", "disloc", "location")

    for el in soup.find_all(True):
        cls = " ".join(el.get("class", []))
        txt = el.get_text(strip=True)
        if len(txt) < 20:
            continue
        if any(kw in cls.lower() for kw in tracking_classes):
            candidates.append(txt)
        elif container_number in txt.upper():
            candidates.append(txt)

    # Оставляем только те блоки, где упоминается номер нашего контейнера
    candidates = [c for c in candidates if container_number in c.upper()]

    if not candidates:
        raise FescoNotFound(
            f"Контейнер {container_number} не найден на сайте Fesco"
        )

    best = max(candidates, key=len)[:600]
    best = re.sub(r"\s+", " ", best).strip()

    return {
        "container_number": container_number,
        "container_type": "",
        "current_location": best[:200],
        "last_updated": datetime.now(),
        "origin_station": "",
        "destination_station": "",
        "km_remaining": "",
        "arrival": "",
        "invoice": "",
        "location_text": f"Fesco: {best}",
        "raw_fields": {"html_text": best},
    }
