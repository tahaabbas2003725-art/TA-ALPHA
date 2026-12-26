
"""Economic calendar and event risk engine for T.A ALPHA - GOLD AI.

Evaluates scheduled economic events and validates external calendar reports.
It does not execute trades or retrieve external data.
"""

import math
from datetime import datetime, timezone


SUPPORTED_EVENTS = {
    "CPI": {
        "name": "US Consumer Price Index",
        "impact": "HIGH",
        "currency": "USD",
    },
    "PCE": {
        "name": "US Personal Consumption Expenditures",
        "impact": "HIGH",
        "currency": "USD",
    },
    "NFP": {
        "name": "US Nonfarm Payrolls",
        "impact": "HIGH",
        "currency": "USD",
    },
    "FOMC": {
        "name": "Federal Open Market Committee",
        "impact": "CRITICAL",
        "currency": "USD",
    },
}

RISK_LEVELS = {
    "LOW": 0,
    "MEDIUM": 1,
    "HIGH": 2,
    "CRITICAL": 3,
}

DEFAULT_MAX_DATA_AGE_HOURS = 48


def _parse_datetime(value):
    """Parse an ISO datetime and require an explicit timezone."""

    if isinstance(value, datetime):
        result = value
    elif isinstance(value, str):
        try:
            result = datetime.fromisoformat(
                value.replace("Z", "+00:00")
            )
        except ValueError:
            return None
    else:
        return None

    if result.tzinfo is None or result.utcoffset() is None:
        return None

    try:
        return result.astimezone(timezone.utc)
    except (ValueError, OverflowError):
        return None


def _is_valid_number(value):
    """Return True for finite numeric values, excluding booleans."""

    return (
        not isinstance(value, bool)
        and isinstance(value, (int, float))
        and math.isfinite(value)
    )


def _fomc_subtype(event):
    """Identify FOMC minutes versus policy announcements."""

    title = event.get("source_title")

    if not isinstance(title, str):
        title = event.get("event_title")

    if not isinstance(title, str):
        title = ""

    normalized = title.lower()

    if "minutes" in normalized:
        return "MINUTES"

    policy_terms = (
        "rate decision",
        "interest rate",
        "policy statement",
        "monetary policy",
        "federal funds rate",
        "fomc statement",
    )

    if any(term in normalized for term in policy_terms):
        return "POLICY_DECISION"

    return "OTHER"


def _validate_event(event):
    """Validate and normalize one economic calendar event."""

    if not isinstance(event, dict):
        return None

    event_type = event.get("type")

    if not isinstance(event_type, str):
        return None

    if event_type not in SUPPORTED_EVENTS:
        return None

    event_time = _parse_datetime(event.get("datetime"))

    if event_time is None:
        return None

    actual = event.get("actual")
    forecast = event.get("forecast")
    previous = event.get("previous")

    for value in (actual, forecast, previous):
        if value is not None and not _is_valid_number(value):
            return None

    details = SUPPORTED_EVENTS[event_type]

    subtype = None
    impact = details["impact"]

    if event_type == "FOMC":
        subtype = _fomc_subtype(event)

        if subtype == "MINUTES":
            impact = "HIGH"

    source_title = event.get("source_title")

    if not isinstance(source_title, str):
        source_title = details["name"]

    return {
        "type": event_type,
        "subtype": subtype,
        "name": source_title,
        "currency": details["currency"],
        "impact": impact,
        "datetime": event_time,
        "actual": actual,
        "forecast": forecast,
        "previous": previous,
    }


def _event_risk(event, now, before_minutes, after_minutes):
    """Determine event risk based on its scheduled time."""

    minutes = (
        event["datetime"] - now
    ).total_seconds() / 60

    if minutes > before_minutes:
        return "LOW", "Event is not close yet."

    if minutes > 0:
        return event["impact"], "Economic event is approaching."

    if minutes >= -after_minutes:
        if (
            event["type"] == "FOMC"
            and event["subtype"] == "MINUTES"
        ):
            return (
                "HIGH",
                "FOMC minutes released; market reaction period.",
            )

        return (
            "CRITICAL",
            "Event has occurred; market reaction period.",
        )

    return "LOW", "Event reaction window has ended."


def _fail_safe_report(now, reason, status="ERROR"):
    """Return a WAIT report whenever calendar data cannot be trusted."""

    return {
        "status": status,
        "timestamp": now.isoformat(),
        "market": "XAUUSD",
        "event_count": 0,
        "highest_risk": "UNKNOWN",
        "decision": "WAIT",
        "trading_decision": "NOT_AUTHORIZED",
        "automatic_trading": False,
        "orders_sent": False,
        "calendar_data_valid": False,
        "warnings": [
            reason,
            "Calendar unavailable or untrusted; WAIT enforced.",
        ],
        "events": [],
    }


