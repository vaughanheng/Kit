"""Reminder and alarm scheduling tools."""


def register(manager, scheduler):
    manager.register_tool("set_reminder", lambda when, message: scheduler.schedule("reminder", when, message),
        "Schedule a spoken reminder for an ISO 8601 local date and time.",
        {"type": "OBJECT", "properties": {"when": {"type": "STRING"}, "message": {"type": "STRING"}}, "required": ["when", "message"]})
    manager.register_tool("set_alarm", lambda when: scheduler.schedule("alarm", when, "Alarm"),
        "Schedule an alarm for an ISO 8601 local date and time. It rings until the wake word is detected.",
        {"type": "OBJECT", "properties": {"when": {"type": "STRING"}}, "required": ["when"]})
