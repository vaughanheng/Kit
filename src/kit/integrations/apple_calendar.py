"""Read and manage iCloud Calendar events using CalDAV and the standard library."""

import base64
from datetime import date, datetime, time, timedelta, timezone
import os
import re
import uuid
from urllib.error import HTTPError, URLError
from urllib.parse import urljoin, urlsplit
from urllib.request import Request, urlopen
import xml.etree.ElementTree as ET
from zoneinfo import ZoneInfo

from dotenv import load_dotenv

load_dotenv()

DAV = "DAV:"
CALDAV = "urn:ietf:params:xml:ns:caldav"
SERVER = "https://caldav.icloud.com/"
DEFAULT_EVENT_CALENDAR = "Home"


def _request(url, method, body, auth, depth="0", extra_headers=None, return_headers=False):
    headers = {
        "Authorization": f"Basic {auth}",
        "User-Agent": "KitCalendar/1.0",
    }
    if body is not None:
        headers["Content-Type"] = "application/xml; charset=utf-8"
    if method in {"PROPFIND", "REPORT"}:
        headers["Depth"] = depth
    headers.update(extra_headers or {})
    request = Request(
        url,
        data=body,
        method=method,
        headers=headers,
    )
    try:
        with urlopen(request, timeout=20) as response:
            content = response.read()
            return (content, response.headers) if return_headers else content
    except HTTPError as error:
        detail = error.read().decode("utf-8", errors="replace")
        if error.code == 401:
            raise RuntimeError("iCloud returned HTTP 401 Unauthorized. Check the Apple Account email and app-specific password in src/kit/.env; the credentials were rejected.") from error
        if error.code == 403:
            operation = "calendar write" if method in {"PUT", "DELETE"} else f"calendar {method} request"
            server_detail = re.sub(r"\s+", " ", detail).strip()[:300]
            message = (
                f"iCloud denied the {operation} with HTTP 403 Forbidden. This does not by itself mean the password is wrong; "
                "the selected calendar may not allow changes, or the account may lack write access."
            )
            if server_detail:
                message += f" iCloud said: {server_detail}"
            raise RuntimeError(message) from error
        if error.code == 412:
            raise RuntimeError("That calendar event changed since it was read. Read the calendar again, then retry the change.") from error
        if error.code == 404:
            raise RuntimeError("That calendar event no longer exists. Read the calendar again to get current events.") from error
        raise RuntimeError(f"iCloud Calendar returned HTTP {error.code}: {detail[:400]}") from error
    except URLError as error:
        raise RuntimeError(f"Could not reach iCloud Calendar: {error.reason}") from error


def _propfind(url, body, auth, depth="0"):
    return ET.fromstring(_request(url, "PROPFIND", body, auth, depth))


def _hrefs(root, tag):
    result = []
    for response in root.findall(f"{{{DAV}}}response"):
        for propstat in response.findall(f"{{{DAV}}}propstat"):
            prop = propstat.find(f"{{{DAV}}}prop")
            if prop is not None:
                node = prop.find(tag)
                if node is not None and node.text:
                    result.append(urljoin(SERVER, node.text))
    return result


def _discover_calendars(auth):
    principal_request = f'''<?xml version="1.0" encoding="utf-8"?>
    <d:propfind xmlns:d="{DAV}"><d:prop><d:current-user-principal/></d:prop></d:propfind>'''.encode()
    principal_root = _propfind(SERVER, principal_request, auth)
    principals = _hrefs(principal_root, f"{{{DAV}}}current-user-principal/{{{DAV}}}href")
    if not principals:
        raise RuntimeError("iCloud did not return the account's CalDAV principal")

    home_request = f'''<?xml version="1.0" encoding="utf-8"?>
    <d:propfind xmlns:d="{DAV}" xmlns:c="{CALDAV}"><d:prop><c:calendar-home-set/></d:prop></d:propfind>'''.encode()
    home_root = _propfind(principals[0], home_request, auth)
    homes = _hrefs(home_root, f"{{{CALDAV}}}calendar-home-set/{{{DAV}}}href")
    if not homes:
        raise RuntimeError("iCloud did not return the account's calendar home")

    list_request = f'''<?xml version="1.0" encoding="utf-8"?>
    <d:propfind xmlns:d="{DAV}" xmlns:c="{CALDAV}">
      <d:prop><d:resourcetype/><d:displayname/></d:prop>
    </d:propfind>'''.encode()
    calendars = []
    root = _propfind(homes[0], list_request, auth, depth="1")
    for response in root.findall(f"{{{DAV}}}response"):
        href = response.findtext(f"{{{DAV}}}href")
        if not href:
            continue
        is_calendar = any(
            prop.find(f"{{{DAV}}}resourcetype/{{{CALDAV}}}calendar") is not None
            for prop in response.findall(f".//{{{DAV}}}prop")
        )
        if is_calendar:
            name = response.findtext(f".//{{{DAV}}}displayname") or "Calendar"
            calendars.append((urljoin(homes[0], href), name))
    return calendars


