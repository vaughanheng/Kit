"""Small Open-Meteo based local weather lookup."""

import json
from urllib.request import urlopen


def _get_json(url):
    with urlopen(url, timeout=8) as response:
        return json.loads(response.read().decode("utf-8"))


def get_local_weather(location):
    """Return current conditions for a place supplied from user context."""
    if not location or not location.strip():
        raise ValueError("A location is needed to look up the weather")
    query = location.replace(" ", "+")
    place = _get_json(
        "https://geocoding-api.open-meteo.com/v1/search?"
        f"name={query}&count=1&language=en&format=json"
    ).get("results", [])
    if not place:
        raise RuntimeError(f"Could not find a location matching {location!r}")
    place = place[0]
    latitude, longitude = place["latitude"], place["longitude"]
    forecast = _get_json(
        "https://api.open-meteo.com/v1/forecast?"
        f"latitude={latitude}&longitude={longitude}&current=temperature_2m,apparent_temperature,relative_humidity_2m,weather_code,wind_speed_10m&timezone=auto"
    )
    current = forecast["current"]
    city = ", ".join(part for part in (place.get("name"), place.get("admin1"), place.get("country")) if part)
    return {
        "location": city,
        "temperature": current["temperature_2m"],
        "feels_like": current["apparent_temperature"],
        "humidity": current["relative_humidity_2m"],
        "wind_speed": current["wind_speed_10m"],
        "condition": _condition(current["weather_code"]),
        "units": forecast.get("current_units", {}),
    }


def _condition(code):
    if code == 0:
        return "clear sky"
    if code in (1, 2, 3):
        return "mainly clear to cloudy"
    if code in (45, 48):
        return "foggy"
    if code in (51, 53, 55, 56, 57):
        return "drizzle"
    if code in (61, 63, 65, 66, 67, 80, 81, 82):
        return "rain"
    if code in (71, 73, 75, 77, 85, 86):
        return "snow"
    if code in (95, 96, 99):
        return "thunderstorms"
    return "variable conditions"
