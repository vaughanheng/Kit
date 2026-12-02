"""Current local weather tool."""

from kit.integrations.weather import get_local_weather


def register(manager, memory_manager):
    location = memory_manager.recall("address", "identity") or ""

    def weather_for_location(location_override=None, time=None):
        return get_local_weather(location_override or location, time)

    manager.register_tool(
        "get_local_weather",
        weather_for_location,
        "Get current weather or an hourly forecast. Optionally provide a city and local time. If city is omitted, use the user's saved location. Pass time as HH:MM or an ISO 8601 local date-time.",
        {"type": "OBJECT", "properties": {
            "location_override": {"type": "STRING", "description": "Optional city or place name, e.g. Manchester."},
            "time": {"type": "STRING", "description": "Optional local time such as 20:00, or ISO date-time such as 2026-12-05T20:00."},
        }},
    )
