"""Entry confirmation engine for T.A ALPHA - GOLD AI.

Analysis only.
No order execution or automated trading.
"""

import math

from analysis.technical import analyze_trend


VALID_TRENDS = {"BULLISH", "BEARISH"}


def _validate_analysis(data, timeframe):
    """Validate technical analysis output."""

    if not isinstance(data, dict):
        raise ValueError(f"{timeframe} analysis must be a dictionary.")

    required = [
        "trend",
        "close",
        "rsi",
        "macd",
        "macd_signal",
        "macd_hist",
        "atr",
    ]

    for key in required:
        if key not in data:
            raise ValueError(
                f"Missing {key} in {timeframe} analysis."
            )

        value = data[key]

        if key == "trend":
            if not isinstance(value, str):
                raise ValueError(f"Invalid {timeframe} trend.")
        else:
            if (
                not isinstance(value, (int, float))
                or isinstance(value, bool)
                or not math.isfinite(value)
            ):
                raise ValueError(
                    f"Invalid {key} in {timeframe} analysis."
                )

    if data["close"] <= 0:
        raise ValueError(f"Invalid {timeframe} close price.")

    if data["atr"] <= 0:
        raise ValueError(f"Invalid {timeframe} ATR.")

    if not 0 <= data["rsi"] <= 100:
        raise ValueError(f"Invalid {timeframe} RSI.")

    return data


def _get_market_structure(data, direction):
    """Identify recent support or resistance using completed candles."""

    if len(data) < 20:
        raise ValueError(
            "At least 20 M15 candles are required for market structure."
        )

    recent = data.iloc[-20:]

    if direction == "BUY":
        return float(recent["low"].min())

    return float(recent["high"].max())


def confirm_entry(h4_data, h1_data, m15_data):
    """Analyze H4, H1 and M15 and confirm a potential entry.

    Returns BUY, SELL or WAIT with confidence, reasons and
    an estimated trade plan.

    This function never sends trading orders.
    """

    reasons = []
    warnings = []

    # Analyze all three timeframes.
    h4 = _validate_analysis(
        analyze_trend(h4_data),
        "H4",
    )

    h1 = _validate_analysis(
        analyze_trend(h1_data),
        "H1",
    )

    m15 = _validate_analysis(
        analyze_trend(m15_data),
        "M15",
    )

    trends = {
        "H4": h4["trend"],
        "H1": h1["trend"],
        "M15": m15["trend"],
    }

    # Step 1: Trend alignment.
    if not all(
        trend in VALID_TRENDS
        for trend in trends.values()
    ):
        return _wait_result(
            "Trend alignment is incomplete or sideways.",
            trends,
        )

    if len(set(trends.values())) != 1:
        return _wait_result(
            "H4, H1 and M15 trends are not aligned.",
            trends,
        )

    direction = trends["H4"]

    if direction == "BULLISH":
        signal = "BUY"
    else:
        signal = "SELL"

    reasons.append(
        f"H4, H1 and M15 are aligned: {direction}."
    )

    # Step 2: Momentum confirmation.
    if signal == "BUY":
        momentum_confirmed = (
            m15["macd"] > m15["macd_signal"]
            and m15["macd_hist"] > 0
        )
    else:
        momentum_confirmed = (
            m15["macd"] < m15["macd_signal"]
            and m15["macd_hist"] < 0
        )

    if not momentum_confirmed:
        return _wait_result(
            "M15 MACD momentum does not confirm the direction.",
            trends,
            reasons,
        )

    reasons.append("M15 MACD momentum confirmed.")

    # Step 3: RSI confirmation.
    rsi = m15["rsi"]

    if signal == "BUY":
        rsi_confirmed = 50 < rsi < 70
    else:
        rsi_confirmed = 30 < rsi < 50

    if not rsi_confirmed:
        return _wait_result(
            "M15 RSI confirmation is not satisfied.",
            trends,
            reasons,
        )

    reasons.append("M15 RSI confirms directional momentum.")

    # Step 4: Volatility validation.
    atr = m15["atr"]
    entry = m15["close"]

    volatility_ratio = atr / entry

    if not 0 < volatility_ratio < 0.03:
        return _wait_result(
            "M15 volatility is outside the permitted range.",
            trends,
            reasons,
        )

    reasons.append("M15 ATR volatility passed validation.")

    # Step 5: Market structure.
    structure_level = _get_market_structure(
        m15_data,
        signal,
    )

    if signal == "BUY":
        if structure_level >= entry:
            return _wait_result(
                "No valid support structure below the entry.",
                trends,
                reasons,
            )

        stop_loss = min(
            entry - (1.5 * atr),
            structure_level - (0.1 * atr),
        )

        risk_distance = entry - stop_loss

    else:
        if structure_level <= entry:
            return _wait_result(
                "No valid resistance structure above the entry.",
                trends,
                reasons,
            )

        stop_loss = max(
            entry + (1.5 * atr),
            structure_level + (0.1 * atr),
        )

        risk_distance = stop_loss - entry

    if risk_distance <= 0:
        return _wait_result(
            "Invalid stop-loss distance.",
            trends,
            reasons,
        )

    if risk_distance > 3 * atr:
        return _wait_result(
            "Stop-loss distance is too large relative to ATR.",
            trends,
            reasons,
        )

    # Step 6: Calculate a 1:2 risk/reward target.
    if signal == "BUY":
        take_profit = entry + (2 * risk_distance)
    else:
        take_profit = entry - (2 * risk_distance)

    if take_profit <= 0:
        return _wait_result(
            "Invalid take-profit price.",
            trends,
            reasons,
        )

    reasons.append("Market structure supports the proposed stop loss.")
    reasons.append("Estimated risk/reward ratio is 1:2.")

    # Step 7: Confidence scoring.
    confidence = 0

    confidence += 35  # Three-timeframe trend alignment
    confidence += 25  # MACD momentum
    confidence += 15  # RSI confirmation
    confidence += 15  # Market structure
    confidence += 10  # ATR validation

    return {
        "decision": signal,
        "confidence": float(confidence),
        "trends": trends,
        "entry": round(entry, 2),
        "stop_loss": round(stop_loss, 2),
        "take_profit": round(take_profit, 2),
        "risk_reward_ratio": 2.0,
        "atr": float(atr),
        "rsi": float(rsi),
        "reasons": reasons,
        "warnings": warnings,
        "analysis_only": True,
        "automatic_trading": False,
        "orders_sent": False,
    }


def _wait_result(reason, trends=None, previous_reasons=None):
    """Return a safe WAIT result."""

    reasons = list(previous_reasons or [])
    reasons.append(reason)

    return {
        "decision": "WAIT",
        "confidence": 0.0,
        "trends": trends or {},
        "entry": None,
        "stop_loss": None,
        "take_profit": None,
        "risk_reward_ratio": None,
        "atr": None,
        "rsi": None,
        "reasons": reasons,
        "warnings": [],
        "analysis_only": True,
        "automatic_trading": False,
        "orders_sent": False,
    }
