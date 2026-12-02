"""Current local weather tool."""

from kit.integrations.weather import get_local_weather


def register(manager):
    manager.register_tool(
        "get_local_weather",
        get_local_weather,
        "Get current weather for a location known from saved context or conversation.",
        {"type": "OBJECT", "properties": {"location": {"type": "STRING"}}, "required": ["location"]},
    )