def _utc_stamp(value):
    return value.astimezone(timezone.utc).strftime("%Y%m%dT%H%M%SZ")


def _query_calendar(url, start, end, auth, calendar_name, expand=True):
    start_utc, end_utc = _utc_stamp(start), _utc_stamp(end)
    calendar_data = (
        f'<c:calendar-data><c:expand start="{start_utc}" end="{end_utc}"/></c:calendar-data>'
        if expand else "<c:calendar-data/>"
    )
    query = f'''<?xml version="1.0" encoding="utf-8"?>
    <c:calendar-query xmlns:d="{DAV}" xmlns:c="{CALDAV}">
      <d:prop><d:getetag/>{calendar_data}</d:prop>
      <c:filter><c:comp-filter name="VCALENDAR"><c:comp-filter name="VEVENT">
        <c:time-range start="{start_utc}" end="{end_utc}"/>
      </c:comp-filter></c:comp-filter></c:filter>
    </c:calendar-query>'''.encode()
    root = ET.fromstring(_request(url, "REPORT", query, auth, depth="1"))
    events = []
    for response in root.findall(f"{{{DAV}}}response"):
        data = response.findtext(f".//{{{CALDAV}}}calendar-data")
        href = response.findtext(f"{{{DAV}}}href")
        if data:
            events.extend(_parse_ics(data, calendar_name, urljoin(url, href) if href else None))
    return events


def _unescape_ics(value):
    return value.replace(r"\n", " ").replace(r"\,", ",").replace(r"\;", ";").replace(r"\\", "\\").strip()


def _property_text(props, key, default=""):
    property_line = props.get(key)
    return _unescape_ics(property_line.split(":", 1)[1]) if property_line else default


def _parse_datetime(property_line, default_timezone):
    name, value = property_line.split(":", 1)
    params = {}
    bits = name.split(";")
    for item in bits[1:]:
        if "=" in item:
            key, val = item.split("=", 1)
            params[key.upper()] = val.strip('"')
    if params.get("VALUE", "").upper() == "DATE" or re.fullmatch(r"\d{8}", value):
        parsed = datetime.strptime(value[:8], "%Y%m%d").date()
        return parsed.isoformat(), True
    fmt = "%Y%m%dT%H%M%S" if len(value.rstrip("Z")) >= 15 else "%Y%m%dT%H%M"
    parsed = datetime.strptime(value.rstrip("Z"), fmt)
    if value.endswith("Z"):
        parsed = parsed.replace(tzinfo=timezone.utc)
    else:
        zone = params.get("TZID")
        try:
            parsed = parsed.replace(tzinfo=ZoneInfo(zone) if zone else default_timezone)
        except Exception:
            parsed = parsed.replace(tzinfo=default_timezone)
    return parsed.isoformat(), False


