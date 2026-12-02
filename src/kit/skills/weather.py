"""Current local weather tool."""

from kit.integrations.weather import get_local_weather


def register(manager, memory_manager):
    location = memory_manager.recall("address", "identity") or ""

    def weather_for_saved_location(time=None):
        return get_local_weather(location, time)

    manager.register_tool(
        "get_local_weather",
        weather_for_saved_location,
        "Get current weather for the user's saved location, or an hourly forecast at an optional local time. Pass time as HH:MM or an ISO 8601 local date-time.",
        {"type": "OBJECT", "properties": {"time": {"type": "STRING", "description": "Optional local time such as 15:00, or ISO date-time such as 2026-12-05T15:00."}}},
    )
