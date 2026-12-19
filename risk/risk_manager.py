
from config import (
    RISK_PER_TRADE_PERCENT,
    MAX_DAILY_TRADES,
    MAX_DAILY_LOSSES,
)


def calculate_position_risk(
    balance,
    entry_price,
    stop_loss,
    risk_percent=RISK_PER_TRADE_PERCENT,
):
    """Calculate maximum money at risk and price distance."""

    if balance <= 0:
        raise ValueError("Balance must be positive.")

    if entry_price <= 0 or stop_loss <= 0:
        raise ValueError("Prices must be positive.")

    if entry_price == stop_loss:
        raise ValueError("Stop loss cannot equal entry.")

    if not 0 < risk_percent <= 2:
        raise ValueError("Risk cannot exceed 2%.")

    risk_amount = balance * (risk_percent / 100)
    stop_distance = abs(entry_price - stop_loss)

    return {
        "risk_percent": risk_percent,
        "risk_amount": round(risk_amount, 2),
        "stop_distance": round(stop_distance, 5),
        "status": "CALCULATED",
        "warning": (
            "Final lot size requires actual MT5 symbol "
            "tick value, tick size and contract settings."
        ),
    }


def check_daily_limits(trades_today, losses_today):
    """Check daily trading limits."""

    if losses_today >= MAX_DAILY_LOSSES:
        return {
            "allowed": False,
            "reason": "DAILY LOSS LIMIT REACHED",
        }

    if trades_today >= MAX_DAILY_TRADES:
        return {
            "allowed": False,
            "reason": "DAILY TRADE LIMIT REACHED",
        }

    return {
        "allowed": True,
        "reason": "WITHIN DAILY LIMITS",
    }