def _parse_ics(calendar_data, calendar_name, event_id=None):
    lines = []
    for line in calendar_data.replace("\r\n", "\n").split("\n"):
        if line.startswith((" ", "\t")) and lines:
            lines[-1] += line[1:]
        else:
            lines.append(line)
    events = []
    in_event = False
    props = {}
    default_timezone = datetime.now().astimezone().tzinfo or timezone.utc
    for line in lines:
        if line == "BEGIN:VEVENT":
            in_event, props = True, {}
        elif line == "END:VEVENT" and in_event:
            status = props.get("STATUS", "").split(":", 1)[-1].upper()
            if status != "CANCELLED" and "DTSTART" in props:
                start, all_day = _parse_datetime(props["DTSTART"], default_timezone)
                end = _parse_datetime(props["DTEND"], default_timezone)[0] if "DTEND" in props else None
                events.append({
                    "calendar": calendar_name,
                    "event_id": event_id,
                    "summary": _property_text(props, "SUMMARY", "Untitled event"),
                    "start": start,
                    "end": end,
                    "all_day": all_day,
                    "location": _property_text(props, "LOCATION"),
                    "description": _property_text(props, "DESCRIPTION"),
                    "recurring": any(key in props for key in ("RRULE", "RDATE", "EXRULE", "RECURRENCE-ID")),
                    "recurrence_rule": _property_text(props, "RRULE"),
                    "recurrence_id": _property_text(props, "RECURRENCE-ID"),
                    "recurrence_dates": _property_text(props, "RDATE"),
                })
            in_event = False
        elif in_event and ":" in line:
            key = line.split(":", 1)[0].split(";", 1)[0].upper()
            if key in {"DTSTART", "DTEND", "SUMMARY", "LOCATION", "DESCRIPTION", "STATUS", "RRULE", "RDATE", "EXRULE", "EXDATE", "RECURRENCE-ID"}:
                props[key] = line
    return events


def read_apple_calendar(start_date=None, end_date=None, include_recurring_series=False):
    """Read events from iCloud calendars for a local date range."""
    email = os.getenv("ICLOUD_EMAIL")
    password = os.getenv("ICLOUD_APP_PASSWORD")
    if not email or not password:
        raise RuntimeError("Set ICLOUD_EMAIL and ICLOUD_APP_PASSWORD in the project .env to connect Apple Calendar.")
    try:
        first_day = date.fromisoformat(start_date) if start_date else date.today()
        last_day = date.fromisoformat(end_date) if end_date else first_day
    except ValueError as error:
        raise ValueError("Calendar dates must use YYYY-MM-DD format.") from error
    if last_day < first_day:
        raise ValueError("end_date must be on or after start_date")
    start = datetime.combine(first_day, time.min).astimezone()
    end = datetime.combine(last_day + timedelta(days=1), time.min).astimezone()
    auth = base64.b64encode(f"{email}:{password}".encode()).decode()
    calendars = _discover_calendars(auth)
    events = []
    recurring_series = []
    for calendar_url, name in calendars:
        found = _query_calendar(calendar_url, start, end, auth, name, expand=not include_recurring_series)
        if include_recurring_series:
            recurring_series.extend(event for event in found if event["recurring"])
            events.extend(event for event in found if not event["recurring"])
        else:
            events.extend(found)
    events.sort(key=lambda event: event["start"])
    recurring_series.sort(key=lambda event: (event["calendar"].casefold(), event["summary"].casefold(), event["start"]))
    return {
        "start_date": first_day.isoformat(),
        "end_date": last_day.isoformat(),
        "calendars_searched": [name for _url, name in calendars],
        "events": events,
        "recurring_series": recurring_series if include_recurring_series else [],
        "count": len(events),
    }


def _calendar_auth():
    email = os.getenv("ICLOUD_EMAIL")
    password = os.getenv("ICLOUD_APP_PASSWORD")
    if not email or not password:
        raise RuntimeError("Set ICLOUD_EMAIL and ICLOUD_APP_PASSWORD in the project .env to connect Apple Calendar.")
    return base64.b64encode(f"{email}:{password}".encode()).decode()


def _escape_ics(value):
    value = str(value).replace("\r\n", "\n").replace("\r", "\n")
    return value.replace("\\", "\\\\").replace(";", r"\;").replace(",", r"\,").replace("\n", r"\n")


