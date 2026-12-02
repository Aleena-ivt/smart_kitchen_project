"""Парсер цен из внутренних (неофициальных) API магазинов.

Пятёрочка, Магнит, Перекрёсток. Каждый магазин — отдельный провайдер.
Общий слой: кэш, обработка 403/таймаутов, выбор лучшей цены.
"""

from __future__ import annotations

import asyncio
import re
import time
from typing import Any, Iterable, Optional, Sequence

import httpx

# ----------------------------- настройки -----------------------------
# Коды магазинов: 5ka.ru / magnit.ru -> DevTools -> Network.
PYATEROCHKA_STORE = "35XY"
MAGNIT_STORE = "543358"
PEREKRESTOK_STORE = "7701"

TIMEOUT = 12.0          # секунд на один запрос
CACHE_TTL = 600         # кэш цен на 10 минут
MAX_OFFERS = 5          # предложений с одного магазина
CONCURRENCY = 4         # сколько ингредиентов ищем параллельно

# Включай, если магазин отдаёт 403 (антибот). Нужен playwright + chromium.
USE_BROWSER_FALLBACK = False
BROWSER_STORES = ("pyaterochka", "perekrestok", "magnit")

HEADERS = {
    "user-agent": (
        "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 "
        "(KHTML, like Gecko) Chrome/126.0.0.0 Safari/537.36"
    ),
    "accept": "application/json, text/plain, */*",
    "accept-language": "ru-RU,ru;q=0.9,en;q=0.8",
}

STORE_LABELS = {
    "pyaterochka": "Пятёрочка",
    "magnit": "Магнит",
    "perekrestok": "Перекрёсток",
}

# ----------------------------- утилиты -----------------------------

_STOPWORDS = {"и", "в", "на", "с", "по", "для", "из", "кг", "г", "л", "мл", "шт", "уп", "гр"}


def _norm(text: Any) -> str:
    s = str(text or "").lower().replace("ё", "е")
    return re.sub(r"[^0-9a-zа-я]+", " ", s).strip()


def _matches(product_name: str, query: str) -> bool:
    """Грубое совпадение названия с запросом: сравниваем начала слов."""
    name = _norm(product_name)
    words = [w for w in _norm(query).split() if w not in _STOPWORDS]
    if not name or not words:
        return False
    name_words = name.split()
    for word in words:
        stem = word[:5]
        if not any(stem in nw or nw.startswith(stem) for nw in name_words):
            return False
    return True


_PRICE_KEYS = (
    "discount", "promo", "promoPrice", "salePrice", "goldPrice",
    "price", "regular", "value", "amount", "current",
)


def _to_price(value: Any) -> Optional[float]:
    """Достаёт цену из 89.9, "89,90", {"discount": 79} и подобного."""
    if value is None or isinstance(value, bool):
        return None
    if isinstance(value, (int, float)):
        return float(value) if 0 < float(value) < 1_000_000 else None
    if isinstance(value, str):
        cleaned = re.sub(r"[^0-9,.]", "", value).replace(",", ".")
        try:
            price = float(cleaned)
            return price if 0 < price < 1_000_000 else None
        except ValueError:
            return None
    if isinstance(value, dict):
        for key in _PRICE_KEYS:
            if key in value:
                price = _to_price(value[key])
                if price is not None:       # discount=None -> берём regular
                    return price
        for key, nested in value.items():
            if "price" in key.lower():
                price = _to_price(nested)
                if price is not None:
                    return price
    if isinstance(value, list):
        for nested in value:
            price = _to_price(nested)
            if price is not None:
                return price
    return None


_NAME_KEYS = ("name", "title", "fullName", "productName", "displayName")


def _to_name(item: dict) -> Optional[str]:
    for key in _NAME_KEYS:
        value = item.get(key)
        if isinstance(value, str) and value.strip():
            return value.strip()
    nested = item.get("product")
    if isinstance(nested, dict):
        return _to_name(nested)
    return None


def _walk(node: Any, depth: int = 0):
    """Обходит JSON и отдаёт все словари — чтобы не зависеть от структуры ответа."""
    if depth > 8:
        return
    if isinstance(node, dict):
        yield node
        for value in node.values():
            yield from _walk(value, depth + 1)
    elif isinstance(node, list):
        for value in node[:500]:
            yield from _walk(value, depth + 1)


def _offers_from_json(payload: Any, query: str, store: str) -> list[dict]:
    offers: list[dict] = []
    seen: set[tuple[str, float]] = set()

    for item in _walk(payload):
        name = _to_name(item)
        if not name or not _matches(name, query):
            continue
        price = _to_price(item.get("price"))
        if price is None:
            price = _to_price(item.get("prices"))
        if price is None:
            continue

        key = (name.lower(), round(price, 2))
        if key in seen:
            continue
        seen.add(key)
        offers.append({"store": store, "name": name, "price": round(price, 2)})
        if len(offers) >= MAX_OFFERS:
            break

    return offers


# ----------------------------- провайдеры -----------------------------

