"""Small Open-Meteo based local weather lookup."""

import json
from datetime import datetime, time as datetime_time, timedelta
from urllib.parse import urlencode
from urllib.request import urlopen
from zoneinfo import ZoneInfo


def _get_json(url):
    with urlopen(url, timeout=8) as response:
        return json.loads(response.read().decode("utf-8"))


def get_local_weather(location, time=None):
    """Return current conditions, or an hourly forecast for an optional local time."""
    if not location or not location.strip():
        raise ValueError("A location is needed to look up the weather")
    known = {
        "heanor": (52.985, -1.353, "Heanor, Derbyshire, United Kingdom"),
    }
    match = next((value for key, value in known.items() if key in location.casefold()), None)
    if match:
        latitude, longitude, city = match
    else:
        query = urlencode({"name": location, "count": 1, "language": "en", "format": "json"})
        place = _get_json(f"https://geocoding-api.open-meteo.com/v1/search?{query}").get("results", [])
        if not place:
            raise RuntimeError(f"Could not find a location matching {location!r}")
        place = place[0]
        latitude, longitude = place["latitude"], place["longitude"]
        city = ", ".join(part for part in (place.get("name"), place.get("admin1"), place.get("country")) if part)
    fields = "temperature_2m,apparent_temperature,relative_humidity_2m,weather_code,wind_speed_10m"
    if time:
        query = urlencode({"latitude": latitude, "longitude": longitude, "hourly": fields, "current": "temperature_2m", "forecast_days": 7, "timezone": "auto"})
        forecast = _get_json(f"https://api.open-meteo.com/v1/forecast?{query}")
        requested = _parse_requested_time(
            time,
            local_now=forecast.get("current", {}).get("time"),
            timezone_name=forecast.get("timezone"),
        )
        hourly_times = [datetime.fromisoformat(value) for value in forecast["hourly"]["time"]]
        if not hourly_times:
            raise RuntimeError("No hourly forecast is available")
        index = min(range(len(hourly_times)), key=lambda i: abs(hourly_times[i] - requested))
        if abs(hourly_times[index] - requested) > timedelta(minutes=59):
            raise ValueError("That time is outside the available seven-day forecast")
        hourly = forecast["hourly"]
        current = {key: values[index] for key, values in hourly.items() if key != "time"}
        forecast_time = hourly_times[index].isoformat(sep=" ")
        units = forecast.get("hourly_units", {})
    else:
        query = urlencode({"latitude": latitude, "longitude": longitude, "current": fields, "timezone": "auto"})
        forecast = _get_json(f"https://api.open-meteo.com/v1/forecast?{query}")
        current = forecast["current"]
        forecast_time = current.get("time")
        units = forecast.get("current_units", {})
    return {
        "location": city,
        "forecast_time": forecast_time,
        "temperature": current["temperature_2m"],
        "feels_like": current["apparent_temperature"],
        "humidity": current["relative_humidity_2m"],
        "wind_speed": current["wind_speed_10m"],
        "condition": _condition(current["weather_code"]),
        "units": units,
    }


def _parse_requested_time(value, local_now=None, timezone_name=None):
    value = value.strip()
    try:
        requested = datetime.fromisoformat(value.replace("Z", "+00:00"))
        if requested.tzinfo is not None:
            requested = requested.astimezone(ZoneInfo(timezone_name)).replace(tzinfo=None) if timezone_name else requested.astimezone().replace(tzinfo=None)
        return requested.replace(minute=0, second=0, microsecond=0)
    except ValueError:
        pass
    try:
        parsed_time = datetime_time.fromisoformat(value)
    except ValueError as error:
        raise ValueError("Use a local time like 15:00 or an ISO date-time") from error
    now = datetime.fromisoformat(local_now) if local_now else datetime.now().astimezone().replace(tzinfo=None)
    requested = datetime.combine(now.date(), parsed_time)
    if requested < now:
        requested += timedelta(days=1)
    return requested.replace(minute=0, second=0, microsecond=0)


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
