"""Проверки на PostgreSQL в отдельной временной схеме."""

import os
from contextlib import closing
from uuid import uuid4

import psycopg2
import pytest
from psycopg2.extensions import make_dsn

from src.database import DBManager, save_snapshot

COUNTRIES = [("at", "Austria", 9, 46, 17, 49), ("de", "Germany", 5, 47, 15, 55)]
FLIGHTS = [
    ("abc001", "at", "ACA15", "Canada", 12, 47, 1000, 100),
    ("abc002", "at", "Xaca", "Canada", 13, 47, 2000, 200),
    ("abc003", "at", None, "Germany", 14, 47, 3000, 300),
    ("abc004", "at", "A%_", "Germany", 15, 47, None, None),
]


@pytest.fixture
def database():
    """Ограничить все запросы теста новой схемой и удалить её в конце."""
    dsn = os.getenv("TEST_DATABASE_URL")
    if not dsn:
        pytest.skip("Для интеграционных тестов задайте TEST_DATABASE_URL")
    schema = "test_" + uuid4().hex
    with closing(psycopg2.connect(dsn)) as conn:
        conn.autocommit = True
        with conn.cursor() as cur:
            cur.execute(f"CREATE SCHEMA {schema}")
            try:
                yield DBManager(make_dsn(dsn, options=f"-c search_path={schema}"))
            finally:
                cur.execute(f"DROP SCHEMA {schema} CASCADE")


def test_reports(database):
    """Проверить нулевой счётчик, NULL, строгое сравнение и поиск."""
    save_snapshot(database.dsn, COUNTRIES, FLIGHTS, 1700000000)
    assert database.get_countries_and_aeroplanes_count() == [
        ("Austria", 4),
        ("Germany", 0),
    ]
    rows = database.get_all_aeroplanes()
    assert len(rows) == 4
    assert rows[0][:-1] == ("abc001", "ACA15", "Austria", "Canada", 12, 47, 1000, 100)
    assert rows[0][-1].timestamp() == 1700000000
    assert database.get_avg_speed() == 200
    assert database.get_aeroplanes_with_higher_speed() == [rows[2]]
    assert database.get_aeroplanes_with_keyword("AcA") == rows[:2]
    assert database.get_aeroplanes_with_keyword("%_") == [rows[3]]
    assert database.get_aeroplanes_with_keyword("' OR TRUE --") == []


def test_replace_and_rollback(database):
    """Ошибка внешнего ключа сохраняет старый снимок, пустой снимок допустим."""
    save_snapshot(database.dsn, COUNTRIES, FLIGHTS, 1)
    with pytest.raises(psycopg2.errors.ForeignKeyViolation):
        save_snapshot(database.dsn, COUNTRIES[1:], FLIGHTS, 2)
    assert len(database.get_all_aeroplanes()) == 4
    save_snapshot(database.dsn, COUNTRIES, [], 3)
    assert database.get_all_aeroplanes() == []
    assert database.get_avg_speed() is None
    assert database.get_aeroplanes_with_higher_speed() == []
    assert database.get_countries_and_aeroplanes_count() == [
        ("Austria", 0),
        ("Germany", 0),
    ]
