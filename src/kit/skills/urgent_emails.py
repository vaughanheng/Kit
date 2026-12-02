"""Check recent unread Gmail for messages that need urgent attention."""

from kit.integrations.gmail import get_unread_emails


def register(manager):
    manager.register_tool(
        "check_urgent_emails",
        get_unread_emails,
        "Check all unread Gmail messages, regardless of age, for urgent or time-sensitive items. Assess sender, subject, and message content. Return candidate messages so Kit can identify deadlines, requests needing prompt action, security alerts, and other genuinely urgent matters. Do not modify messages.",
        {"type": "OBJECT", "properties": {}},
    )
