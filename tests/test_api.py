"""Автономные проверки без запросов к внешним сервисам."""

from unittest.mock import Mock

import pytest
from shapely.geometry import Polygon, mapping

from src import api
from src.flights import select_flights

BORDER = Polygon([(0, 0), (4, 0), (0, 4)])
BORDERS = {"at": BORDER}


def test_filter():
    """Проверить отсев наземных бортов и точек вне полигона внутри его рамки."""
    row = ["abc123", " ACA1 ", "Canada", 0, 0, 1, 1, None, False, 120]
    states = [
        row,
        row,
        ["bad"],
        None,
        row[:5] + [3, 3, 200, False, 130],
        ["abc124", *row[1:8], True, 0],
        ["abc125", *row[1:5], None, 1, 100, False, 20],
    ]
    assert select_flights(states, BORDERS) == [
        ("abc123", "at", "ACA1", "Canada", 1, 1, None, 120)
    ]
    assert select_flights([row[:9] + [float("nan")]], BORDERS)[0][-1] is None


def test_cache(monkeypatch, tmp_path):
    """Повторное чтение границ не расходует запросы."""
    monkeypatch.setattr(api, "COUNTRIES", {"at": "Austria"})
    monkeypatch.setattr(api, "sleep", Mock())
    fetch = Mock(return_value=[{"geojson": mapping(BORDER)}])
    monkeypatch.setattr(api, "fetch", fetch)
    assert api.load_countries(tmp_path) == api.load_countries(tmp_path) == BORDERS
    fetch.assert_called_once()


@pytest.mark.parametrize("data", [None, {}, {"time": 2, "states": "error"}])
def test_bad_response(monkeypatch, data):
    """Неверный формат ответа не считается пустым снимком."""
    monkeypatch.setattr(api, "fetch", Mock(return_value=data))
    with pytest.raises(ValueError):
        api.load_states(BORDERS)


def test_empty(monkeypatch):
    """Проверить заголовок, параметры и отсутствие рейсов."""
    get = Mock()
    get.return_value.json.return_value = {"time": 42, "states": None}
    monkeypatch.setattr(api.requests, "get", get)
    monkeypatch.setenv("OPENSKY_TOKEN", "example")
    assert api.load_states(BORDERS) == (42, [])
    assert get.call_args.kwargs["headers"]["Authorization"] == "Bearer example"
    assert get.call_args.kwargs["params"] == {
        "lamin": 0,
        "lamax": 4,
        "lomin": 0,
        "lomax": 4,
    }
    get.return_value.raise_for_status.assert_called_once()