async def _get_json(client, url, *, params=None, body=None, store="", headers=None):
    merged = dict(HEADERS)
    if headers:
        merged.update(headers)
    response = await client.request(
        "POST" if body is not None else "GET",
        url, params=params, json=body, headers=merged,
    )
    if response.status_code == 403:
        raise PermissionError(f"{store}: 403 — защита от ботов")
    response.raise_for_status()
    return response.json()


async def _search_pyaterochka(client, query: str) -> list[dict]:
    url = f"https://5d.5ka.ru/api/catalog/v2/stores/{PYATEROCHKA_STORE}/search"
    payload = await _get_json(
        client, url,
        params={"searchtext": query, "mode": "delivery", "limit": 20},
        headers={"origin": "https://5ka.ru", "referer": "https://5ka.ru/"},
        store="Пятёрочка",
    )
    return _offers_from_json(payload, query, STORE_LABELS["pyaterochka"])


async def _search_magnit(client, query: str) -> list[dict]:
    url = "https://web-gateway.middle-api.magnit.ru/v3/goods"
    body = {
        "searchText": query,
        "storeCodes": [MAGNIT_STORE],
        "shopType": 1,
        "pagination": {"number": 1, "size": 20},
        "order": "desc",
        "sortBy": "price",
        "onlyDiscount": False,
        "includeForAdults": True,
    }
    payload = await _get_json(
        client, url, body=body,
        headers={
            "origin": "https://magnit.ru",
            "referer": "https://magnit.ru/",
            "x-app-version": "0.1.0",
            "x-client-name": "magnit",
            "x-device-platform": "Web",
        },
        store="Магнит",
    )
    return _offers_from_json(payload, query, STORE_LABELS["magnit"])


async def _search_perekrestok(client, query: str) -> list[dict]:
    url = "https://www.perekrestok.ru/api/customer/1.4.1.0/catalog/search"
    payload = await _get_json(
        client, url,
        params={"text": query, "page": 1, "perPage": 20},
        headers={
            "origin": "https://www.perekrestok.ru",
            "referer": "https://www.perekrestok.ru/",
            "x-app-version": "0.1.0",
        },
        store="Перекрёсток",
    )
    return _offers_from_json(payload, query, STORE_LABELS["perekrestok"])


PROVIDERS = {
    "pyaterochka": _search_pyaterochka,
    "magnit": _search_magnit,
    "perekrestok": _search_perekrestok,
}

# Сначала проверь один магазин, потом добавляй остальные.
DEFAULT_STORES: tuple[str, ...] = ("pyaterochka",)

# ----------------------------- публичный API -----------------------------

_cache: dict[tuple[str, tuple[str, ...]], tuple[float, list[dict]]] = {}


def _new_client() -> httpx.AsyncClient:
    return httpx.AsyncClient(timeout=TIMEOUT, follow_redirects=True, headers=HEADERS)


async def _browser_offers(query: str, store: str) -> list[dict]:
    from store_service.browser_provider import search_via_browser
    return await asyncio.to_thread(search_via_browser, query, store)


async def search_prices(
    query: str,
    stores: Sequence[str] = DEFAULT_STORES,
    client: Optional[httpx.AsyncClient] = None,
) -> list[dict]:
    """Предложения по одному товару, отсортированные по цене."""
    active = [s for s in stores if s in PROVIDERS]
    cache_key = (_norm(query), tuple(active))
    cached = _cache.get(cache_key)
    if cached and time.time() - cached[0] < CACHE_TTL:
        return cached[1]

    if client is None:
        async with _new_client() as own_client:
            return await search_prices(query, active, own_client)

    results = await asyncio.gather(
        *(PROVIDERS[store](client, query) for store in active),
        return_exceptions=True,
    )

    offers: list[dict] = []
    for store, result in zip(active, results):
        if isinstance(result, Exception):
            print(f"[price_parser] {store}: {type(result).__name__}: {result}")
            store_offers: list[dict] = []
        else:
            store_offers = result

        if not store_offers and USE_BROWSER_FALLBACK and store in BROWSER_STORES:
            try:
                store_offers = await _browser_offers(query, store)
                print(f"[price_parser] {store}: браузер дал {len(store_offers)} предложений")
            except Exception as e:
                print(f"[price_parser] {store}: браузер не смог: {type(e).__name__}: {e}")

        offers.extend(store_offers)

    offers.sort(key=lambda offer: offer["price"])
    _cache[cache_key] = (time.time(), offers)
    return offers


async def get_best_price(
    query: str, stores: Sequence[str] = DEFAULT_STORES
) -> Optional[float]:
    offers = await search_prices(query, stores)
    return offers[0]["price"] if offers else None


async def get_prices(
    queries: Iterable[str], stores: Sequence[str] = DEFAULT_STORES
) -> dict[str, Optional[float]]:
    """Цены на список ингредиентов. None = товар не найден ни в одном магазине."""
    semaphore = asyncio.Semaphore(CONCURRENCY)

    async with _new_client() as client:
        async def one(query: str):
            async with semaphore:
                offers = await search_prices(query, stores, client)
                return query, (offers[0]["price"] if offers else None)

        pairs = await asyncio.gather(*(one(query) for query in queries))

    return dict(pairs)