def _fold_ical_line(line, limit=75):
    folded = []
    current = ""
    byte_count = 0
    for character in line:
        character_size = len(character.encode("utf-8"))
        if byte_count + character_size > limit:
            folded.append(current)
            current = " " + character
            byte_count = 1 + character_size
        else:
            current += character
            byte_count += character_size
    folded.append(current)
    return folded


def _validate_bounds(start, end):
    if not isinstance(start, str) or not isinstance(end, str):
        raise ValueError("Event start and end must be ISO 8601 strings.")
    start_is_date = bool(re.fullmatch(r"\d{4}-\d{2}-\d{2}", start))
    end_is_date = bool(re.fullmatch(r"\d{4}-\d{2}-\d{2}", end))
    if start_is_date != end_is_date:
        raise ValueError("Use dates for both start and end of an all-day event, or date-times for both.")
    try:
        if start_is_date:
            start_value, end_value = date.fromisoformat(start), date.fromisoformat(end)
        else:
            start_value = datetime.fromisoformat(start.replace("Z", "+00:00"))
            end_value = datetime.fromisoformat(end.replace("Z", "+00:00"))
            start_value = start_value.astimezone() if start_value.tzinfo is None else start_value
            end_value = end_value.astimezone() if end_value.tzinfo is None else end_value
    except ValueError as error:
        raise ValueError("Event start and end must use ISO 8601 dates or date-times.") from error
    if end_value <= start_value:
        raise ValueError("Event end must be later than its start.")


def _datetime_property(name, value):
    if not isinstance(value, str):
        raise ValueError(f"{name} must be an ISO date or date-time string.")
    if re.fullmatch(r"\d{4}-\d{2}-\d{2}", value):
        parsed = date.fromisoformat(value)
        return f"{name};VALUE=DATE:{parsed.strftime('%Y%m%d')}"
    try:
        parsed = datetime.fromisoformat(value.replace("Z", "+00:00"))
    except ValueError as error:
        raise ValueError(f"{name} must be an ISO date or date-time") from error
    if parsed.tzinfo is None:
        parsed = parsed.astimezone()
    return f"{name}:{parsed.astimezone(timezone.utc).strftime('%Y%m%dT%H%M%SZ')}"


def _build_event(uid, title, start, end, description="", location=""):
    start_line = _datetime_property("DTSTART", start)
    end_line = _datetime_property("DTEND", end)
    lines = [
        "BEGIN:VCALENDAR", "VERSION:2.0", "PRODID:-//Kit//Apple Calendar//EN",
        "CALSCALE:GREGORIAN", "BEGIN:VEVENT", f"UID:{uid}",
        f"DTSTAMP:{datetime.now(timezone.utc).strftime('%Y%m%dT%H%M%SZ')}",
        start_line, end_line, f"SUMMARY:{_escape_ics(title)}",
    ]
    if description:
        lines.append(f"DESCRIPTION:{_escape_ics(description)}")
    if location:
        lines.append(f"LOCATION:{_escape_ics(location)}")
    lines.extend(["END:VEVENT", "END:VCALENDAR", ""])
    return "\r\n".join(part for line in lines for part in _fold_ical_line(line)).encode("utf-8")


def _select_calendar(calendars, calendar_name=None):
    if not calendars:
        raise RuntimeError("No iCloud calendars were found.")
    calendar_name = calendar_name or DEFAULT_EVENT_CALENDAR
    for calendar in calendars:
        if calendar[1].casefold() == calendar_name.casefold():
            return calendar
    available = ", ".join(name for _url, name in calendars)
    raise ValueError(f"No calendar named {calendar_name!r} was found. Available iCloud calendars: {available}.")


def _calendar_can_create_events(calendar_url, auth):
    request_body = f'''<?xml version="1.0" encoding="utf-8"?>
    <d:propfind xmlns:d="{DAV}"><d:prop><d:current-user-privilege-set/></d:prop></d:propfind>'''.encode()
    root = _propfind(calendar_url, request_body, auth)
    privileges = root.find(f".//{{{DAV}}}current-user-privilege-set")
    if privileges is None:
        return None
    granted = {node.tag for node in privileges.iter()}
    return any(f"{{{DAV}}}{privilege}" in granted for privilege in ("bind", "write", "all"))


