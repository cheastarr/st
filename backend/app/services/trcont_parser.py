"""
Парсер дислокации контейнеров ТрансКонтейнер (isales.trcont.com).

Алгоритм:
  1. Открываем браузер (Playwright, headless Chromium)
  2. Переходим на isales.trcont.com/tracking?lang=ru
  3. Находим поле ввода → вводим номер → нажимаем «Найти»
  4. Перехватываем JSON-ответы от isales.trcont.com
  5. Если Yandex SmartCaptcha заблокировала → TrcontNotFound → каскад → Евросиб

Примечание:
  Трекинг публично доступен без авторизации (проверено вручную 2026-05-24).
  SmartCaptcha защищает форму — может блокировать headless Chromium.
  В случае блокировки каскад в tracking.py переключается на Евросиб.
"""

import re
from datetime import datetime

from bs4 import BeautifulSoup
from playwright.async_api import async_playwright, TimeoutError as PlaywrightTimeout

from app.services import ContainerNotFound

_TRACKING_URL = "https://isales.trcont.com/tracking?lang=ru"

_BROWSER_ARGS = [
    "--no-sandbox",
    "--disable-dev-shm-usage",
    "--disable-gpu",
    "--disable-setuid-sandbox",
    # Убираем --single-process и добавляем флаг против детекции автоматизации
    "--disable-blink-features=AutomationControlled",
]

_USER_AGENT = (
    "Mozilla/5.0 (Windows NT 10.0; Win64; x64) "
    "AppleWebKit/537.36 (KHTML, like Gecko) "
    "Chrome/124.0.0.0 Safari/537.36"
)


class TrcontNotFound(ContainerNotFound):
    """Контейнер не найден или SmartCaptcha заблокировала запрос."""


async def parse_trcont(container_number: str) -> dict:
    """
    Возвращает dict с данными дислокации.
    Бросает TrcontNotFound если сайт недоступен или контейнер не найден.
    """
    container_number = container_number.upper().strip()
    api_hits: list[dict] = []

    async with async_playwright() as p:
        browser = await p.chromium.launch(headless=True, args=_BROWSER_ARGS)
        context = await browser.new_context(
            user_agent=_USER_AGENT,
            viewport={"width": 1280, "height": 800},
        )
        page = await context.new_page()

        async def on_response(response):
            if response.status != 200:
                return
            if "isales.trcont.com" not in response.url:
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

        html = ""
        try:
            await page.goto(_TRACKING_URL, wait_until="domcontentloaded", timeout=40000)
            # Ждём пока Vue SPA инициализируется
            await page.wait_for_timeout(3000)

            # Ищем поле ввода для номера контейнера
            inp = None
            for sel in [
                "input[placeholder*='TKRU']",
                "input[placeholder*='оборудования']",
                "input[placeholder*='контейнера']",
                "input[placeholder*='equipment']",
                "input[placeholder*='number']",
                ".tracking__input input",
                ".tracking__form input",
                "input[type='search']",
                "input[type='text']",
            ]:
                inp = await page.query_selector(sel)
                if inp:
                    break

            if not inp:
                raise TrcontNotFound(
                    f"Контейнер {container_number}: поле ввода не найдено на странице TrCont"
                )

            await inp.click()
            await inp.fill(container_number)
            await page.wait_for_timeout(500)

            # Нажимаем «Найти»
            btn = await page.query_selector("button:has-text('Найти')")
            if btn:
                await btn.click()
            else:
                await inp.press("Enter")

            # Ждём загрузки результата
            await page.wait_for_timeout(8000)

            html = await page.content()

        except PlaywrightTimeout:
            html = ""
        except TrcontNotFound:
            raise
        finally:
            await browser.close()

    # Приоритет: перехваченные JSON-ответы от API
    for hit in api_hits:
        result = _try_parse_response(container_number, hit["data"])
        if result:
            return result

    # Fallback: парсим HTML
    return _parse_trcont_html(container_number, html)


