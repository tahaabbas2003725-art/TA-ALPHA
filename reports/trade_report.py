
"""Structured reporting for T.A ALPHA - GOLD AI."""

import math
from datetime import datetime, timezone


VALID_SIGNALS = {"BUY", "SELL", "WAIT"}
VALID_CALENDAR_RISKS = {"LOW", "MEDIUM", "HIGH", "CRITICAL"}


def generate_trade_report(
    technical,
    fundamental,
    risk,
    signal="WAIT",
    entry=None,
    stop_loss=None,
    take_profit=None,
    confidence=0,
    reasons=None,
    economic_calendar=None,
):
    """Generate a validated XAUUSD analysis report."""

    if signal not in VALID_SIGNALS:
        raise ValueError("Invalid trading signal.")

    if (
        not isinstance(confidence, (int, float))
        or isinstance(confidence, bool)
        or not math.isfinite(confidence)
        or not 0 <= confidence <= 100
    ):
        raise ValueError("Confidence must be between 0 and 100.")

    if not isinstance(technical, dict):
        raise ValueError("Technical analysis must be a dictionary.")

    if not isinstance(fundamental, dict):
        raise ValueError("Fundamental analysis must be a dictionary.")

    if not isinstance(risk, dict):
        raise ValueError("Risk information must be a dictionary.")

    if reasons is None:
        reasons = []

    if not isinstance(reasons, list):
        raise ValueError("Reasons must be a list.")

    reasons = list(reasons)
    warnings = []

    fundamental_status = fundamental.get("status", "UNKNOWN")

    if fundamental_status not in {"OK", "READY_FOR_REVIEW"}:
        warnings.append(
            "Fundamental data is incomplete or requires validation."
        )

    if fundamental.get("invalid_factors"):
        warnings.append("Invalid fundamental data detected.")

    # Economic calendar protection
    calendar_valid = True
    calendar_risk = "NOT_CHECKED"

    if economic_calendar is not None:
        calendar_valid = (
            isinstance(economic_calendar, dict)
            and economic_calendar.get("status") == "OK"
            and economic_calendar.get("calendar_data_valid") is True
            and economic_calendar.get("highest_risk")
            in VALID_CALENDAR_RISKS
        )

        if calendar_valid:
            calendar_risk = economic_calendar["highest_risk"]

            if calendar_risk in ("HIGH", "CRITICAL"):
                signal = "WAIT"
                confidence = 0
                reasons.append(
                    f"Trading blocked by {calendar_risk} economic event risk."
                )
        else:
            signal = "WAIT"
            confidence = 0
            calendar_risk = "UNKNOWN"
            reasons.append(
                "Trading blocked because economic calendar data is invalid or unavailable."
            )
            warnings.append("Economic calendar validation failed.")

    # Risk validation
    risk_allowed = risk.get("allowed") is True

    if signal in ("BUY", "SELL") and not risk_allowed:
        signal = "WAIT"
        confidence = 0
        reasons.append(
            "Trading blocked because risk authorization is unavailable."
        )

    # Validate trade plan
    if signal in ("BUY", "SELL"):

        if any(
            value is None
            for value in (entry, stop_loss, take_profit)
        ):
            signal = "WAIT"
            confidence = 0
            reasons.append("Trade plan is incomplete.")

        elif not all(
            isinstance(value, (int, float))
            and not isinstance(value, bool)
            and math.isfinite(value)
            for value in (entry, stop_loss, take_profit)
        ):
            signal = "WAIT"
            confidence = 0
            reasons.append("Trade prices are invalid.")

        elif entry <= 0 or stop_loss <= 0 or take_profit <= 0:
            signal = "WAIT"
            confidence = 0
            reasons.append("Trade prices must be positive.")

        elif signal == "BUY" and not (
            stop_loss < entry < take_profit
        ):
            signal = "WAIT"
            confidence = 0
            reasons.append("Invalid BUY trade price arrangement.")

        elif signal == "SELL" and not (
            take_profit < entry < stop_loss
        ):
            signal = "WAIT"
            confidence = 0
            reasons.append("Invalid SELL trade price arrangement.")

    if signal == "WAIT":
        entry = None
        stop_loss = None
        take_profit = None
        confidence = 0

    return {
        "project": "T.A ALPHA - GOLD AI",
        "timestamp": datetime.now(timezone.utc).isoformat(),
        "symbol": "XAUUSD.c",
        "decision": signal,
        "confidence_percent": round(float(confidence), 1),
        "trade_plan": {
            "entry": entry,
            "stop_loss": stop_loss,
            "take_profit": take_profit,
        },
        "technical_analysis": technical,
        "fundamental_analysis": fundamental,
        "economic_calendar": economic_calendar,
        "economic_calendar_valid": calendar_valid,
        "economic_calendar_risk": calendar_risk,
        "risk_management": risk,
        "fundamental_status": fundamental_status,
        "risk_authorized": risk_allowed,
        "reasons": reasons,
        "warnings": warnings,
        "execution": "MANUAL ONLY",
        "automatic_trading": False,
        "orders_sent": False,
        "disclaimer": (
            "Analysis is not a guarantee of profit. "
            "Verify market data, broker specifications, "
            "risk and trade conditions before any manual decision."
        ),
    }
