# Самолёты над Европой

Курсовой проект 3 по Python и PostgreSQL. Программа получает границы десяти стран из Nominatim, запрашивает один снимок OpenSky и сохраняет в PostgreSQL самолёты в воздухе. Из базы можно получить пять отчётов без повторного обращения к API.

## Запуск

Проверено на Python 3.12 и PostgreSQL 16. Нужен запущенный сервер PostgreSQL. Создайте **отдельную пустую базу** для проекта. При каждом обновлении программа заменяет содержимое таблиц `countries` и `aeroplanes` в текущей схеме. История полётов не хранится.

Пример для Linux и macOS, если локальная роль PostgreSQL совпадает с именем пользователя и может создавать базы данных.

```bash
git clone https://github.com/venchik111/opensky-postgres.git
cd opensky-postgres
python3 -m venv .venv
source .venv/bin/activate
python -m pip install -r requirements.txt
createdb opensky
export PGDATABASE=opensky
python main.py refresh
```

Для подключения к существующей базе можно задать `PGHOST`, `PGPORT`, `PGUSER`, `PGDATABASE` и использовать файл паролей PostgreSQL. Также поддерживается `DATABASE_URL`, например `postgresql://ivan@localhost:5432/opensky`. Пользователю базы нужны права на создание таблиц в рабочей схеме. В PyCharm выберите интерпретатор из .venv и укажите переменные в конфигурации запуска. Программа читает переменные окружения напрямую.

При первом запуске запросы к Nominatim идут последовательно с паузой 1,1 секунды. Границы сохраняются в `.cache/`. Для повторного получения границ удалите соответствующий JSON из кэша. Для OpenSky можно задать действующий токен доступа в `OPENSKY_TOKEN`. Без него запрос анонимный. При ошибке 429 дождитесь восстановления лимита. Для чтения сохранённых отчётов сеть не нужна.

## Команды

| Команда | Метод DBManager | Результат |
| --- | --- | --- |
| `python main.py counts` | `get_countries_and_aeroplanes_count()` | Число бортов по каждой стране, включая нули |
| `python main.py all` | `get_all_aeroplanes()` | Все борта с координатами, временем снимка и странами полёта и регистрации |
| `python main.py average` | `get_avg_speed()` | Средняя путевая скорость в м/с по известным значениям |
| `python main.py faster` | `get_aeroplanes_with_higher_speed()` | Самолёты со скоростью строго выше средней |
| `python main.py search ACA` | `get_aeroplanes_with_keyword("ACA")` | Поиск подстроки в позывном без учёта регистра |

Запуск без аргументов равнозначен `refresh`. Он обновляет снимок и выводит количество самолётов по странам. Если позывной, барометрическая высота в метрах или скорость неизвестны, в отчёте выводится прочерк. Результаты зависят от времени и покрытия OpenSky.

## Как устроен проект

- [src/api.py](src/api.py) получает границы Австрии, Швейцарии, Чехии, Словакии, Венгрии, Словении, Хорватии, Польши, Германии и Бельгии. Для OpenSky используется общий охватывающий прямоугольник.
- [src/flights.py](src/flights.py) исключает наземные борта и записи без координат. Shapely проверяет попадание в упрощённый полигон страны. Вблизи границ возможна погрешность. Страна регистрации из OpenSky хранится отдельно.
- [src/schema.sql](src/schema.sql) описывает связь один ко многим. В countries хранятся код, название, границы прямоугольника и время снимка. В aeroplanes ключом служит ICAO24, внешний ключ country_code ссылается на countries.code.
- [src/database.py](src/database.py) записывает обе таблицы в одной транзакции через psycopg2. При ошибке записи предыдущий снимок сохраняется. Корректный пустой ответ оставляет все страны с нулевыми счётчиками.
- [main.py](main.py) связывает загрузку и консольные отчёты.

## Проверка

```bash
python -m pip install -r requirements-dev.txt
createdb opensky_test
export TEST_DATABASE_URL=postgresql:///opensky_test
python -m pytest -q --cov=src
ruff check .
ruff format --check .
```

Для интеграционных тестов нужны права на создание схем. Каждый тест создаёт изолированную схему и удаляет её после проверки. Без TEST_DATABASE_URL два теста PostgreSQL пропускаются. Сетевые вызовы в тестах заменены локальными ответами.

## Источники

Границы © [участники OpenStreetMap](https://www.openstreetmap.org/copyright), ODbL. Используется [Nominatim Search](https://nominatim.org/release-docs/latest/api/Search/) с учётом [правил сервиса](https://operations.osmfoundation.org/policies/nominatim/). Данные о полётах предоставляет [The OpenSky Network](https://openskynetwork.github.io/opensky-api/rest.html).
