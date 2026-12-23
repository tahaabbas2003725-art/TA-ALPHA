
"""Economic calendar and event risk engine for T.A ALPHA - GOLD AI.

This module evaluates scheduled economic events and produces risk warnings.
It does not execute trades or retrieve external data.
"""

from datetime import datetime, timezone
from typing import Optional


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

    return result.astimezone(timezone.utc)


def _validate_event(event):
    """Validate one economic calendar event."""

    if not isinstance(event, dict):
        return None

    event_type = event.get("type")

    if event_type not in SUPPORTED_EVENTS:
        return None

    event_time = _parse_datetime(event.get("datetime"))

    if event_time is None:
        return None

    actual = event.get("actual")
    forecast = event.get("forecast")
    previous = event.get("previous")

    for value in (actual, forecast, previous):
        if value is not None:
            if isinstance(value, bool):
                return None
            if not isinstance(value, (int, float)):
                return None

    details = SUPPORTED_EVENTS[event_type]

    return {
        "type": event_type,
        "name": details["name"],
        "currency": details["currency"],
        "impact": details["impact"],
        "datetime": event_time,
        "actual": actual,
        "forecast": forecast,
        "previous": previous,
    }


def _event_risk(event, now, before_minutes, after_minutes):
    """Determine event risk based on its scheduled time."""

    minutes = (event["datetime"] - now).total_seconds() / 60

    if minutes > before_minutes:
        return "LOW", "Event is not close yet."

    if minutes > 0:
        return event["impact"], "Economic event is approaching."

    if minutes >= -after_minutes:
        return "CRITICAL", "Event has occurred; market reaction period."

    return "LOW", "Event reaction window has ended."


def analyze_calendar(
    events,
    now=None,
    before_minutes=60,
    after_minutes=30,
):
    """Analyze economic events and return a risk report.

    All datetimes must include a timezone.
    """

    if not isinstance(events, (list, tuple)):
        raise ValueError("events must be a list or tuple")

    if (
        isinstance(before_minutes, bool)
        or not isinstance(before_minutes, int)
        or before_minutes < 0
    ):
        raise ValueError("before_minutes must be a non-negative integer")

    if (
        isinstance(after_minutes, bool)
        or not isinstance(after_minutes, int)
        or after_minutes < 0
    ):
        raise ValueError("after_minutes must be a non-negative integer")

    current_time = (
        datetime.now(timezone.utc)
        if now is None
        else _parse_datetime(now)
    )

    if current_time is None:
        raise ValueError("now must be a timezone-aware datetime")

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
        "warnings": warnings,
        "events": report_events,
    }


def compare_event_data(actual, forecast, previous):
    """Compare actual, forecast and previous values.

    This function reports the numerical surprise only.
    It does not automatically determine a BUY or SELL signal.
    """

    values = (actual, forecast, previous)

    for value in values:
        if value is not None:
            if isinstance(value, bool):
                raise ValueError("Values must be numeric or None")
            if not isinstance(value, (int, float)):
                raise ValueError("Values must be numeric or None")

    if actual is None or forecast is None:
        return {
            "status": "UNKNOWN",
            "surprise": None,
            "previous_change": None,
            "interpretation": "Actual or forecast data unavailable.",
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
