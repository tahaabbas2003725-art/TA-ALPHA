
"""Entry confirmation engine for T.A ALPHA - GOLD AI.

Analysis only.
Manual trading only.
No automatic order execution.
"""

import math

from analysis.technical import analyze_trend


VALID_TRENDS = {"BULLISH", "BEARISH"}
VALID_DIRECTIONS = {"BUY", "SELL"}

STRUCTURE_LOOKBACK = 20
SWING_RADIUS = 2

# Risk management parameters.
STOP_ATR_MULTIPLIER = 1.5
STRUCTURE_BUFFER_ATR = 0.1
MAX_STOP_ATR = 3.0
REWARD_RISK_RATIO = 2.0

# Confidence component weights.
TREND_WEIGHT = 25.0
MOMENTUM_WEIGHT = 25.0
RSI_WEIGHT = 15.0
VOLATILITY_WEIGHT = 15.0
STRUCTURE_WEIGHT = 20.0

# Volatility scoring parameters.
IDEAL_ATR_RATIO = 0.0015
MAX_ATR_DEVIATION = 0.003


def _is_finite_number(value):
    """Return True only for finite numeric values."""

    return (
        isinstance(value, (int, float))
        and not isinstance(value, bool)
        and math.isfinite(value)
    )


def _validate_analysis(data, timeframe):
    """Validate technical analysis output."""

    if not isinstance(data, dict):
        raise ValueError(
            f"{timeframe} analysis must be a dictionary."
        )

    required = (
        "trend",
        "close",
        "rsi",
        "macd",
        "macd_signal",
        "macd_hist",
        "atr",
    )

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
        elif not _is_finite_number(value):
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


def _validate_market_structure_data(data):
    """Validate OHLC data used for market structure."""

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

        if low <= 0 or high <= 0 or close <= 0:
            raise ValueError(
                "Market structure prices must be positive."
            )

        if high < low:
            raise ValueError(
                "Candle high cannot be below candle low."
            )

        if close > high or close < low:
            raise ValueError(
                "Candle close must be between high and low."
            )

        highs.append(high)
        lows.append(low)
        closes.append(close)

    return recent, highs, lows, closes


def _get_market_structure(data, direction):
    """Find the nearest confirmed swing support or resistance."""

    if direction not in VALID_DIRECTIONS:
        raise ValueError(
            "Direction must be BUY or SELL."
        )

    _, highs, lows, closes = _validate_market_structure_data(data)

    current_price = closes[-1]
    swing_levels = []

    for index in range(
        SWING_RADIUS,
        len(closes) - SWING_RADIUS,
    ):
        left_start = index - SWING_RADIUS
        right_end = index + SWING_RADIUS + 1

        if direction == "BUY":
            level = lows[index]

            neighbors = (
                lows[left_start:index]
                + lows[index + 1:right_end]
            )

            is_swing = (
                level <= min(neighbors)
                and level < max(neighbors)
            )

            # A valid support must be below current price.
            if is_swing and level < current_price:
                swing_levels.append(level)

        else:
            level = highs[index]

            neighbors = (
                highs[left_start:index]
                + highs[index + 1:right_end]
            )

            is_swing = (
                level >= max(neighbors)
                and level > min(neighbors)
            )

            # A valid resistance must be above current price.
            if is_swing and level > current_price:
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
    macd_hist,
):
    """Calculate dynamic confidence from five components."""

    # Trend alignment:
    # Reaching this function means all three timeframes
    # have already passed the alignment checks.
    trend_score = TREND_WEIGHT

    # Momentum strength relative to market volatility.
    momentum_strength = abs(macd_hist) / atr

    momentum_score = MOMENTUM_WEIGHT * min(
        momentum_strength / 0.15,
        1.0,
    )

    # RSI quality.
    if signal == "BUY":
        rsi_distance = min(
            rsi - 50.0,
            70.0 - rsi,
        )
    else:
        rsi_distance = min(
            rsi - 30.0,
            50.0 - rsi,
        )

    rsi_score = RSI_WEIGHT * min(
        max(rsi_distance, 0.0) / 10.0,
        1.0,
    )

    # Volatility quality.
    atr_deviation = abs(
        volatility_ratio - IDEAL_ATR_RATIO
    )

    volatility_score = VOLATILITY_WEIGHT * max(
        0.0,
        1.0 - atr_deviation / MAX_ATR_DEVIATION,
    )

    # Market structure proximity.
    structure_distance = abs(
        entry - structure_level
    )

    structure_score = STRUCTURE_WEIGHT * max(
        0.0,
        1.0 - structure_distance / (3.0 * atr),
    )

    confidence = (
        trend_score
        + momentum_score
        + rsi_score
        + volatility_score
        + structure_score
    )

    return round(
        min(max(confidence, 0.0), 100.0),
        2,
    )