def _try_parse_response(container_number: str, data) -> dict | None:
    """
    Пробует извлечь данные о контейнере из JSON-ответа API TrCont.
    Возвращает None если структура не подходит.
    """
    # Разворачиваем обёртки {result: ...}, {data: ...}, {items: ...}
    if isinstance(data, dict):
        inner = data.get("result") or data.get("data") or data.get("items")
        if inner is not None:
            data = inner

    items = data if isinstance(data, list) else [data]

    for item in items:
        if not isinstance(item, dict):
            continue

        # Проверяем что это наш контейнер (если есть поле с номером)
        cont_num = (
            item.get("containerNumber") or item.get("containerId")
            or item.get("container") or item.get("number")
            or item.get("equipmentNumber") or ""
        )
        if cont_num and container_number not in str(cont_num).upper():
            continue

        # Ищем поля последней станции (TrCont/РЖД стиль)
        station = (
            item.get("lastStation") or item.get("currentStation")
            or item.get("stationName") or item.get("location")
            or item.get("station") or item.get("regStation")
            or item.get("currentLocation") or item.get("place")
        )
        if not station:
            continue

        reg_date = (
            item.get("regDate") or item.get("registrationDate")
            or item.get("date") or item.get("lastUpdate")
            or item.get("eventDate") or ""
        )
        operation = (
            item.get("operation") or item.get("operationName")
            or item.get("event") or item.get("eventName") or ""
        )
        road = item.get("road") or item.get("railway") or ""
        cont_type = item.get("containerType") or item.get("type") or ""

        lines = [
            f"Станция: {station}",
            f"Дата: {reg_date}" if reg_date else None,
            f"Операция: {operation}" if operation else None,
            f"Дорога: {road}" if road else None,
        ]
        location_text = " | ".join(ln for ln in lines if ln)

        return {
            "container_number": container_number,
            "container_type": str(cont_type),
            "current_location": str(station),
            "last_updated": datetime.now(),
            "origin_station": "",
            "destination_station": "",
            "km_remaining": "",
            "arrival": str(reg_date),
            "invoice": item.get("invoiceNumber") or item.get("waybill") or "",
            "location_text": location_text,
            "raw_fields": item,
        }

    return None


def _parse_trcont_html(container_number: str, html: str) -> dict:
    """
    Fallback-парсер HTML-страницы TrCont после взаимодействия с формой.
    Ищет блок «События по НОМЕР» и извлекает из него данные.
    """
    if not html:
        raise TrcontNotFound(
            f"Контейнер {container_number}: нет ответа от сайта TrCont"
        )

    # Если SmartCaptcha заблокировала — в HTML будет упоминание капчи
    if "smartcaptcha" in html.lower() or "yandex.ru/js/captcha" in html.lower():
        raise TrcontNotFound(
            f"Контейнер {container_number}: Yandex SmartCaptcha заблокировала запрос. "
            "Переключаемся на Евросиб."
        )

    soup = BeautifulSoup(html, "lxml")
    full_text = soup.get_text(" ", strip=True)

    not_found_phrases = [
        "не найден", "not found", "нет данных", "нет результатов",
        "no data", "no result",
    ]
    if any(ph in full_text.lower() for ph in not_found_phrases):
        raise TrcontNotFound(
            f"Контейнер {container_number} не найден на сайте TrCont"
        )

    # Ищем фрагмент HTML где упоминается номер контейнера
    idx = full_text.find(container_number)
    if idx == -1:
        raise TrcontNotFound(
            f"Контейнер {container_number}: данные не отображаются на странице TrCont "
            "(возможно SmartCaptcha или требуется авторизация)"
        )

    # Берём контекст вокруг номера контейнера (локация и операция идут рядом)
    fragment = full_text[max(0, idx - 30):idx + 500]
    fragment = re.sub(r"\s+", " ", fragment).strip()

    return {
        "container_number": container_number,
        "container_type": "",
        "current_location": fragment[:200],
        "last_updated": datetime.now(),
        "origin_station": "",
        "destination_station": "",
        "km_remaining": "",
        "arrival": "",
        "invoice": "",
        "location_text": f"ТрансКонтейнер: {fragment}",
        "raw_fields": {"html_text": fragment},
    }
