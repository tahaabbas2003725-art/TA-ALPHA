
from datetime import datetime, timezone


# Economic factors affecting gold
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
    Organize fundamental information for gold analysis.

    This module does not invent economic data or news.
    Values must come from verified external sources.
    """

    factors = {
        "USD_STRENGTH": usd_trend,
        "FED_POLICY": fed_outlook,
        "INFLATION": inflation,
        "EMPLOYMENT": employment,
        "BOND_YIELDS": bond_yields,
        "GEOPOLITICS": geopolitics,
        "CENTRAL_BANKS": central_bank_demand,
        "GOLD_ETF": gold_etf_flows,
    }

    available = {
        key: value
        for key, value in factors.items()
        if value is not None
    }

    missing = [
        key for key, value in factors.items()
        if value is None
    ]

    return {
        "timestamp": datetime.now(timezone.utc).isoformat(),
        "market": "XAUUSD",
        "factors": available,
        "missing_factors": missing,
        "coverage": round(
            len(available) / len(factors) * 100, 1
        ),
        "status": (
            "PARTIAL"
            if missing else "READY_FOR_REVIEW"
        ),
        "warning": (
            "No trade decision should rely on "
            "unverified or missing fundamental data."
        ),
    }