def analyze_calendar(
    events,
    now=None,
    before_minutes=60,
    after_minutes=30,
):
    """Analyze a list of already retrieved economic events."""

    if not isinstance(events, (list, tuple)):
        raise ValueError("events must be a list or tuple")

    if (
        isinstance(before_minutes, bool)
        or not isinstance(before_minutes, int)
        or before_minutes < 0
    ):
        raise ValueError(
            "before_minutes must be a non-negative integer"
        )

    if (
        isinstance(after_minutes, bool)
        or not isinstance(after_minutes, int)
        or after_minutes < 0
    ):
        raise ValueError(
            "after_minutes must be a non-negative integer"
        )

    current_time = (
        datetime.now(timezone.utc)
        if now is None
        else _parse_datetime(now)
    )

    if current_time is None:
        raise ValueError(
            "now must be a timezone-aware datetime"
        )

    report_events = []
    warnings = []
    highest_risk = "LOW"

    for raw_event in events:
        event = _validate_event(raw_event)

        if event is None:
            warnings.append(
                "An invalid or unsupported event was ignored."
            )
            continue

        risk, message = _event_risk(
            event,
            current_time,
            before_minutes,
            after_minutes,
        )

        minutes = (
            event["datetime"] - current_time
        ).total_seconds() / 60

        item = {
            "type": event["type"],
            "subtype": event["subtype"],
            "name": event["name"],
            "currency": event["currency"],
            "datetime": event["datetime"].isoformat(),
            "minutes_until_event": round(minutes, 2),
            "impact": event["impact"],
            "risk": risk,
            "message": message,
            "actual": event["actual"],
            "forecast": event["forecast"],
            "previous": event["previous"],
        }

        report_events.append(item)

        if RISK_LEVELS[risk] > RISK_LEVELS[highest_risk]:
            highest_risk = risk

        if risk in ("HIGH", "CRITICAL"):
            warnings.append(
                f"{event['type']}: {message} Risk: {risk}"
            )

    report_events.sort(
        key=lambda item: item["datetime"]
    )

    decision = (
        "WAIT"
        if highest_risk in ("HIGH", "CRITICAL")
        else "CONTINUE_ANALYSIS"
    )

    return {
        "status": "OK",
        "timestamp": current_time.isoformat(),
        "market": "XAUUSD",
        "event_count": len(report_events),
        "highest_risk": highest_risk,
        "decision": decision,
        "trading_decision": "NOT_AUTHORIZED",
        "automatic_trading": False,
        "orders_sent": False,
        "calendar_data_valid": True,
        "warnings": warnings,
        "events": report_events,
    }


def analyze_calendar_report(
    calendar_report,
    now=None,
    before_minutes=60,
    after_minutes=30,
    max_data_age_hours=DEFAULT_MAX_DATA_AGE_HOURS,
):
    """Validate a provider report before analyzing its events.

    Invalid, failed, empty, future-dated, or stale reports always
    produce WAIT. Retrieval time determines data freshness.
    Provider update time is separately validated.
    """

    current_time = (
        datetime.now(timezone.utc)
        if now is None
        else _parse_datetime(now)
    )

    if current_time is None:
        raise ValueError(
            "now must be a timezone-aware datetime"
        )

    if (
        isinstance(max_data_age_hours, bool)
        or not isinstance(max_data_age_hours, (int, float))
        or not math.isfinite(max_data_age_hours)
        or max_data_age_hours <= 0
    ):
        raise ValueError(
            "max_data_age_hours must be a positive finite number"
        )

    if not isinstance(calendar_report, dict):
        return _fail_safe_report(
            current_time,
            "Calendar report is missing or invalid.",
        )

    if calendar_report.get("status") != "OK":
        return _fail_safe_report(
            current_time,
            "Calendar provider returned an error.",
        )

    events = calendar_report.get("events")

    if not isinstance(events, list) or not events:
        return _fail_safe_report(
            current_time,
            "Calendar contains no supported events.",
        )

    # Validate the provider's update timestamp.
    # This timestamp is informational, not the freshness clock.
    updated_at = _parse_datetime(
        calendar_report.get("updated_at")
    )

    if updated_at is None:
        return _fail_safe_report(
            current_time,
            "Calendar update timestamp is missing or invalid.",
        )

    if updated_at > current_time:
        return _fail_safe_report(
            current_time,
            "Calendar update timestamp is in the future.",
        )

    # Use retrieval time to measure response freshness.
    retrieved_at = _parse_datetime(
        calendar_report.get("retrieved_at")
    )

    if retrieved_at is None:
        return _fail_safe_report(
            current_time,
            "Calendar retrieval timestamp is missing or invalid.",
        )

    age_seconds = (
        current_time - retrieved_at
    ).total_seconds()

    if age_seconds < 0:
        return _fail_safe_report(
            current_time,
            "Calendar retrieval timestamp is in the future.",
        )

    max_age_seconds = max_data_age_hours * 3600

    if age_seconds > max_age_seconds:
        return _fail_safe_report(
            current_time,
            "Calendar response is stale; safe analysis is blocked.",
            status="STALE",
        )

    report = analyze_calendar(
        events,
        now=current_time,
        before_minutes=before_minutes,
        after_minutes=after_minutes,
    )

    if report["event_count"] == 0:
        return _fail_safe_report(
            current_time,
            "Calendar contains no valid supported events.",
        )

    report["calendar_data_valid"] = True
    report["calendar_source"] = calendar_report.get("source")
    report["calendar_updated_at"] = updated_at.isoformat()
    report["calendar_retrieved_at"] = retrieved_at.isoformat()
    report["calendar_age_hours"] = round(
        age_seconds / 3600,
        2,
    )

    return report


def compare_event_data(actual, forecast, previous):
    """Compare actual, forecast and previous values.

    This function reports numerical surprise only.
    It does not determine a BUY or SELL signal.
    """

    values = (actual, forecast, previous)

    for value in values:
        if value is not None and not _is_valid_number(value):
            raise ValueError(
                "Values must be finite numeric values or None"
            )

    if actual is None or forecast is None:
        return {
            "status": "UNKNOWN",
            "surprise": None,
            "previous_change": None,
            "interpretation": (
                "Actual or forecast data unavailable."
            ),
        }

    return {
        "status": "OK",
        "actual": actual,
        "forecast": forecast,
        "previous": previous,
        "surprise": round(actual - forecast, 6),
        "previous_change": (
            round(actual - previous, 6)
            if previous is not None
            else None
        ),
        "interpretation": (
            "Actual above forecast."
            if actual > forecast
            else "Actual below forecast."
            if actual < forecast
            else "Actual matched forecast."
        ),
        "trading_signal": "NOT_AUTHORIZED",
    }
