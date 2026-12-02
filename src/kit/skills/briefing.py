"""Daily spoken briefing: local time, weather, and recent headlines."""

from datetime import datetime
import json
from pathlib import Path
from urllib.request import Request, urlopen
import xml.etree.ElementTree as ET

from kit.integrations.weather import get_local_weather


def _news_headlines(limit=5):
    request = Request(
        "https://feeds.bbci.co.uk/news/rss.xml",
        headers={"User-Agent": "KitAssistant/1.0"},
    )
    with urlopen(request, timeout=8) as response:
        root = ET.fromstring(response.read())
    return [item.findtext("title", "").strip() for item in root.findall("./channel/item")[:limit]]


def build_briefing(location):
    now = datetime.now().astimezone()
    briefing = {"time": now.strftime("%A %d %B, %I:%M %p %Z"), "location": location}
    try:
        briefing["weather"] = get_local_weather(location)
    except Exception as error:
        briefing["weather_error"] = str(error)
    try:
        briefing["headlines"] = _news_headlines()
    except Exception as error:
        briefing["news_error"] = str(error)
    return briefing


def register(manager, memory_manager):
    location = memory_manager.recall("address", "identity") or ""
    manager.register_tool(
        "daily_briefing",
        lambda: build_briefing(location),
        "Give the user a daily briefing with the current local time, weather for their saved location, and important recent news headlines.",
        {"type": "OBJECT", "properties": {}},
    )
