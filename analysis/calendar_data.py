
"""Official economic calendar data provider for T.A ALPHA.

Initial provider: US Bureau of Labor Statistics (BLS) ICS calendar.
Supported events: CPI and Employment Situation (NFP).

Uses Python standard library only.
"""

import re
import urllib.request
from datetime import datetime, timezone, timedelta
from zoneinfo import ZoneInfo, ZoneInfoNotFoundError


BLS_CALENDAR_URL = (
    "https://www.bls.gov/schedule/news_release/bls.ics"
)

EASTERN_TIME = "America/New_York"
MAX_RESPONSE_SIZE = 5 * 1024 * 1024
REQUEST_TIMEOUT = 30


def _unfold_ics_lines(content):
    """Join folded ICS lines according to the ICS format."""

    lines = content.replace("\r\n", "\n").replace("\r", "\n").split("\n")
    unfolded = []

    for line in lines:
        if line.startswith((" ", "\t")) and unfolded:
            unfolded[-1] += line[1:]
        else:
            unfolded.append(line)

    return unfolded


def _unescape_ics(value):
    """Decode common ICS escaped characters."""

    return (
        value.replace("\\n", " ")
        .replace("\\N", " ")
        .replace("\\,", ",")
        .replace("\\;", ";")
        .replace("\\\\", "\\")
    )


def _parse_ics_datetime(property_line):
    """Parse DTSTART, including UTC and TZID timestamps."""

    if ":" not in property_line:
        return None

    metadata, value = property_line.split(":", 1)

    if not metadata.startswith("DTSTART"):
        return None

    # All-day events do not have a precise release time.
    if "VALUE=DATE" in metadata or re.fullmatch(r"\d{8}", value):
        return None

    try:
        if value.endswith("Z"):
            result = datetime.strptime(
                value, "%Y%m%dT%H%M%SZ"
            ).replace(tzinfo=timezone.utc)

        else:
            result = datetime.strptime(
                value, "%Y%m%dT%H%M%S"
            )

            timezone_match = re.search(
                r"(?:^|;)TZID=([^;:]+)",
                metadata,
            )

            if timezone_match:
                timezone_name = timezone_match.group(1).strip('"')
            else:
                # BLS publishes its calendar in Eastern Time.
                timezone_name = EASTERN_TIME

            try:
                event_timezone = ZoneInfo(timezone_name)
            except ZoneInfoNotFoundError:
                return None

            result = result.replace(tzinfo=event_timezone)

        return result.astimezone(timezone.utc)

    except (ValueError, OverflowError):
        return None


def _classify_bls_event(summary):
    """Identify supported BLS releases."""

    normalized = summary.lower()

    if "consumer price index" in normalized:
        return "CPI"

    if "employment situation" in normalized:
        return "NFP"

    return None


def parse_bls_ics(content, now=None):
    """Parse BLS ICS content into normalized economic events."""

    if not isinstance(content, str) or not content.strip():
        raise ValueError("ICS content is empty or invalid.")

    current_time = (
        datetime.now(timezone.utc)
        if now is None
        else now
    )

    if (
        current_time.tzinfo is None
        or current_time.utcoffset() is None
    ):
        raise ValueError("now must include a timezone.")

    current_time = current_time.astimezone(timezone.utc)

    lines = _unfold_ics_lines(content)

    events = []
    current_event = None

    for line in lines:
        if line == "BEGIN:VEVENT":
            current_event = {}

        elif line == "END:VEVENT":
            if current_event is None:
                continue

            summary = current_event.get("SUMMARY", "")
            event_type = _classify_bls_event(summary)
            event_time = current_event.get("DTSTART")

            if event_type and event_time:
                events.append({
                    "type": event_type,
                    "datetime": event_time.isoformat(),
                    "actual": None,
                    "forecast": None,
                    "previous": None,
                    "source": "BLS",
                    "source_title": summary,
                })

            current_event = None

        elif current_event is not None:
            if line.startswith("DTSTART"):
                event_time = _parse_ics_datetime(line)

                if event_time is not None:
                    current_event["DTSTART"] = event_time

            elif line.startswith("SUMMARY:"):
                current_event["SUMMARY"] = _unescape_ics(
                    line.split(":", 1)[1]
                )

    # Remove duplicate events and sort by release time.
    unique_events = {}

    for event in events:
        key = (event["type"], event["datetime"])
        unique_events[key] = event

    result = list(unique_events.values())

    result.sort(key=lambda item: item["datetime"])

    return result


def fetch_bls_calendar(now=None):
    """Download and parse the official BLS economic calendar."""

    request = urllib.request.Request(
        BLS_CALENDAR_URL,
        headers={
            "User-Agent": "TA-ALPHA-GOLD-AI/1.0",
            "Accept": "text/calendar,text/plain,*/*",
        },
    )

    try:
        with urllib.request.urlopen(
            request,
            timeout=REQUEST_TIMEOUT,
        ) as response:

            content_type = response.headers.get(
                "Content-Type", ""
            ).lower()

            raw_content = response.read(
                MAX_RESPONSE_SIZE + 1
            )

            if len(raw_content) > MAX_RESPONSE_SIZE:
                raise ValueError("Calendar response exceeds size limit.")

            if response.status != 200:
                raise ValueError(
                    f"Unexpected HTTP status: {response.status}"
                )

            if not raw_content:
                raise ValueError("Calendar response is empty.")

            content = raw_content.decode(
                "utf-8-sig"
            )

            if "BEGIN:VCALENDAR" not in content:
                raise ValueError(
                    "Response is not a valid ICS calendar."
                )

            events = parse_bls_ics(content, now=now)

            return {
                "status": "OK",
                "source": "BLS",
                "source_url": BLS_CALENDAR_URL,
                "retrieved_at": datetime.now(
                    timezone.utc
                ).isoformat(),
                "content_type": content_type,
                "event_count": len(events),
                "coverage": ["CPI", "NFP"],
                "events": events,
                "errors": [],
            }

    except Exception as error:
        return {
            "status": "ERROR",
            "source": "BLS",
            "source_url": BLS_CALENDAR_URL,
            "retrieved_at": datetime.now(
                timezone.utc
            ).isoformat(),
            "event_count": 0,
            "coverage": [],
            "events": [],
            "errors": [str(error)],
        }
