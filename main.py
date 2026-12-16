"""Консольный запуск обновления и отчётов."""

import argparse
import os

import psycopg2
import requests
from shapely.errors import ShapelyError

from src.api import COUNTRIES, load_countries, load_states
from src.database import DBManager, save_snapshot
from src.flights import select_flights


def refresh(dsn):
    """Сначала собрать данные обоих сервисов, затем обновить БД."""
    borders = load_countries()
    timestamp, states = load_states(borders)
    flights = select_flights(states, borders)
    countries = [
        (code, COUNTRIES[code], *border.bounds) for code, border in borders.items()
    ]
    save_snapshot(dsn, countries, flights, timestamp)
    print(f"Загружено стран: {len(countries)}, самолётов: {len(flights)}.")
    print("Границы © OpenStreetMap contributors. Данные полётов — The OpenSky Network.")


def report(db, command, keyword):
    """Вывести выбранный отчёт с подписями и единицами измерения."""
    if command == "average":
        speed = db.get_avg_speed()
        print(
            "Нет данных о скорости"
            if speed is None
            else f"Средняя скорость: {speed:.2f} м/с"
        )
        return
    if command == "counts":
        print("Страна | Самолётов")
        rows = db.get_countries_and_aeroplanes_count()
    else:
        print(
            "ICAO24 | Позывной | Над страной | Регистрация | Долгота | Широта | Высота, м | Скорость, м/с | Снимок"
        )
        if command == "all":
            rows = db.get_all_aeroplanes()
        elif command == "faster":
            rows = db.get_aeroplanes_with_higher_speed()
        else:
            rows = db.get_aeroplanes_with_keyword(keyword)
    for row in rows:
        print(" | ".join("—" if field is None else str(field) for field in row))
    if not rows:
        print("Ничего не найдено")


def main():
    """Разобрать параметры запуска и обработать ошибки сети и базы."""
    parser = argparse.ArgumentParser(description="Самолёты над Европой")
    parser.add_argument(
        "command",
        choices=["refresh", "counts", "all", "average", "faster", "search"],
        nargs="?",
        default="refresh",
    )
    parser.add_argument("keyword", nargs="?")
    args = parser.parse_args()
    if args.command == "search" and not (args.keyword or "").strip():
        parser.error("Укажите часть позывного, например search ACA")
    if args.keyword is not None and args.command != "search":
        parser.error("Позывной нужен только для search")
    dsn = os.getenv("DATABASE_URL", "")
    try:
        if args.command == "refresh":
            refresh(dsn)
            args.command = "counts"
        report(DBManager(dsn), args.command, args.keyword)
    except psycopg2.errors.UndefinedTable:
        parser.exit(1, "Сначала выполните python main.py refresh\n")
    except (
        psycopg2.Error,
        requests.RequestException,
        ValueError,
        OSError,
        ShapelyError,
    ) as error:
        parser.exit(1, f"Ошибка: {error}\n")


if __name__ == "__main__":
    main()
