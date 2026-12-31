
"""Entry confirmation engine for T.A ALPHA - GOLD AI.

Analysis only.
No order execution or automated trading.
"""

import math

from analysis.technical import analyze_trend

VALID_TRENDS = {"BULLISH", "BEARISH"}
VALID_DIRECTIONS = {"BUY", "SELL"}

STRUCTURE_LOOKBACK = 20
SWING_RADIUS = 2


def _validate_analysis(data, timeframe):
    """Validate technical analysis output."""

    if not isinstance(data, dict):
        raise ValueError(
            f"{timeframe} analysis must be a dictionary."
        )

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
                raise ValueError(
                    f"Invalid {timeframe} trend."
                )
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
        raise ValueError(
            f"Invalid {timeframe} close price."
        )

    if data["atr"] <= 0:
        raise ValueError(
            f"Invalid {timeframe} ATR."
        )

    if not 0 <= data["rsi"] <= 100:
        raise ValueError(
            f"Invalid {timeframe} RSI."
        )

    return data


def _get_market_structure(data, direction):
    """Find the nearest confirmed swing support or resistance."""

    if direction not in VALID_DIRECTIONS:
        raise ValueError(
            "Direction must be BUY or SELL."
        )

    required_columns = {"high", "low", "close"}

    if (
        not hasattr(data, "columns")
        or not required_columns.issubset(set(data.columns))
    ):
        raise ValueError(
            "Market structure data must contain "
            "high, low and close columns."
        )

    if len(data) < STRUCTURE_LOOKBACK:
        raise ValueError(
            f"At least {STRUCTURE_LOOKBACK} candles are required "
            "for market structure detection."
        )

    recent = data.iloc[-STRUCTURE_LOOKBACK:].reset_index(
        drop=True
    )

    highs = []
    lows = []
    closes = []

    for _, candle in recent.iterrows():
        try:
            high = float(candle["high"])
            low = float(candle["low"])
            close = float(candle["close"])
        except (TypeError, ValueError, KeyError):
            raise ValueError(
                "Market structure contains invalid price data."
            )

        if not all(
            math.isfinite(value)
            for value in (high, low, close)
        ):
            raise ValueError(
                "Market structure contains non-finite prices."
            )

        if high < low:
            raise ValueError(
                "Candle high cannot be below candle low."
            )

        if close <= 0:
            raise ValueError(
                "Candle close must be positive."
            )

        if close > high or close < low:
            raise ValueError(
                "Candle close must be between high and low."
            )

        highs.append(high)
        lows.append(low)
        closes.append(close)

    current_price = closes[-1]
    swing_levels = []

    for index in range(
        SWING_RADIUS,
        len(recent) - SWING_RADIUS,
    ):
        left = slice(
            index - SWING_RADIUS,
            index,
        )

        right = slice(
            index + 1,
            index + SWING_RADIUS + 1,
        )

        if direction == "BUY":
            neighbors = lows[left] + lows[right]
            level = lows[index]

            is_swing = (
                level <= min(neighbors)
                and level < max(neighbors)
            )

            if is_swing and level < current_price:
                swing_levels.append(level)

        else:
            neighbors = highs[left] + highs[right]
            level = highs[index]

            is_swing = (
                level >= max(neighbors)
                and level > min(neighbors)
            )

            if is_swing:
                swing_levels.append(level)

    if not swing_levels:
        side = (
            "support"
            if direction == "BUY"
            else "resistance"
        )

        raise ValueError(
            f"No confirmed swing {side} found."
        )

    if direction == "BUY":
        return float(max(swing_levels))

    return float(min(swing_levels))


def _calculate_confidence(
    signal,
    rsi,
    volatility_ratio,
    entry,
    structure_level,
    atr,
):
    """Calculate confidence using five independent components."""

    # Trend alignment: 30 points.
    trend_score = 30.0

    # MACD confirmation: 25 points.
    momentum_score = 25.0

    # RSI quality: 15 points.
    if signal == "BUY":
        rsi_distance = min(rsi - 50, 70 - rsi)
    else:
        rsi_distance = min(rsi - 30, 50 - rsi)

    rsi_score = 15.0 * min(
        max(rsi_distance, 0.0) / 10.0,
        1.0,
    )

    # ATR quality: 15 points.
    ideal_atr_ratio = 0.006

    atr_deviation = abs(
        volatility_ratio - ideal_atr_ratio
    )

    atr_score = 15.0 * max(
        0.0,
        1.0 - (atr_deviation / 0.024),
    )

    # Market structure proximity: 15 points.
    structure_distance = abs(
        entry - structure_level
    )

    structure_score = 15.0 * max(
        0.0,
        1.0 - (structure_distance / (3.0 * atr)),
    )

    confidence = (
        trend_score
        + momentum_score
        + rsi_score
        + atr_score
        + structure_score
    )

    return round(
        min(max(confidence, 0.0), 100.0),
        2,
    )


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
            "Trend alignment is incomplete, unknown or sideways.",
            trends,
        )

    if len(set(trends.values())) != 1:
        return _wait_result(
            "H4, H1 and M15 trends are not aligned.",
            trends,
        )

    direction = trends["H4"]

    signal = (
        "BUY"
        if direction == "BULLISH"
        else "SELL"
    )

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

    reasons.append(
        "M15 MACD momentum confirmed."
    )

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

    reasons.append(
        "M15 RSI confirms directional momentum."
    )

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

    reasons.append(
        "M15 ATR volatility passed validation."
    )

    # Step 5: Confirmed market structure.
    try:
        structure_level = _get_market_structure(
            m15_data,
            signal,
        )
    except ValueError as error:
        return _wait_result(
            f"Market structure unavailable: {error}",
            trends,
            reasons,
        )

    if signal == "BUY":
        stop_loss = min(
            entry - (1.5 * atr),
            structure_level - (0.1 * atr),
        )

        risk_distance = entry - stop_loss

    else:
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

    reasons.append(
        f"Confirmed swing structure level: {structure_level:.2f}."
    )

    reasons.append(
        "Market structure supports the proposed stop loss."
    )

    reasons.append(
        "Estimated risk/reward ratio is 1:2."
    )

    # Step 7: Calculate confidence.
    confidence = _calculate_confidence(
        signal=signal,
        rsi=rsi,
        volatility_ratio=volatility_ratio,
        entry=entry,
        structure_level=structure_level,
        atr=atr,
    )

    return {
        "decision": signal,
        "confidence": confidence,
        "trends": trends,
        "entry": round(entry, 2),
        "stop_loss": round(stop_loss, 2),
        "take_profit": round(take_profit, 2),
        "risk_reward_ratio": 2.0,
        "atr": float(atr),
        "rsi": float(rsi),
        "market_structure": float(structure_level),
        "reasons": reasons,
        "warnings": warnings,
        "analysis_only": True,
        "automatic_trading": False,
        "orders_sent": False,
    }


def _wait_result(
    reason,
    trends=None,
    previous_reasons=None,
):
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
        "market_structure": None,
        "reasons": reasons,
        "warnings": [],
        "analysis_only": True,
        "automatic_trading": False,
        "orders_sent": False,
    }
