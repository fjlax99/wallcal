"""Weather from Open-Meteo (free, no API key)."""
import re

import requests

GEOCODE_URL = "https://geocoding-api.open-meteo.com/v1/search"
FORECAST_URL = "https://api.open-meteo.com/v1/forecast"
TIMEOUT = 20
HEADERS = {"User-Agent": "WallCal/1.0"}

US_STATES = {
    "AL": "Alabama", "AK": "Alaska", "AZ": "Arizona", "AR": "Arkansas", "CA": "California",
    "CO": "Colorado", "CT": "Connecticut", "DE": "Delaware", "DC": "District of Columbia",
    "FL": "Florida", "GA": "Georgia", "HI": "Hawaii", "ID": "Idaho", "IL": "Illinois",
    "IN": "Indiana", "IA": "Iowa", "KS": "Kansas", "KY": "Kentucky", "LA": "Louisiana",
    "ME": "Maine", "MD": "Maryland", "MA": "Massachusetts", "MI": "Michigan", "MN": "Minnesota",
    "MS": "Mississippi", "MO": "Missouri", "MT": "Montana", "NE": "Nebraska", "NV": "Nevada",
    "NH": "New Hampshire", "NJ": "New Jersey", "NM": "New Mexico", "NY": "New York",
    "NC": "North Carolina", "ND": "North Dakota", "OH": "Ohio", "OK": "Oklahoma", "OR": "Oregon",
    "PA": "Pennsylvania", "RI": "Rhode Island", "SC": "South Carolina", "SD": "South Dakota",
    "TN": "Tennessee", "TX": "Texas", "UT": "Utah", "VT": "Vermont", "VA": "Virginia",
    "WA": "Washington", "WV": "West Virginia", "WI": "Wisconsin", "WY": "Wyoming",
    "PR": "Puerto Rico",
}

# WMO weather codes -> (description, day icon, night icon)
WMO = {
    0: ("Clear", "☀️", "🌙"),
    1: ("Mostly clear", "🌤️", "🌙"),
    2: ("Partly cloudy", "⛅", "☁️"),
    3: ("Cloudy", "☁️", "☁️"),
    45: ("Fog", "🌫️", "🌫️"), 48: ("Fog", "🌫️", "🌫️"),
    51: ("Light drizzle", "🌦️", "🌧️"), 53: ("Drizzle", "🌦️", "🌧️"), 55: ("Drizzle", "🌧️", "🌧️"),
    56: ("Freezing drizzle", "🌧️", "🌧️"), 57: ("Freezing drizzle", "🌧️", "🌧️"),
    61: ("Light rain", "🌦️", "🌧️"), 63: ("Rain", "🌧️", "🌧️"), 65: ("Heavy rain", "🌧️", "🌧️"),
    66: ("Freezing rain", "🌧️", "🌧️"), 67: ("Freezing rain", "🌧️", "🌧️"),
    71: ("Light snow", "🌨️", "🌨️"), 73: ("Snow", "🌨️", "🌨️"), 75: ("Heavy snow", "❄️", "❄️"),
    77: ("Snow grains", "🌨️", "🌨️"),
    80: ("Showers", "🌦️", "🌧️"), 81: ("Showers", "🌧️", "🌧️"), 82: ("Heavy showers", "🌧️", "🌧️"),
    85: ("Snow showers", "🌨️", "🌨️"), 86: ("Snow showers", "🌨️", "🌨️"),
    95: ("Thunderstorm", "⛈️", "⛈️"), 96: ("Thunderstorm", "⛈️", "⛈️"), 99: ("Thunderstorm", "⛈️", "⛈️"),
}


class WeatherError(Exception):
    pass


def geocode(location):
    """Turn a ZIP code or 'City, ST' into (lat, lon, label)."""
    loc = (location or "").strip()
    if not loc:
        raise WeatherError("No weather location set yet.")
    params = {"count": 10, "language": "en", "format": "json"}
    region = ""
    zip_match = re.match(r"^(\d{5})(?:-\d{4})?$", loc)
    if zip_match:
        params["name"] = zip_match.group(1)
        params["countryCode"] = "US"
    else:
        parts = [p.strip() for p in loc.split(",") if p.strip()]
        params["name"] = parts[0]
        region = parts[1] if len(parts) > 1 else ""
    r = requests.get(GEOCODE_URL, params=params, timeout=TIMEOUT, headers=HEADERS)
    r.raise_for_status()
    results = r.json().get("results") or []
    if region:
        want = US_STATES.get(region.upper(), region).casefold()
        filtered = [x for x in results
                    if want in (str(x.get("admin1", "")).casefold(), str(x.get("country", "")).casefold(),
                                str(x.get("country_code", "")).casefold())]
        results = filtered or results
    if not results:
        raise WeatherError(f"Couldn't find “{loc}”. Try a 5-digit ZIP code or “City, ST”.")
    best = results[0]
    label = best.get("name", loc)
    if best.get("admin1"):
        label += ", " + best["admin1"]
    return float(best["latitude"]), float(best["longitude"]), label


def fetch_weather(lat, lon, tz="America/New_York"):
    params = {
        "latitude": lat,
        "longitude": lon,
        "current": "temperature_2m,weather_code,is_day",
        "daily": "temperature_2m_max,temperature_2m_min,precipitation_probability_max,weather_code",
        "temperature_unit": "fahrenheit",
        "timezone": tz,
        "forecast_days": 1,
    }
    r = requests.get(FORECAST_URL, params=params, timeout=TIMEOUT, headers=HEADERS)
    r.raise_for_status()
    return summarize(r.json())


def summarize(data):
    cur = data.get("current") or {}
    daily = data.get("daily") or {}

    def first(key):
        vals = daily.get(key) or [None]
        return vals[0]

    code = int(cur.get("weather_code", first("weather_code") or 0) or 0)
    desc, day_icon, night_icon = WMO.get(code, ("", "🌡️", "🌡️"))
    is_day = bool(cur.get("is_day", 1))
    rain = first("precipitation_probability_max")

    def deg(v):
        return None if v is None else round(float(v))

    return {
        "temp": deg(cur.get("temperature_2m")),
        "high": deg(first("temperature_2m_max")),
        "low": deg(first("temperature_2m_min")),
        "rain": None if rain is None else int(round(float(rain))),
        "code": code,
        "desc": desc,
        "icon": day_icon if is_day else night_icon,
    }
