"""Apple Calendar tools exposed to Gemini Live."""

from kit.integrations.apple_calendar import (
    create_calendar_event,
    delete_calendar_event,
    read_apple_calendar,
    update_calendar_event,
)


def register(manager):
    manager.register_tool(
        "read_apple_calendar",
        read_apple_calendar,
        "Read events from every calendar collection discovered in the user's iCloud account. Use local YYYY-MM-DD start_date and end_date for an inclusive range; omit both to read today. Set include_recurring_series true to return recurring rules rather than expanded occurrences. The result lists calendars_searched. Event results include an internal event_id for later edits or deletion; do not read the ID aloud.",
        {
            "type": "OBJECT",
            "properties": {
                "start_date": {"type": "STRING", "description": "Optional first local date, YYYY-MM-DD."},
                "end_date": {"type": "STRING", "description": "Optional last local date inclusive, YYYY-MM-DD."},
                "include_recurring_series": {"type": "BOOLEAN", "description": "Set true to list recurring event series and recurrence rules instead of their expanded instances."},
            },
        },
    )
    manager.register_tool(
        "create_calendar_event",
        create_calendar_event,
        "Create an event in the user's iCloud Apple Calendar. Provide local ISO 8601 start and end date-times, or YYYY-MM-DD dates for an all-day event. For all-day events, end is the exclusive date after the event. The calendar name is optional and defaults to Home. Use the calendar argument only when the user requests another calendar.",
        {
            "type": "OBJECT",
            "properties": {
                "title": {"type": "STRING", "description": "Event title."},
                "start": {"type": "STRING", "description": "Local ISO 8601 date-time such as 2026-12-04T14:00, or YYYY-MM-DD for an all-day event."},
                "end": {"type": "STRING", "description": "Local ISO 8601 date-time after start, or exclusive YYYY-MM-DD end date for an all-day event."},
                "description": {"type": "STRING", "description": "Optional event notes."},
                "location": {"type": "STRING", "description": "Optional event location."},
                "calendar": {"type": "STRING", "description": "Optional exact name of the calendar to use."},
            },
            "required": ["title", "start", "end"],
        },
    )
    manager.register_tool(
        "update_calendar_event",
        update_calendar_event,
        "Edit the title, time, description, or location of an existing iCloud calendar event. Obtain event_id from read_apple_calendar first. Only include fields that should change. Set apply_to_series true only when the user explicitly wants to edit every occurrence of a repeating series; single-occurrence edits are unsupported. Date-times must be local ISO 8601; use YYYY-MM-DD for all-day events.",
        {
            "type": "OBJECT",
            "properties": {
                "event_id": {"type": "STRING", "description": "The event_id returned by read_apple_calendar."},
                "title": {"type": "STRING", "description": "Optional replacement title."},
                "start": {"type": "STRING", "description": "Optional new local ISO 8601 date-time or YYYY-MM-DD for an all-day event."},
                "end": {"type": "STRING", "description": "Optional new local ISO 8601 end date-time or exclusive YYYY-MM-DD for an all-day event."},
                "description": {"type": "STRING", "description": "Optional replacement notes; an empty string clears them."},
                "location": {"type": "STRING", "description": "Optional replacement location; an empty string clears it."},
                "apply_to_series": {"type": "BOOLEAN", "description": "Set true only when the user explicitly requests changing the entire repeating series."},
            },
            "required": ["event_id"],
        },
    )
    manager.register_tool(
        "delete_calendar_event",
        delete_calendar_event,
        "Delete an existing iCloud calendar event. Obtain event_id from read_apple_calendar first. Set delete_series true only when the user explicitly wants the entire repeating series removed.",
        {
            "type": "OBJECT",
            "properties": {
                "event_id": {"type": "STRING", "description": "The event_id returned by read_apple_calendar."},
                "delete_series": {"type": "BOOLEAN", "description": "Set true only when the user explicitly wants to delete the entire repeating series."},
            },
            "required": ["event_id"],
        },
    )