def _select_writable_calendar(calendars, auth, calendar_name=None):
    selected = _select_calendar(calendars, calendar_name)
    can_create = _calendar_can_create_events(selected[0], auth)
    if can_create is False:
        raise RuntimeError(f"iCloud reports that calendar {selected[1]!r} does not allow new events.")
    return (*selected, can_create)


def _calendar_event_url(event_id, calendars):
    """Only allow event URLs inside a discovered iCloud calendar collection."""
    try:
        event = urlsplit(event_id)
    except (TypeError, ValueError) as error:
        raise ValueError("The event ID is invalid. Read the calendar again to get a current event ID.") from error
    if event.scheme != "https" or event.query or event.fragment or event.username or event.password:
        raise ValueError("The event ID is invalid. Read the calendar again to get a current event ID.")
    for calendar_url, _name in calendars:
        calendar = urlsplit(calendar_url)
        prefix = calendar.path.rstrip("/") + "/"
        if (event.netloc == calendar.netloc and event.path.startswith(prefix)
                and event.path[len(prefix):] and "/" not in event.path[len(prefix):]):
            return event_id
    raise ValueError("That event ID does not belong to one of the current iCloud calendars.")


def _event_components(calendar_data):
    lines = []
    for line in calendar_data.replace("\r\n", "\n").split("\n"):
        if line.startswith((" ", "\t")) and lines:
            lines[-1] += line[1:]
        else:
            lines.append(line)
    components = []
    current = None
    for line in lines:
        if line == "BEGIN:VEVENT":
            current = {}
            components.append(current)
        elif line == "END:VEVENT":
            current = None
        elif current is not None and ":" in line:
            key = line.split(":", 1)[0].split(";", 1)[0].upper()
            current[key] = line
    return components


def _get_calendar_event(event_id, calendars, auth):
    event_id = _calendar_event_url(event_id, calendars)
    event_parts = urlsplit(event_id)
    calendar_url, name = next(
        (url, name) for url, name in calendars
        if event_parts.netloc == urlsplit(url).netloc
        and event_parts.path.startswith(urlsplit(url).path.rstrip("/") + "/")
    )
    data, headers = _request(event_id, "GET", None, auth, return_headers=True)
    return calendar_url, name, data.decode("utf-8"), headers.get("ETag")


def create_calendar_event(title, start, end, description="", location="", calendar=None):
    """Create one iCloud calendar event."""
    if not isinstance(title, str) or not title.strip():
        raise ValueError("Event title cannot be empty.")
    _validate_bounds(start, end)
    auth = _calendar_auth()
    calendars = _discover_calendars(auth)
    calendar_url, calendar_name, can_create = _select_writable_calendar(calendars, auth, calendar)
    uid = f"{uuid.uuid4()}@kit.local"
    url = urljoin(calendar_url.rstrip("/") + "/", f"{uid}.ics")
    body = _build_event(uid, title, start, end, description, location)
    try:
        _request(url, "PUT", body, auth, extra_headers={"Content-Type": "text/calendar; charset=utf-8", "If-None-Match": "*"})
    except RuntimeError as error:
        if "HTTP 403" in str(error):
            permission = "granted" if can_create is True else "not reported by iCloud"
            raise RuntimeError(f"Could not add the event to calendar {calendar_name!r}. iCloud reported that create permission was {permission}. {error}") from error
        raise
    return {"created": True, "title": title, "start": start, "end": end, "calendar": calendar_name, "event_id": url}


def _replace_ics_properties(calendar_data, changes):
    lines = []
    for line in calendar_data.replace("\r\n", "\n").split("\n"):
        if line.startswith((" ", "\t")) and lines:
            lines[-1] += line[1:]
        else:
            lines.append(line)
    output = []
    seen = set()
    in_event = False
    for line in lines:
        if line == "BEGIN:VEVENT":
            in_event = True
        if in_event and ":" in line:
            key = line.split(":", 1)[0].split(";", 1)[0].upper()
            if key in changes:
                if key not in seen:
                    if changes[key] is not None:
                        output.append(changes[key])
                    seen.add(key)
                continue
        if line == "END:VEVENT" and in_event:
            for key, value in changes.items():
                if key not in seen:
                    if value is not None:
                        output.append(value)
                    seen.add(key)
            in_event = False
        output.append(line)
    return "\r\n".join(part for line in output for part in _fold_ical_line(line)).encode("utf-8")


