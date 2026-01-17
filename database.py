"""
SQLite database module for caching weather data.

Stores location information and daily weather records to avoid
re-fetching data from the API.
"""

import sqlite3
from datetime import datetime
from pathlib import Path
from typing import Optional

import pandas as pd

DATABASE_PATH = Path(__file__).parent / "data" / "weather.db"


def get_connection() -> sqlite3.Connection:
    """Get a database connection, creating the database if needed."""
    DATABASE_PATH.parent.mkdir(parents=True, exist_ok=True)
    conn = sqlite3.connect(DATABASE_PATH)
    conn.row_factory = sqlite3.Row
    return conn


def init_db():
    """Initialize the database schema."""
    conn = get_connection()
    cursor = conn.cursor()

    cursor.execute("""
        CREATE TABLE IF NOT EXISTS locations (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            name TEXT NOT NULL,
            latitude REAL NOT NULL,
            longitude REAL NOT NULL,
            created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
            UNIQUE(latitude, longitude)
        )
    """)

    cursor.execute("""
        CREATE TABLE IF NOT EXISTS daily_weather (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            location_id INTEGER NOT NULL,
            date DATE NOT NULL,
            temp_max REAL,
            temp_min REAL,
            temp_mean REAL,
            precipitation REAL,
            wind_speed_max REAL,
            FOREIGN KEY (location_id) REFERENCES locations(id),
            UNIQUE(location_id, date)
        )
    """)

    cursor.execute("""
        CREATE INDEX IF NOT EXISTS idx_daily_weather_location_date
        ON daily_weather(location_id, date)
    """)

    conn.commit()
    conn.close()


def get_or_create_location(name: str, latitude: float, longitude: float) -> int:
    """
    Get existing location ID or create a new one.

    Returns:
        Location ID
    """
    conn = get_connection()
    cursor = conn.cursor()

    # Try to find existing location (within small tolerance for float comparison)
    cursor.execute(
        """
        SELECT id FROM locations
        WHERE ABS(latitude - ?) < 0.001 AND ABS(longitude - ?) < 0.001
        """,
        (latitude, longitude),
    )
    row = cursor.fetchone()

    if row:
        location_id = row["id"]
    else:
        cursor.execute(
            "INSERT INTO locations (name, latitude, longitude) VALUES (?, ?, ?)",
            (name, latitude, longitude),
        )
        location_id = cursor.lastrowid
        conn.commit()

    conn.close()
    return location_id


def get_all_locations() -> list[dict]:
    """Get all cached locations."""
    conn = get_connection()
    cursor = conn.cursor()

    cursor.execute("""
        SELECT l.id, l.name, l.latitude, l.longitude, l.created_at,
               MIN(d.date) as data_start,
               MAX(d.date) as data_end,
               COUNT(d.id) as record_count
        FROM locations l
        LEFT JOIN daily_weather d ON l.id = d.location_id
        GROUP BY l.id
        ORDER BY l.created_at DESC
    """)

    locations = [dict(row) for row in cursor.fetchall()]
    conn.close()
    return locations


def get_location(location_id: int) -> Optional[dict]:
    """Get a specific location by ID."""
    conn = get_connection()
    cursor = conn.cursor()

    cursor.execute(
        """
        SELECT l.id, l.name, l.latitude, l.longitude, l.created_at,
               MIN(d.date) as data_start,
               MAX(d.date) as data_end,
               COUNT(d.id) as record_count
        FROM locations l
        LEFT JOIN daily_weather d ON l.id = d.location_id
        WHERE l.id = ?
        GROUP BY l.id
        """,
        (location_id,),
    )

    row = cursor.fetchone()
    conn.close()
    return dict(row) if row else None


def save_daily_weather(location_id: int, df: pd.DataFrame):
    """
    Save daily weather data to the database.

    Args:
        location_id: The location ID
        df: DataFrame with date index and weather columns
            Expected columns: temperature_2m_max, temperature_2m_min,
            temperature_2m_mean, precipitation_sum, wind_speed_10m_max
    """
    conn = get_connection()
    cursor = conn.cursor()

    # Column mapping from API names to our schema
    column_map = {
        "temperature_2m_max": "temp_max",
        "temperature_2m_min": "temp_min",
        "temperature_2m_mean": "temp_mean",
        "precipitation_sum": "precipitation",
        "wind_speed_10m_max": "wind_speed_max",
    }

    for date, row in df.iterrows():
        date_str = date.strftime("%Y-%m-%d")
        cursor.execute(
            """
            INSERT OR REPLACE INTO daily_weather
            (location_id, date, temp_max, temp_min, temp_mean, precipitation, wind_speed_max)
            VALUES (?, ?, ?, ?, ?, ?, ?)
            """,
            (
                location_id,
                date_str,
                row.get("temperature_2m_max"),
                row.get("temperature_2m_min"),
                row.get("temperature_2m_mean"),
                row.get("precipitation_sum"),
                row.get("wind_speed_10m_max"),
            ),
        )

    conn.commit()
    conn.close()


def get_daily_weather(
    location_id: int,
    start_date: Optional[str] = None,
    end_date: Optional[str] = None,
) -> pd.DataFrame:
    """
    Retrieve daily weather data from the database.

    Args:
        location_id: The location ID
        start_date: Optional start date filter (YYYY-MM-DD)
        end_date: Optional end date filter (YYYY-MM-DD)

    Returns:
        DataFrame with date index and weather columns
    """
    conn = get_connection()

    query = "SELECT * FROM daily_weather WHERE location_id = ?"
    params = [location_id]

    if start_date:
        query += " AND date >= ?"
        params.append(start_date)
    if end_date:
        query += " AND date <= ?"
        params.append(end_date)

    query += " ORDER BY date"

    df = pd.read_sql_query(query, conn, params=params, parse_dates=["date"])
    conn.close()

    if not df.empty:
        df.set_index("date", inplace=True)

    return df


def get_cached_date_range(location_id: int) -> tuple[Optional[str], Optional[str]]:
    """
    Get the date range of cached data for a location.

    Returns:
        Tuple of (start_date, end_date) or (None, None) if no data
    """
    conn = get_connection()
    cursor = conn.cursor()

    cursor.execute(
        "SELECT MIN(date) as start, MAX(date) as end FROM daily_weather WHERE location_id = ?",
        (location_id,),
    )
    row = cursor.fetchone()
    conn.close()

    if row and row["start"]:
        return row["start"], row["end"]
    return None, None


def delete_location(location_id: int):
    """Delete a location and all its weather data."""
    conn = get_connection()
    cursor = conn.cursor()

    cursor.execute("DELETE FROM daily_weather WHERE location_id = ?", (location_id,))
    cursor.execute("DELETE FROM locations WHERE id = ?", (location_id,))

    conn.commit()
    conn.close()


def export_to_csv(location_id: int, filepath: str):
    """Export location's weather data to CSV."""
    df = get_daily_weather(location_id)
    location = get_location(location_id)

    if not df.empty and location:
        df.to_csv(filepath)
        return True
    return False


# Initialize database on module import
init_db()
