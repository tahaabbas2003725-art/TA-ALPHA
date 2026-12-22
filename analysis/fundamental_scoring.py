
"""Fundamental scoring engine for T.A ALPHA - GOLD AI."""

from datetime import datetime, timezone


# Factor weights. Unknown factors are excluded from normalization.
WEIGHTS = {
    "USD_INDEX": 0.20,
    "TREASURY_2Y": 0.15,
    "TREASURY_10Y": 0.15,
    "FED_FUNDS": 0.15,
    "UNEMPLOYMENT": 0.10,
    "NONFARM_PAYROLLS": 0.10,
    "CPI": 0.15,
}

MAX_AGE_DAYS = {
    "USD_INDEX": 10,
    "TREASURY_2Y": 10,
    "TREASURY_10Y": 10,
    "FED_FUNDS": 60,
}


def _number(value):
    try:
        result = float(value)
        if result != result or abs(result) == float("inf"):
            return None
        return result
    except (TypeError, ValueError):
        return None


def _valid_age(item, max_age):
    age = _number(item.get("age_days"))
    if age is None:
        return False
    return 0 <= age <= max_age


def _macro_factor(name, item, scale, positive_is_bearish=True):
    if not isinstance(item, dict):
        return None

    if item.get("status") != "OK":
        return None

    if not _valid_age(item, MAX_AGE_DAYS[name]):
        return None

    change = _number(item.get("change"))
    if change is None:
        return None

    if abs(change) < 0.0000001:
        return {
            "direction": "NEUTRAL",
            "strength": 0.0,
            "reason": "No meaningful change in the latest observation.",
        }

    strength = min(abs(change) / scale, 1.0)

    bearish = change > 0 if positive_is_bearish else change < 0

    direction = "BEARISH" if bearish else "BULLISH"

    return {
        "direction": direction,
        "strength": round(strength, 3),
        "reason": (
            f"Latest change: {change}. "
            "This is a preliminary macroeconomic interpretation."
        ),
    }


def _extract_bls_change(item, factor_name):
    if not isinstance(item, dict):
        return None

    if item.get("status") not in ("OK", "PARTIAL"):
        return None

    # Format used by the earlier BLS data module.
    latest = item.get("latest")
    previous = item.get("previous")

    if isinstance(latest, dict) and isinstance(previous, dict):
        latest_value = _number(latest.get("value"))
        previous_value = _number(previous.get("value"))

        if latest_value is not None and previous_value is not None:
            return latest_value - previous_value

    # Alternative format: latest_value / previous_value.
    latest_value = _number(item.get("latest_value"))
    previous_value = _number(item.get("previous_value"))

    if latest_value is not None and previous_value is not None:
        return latest_value - previous_value

    # Alternative format: explicit change.
    return _number(item.get("change"))


def _bls_factor(name, item):
    change = _extract_bls_change(item, name)

    if change is None:
        return None

    if name == "UNEMPLOYMENT":
        if abs(change) < 0.000001:
            direction = "NEUTRAL"
            strength = 0.0
            reason = "Unemployment rate was unchanged."

        elif change > 0:
            direction = "BULLISH"
            strength = min(abs(change) / 0.3, 1.0)
            reason = "Unemployment increased; labor-market weakness may support gold."

        else:
            direction = "BEARISH"
            strength = min(abs(change) / 0.3, 1.0)
            reason = "Unemployment decreased; labor-market strength may pressure gold."

    elif name == "NONFARM_PAYROLLS":
        if abs(change) < 0.000001:
            direction = "NEUTRAL"
            strength = 0.0
            reason = "Payroll employment level was unchanged."

        elif change < 0:
            direction = "BULLISH"
            strength = min(abs(change) / 100.0, 1.0)
            reason = "Payroll employment decreased; this may indicate labor weakness."

        else:
            direction = "BEARISH"
            strength = min(abs(change) / 100.0, 1.0)
            reason = "Payroll employment increased; this may indicate labor strength."

    else:
        return None

    return {
        "direction": direction,
        "strength": round(strength, 3),
        "reason": reason,
    }


def score_fundamental_data(economic_report, macro_report=None):
    """
    Calculate preliminary economic bias for XAUUSD.

    This function never authorizes or executes trades.
    """

    if not isinstance(economic_report, dict):
        economic_report = {}

    if not isinstance(macro_report, dict):
        macro_report = {}

    economic_data = economic_report.get("data", {})
    macro_data = macro_report.get("data", {})

    if not isinstance(economic_data, dict):
        economic_data = {}

    if not isinstance(macro_data, dict):
        macro_data = {}

    factors = {}
    warnings = []

    macro_specs = {
        "USD_INDEX": (0.5, True),
        "TREASURY_2Y": (0.15, True),
        "TREASURY_10Y": (0.15, True),
        "FED_FUNDS": (0.25, True),
    }

    for name, (scale, positive_is_bearish) in macro_specs.items():
        result = _macro_factor(
            name,
            macro_data.get(name),
            scale,
            positive_is_bearish,
        )

        if result is None:
            warnings.append(f"{name}: missing, stale, or invalid data.")
            continue

        result["weight"] = WEIGHTS[name]
        factors[name] = result

    for name in ("UNEMPLOYMENT", "NONFARM_PAYROLLS"):
        result = _bls_factor(name, economic_data.get(name))

        if result is None:
            warnings.append(f"{name}: missing or invalid BLS data.")
            continue

        result["weight"] = WEIGHTS[name]
        factors[name] = result

    cpi = economic_data.get("CPI")

    if isinstance(cpi, dict) and cpi.get("latest"):
        factors["CPI"] = {
            "direction": "UNKNOWN",
            "strength": 0.0,
            "weight": WEIGHTS["CPI"],
            "reason": (
                "CPI received. Inflation interpretation requires "
                "Fed expectations and market context."
            ),
        }
    else:
        warnings.append("CPI data is missing.")

    weighted_score = 0.0
    available_weight = 0.0

    for factor in factors.values():
        direction = factor["direction"]

        if direction == "UNKNOWN":
            continue

        sign = 1.0 if direction == "BULLISH" else (
            -1.0 if direction == "BEARISH" else 0.0
        )

        weight = factor["weight"]
        contribution = sign * factor["strength"] * weight

        factor["contribution"] = round(contribution, 4)

        weighted_score += contribution
        available_weight += weight

    if available_weight == 0:
        normalized_score = 0.0
        bias = "UNKNOWN"
        status = "INSUFFICIENT_DATA"

    else:
        normalized_score = weighted_score / available_weight

        if normalized_score >= 0.20:
            bias = "BULLISH"
        elif normalized_score <= -0.20:
            bias = "BEARISH"
        else:
            bias = "NEUTRAL"

        status = "OK" if not warnings else "PARTIAL"

    return {
        "timestamp": datetime.now(timezone.utc).isoformat(),
        "market": "XAUUSD",
        "status": status,
        "factor_count": len(factors),
        "available_weight": round(available_weight, 3),
        "score": round(normalized_score, 3),
        "economic_bias": bias,
        "factors": factors,
        "warnings": warnings,
        "trading_decision": "NOT_AUTHORIZED",
        "decision": "WAIT",
        "automatic_trading": False,
        "orders_sent": False,
        "warning": (
            "Preliminary economic bias only. "
            "No BUY or SELL authorization. "
            "Market expectations, data revisions, "
            "technical confirmation and risk checks are required."
        ),
    }


if __name__ == "__main__":
    print("Fundamental scoring engine loaded successfully.")
