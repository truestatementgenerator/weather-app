"""
Open-Meteo Historical Weather API Client

Fetches historical weather data for any location and date range.
API docs: https://open-meteo.com/en/docs/historical-weather-api
"""

import requests
import pandas as pd
from datetime import datetime
from typing import Optional

BASE_URL = "https://archive-api.open-meteo.com/v1/archive"

# Available daily variables from Open-Meteo Historical API
DAILY_VARIABLES = [
    "temperature_2m_max",
    "temperature_2m_min",
    "temperature_2m_mean",
    "precipitation_sum",
    "rain_sum",
    "snowfall_sum",
    "wind_speed_10m_max",
    "wind_gusts_10m_max",
    "wind_direction_10m_dominant",
    "shortwave_radiation_sum",
    "et0_fao_evapotranspiration",
]

# Available hourly variables
HOURLY_VARIABLES = [
    "temperature_2m",
    "relative_humidity_2m",
    "precipitation",
    "rain",
    "snowfall",
    "wind_speed_10m",
    "wind_direction_10m",
    "pressure_msl",
    "cloud_cover",
]

# Pre-defined US cities with coordinates (name, state, latitude, longitude)
US_CITIES = [
    ("Albuquerque", "NM", 35.0844, -106.6504),
    ("Anchorage", "AK", 61.2181, -149.9003),
    ("Atlanta", "GA", 33.7490, -84.3880),
    ("Austin", "TX", 30.2672, -97.7431),
    ("Baltimore", "MD", 39.2904, -76.6122),
    ("Boise", "ID", 43.6150, -116.2023),
    ("Boston", "MA", 42.3601, -71.0589),
    ("Charlotte", "NC", 35.2271, -80.8431),
    ("Chicago", "IL", 41.8781, -87.6298),
    ("Cincinnati", "OH", 39.1031, -84.5120),
    ("Cleveland", "OH", 41.4993, -81.6944),
    ("Columbus", "OH", 39.9612, -82.9988),
    ("Dallas", "TX", 32.7767, -96.7970),
    ("Denver", "CO", 39.7392, -104.9903),
    ("Detroit", "MI", 42.3314, -83.0458),
    ("El Paso", "TX", 31.7619, -106.4850),
    ("Fort Worth", "TX", 32.7555, -97.3308),
    ("Fresno", "CA", 36.7378, -119.7871),
    ("Honolulu", "HI", 21.3069, -157.8583),
    ("Houston", "TX", 29.7604, -95.3698),
    ("Indianapolis", "IN", 39.7684, -86.1581),
    ("Jacksonville", "FL", 30.3322, -81.6557),
    ("Kansas City", "MO", 39.0997, -94.5786),
    ("Las Vegas", "NV", 36.1699, -115.1398),
    ("Los Angeles", "CA", 34.0522, -118.2437),
    ("Louisville", "KY", 38.2527, -85.7585),
    ("Memphis", "TN", 35.1495, -90.0490),
    ("Miami", "FL", 25.7617, -80.1918),
    ("Milwaukee", "WI", 43.0389, -87.9065),
    ("Minneapolis", "MN", 44.9778, -93.2650),
    ("Nashville", "TN", 36.1627, -86.7816),
    ("New Orleans", "LA", 29.9511, -90.0715),
    ("New York City", "NY", 40.7128, -74.0060),
    ("Oakland", "CA", 37.8044, -122.2712),
    ("Oklahoma City", "OK", 35.4676, -97.5164),
    ("Omaha", "NE", 41.2565, -95.9345),
    ("Orlando", "FL", 28.5383, -81.3792),
    ("Philadelphia", "PA", 39.9526, -75.1652),
    ("Phoenix", "AZ", 33.4484, -112.0740),
    ("Pittsburgh", "PA", 40.4406, -79.9959),
    ("Portland", "OR", 45.5152, -122.6784),
    ("Raleigh", "NC", 35.7796, -78.6382),
    ("Sacramento", "CA", 38.5816, -121.4944),
    ("Salt Lake City", "UT", 40.7608, -111.8910),
    ("San Antonio", "TX", 29.4241, -98.4936),
    ("San Diego", "CA", 32.7157, -117.1611),
    ("San Francisco", "CA", 37.7749, -122.4194),
    ("San Jose", "CA", 37.3382, -121.8863),
    ("Seattle", "WA", 47.6062, -122.3321),
    ("St. Louis", "MO", 38.6270, -90.1994),
    ("Tampa", "FL", 27.9506, -82.4572),
    ("Tucson", "AZ", 32.2226, -110.9747),
    ("Virginia Beach", "VA", 36.8529, -75.9780),
    ("Washington", "DC", 38.9072, -77.0369),
]


def get_city_by_index(index: int) -> tuple[str, float, float]:
    """Get city name and coordinates by index."""
    if 0 <= index < len(US_CITIES):
        name, state, lat, lon = US_CITIES[index]
        return f"{name}, {state}", lat, lon
    raise ValueError(f"Invalid city index: {index}")


