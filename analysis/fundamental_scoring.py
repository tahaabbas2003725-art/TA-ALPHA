
"""Fundamental scoring engine for T.A ALPHA - GOLD AI."""

from datetime import datetime, timezone


def score_fundamental_data(economic_report):
    """
    Evaluate US economic data for its potential effect on gold.

    This is an economic assessment only.
    It does not authorize BUY or SELL decisions.
    """

    if not isinstance(economic_report, dict):
        return {
            "status": "INVALID_DATA",
            "decision": "WAIT",
            "reason": "Invalid economic report.",
        }

    if economic_report.get("status") not in ("OK", "PARTIAL"):
        return {
            "status": "UNAVAILABLE",
            "decision": "WAIT",
            "reason": "Economic data is unavailable.",
        }

    data = economic_report.get("data", {})

    if not isinstance(data, dict):
        return {
            "status": "INVALID_DATA",
            "decision": "WAIT",
            "reason": "Invalid economic data structure.",
        }

    score = 0.0
    factors = {}
    warnings = []

    def add_factor(name, direction, strength, reason, weight):
        nonlocal score

        contribution = 0.0

        if direction == "BULLISH":
            contribution = strength * weight
        elif direction == "BEARISH":
            contribution = -strength * weight

        score += contribution

        factors[name] = {
            "direction": direction,
            "strength": round(strength, 2),
            "weight": weight,
            "contribution": round(contribution, 3),
            "reason": reason,
        }

    # 1. Unemployment:
    # Rising unemployment may weaken the labor market
    # and increase expectations of monetary easing.
    unemployment = data.get("UNEMPLOYMENT")

    if unemployment:
        latest = unemployment.get("latest")
        previous = unemployment.get("previous")

        if latest and previous:
            change = latest["value"] - previous["value"]

            if change > 0:
                add_factor(
                    "UNEMPLOYMENT",
                    "BULLISH",
                    min(abs(change) / 0.3, 1.0),
                    "Unemployment increased; this may weaken the labor market.",
                    0.30,
                )
            elif change < 0:
                add_factor(
                    "UNEMPLOYMENT",
                    "BEARISH",
                    min(abs(change) / 0.3, 1.0),
                    "Unemployment decreased; this may indicate labor-market strength.",
                    0.30,
                )
            else:
                add_factor(
                    "UNEMPLOYMENT",
                    "NEUTRAL",
                    0.0,
                    "Unemployment was unchanged.",
                    0.30,
                )
        else:
            warnings.append("Insufficient unemployment history.")
    else:
        warnings.append("Unemployment data is missing.")

    # 2. Nonfarm payrolls:
    # Falling payroll growth may indicate labor-market weakness.
    payrolls = data.get("NONFARM_PAYROLLS")

    if payrolls:
        latest = payrolls.get("latest")
        previous = payrolls.get("previous")

        if latest and previous:
            change = latest["value"] - previous["value"]

            if change < 0:
                add_factor(
                    "NONFARM_PAYROLLS",
                    "BULLISH",
                    min(abs(change) / 100.0, 1.0),
                    "Payroll employment decreased compared with the previous month.",
                    0.30,
                )
            elif change > 0:
                add_factor(
                    "NONFARM_PAYROLLS",
                    "BEARISH",
                    min(abs(change) / 100.0, 1.0),
                    "Payroll employment increased compared with the previous month.",
                    0.30,
                )
            else:
                add_factor(
                    "NONFARM_PAYROLLS",
                    "NEUTRAL",
                    0.0,
                    "Payroll employment was unchanged.",
                    0.30,
                )
        else:
            warnings.append("Insufficient payroll history.")
    else:
        warnings.append("Payroll data is missing.")

    # 3. CPI:
    # Inflation has multiple possible effects on gold.
    # Without Fed expectations and Treasury yields,
    # CPI alone cannot establish a reliable gold direction.
    cpi = data.get("CPI")

    if cpi and cpi.get("latest"):
        add_factor(
            "CPI",
            "UNKNOWN",
            0.0,
            "Inflation data received; Fed and yield context is required.",
            0.40,
        )
    else:
        warnings.append("CPI data is missing.")

    available_labor_factors = sum(
        1 for name in ("UNEMPLOYMENT", "NONFARM_PAYROLLS")
        if name in factors
    )

    if available_labor_factors == 0:
        status = "INSUFFICIENT_DATA"
        direction = "UNKNOWN"
    else:
        status = "PARTIAL"
        if score > 0.15:
            direction = "BULLISH"
        elif score < -0.15:
            direction = "BEARISH"
        else:
            direction = "NEUTRAL"

    return {
        "timestamp": datetime.now(timezone.utc).isoformat(),
        "market": "XAUUSD",
        "status": status,
        "factor_count": len(factors),
        "score": round(score, 3),
        "maximum_absolute_score": 0.60,
        "economic_bias": direction,
        "factors": factors,
        "warnings": warnings,
        "trading_decision": "NOT_AUTHORIZED",
        "decision": "WAIT",
        "automatic_trading": False,
        "warning": (
            "Economic bias is preliminary. "
            "Fed policy, USD strength, Treasury yields, "
            "market expectations and technical confirmation "
            "are still required."
        ),
    }


if __name__ == "__main__":
    print(
        "Fundamental scoring engine loaded successfully."
    )
