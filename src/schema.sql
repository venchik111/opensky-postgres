CREATE TABLE IF NOT EXISTS countries (
    code CHAR(2) PRIMARY KEY,
    name TEXT UNIQUE NOT NULL,
    west DOUBLE PRECISION NOT NULL,
    south DOUBLE PRECISION NOT NULL,
    east DOUBLE PRECISION NOT NULL,
    north DOUBLE PRECISION NOT NULL,
    observed_at TIMESTAMPTZ NOT NULL,
    CHECK (-180 <= west AND west < east AND east <= 180),
    CHECK (-90 <= south AND south < north AND north <= 90)
);

CREATE TABLE IF NOT EXISTS aeroplanes (
    icao24 CHAR(6) PRIMARY KEY,
    country_code CHAR(2) NOT NULL REFERENCES countries(code),
    callsign TEXT,
    origin_country TEXT,
    longitude DOUBLE PRECISION NOT NULL CHECK (longitude BETWEEN -180 AND 180),
    latitude DOUBLE PRECISION NOT NULL CHECK (latitude BETWEEN -90 AND 90),
    altitude DOUBLE PRECISION,
    speed DOUBLE PRECISION CHECK (speed >= 0)
);