def fetch_historical_daily(
    latitude: float,
    longitude: float,
    start_date: str,
    end_date: str,
    variables: Optional[list] = None,
    temperature_unit: str = "fahrenheit",
    timezone: str = "auto",
) -> pd.DataFrame:
    """
    Fetch daily historical weather data.

    Args:
        latitude: Location latitude
        longitude: Location longitude
        start_date: Start date in YYYY-MM-DD format
        end_date: End date in YYYY-MM-DD format
        variables: List of variables to fetch (defaults to common ones)
        temperature_unit: 'celsius' or 'fahrenheit'
        timezone: Timezone string or 'auto'

    Returns:
        DataFrame with date index and weather variables as columns
    """
    if variables is None:
        variables = [
            "temperature_2m_max",
            "temperature_2m_min",
            "temperature_2m_mean",
            "precipitation_sum",
            "wind_speed_10m_max",
        ]

    params = {
        "latitude": latitude,
        "longitude": longitude,
        "start_date": start_date,
        "end_date": end_date,
        "daily": ",".join(variables),
        "temperature_unit": temperature_unit,
        "timezone": timezone,
    }

    response = requests.get(BASE_URL, params=params, timeout=30)
    response.raise_for_status()
    data = response.json()

    if "daily" not in data:
        raise ValueError(f"No daily data returned: {data}")

    daily = data["daily"]
    df = pd.DataFrame(daily)
    df["time"] = pd.to_datetime(df["time"])
    df.set_index("time", inplace=True)
    df.index.name = "date"

    return df


def fetch_historical_hourly(
    latitude: float,
    longitude: float,
    start_date: str,
    end_date: str,
    variables: Optional[list] = None,
    temperature_unit: str = "fahrenheit",
    timezone: str = "auto",
) -> pd.DataFrame:
    """
    Fetch hourly historical weather data.

    Args:
        latitude: Location latitude
        longitude: Location longitude
        start_date: Start date in YYYY-MM-DD format
        end_date: End date in YYYY-MM-DD format
        variables: List of hourly variables to fetch
        temperature_unit: 'celsius' or 'fahrenheit'
        timezone: Timezone string or 'auto'

    Returns:
        DataFrame with datetime index and weather variables as columns
    """
    if variables is None:
        variables = [
            "temperature_2m",
            "relative_humidity_2m",
            "precipitation",
            "wind_speed_10m",
        ]

    params = {
        "latitude": latitude,
        "longitude": longitude,
        "start_date": start_date,
        "end_date": end_date,
        "hourly": ",".join(variables),
        "temperature_unit": temperature_unit,
        "timezone": timezone,
    }

    response = requests.get(BASE_URL, params=params, timeout=60)
    response.raise_for_status()
    data = response.json()

    if "hourly" not in data:
        raise ValueError(f"No hourly data returned: {data}")

    hourly = data["hourly"]
    df = pd.DataFrame(hourly)
    df["time"] = pd.to_datetime(df["time"])
    df.set_index("time", inplace=True)

    return df


def geocode_location(name: str) -> tuple[float, float, str]:
    """
    Convert a location name to coordinates using Open-Meteo Geocoding API.

    Args:
        name: Location name (e.g., "San Francisco" or "London, UK")

    Returns:
        Tuple of (latitude, longitude, formatted_name)
    """
    url = "https://geocoding-api.open-meteo.com/v1/search"
    params = {"name": name, "count": 1, "format": "json"}

    response = requests.get(url, params=params, timeout=10)
    response.raise_for_status()
    data = response.json()

    if "results" not in data or len(data["results"]) == 0:
        raise ValueError(f"Location not found: {name}")

    result = data["results"][0]
    formatted_name = f"{result['name']}, {result.get('admin1', '')}, {result['country']}"

    return result["latitude"], result["longitude"], formatted_name.strip(", ")


def search_locations(query: str, count: int = 8) -> list[dict]:
    """
    Search for locations and return multiple results for user selection.

    Args:
        query: Search string
        count: Number of results to return (max 100)

    Returns:
        List of location dicts with name, lat, lon, country, admin1 (state/region)
    """
    url = "https://geocoding-api.open-meteo.com/v1/search"
    params = {"name": query, "count": count, "format": "json"}

    response = requests.get(url, params=params, timeout=10)
    response.raise_for_status()
    data = response.json()

    if "results" not in data:
        return []

    results = []
    for r in data["results"]:
        admin1 = r.get("admin1", "")
        country = r.get("country", "")

        # Format display name
        if admin1 and country:
            display = f"{r['name']}, {admin1}, {country}"
        elif country:
            display = f"{r['name']}, {country}"
        else:
            display = r['name']

        results.append({
            "name": r["name"],
            "display": display,
            "latitude": r["latitude"],
            "longitude": r["longitude"],
            "country": country,
            "admin1": admin1,
            "population": r.get("population", 0),
        })

    return results


if __name__ == "__main__":
    # Quick test
    lat, lon, name = geocode_location("San Francisco")
    print(f"Location: {name} ({lat}, {lon})")

    df = fetch_historical_daily(lat, lon, "2024-01-01", "2024-01-07")
    print(df)
