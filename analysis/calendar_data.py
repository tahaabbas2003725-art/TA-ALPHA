
"""Economic calendar data provider for T.A ALPHA - GOLD AI.

Provider: XOOMAR public economic calendar API.
No API key or third-party Python packages required.

Supported events:
- CPI
- NFP
- PCE
- FOMC (including minutes and policy announcements)
"""

import json
import math
import subprocess
from datetime import datetime, timezone


CALENDAR_URL = (
    "https://xoomar.com/api/markets/calendar"
)

REQUEST_TIMEOUT = 30
MAX_RESPONSE_SIZE = 2 * 1024 * 1024


def _parse_timestamp(value):
    """Parse an ISO timestamp and normalize it to UTC."""

    if not isinstance(value, str) or not value.strip():
        return None

    try:
        result = datetime.fromisoformat(
            value.replace("Z", "+00:00")
        )

        if result.tzinfo is None or result.utcoffset() is None:
            return None

        return result.astimezone(timezone.utc)

    except (ValueError, OverflowError):
        return None


def _parse_number(value):
    """Convert a valid numeric value to float."""

    if value is None or isinstance(value, bool):
        return None

    try:
        result = float(value)
    except (TypeError, ValueError, OverflowError):
        return None

    if not math.isfinite(result):
        return None

    return result


def _classify_event(event_name):
    """Map provider event names to supported event types."""

    if not isinstance(event_name, str):
        return None

    name = event_name.lower()

    if "consumer price index" in name or name.startswith("cpi"):
        return "CPI"

    if "nonfarm payroll" in name or "employment situation" in name:
        return "NFP"

    if "personal income and outlays" in name or (
        "pce" in name and "price" in name
    ):
        return "PCE"

    if "fomc" in name:
        return "FOMC"

    return None


def _download_calendar():
    """Download the public calendar using curl.exe."""

    command = [
        "curl.exe",
        "-L",
        "--fail",
        "--silent",
        "--show-error",
        "--max-time",
        str(REQUEST_TIMEOUT),
        "-H",
        "Accept: application/json",
        "-w",
        "\n%{http_code}",
        CALENDAR_URL,
    ]

    result = subprocess.run(
        command,
        capture_output=True,
        text=True,
        encoding="utf-8",
        errors="replace",
        timeout=REQUEST_TIMEOUT + 5,
        check=False,
    )

    if result.returncode != 0:
        raise RuntimeError(
            result.stderr.strip()
            or f"curl failed with code {result.returncode}"
        )

    output = result.stdout

    if len(output.encode("utf-8")) > MAX_RESPONSE_SIZE:
        raise ValueError("Calendar response exceeds size limit.")

    body, separator, status_code = output.rpartition("\n")

    if not separator or status_code.strip() != "200":
        raise RuntimeError(
            f"Unexpected HTTP status: {status_code.strip()}"
        )

    if not body.strip():
        raise ValueError("Calendar response is empty.")

    try:
        return json.loads(body)
    except json.JSONDecodeError as error:
        raise ValueError(
            f"Invalid calendar JSON: {error}"
        ) from error


def normalize_calendar(payload):
    """Validate and normalize provider data."""

    if not isinstance(payload, dict):
        raise ValueError("Calendar payload must be an object.")

    raw_events = payload.get("data")

    if not isinstance(raw_events, list):
        raise ValueError("Calendar data list is missing.")

    updated_at = _parse_timestamp(
        payload.get("updatedAt")
    )

    if updated_at is None:
        raise ValueError("Calendar update timestamp is missing or invalid.")

    now = datetime.now(timezone.utc)

    if updated_at > now:
        raise ValueError("Calendar update timestamp is in the future.")

    events = []
    seen = set()

    for item in raw_events:
        if not isinstance(item, dict):
            continue

        event_name = item.get("eventName")
        event_type = _classify_event(event_name)

        if event_type is None:
            continue

        event_time = _parse_timestamp(
            item.get("scheduledAt")
        )

        if event_time is None:
            continue

        event = {
            "type": event_type,
            "datetime": event_time.isoformat(),
            "actual": _parse_number(item.get("actual")),
            "forecast": _parse_number(item.get("forecast")),
            "previous": _parse_number(item.get("previous")),
            "source": "XOOMAR",
            "source_name": item.get("source"),
            "source_title": event_name,
            "importance": item.get("importance"),
            "period_label": item.get("periodLabel"),
            "unit": item.get("unit"),
            "source_url": item.get("canonicalUrl"),
        }

        key = (event_type, event["datetime"], event_name)

        if key not in seen:
            seen.add(key)
            events.append(event)

    if not events:
        raise ValueError(
            "No supported economic events were found."
        )

    events.sort(key=lambda item: item["datetime"])

    coverage = sorted({
        event["type"] for event in events
    })

    return {
        "status": "OK",
        "source": "XOOMAR",
        "source_url": CALENDAR_URL,
        "attribution": "Data: XOOMAR",
        "updated_at": updated_at.isoformat(),
        "retrieved_at": now.isoformat(),
        "event_count": len(events),
        "coverage": coverage,
        "events": events,
        "errors": [],
    }


def fetch_economic_calendar():
    """Fetch and normalize the public economic calendar."""

    try:
        payload = _download_calendar()
        return normalize_calendar(payload)

    except Exception as error:
        return {
            "status": "ERROR",
            "source": "XOOMAR",
            "source_url": CALENDAR_URL,
            "retrieved_at": datetime.now(
                timezone.utc
            ).isoformat(),
            "event_count": 0,
            "coverage": [],
            "events": [],
            "errors": [str(error)],
        }
