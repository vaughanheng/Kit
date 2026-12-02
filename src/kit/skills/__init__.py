"""Skill registration entry point."""

from kit.skills import apple_calendar, briefing, memory, notifications, session, unread_email_count, urgent_emails, volume, weather


def register_core_skills(manager, memory_manager, notification_scheduler, end_requested):
    memory.register(manager, memory_manager)
    notifications.register(manager, notification_scheduler)
    weather.register(manager, memory_manager)
    briefing.register(manager, memory_manager)
    urgent_emails.register(manager)
    unread_email_count.register(manager)
    volume.register(manager)
    session.register(manager, end_requested)
    apple_calendar.register(manager)