def update_calendar_event(event_id, title=None, start=None, end=None, description=None, location=None, apply_to_series=False):
    """Update selected fields on an existing iCloud event."""
    changes = {}
    if title is not None:
        if not isinstance(title, str) or not title.strip():
            raise ValueError("Event title cannot be empty.")
        changes["SUMMARY"] = f"SUMMARY:{_escape_ics(title)}"
    if start is not None:
        changes["DTSTART"] = _datetime_property("DTSTART", start)
    if end is not None:
        changes["DTEND"] = _datetime_property("DTEND", end)
    if description is not None:
        changes["DESCRIPTION"] = f"DESCRIPTION:{_escape_ics(description)}"
    if location is not None:
        changes["LOCATION"] = f"LOCATION:{_escape_ics(location)}"
    if not changes:
        raise ValueError("Provide at least one event field to update.")
    updated_fields = sorted(changes)
    auth = _calendar_auth()
    calendars = _discover_calendars(auth)
    _calendar_url, _name, existing, etag = _get_calendar_event(event_id, calendars, auth)
    components = _event_components(existing)
    if len(components) != 1:
        raise RuntimeError("This calendar item has multiple components and cannot be edited safely by Kit.")
    if "RECURRENCE-ID" in components[0]:
        raise RuntimeError("This is an occurrence of a repeating event. Kit cannot edit one occurrence yet; edit it in Apple Calendar.")
    if "RRULE" in components[0] and not apply_to_series:
        raise RuntimeError("This is a repeating event. Ask whether the user wants to edit the entire series before changing it.")
    if end is not None and "DURATION" in components[0]:
        changes["DURATION"] = None
    if (start is not None or end is not None) and "DTEND" in components[0]:
        effective_start = changes.get("DTSTART", components[0]["DTSTART"])
        effective_end = changes.get("DTEND", components[0]["DTEND"])
        default_timezone = datetime.now().astimezone().tzinfo or timezone.utc
        start_value, start_is_date = _parse_datetime(effective_start, default_timezone)
        end_value, end_is_date = _parse_datetime(effective_end, default_timezone)
        if start_is_date != end_is_date:
            raise ValueError("Use dates for both start and end of an all-day event, or date-times for both.")
        _validate_bounds(start_value, end_value)
    if not etag:
        raise RuntimeError("iCloud did not provide an event version. Read the calendar again before editing it.")
    body = _replace_ics_properties(existing, changes)
    headers = {"Content-Type": "text/calendar; charset=utf-8"}
    headers["If-Match"] = etag
    _request(event_id, "PUT", body, auth, extra_headers=headers)
    return {"updated": True, "event_id": event_id, "fields": updated_fields}


def delete_calendar_event(event_id, delete_series=False):
    """Delete one event after resolving its ID against the user's calendars."""
    auth = _calendar_auth()
    calendars = _discover_calendars(auth)
    _calendar_url, name, existing, etag = _get_calendar_event(event_id, calendars, auth)
    components = _event_components(existing)
    recurring = any("RRULE" in component or "RECURRENCE-ID" in component for component in components)
    if recurring and not delete_series:
        raise RuntimeError("This is a repeating calendar event. Ask whether the user wants to delete the entire series; deleting a single occurrence is unsupported.")
    if len(components) != 1 and not (recurring and delete_series):
        raise RuntimeError("This calendar item has multiple components and cannot be deleted safely by Kit.")
    if not etag:
        raise RuntimeError("iCloud did not provide an event version. Read the calendar again before deleting it.")
    headers = {"If-Match": etag}
    _request(event_id, "DELETE", None, auth, extra_headers=headers)
    return {"deleted": True, "event_id": event_id, "calendar": name}
