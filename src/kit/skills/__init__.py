"""Skill registration entry point."""

from kit.skills import briefing, memory, notifications, session, volume, weather


def register_core_skills(manager, memory_manager, notification_scheduler, end_requested):
    memory.register(manager, memory_manager)
    notifications.register(manager, notification_scheduler)
    weather.register(manager, memory_manager)
    briefing.register(manager, memory_manager)
    volume.register(manager)
    session.register(manager, end_requested)
