"""Загрузка границ стран и одного общего снимка рейсов."""

import json
import os
from pathlib import Path
from time import sleep

import requests
from shapely import prepare
from shapely.geometry import shape

COUNTRIES = {
    "at": "Austria",
    "ch": "Switzerland",
    "cz": "Czechia",
    "sk": "Slovakia",
    "hu": "Hungary",
    "si": "Slovenia",
    "hr": "Croatia",
    "pl": "Poland",
    "de": "Germany",
    "be": "Belgium",
}
CACHE = Path(__file__).resolve().parents[1] / ".cache"
AGENT = "opensky-postgres/1.0 (https://github.com/venchik111/opensky-postgres)"


def fetch(url, params, token=None):
    """Выполнить GET с ограничением времени и проверить статус."""
    headers = {"User-Agent": AGENT}
    if token:
        headers["Authorization"] = f"Bearer {token}"
    response = requests.get(url, params=params, headers=headers, timeout=30)
    response.raise_for_status()
    return response.json()


def load_countries(cache=CACHE):
    """Получить полигоны Nominatim и сохранить их для следующих запусков."""
    cache.mkdir(parents=True, exist_ok=True)
    borders = {}
    for code, name in COUNTRIES.items():
        path = cache / f"{code}.json"
        if path.exists():
            geometry = json.loads(path.read_text(encoding="utf-8"))
        else:
            sleep(1.1)
            data = fetch(
                "https://nominatim.openstreetmap.org/search",
                {
                    "country": name,
                    "countrycodes": code,
                    "format": "jsonv2",
                    "polygon_geojson": 1,
                    "polygon_threshold": 0.001,
                    "limit": 1,
                },
            )
            if not data or not isinstance(data, list) or not isinstance(data[0], dict):
                raise ValueError(f"Страна не найдена: {name}")
            geometry = data[0].get("geojson")
        if not isinstance(geometry, dict) or geometry.get("type") not in (
            "Polygon",
            "MultiPolygon",
        ):
            raise ValueError(f"Нет границы для {name}")
        border = shape(geometry)
        if border.is_empty or not border.is_valid:
            raise ValueError(f"Повреждена граница для {name}")
        if not path.exists():
            path.write_text(json.dumps(geometry), encoding="utf-8")
        prepare(border)
        borders[code] = border
    return borders


def load_states(borders):
    """Запросить текущие состояния OpenSky в общем прямоугольнике стран."""
    west, south, east, north = zip(*(border.bounds for border in borders.values()))
    data = fetch(
        "https://opensky-network.org/api/states/all",
        {
            "lamin": min(south),
            "lamax": max(north),
            "lomin": min(west),
            "lomax": max(east),
        },
        os.getenv("OPENSKY_TOKEN"),
    )
    if (
        not isinstance(data, dict)
        or not isinstance(data.get("time"), int)
        or "states" not in data
    ):
        raise ValueError("Неверный ответ OpenSky")
    if data["states"] is not None and not isinstance(data["states"], list):
        raise ValueError("Неверный список состояний")
    return data["time"], data["states"] or []
