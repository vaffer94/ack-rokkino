import sqlite3
from datetime import datetime, timedelta, timezone
from pathlib import Path

DB_PATH = Path(__file__).parent / "data" / "sensors.db"

PERIOD_DELTAS = {
    "today": timedelta(days=1),
    "week": timedelta(weeks=1),
    "month": timedelta(days=30),
}


def get_connection():
    conn = sqlite3.connect(DB_PATH)
    conn.row_factory = sqlite3.Row
    return conn


def init_db():
    DB_PATH.parent.mkdir(parents=True, exist_ok=True)
    conn = get_connection()
    conn.execute(
        """
        CREATE TABLE IF NOT EXISTS sensor_readings (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            timestamp TEXT NOT NULL,
            temperature REAL,
            humidity REAL,
            gas INTEGER,
            lux REAL,
            alarm_state INTEGER
        )
        """
    )
    conn.execute(
        """
        CREATE TABLE IF NOT EXISTS weather_readings (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            timestamp TEXT NOT NULL,
            temperature REAL,
            humidity REAL,
            description TEXT
        )
        """
    )
    conn.execute(
        """
        CREATE TABLE IF NOT EXISTS pollen_readings (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            timestamp TEXT NOT NULL,
            grass REAL,
            birch REAL,
            alder REAL,
            mugwort REAL,
            olive REAL,
            ragweed REAL
        )
        """
    )
    conn.execute(
        """
        CREATE TABLE IF NOT EXISTS greenhouse_readings (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            timestamp TEXT NOT NULL,
            temperature REAL,
            humidity REAL,
            battery REAL
        )
        """
    )
    conn.execute(
        """
        CREATE TABLE IF NOT EXISTS window_events (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            timestamp TEXT NOT NULL,
            event TEXT NOT NULL
        )
        """
    )
    conn.commit()
    conn.close()


def insert_sensor_reading(temperature, humidity, gas, lux, alarm_state, timestamp=None):
    timestamp = timestamp or datetime.now(timezone.utc).isoformat()
    conn = get_connection()
    conn.execute(
        """
        INSERT INTO sensor_readings (timestamp, temperature, humidity, gas, lux, alarm_state)
        VALUES (?, ?, ?, ?, ?, ?)
        """,
        (timestamp, temperature, humidity, gas, lux, alarm_state),
    )
    conn.commit()
    conn.close()


def insert_weather_reading(temperature, humidity, description, timestamp=None):
    timestamp = timestamp or datetime.now(timezone.utc).isoformat()
    conn = get_connection()
    conn.execute(
        """
        INSERT INTO weather_readings (timestamp, temperature, humidity, description)
        VALUES (?, ?, ?, ?)
        """,
        (timestamp, temperature, humidity, description),
    )
    conn.commit()
    conn.close()


def insert_greenhouse_reading(temperature, humidity, battery=None, timestamp=None):
    timestamp = timestamp or datetime.now(timezone.utc).isoformat()
    conn = get_connection()
    conn.execute(
        "INSERT INTO greenhouse_readings (timestamp, temperature, humidity, battery)"
        " VALUES (?, ?, ?, ?)",
        (timestamp, temperature, humidity, battery),
    )
    conn.commit()
    conn.close()


def insert_pollen_reading(grass, birch, alder, mugwort, olive, ragweed, timestamp=None):
    timestamp = timestamp or datetime.now(timezone.utc).isoformat()
    conn = get_connection()
    conn.execute(
        """
        INSERT INTO pollen_readings (timestamp, grass, birch, alder, mugwort, olive, ragweed)
        VALUES (?, ?, ?, ?, ?, ?, ?)
        """,
        (timestamp, grass, birch, alder, mugwort, olive, ragweed),
    )
    conn.commit()
    conn.close()


def get_daily_pollen(days=15):
    """Media giornaliera per specie negli ultimi `days` giorni.

    La media nelle 24 ore è lo standard dei bollettini pollinici: le soglie di
    rischio (bassa/media/alta) sono calibrate su di essa. Giorni in ora locale.
    """
    since = (datetime.now(timezone.utc) - timedelta(days=days)).isoformat()
    conn = get_connection()
    rows = conn.execute(
        """
        SELECT date(timestamp, 'localtime') AS day,
               AVG(grass) AS grass, AVG(birch) AS birch, AVG(alder) AS alder,
               AVG(mugwort) AS mugwort, AVG(olive) AS olive, AVG(ragweed) AS ragweed
        FROM pollen_readings
        WHERE timestamp >= ?
        GROUP BY day
        ORDER BY day ASC
        """,
        (since,),
    ).fetchall()
    conn.close()
    return [dict(row) for row in rows]


def insert_window_event(event, timestamp=None):
    timestamp = timestamp or datetime.now(timezone.utc).isoformat()
    conn = get_connection()
    conn.execute(
        "INSERT INTO window_events (timestamp, event) VALUES (?, ?)",
        (timestamp, event),
    )
    conn.commit()
    conn.close()


def get_last_window_event():
    """Ultimo evento finestra come dict, o None se non ce ne sono ancora."""
    conn = get_connection()
    row = conn.execute(
        "SELECT * FROM window_events ORDER BY timestamp DESC LIMIT 1"
    ).fetchone()
    conn.close()
    return dict(row) if row else None


def get_latest_readings(table, limit=15):
    """Ultime `limit` letture, più recente per prima."""
    if table not in ("sensor_readings", "weather_readings", "greenhouse_readings"):
        raise ValueError(f"Tabella sconosciuta: {table}")
    conn = get_connection()
    rows = conn.execute(
        f"SELECT * FROM {table} ORDER BY timestamp DESC LIMIT ?",
        (limit,),
    ).fetchall()
    conn.close()
    return [dict(row) for row in rows]


def get_readings(table, period="today"):
    if table not in ("sensor_readings", "weather_readings", "pollen_readings", "greenhouse_readings"):
        raise ValueError(f"Tabella sconosciuta: {table}")
    if period not in PERIOD_DELTAS:
        raise ValueError(f"Periodo sconosciuto: {period}")

    since = (datetime.now(timezone.utc) - PERIOD_DELTAS[period]).isoformat()
    conn = get_connection()
    rows = conn.execute(
        f"SELECT * FROM {table} WHERE timestamp >= ? ORDER BY timestamp ASC",
        (since,),
    ).fetchall()
    conn.close()
    return [dict(row) for row in rows]
