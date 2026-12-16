"""Проверка состояний OpenSky и определение страны полёта."""

import re
from math import isfinite

from shapely import contains_xy


def number(value):
    """Проверить числовое поле, исключая логические значения и NaN."""
    return type(value) in (float, int) and isfinite(value)


def select_flights(states, borders):
    """Отобрать по одной записи на ICAO24 только для бортов в воздухе."""
    flights = {}
    for row in states:
        if not isinstance(row, list) or len(row) < 10 or row[8] is not False:
            continue
        address, call, origin = row[:3]
        lon, lat, alt, _, speed = row[5:10]
        if not isinstance(address, str) or not re.fullmatch("[0-9a-fA-F]{6}", address):
            continue
        if not number(lon) or not number(lat):
            continue
        for code, border in borders.items():
            if contains_xy(border, lon, lat):
                flights[address.lower()] = (
                    address.lower(),
                    code,
                    call.strip() or None if isinstance(call, str) else None,
                    origin if isinstance(origin, str) else None,
                    lon,
                    lat,
                    alt if number(alt) else None,
                    speed if number(speed) and speed >= 0 else None,
                )
                break
    return list(flights.values())
