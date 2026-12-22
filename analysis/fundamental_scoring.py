"""Fundamental scoring engine for T.A ALPHA - GOLD AI."""

from datetime import datetime, timezone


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

BLS_MAX_AGE_MONTHS = 2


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
    return age is not None and 0 <= age <= max_age


def _macro_factor(name, item, scale):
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
        direction = "NEUTRAL"
        strength = 0.0
        reason = "No meaningful change in the latest observation."

    else:
        strength = min(abs(change) / scale, 1.0)

        # Stronger USD or higher yields generally pressure gold.
        direction = "BEARISH" if change > 0 else "BULLISH"

        reason = (
            f"Latest change: {change}. "
            "Preliminary macroeconomic interpretation."
        )

    return {
        "direction": direction,
        "strength": round(strength, 3),
        "reason": reason,
    }


def _month_age(date_text):
    if not isinstance(date_text, str):
        return None

    try:
        observation_date = datetime.strptime(
            date_text[:7], "%Y-%m"
        ).date()

        today = datetime.now(timezone.utc).date()

        if observation_date > today.replace(day=1):
            return None

        return (
            (today.year - observation_date.year) * 12
            + today.month - observation_date.month
        )

    except ValueError:
        return None


def _extract_bls_values(item):
    if not isinstance(item, dict):
        return None

    latest = item.get("latest")
    previous = item.get("previous")

    # Current BLS format.
    if isinstance(latest, dict) and isinstance(previous, dict):
        latest_value = _number(latest.get("value"))
        previous_value = _number(previous.get("value"))

        latest_date = latest.get("date")
        previous_date = previous.get("date")

        if latest_value is None or previous_value is None:
            return None

        age = _month_age(latest_date)

        if age is None or age > BLS_MAX_AGE_MONTHS:
            return None

        if not isinstance(previous_date, str):
            return None

        if previous_date[:7] >= latest_date[:7]:
            return None

        return {
            "change": latest_value - previous_value,
            "latest_date": latest_date,
            "age_months": age,
        }

    # Alternative format using observations.
    observations = item.get("observations")

    if isinstance(observations, list) and len(observations) >= 2:
        valid = [
            row for row in observations
            if isinstance(row, dict)
            and _number(row.get("value")) is not None
            and isinstance(row.get("date"), str)
        ]

        if len(valid) >= 2:
            latest = valid[-1]
            previous = valid[-2]

            age = _month_age(latest["date"])

            if age is None or age > BLS_MAX_AGE_MONTHS:
                return None

            return {
                "change": (
                    _number(latest["value"])
                    - _number(previous["value"])
                ),
                "latest_date": latest["date"],
                "age_months": age,
            }

    return None


def _bls_factor(name, item):
    extracted = _extract_bls_values(item)

    if extracted is None:
        return None

    change = extracted["change"]

    if name == "UNEMPLOYMENT":
        if abs(change) < 0.000001:
            direction = "NEUTRAL"
            strength = 0.0
            reason = "Unemployment rate was unchanged."

        elif change > 0:
            direction = "BULLISH"
            strength = min(abs(change) / 0.3, 1.0)
            reason = (
                "Unemployment increased; labor weakness "
                "may support gold."
            )

        else:
            direction = "BEARISH"
            strength = min(abs(change) / 0.3, 1.0)
            reason = (
                "Unemployment decreased; labor strength "
                "may pressure gold."
            )

    elif name == "NONFARM_PAYROLLS":
        if abs(change) < 0.000001:
            direction = "NEUTRAL"
            strength = 0.0
            reason = "Payroll employment level was unchanged."

        elif change < 0:
            direction = "BULLISH"
            strength = min(abs(change) / 100.0, 1.0)
            reason = (
                "Payroll employment decreased; "
                "this may indicate labor weakness."
            )

        else:
            direction = "BEARISH"
            strength = min(abs(change) / 100.0, 1.0)
            reason = (
                "Payroll employment increased; "
                "this may indicate labor strength."
            )

    else:
        return None

    return {
        "direction": direction,
        "strength": round(strength, 3),
        "reason": reason,
        "latest_date": extracted["latest_date"],
        "age_months": extracted["age_months"],
    }


def score_fundamental_data(economic_report, macro_report=None):
    """Calculate preliminary economic bias for XAUUSD."""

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

    # FRED macroeconomic indicators.
    macro_specs = {
        "USD_INDEX": 0.5,
        "TREASURY_2Y": 0.15,
        "TREASURY_10Y": 0.15,
        "FED_FUNDS": 0.25,
    }

    for name, scale in macro_specs.items():
        result = _macro_factor(
            name,
            macro_data.get(name),
            scale,
        )

        if result is None:
            warnings.append(
                f"{name}: missing, stale, or invalid data."
            )
            continue

        result["weight"] = WEIGHTS[name]
        factors[name] = result

    # BLS labor indicators.
    for name in ("UNEMPLOYMENT", "NONFARM_PAYROLLS"):
        result = _bls_factor(
            name,
            economic_data.get(name),
        )

        if result is None:
            warnings.append(
                f"{name}: missing, stale, or invalid BLS data."
            )
            continue

        result["weight"] = WEIGHTS[name]
        factors[name] = result

    # CPI is not directional without Fed and yield context.
    cpi = economic_data.get("CPI")

    if isinstance(cpi, dict):
        latest_cpi = cpi.get("latest")
        extracted_cpi = _extract_bls_values(cpi)

        if isinstance(latest_cpi, dict):
            cpi_age = _month_age(latest_cpi.get("date"))

            if cpi_age is not None and cpi_age <= BLS_MAX_AGE_MONTHS:
                factors["CPI"] = {
                    "direction": "UNKNOWN",
                    "strength": 0.0,
                    "weight": WEIGHTS["CPI"],
                    "reason": (
                        "CPI received. Fed expectations and "
                        "market context are required."
                    ),
                }
            else:
                warnings.append("CPI data is stale or invalid.")
        else:
            warnings.append("CPI data is missing.")
    else:
        warnings.append("CPI data is missing.")

    weighted_score = 0.0
    available_weight = 0.0

    for factor in factors.values():
        direction = factor["direction"]

        if direction == "UNKNOWN":
            continue

        sign = (
            1.0 if direction == "BULLISH"
            else -1.0 if direction == "BEARISH"
            else 0.0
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