def _wait_result(
    reason,
    trends=None,
    previous_reasons=None,
    warnings=None,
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
        "warnings": list(warnings or []),
        "analysis_only": True,
        "automatic_trading": False,
        "orders_sent": False,
    }


def confirm_entry(h4_data, h1_data, m15_data):
    """Confirm a potential entry using H4, H1 and M15.

    Returns BUY, SELL or WAIT with confidence, reasons
    and an estimated trade plan.

    This function never sends trading orders.
    """

    reasons = []
    warnings = []

    try:
        # Step 1: Analyze and validate all timeframes.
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

        # Step 2: Trend alignment.
        normalized_trends = {
            timeframe: trend.strip().upper()
            for timeframe, trend in trends.items()
        }

        if not all(
            trend in VALID_TRENDS
            for trend in normalized_trends.values()
        ):
            return _wait_result(
                "Trend alignment is incomplete, unknown or sideways.",
                trends,
            )

        if len(set(normalized_trends.values())) != 1:
            return _wait_result(
                "H4, H1 and M15 trends are not aligned.",
                trends,
            )

        direction = normalized_trends["H4"]

        signal = (
            "BUY"
            if direction == "BULLISH"
            else "SELL"
        )

        reasons.append(
            f"H4, H1 and M15 are aligned: {direction}."
        )

        # Step 3: MACD momentum confirmation.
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

        # Step 4: RSI confirmation.
        rsi = float(m15["rsi"])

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

        # Step 5: Volatility validation.
        atr = float(m15["atr"])
        entry = float(m15["close"])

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

        # Step 6: Market structure.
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
                entry - STOP_ATR_MULTIPLIER * atr,
                structure_level - STRUCTURE_BUFFER_ATR * atr,
            )

            risk_distance = entry - stop_loss

        else:
            stop_loss = max(
                entry + STOP_ATR_MULTIPLIER * atr,
                structure_level + STRUCTURE_BUFFER_ATR * atr,
            )

            risk_distance = stop_loss - entry

        if not math.isfinite(risk_distance) or risk_distance <= 0:
            return _wait_result(
                "Invalid stop-loss distance.",
                trends,
                reasons,
            )

        if risk_distance > MAX_STOP_ATR * atr:
            return _wait_result(
                "Stop-loss distance is too large relative to ATR.",
                trends,
                reasons,
            )

        # Step 7: Calculate take profit.
        if signal == "BUY":
            take_profit = (
                entry + REWARD_RISK_RATIO * risk_distance
            )
        else:
            take_profit = (
                entry - REWARD_RISK_RATIO * risk_distance
            )

        if not math.isfinite(take_profit) or take_profit <= 0:
            return _wait_result(
                "Invalid take-profit price.",
                trends,
                reasons,
            )

        # Verify price ordering.
        if signal == "BUY":
            valid_plan = stop_loss < entry < take_profit
        else:
            valid_plan = take_profit < entry < stop_loss

        if not valid_plan:
            return _wait_result(
                "Trade plan price ordering is invalid.",
                trends,
                reasons,
            )

        reasons.append(
            f"Confirmed market structure level: {structure_level:.2f}."
        )

        reasons.append(
            "Stop loss validated against ATR and market structure."
        )

        reasons.append(
            f"Estimated risk/reward ratio is 1:{REWARD_RISK_RATIO:.0f}."
        )

        # Step 8: Dynamic confidence.
        confidence = _calculate_confidence(
            signal=signal,
            rsi=rsi,
            volatility_ratio=volatility_ratio,
            entry=entry,
            structure_level=structure_level,
            atr=atr,
            macd_hist=float(m15["macd_hist"]),
        )

        if confidence < 50:
            return _wait_result(
                "Confidence is below the minimum confirmation threshold.",
                trends,
                reasons,
                warnings,
            )

        reasons.append(
            "Dynamic confidence threshold passed."
        )

        return {
            "decision": signal,
            "confidence": confidence,
            "trends": trends,
            "entry": round(entry, 2),
            "stop_loss": round(stop_loss, 2),
            "take_profit": round(take_profit, 2),
            "risk_reward_ratio": REWARD_RISK_RATIO,
            "atr": atr,
            "rsi": rsi,
            "market_structure": float(structure_level),
            "reasons": reasons,
            "warnings": warnings,
            "analysis_only": True,
            "automatic_trading": False,
            "orders_sent": False,
        }

    except (ValueError, TypeError, KeyError, ArithmeticError) as error:
        return _wait_result(
            f"Entry analysis validation failed: {error}",
            warnings=warnings,
        )
