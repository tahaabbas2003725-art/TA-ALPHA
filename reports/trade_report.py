
from datetime import datetime, timezone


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
):
    """Generate a structured XAUUSD analysis report."""

    if signal not in ("BUY", "SELL", "WAIT"):
        raise ValueError("Invalid trading signal.")

    if not 0 <= confidence <= 100:
        raise ValueError("Confidence must be between 0 and 100.")

    if signal == "WAIT":
        entry = None
        stop_loss = None
        take_profit = None

    return {
        "project": "T.A ALPHA - GOLD AI",
        "timestamp": datetime.now(timezone.utc).isoformat(),
        "symbol": "XAUUSD",
        "decision": signal,
        "confidence_percent": confidence,
        "trade_plan": {
            "entry": entry,
            "stop_loss": stop_loss,
            "take_profit": take_profit,
        },
        "technical_analysis": technical,
        "fundamental_analysis": fundamental,
        "risk_management": risk,
        "reasons": reasons or [],
        "execution": "MANUAL ONLY",
        "automatic_trading": False,
        "disclaimer": (
            "Analysis is not a guarantee of profit. "
            "Verify all data before making a decision."
        ),
    }
