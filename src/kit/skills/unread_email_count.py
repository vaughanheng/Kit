"""Read-only Gmail unread-message count skill."""

from kit.integrations.gmail import count_unread_emails


def register(manager):
    manager.register_tool(
        "check_unread_email_count",
        count_unread_emails,
        "Count the user's unread Gmail messages without reading their contents or changing them.",
        {"type": "OBJECT", "properties": {}},
    )
