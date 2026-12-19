
"""Fundamental analysis framework for T.A ALPHA - GOLD AI."""

from datetime import datetime, timezone


FUNDAMENTAL_FACTORS = {
    "USD_STRENGTH": "US dollar strength or weakness",
    "FED_POLICY": "Federal Reserve interest rate policy",
    "INFLATION": "US CPI and PCE inflation",
    "EMPLOYMENT": "NFP and unemployment data",
    "BOND_YIELDS": "US Treasury yields",
    "GEOPOLITICS": "Wars, sanctions and global tensions",
    "CENTRAL_BANKS": "Central bank gold purchases",
    "GOLD_ETF": "Gold ETF inflows and outflows",
}


VALID_DIRECTIONS = {
    "BULLISH",
    "BEARISH",
    "NEUTRAL",
    "UNKNOWN",
}


def create_fundamental_report(
    usd_trend=None,
    fed_outlook=None,
    inflation=None,
    employment=None,
    bond_yields=None,
    geopolitics=None,
    central_bank_demand=None,
    gold_etf_flows=None,
):
    """
    Organize verified fundamental information.

    Each supplied factor should be a dictionary:
    {
        "direction": "BULLISH",
        "strength": 0.8,
        "source": "Verified source name",
        "published_at": "2026-12-19T00:00:00+00:00",
        "details": "Brief factual explanation"
    }

    Direction describes the expected effect on gold.
    Strength must be between 0 and 1.
    """

    raw_factors = {
        "USD_STRENGTH": usd_trend,
        "FED_POLICY": fed_outlook,
        "INFLATION": inflation,
        "EMPLOYMENT": employment,
        "BOND_YIELDS": bond_yields,
        "GEOPOLITICS": geopolitics,
        "CENTRAL_BANKS": central_bank_demand,
        "GOLD_ETF": gold_etf_flows,
    }

    analyzed = {}
    missing = []
    invalid = []

    for key, value in raw_factors.items():

        if value is None:
            missing.append(key)
            continue

        if not isinstance(value, dict):
            invalid.append(key)
            continue

        direction = value.get("direction")
        strength = value.get("strength")
        source = value.get("source")
        published_at = value.get("published_at")
        details = value.get("details", "")

        if direction not in VALID_DIRECTIONS:
            invalid.append(key)
            continue

        if direction == "UNKNOWN":
            missing.append(key)
            continue

        if (
            not isinstance(strength, (int, float))
            or isinstance(strength, bool)
            or not 0 <= strength <= 1
        ):
            invalid.append(key)
            continue

        if not isinstance(source, str) or not source.strip():
            invalid.append(key)
            continue

        if not isinstance(published_at, str):
            invalid.append(key)
            continue

        try:
            published_time = datetime.fromisoformat(
                published_at.replace("Z", "+00:00")
            )

            if published_time.tzinfo is None:
                invalid.append(key)
                continue

            if published_time > datetime.now(timezone.utc):
                invalid.append(key)
                continue

        except ValueError:
            invalid.append(key)
            continue

        if not isinstance(details, str):
            invalid.append(key)
            continue

        analyzed[key] = {
            "description": FUNDAMENTAL_FACTORS[key],
            "direction": direction,
            "strength": round(float(strength), 2),
            "source": source.strip(),
            "published_at": published_time.astimezone(
                timezone.utc
            ).isoformat(),
            "details": details.strip(),
        }

    bullish = sum(
        1 for item in analyzed.values()
        if item["direction"] == "BULLISH"
    )

    bearish = sum(
        1 for item in analyzed.values()
        if item["direction"] == "BEARISH"
    )

    neutral = sum(
        1 for item in analyzed.values()
        if item["direction"] == "NEUTRAL"
    )

    total = len(FUNDAMENTAL_FACTORS)
    coverage = round(len(analyzed) / total * 100, 1)

    if invalid:
        status = "INVALID_DATA"
    elif missing:
        status = "PARTIAL"
    else:
        status = "READY_FOR_REVIEW"

    return {
        "timestamp": datetime.now(timezone.utc).isoformat(),
        "market": "XAUUSD",
        "factors": analyzed,
        "missing_factors": missing,
        "invalid_factors": invalid,
        "coverage": coverage,
        "factor_count": len(analyzed),
        "total_factors": total,
        "direction_counts": {
            "bullish": bullish,
            "bearish": bearish,
            "neutral": neutral,
        },
        "status": status,
        "trading_decision": "NOT_AUTHORIZED",
        "warning": (
            "Fundamental data must be verified and evaluated "
            "alongside technical analysis. No automatic trade "
            "decision is permitted."
        ),
    }
