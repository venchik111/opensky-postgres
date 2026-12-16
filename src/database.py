"""Сохранение снимка и запросы к PostgreSQL."""

from contextlib import closing
from pathlib import Path

import psycopg2
from psycopg2.extras import execute_values

SCHEMA = Path(__file__).with_name("schema.sql")
PLANES = """
    SELECT a.icao24, a.callsign, c.name, a.origin_country, a.longitude,
           a.latitude, a.altitude, a.speed, c.observed_at
    FROM aeroplanes AS a JOIN countries AS c ON c.code = a.country_code
"""


def save_snapshot(dsn, countries, flights, timestamp):
    """Создать таблицы и атомарно заменить содержимое текущим снимком."""
    with closing(psycopg2.connect(dsn)) as conn, conn, conn.cursor() as cur:
        cur.execute(SCHEMA.read_text(encoding="utf-8"))
        cur.execute("LOCK TABLE countries, aeroplanes IN EXCLUSIVE MODE")
        cur.execute("DELETE FROM aeroplanes")
        cur.execute("DELETE FROM countries")
        execute_values(
            cur,
            """
            INSERT INTO countries (code,name,west,south,east,north,observed_at)
            VALUES %s""",
            [(*country, timestamp) for country in countries],
            template="(%s,%s,%s,%s,%s,%s,to_timestamp(%s))",
        )
        execute_values(
            cur,
            """
            INSERT INTO aeroplanes
                (icao24,country_code,callsign,origin_country,longitude,latitude,altitude,speed)
            VALUES %s""",
            flights,
        )


class DBManager:
    """Чтение последнего сохранённого снимка через psycopg2."""

    def __init__(self, dsn=""):
        """Принять строку подключения или использовать переменные PG*."""
        self.dsn = dsn

    def _query(self, sql, params=()):
        """Выполнить параметризованный запрос и закрыть подключение."""
        with closing(psycopg2.connect(self.dsn)) as conn, conn, conn.cursor() as cur:
            cur.execute(sql, params)
            return cur.fetchall()

    def get_countries_and_aeroplanes_count(self):
        """Посчитать самолёты, включая страны без рейсов."""
        return self._query("""
            SELECT c.name, COUNT(a.icao24)
            FROM countries AS c LEFT JOIN aeroplanes AS a ON a.country_code = c.code
            GROUP BY c.code, c.name ORDER BY c.name
        """)

    def get_all_aeroplanes(self):
        """Вернуть все борта со страной полёта и временем снимка."""
        return self._query(PLANES + " ORDER BY a.icao24")

    def get_avg_speed(self):
        """Вернуть среднюю скорость в м/с или None при отсутствии измерений."""
        return self._query("SELECT AVG(speed) FROM aeroplanes")[0][0]

    def get_aeroplanes_with_higher_speed(self):
        """Найти борта со скоростью строго выше общей средней."""
        return self._query(
            PLANES
            + """
            WHERE a.speed > (SELECT AVG(speed) FROM aeroplanes)
            ORDER BY a.speed DESC, a.icao24
        """
        )

    def get_aeroplanes_with_keyword(self, keyword):
        """Найти буквальную подстроку в позывном без учёта регистра."""
        return self._query(
            PLANES
            + """
            WHERE strpos(upper(a.callsign), upper(%s)) > 0 ORDER BY a.icao24
        """,
            (keyword,),
        )
