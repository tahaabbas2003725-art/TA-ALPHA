
"""Risk management for T.A ALPHA.
Calculations only. No trade execution.
"""

import math
import MetaTrader5 as mt5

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
    """Calculate the permitted money risk and stop distance."""

    values = [balance, entry_price, stop_loss, risk_percent]

    if not all(math.isfinite(float(v)) for v in values):
        raise ValueError("All inputs must be finite numbers.")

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
        "risk_percent": float(risk_percent),
        "risk_amount": round(risk_amount, 2),
        "stop_distance": round(stop_distance, 5),
        "status": "CALCULATED",
    }


def calculate_position_size(
    symbol,
    order_type,
    entry_price,
    stop_loss,
    balance,
    risk_percent=RISK_PER_TRADE_PERCENT,
):
    """Estimate lot size using MT5 profit calculation.
    This function never sends an order.
    """

    risk = calculate_position_risk(
        balance,
        entry_price,
        stop_loss,
        risk_percent,
    )

    if order_type not in ("BUY", "SELL"):
        raise ValueError("order_type must be BUY or SELL.")

    if order_type == "BUY" and stop_loss >= entry_price:
        raise ValueError("BUY stop loss must be below entry.")

    if order_type == "SELL" and stop_loss <= entry_price:
        raise ValueError("SELL stop loss must be above entry.")

    symbol_info = mt5.symbol_info(symbol)

    if symbol_info is None:
        raise RuntimeError("Cannot read MT5 symbol specifications.")

    volume_min = float(symbol_info.volume_min)
    volume_max = float(symbol_info.volume_max)
    volume_step = float(symbol_info.volume_step)

    if volume_min <= 0 or volume_max < volume_min or volume_step <= 0:
        raise RuntimeError("Invalid MT5 volume specifications.")

    action = (
        mt5.ORDER_TYPE_BUY
        if order_type == "BUY"
        else mt5.ORDER_TYPE_SELL
    )

    risk_budget = risk["risk_amount"]

    def estimate_loss(volume):
        result = mt5.order_calc_profit(
            action,
            symbol,
            volume,
            entry_price,
            stop_loss,
        )

        if result is None:
            raise RuntimeError(
                f"MT5 profit calculation failed: {mt5.last_error()}"
            )

        return abs(float(result))

    # Find the largest valid volume within the risk budget.
    steps = math.floor((volume_max - volume_min) / volume_step)

    low = 0
    high = steps
    best_volume = None
    best_loss = None

    while low <= high:
        middle = (low + high) // 2
        volume = volume_min + middle * volume_step
        volume = round(volume, 8)

        estimated_loss = estimate_loss(volume)

        if estimated_loss <= risk_budget:
            best_volume = volume
            best_loss = estimated_loss
            low = middle + 1
        else:
            high = middle - 1

    if best_volume is None:
        minimum_loss = estimate_loss(volume_min)

        return {
            "status": "REJECTED",
            "reason": "Minimum lot exceeds risk budget.",
            "risk_budget": risk_budget,
            "minimum_lot_loss": round(minimum_loss, 2),
            "volume": 0.0,
        }

    return {
        "status": "CALCULATED",
        "symbol": symbol,
        "order_type": order_type,
        "volume": best_volume,
        "estimated_loss": round(best_loss, 2),
        "risk_budget": risk_budget,
        "risk_percent": risk["risk_percent"],
        "stop_distance": risk["stop_distance"],
        "warning": (
            "Estimate only. Actual execution price, spread, "
            "slippage and commission may change the final loss."
        ),
    }


def check_daily_limits(trades_today=None, losses_today=None):
    """Reject trading when daily history is unknown or limits are reached."""

    if trades_today is None or losses_today is None:
        return {
            "allowed": False,
            "reason": "DAILY HISTORY UNKNOWN",
            "status": "UNKNOWN",
        }

    if (
        not isinstance(trades_today, int)
        or isinstance(trades_today, bool)
        or not isinstance(losses_today, int)
        or isinstance(losses_today, bool)
        or trades_today < 0
        or losses_today < 0
        or losses_today > trades_today
    ):
        return {
            "allowed": False,
            "reason": "INVALID DAILY HISTORY",
            "status": "INVALID",
        }

    if losses_today >= MAX_DAILY_LOSSES:
        return {
            "allowed": False,
            "reason": "DAILY LOSS LIMIT REACHED",
            "status": "BLOCKED",
        }

    if trades_today >= MAX_DAILY_TRADES:
        return {
            "allowed": False,
            "reason": "DAILY TRADE LIMIT REACHED",
            "status": "BLOCKED",
        }

    return {
        "allowed": True,
        "reason": "WITHIN DAILY LIMITS",
        "status": "OK",
    }
