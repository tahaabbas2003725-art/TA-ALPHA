
"""Fetch macroeconomic market data from FRED."""

import csv
import io
import urllib.request
from datetime import datetime, timezone


FRED_URL = "https://fred.stlouisfed.org/graph/fredgraph.csv?id="

SERIES = {
    "USD_INDEX": {
        "id": "DTWEXBGS",
        "max_age_days": 10,
    },
    "TREASURY_2Y": {
        "id": "DGS2",
        "max_age_days": 10,
    },
    "TREASURY_10Y": {
        "id": "DGS10",
        "max_age_days": 10,
    },
    "FED_FUNDS": {
        "id": "FEDFUNDS",
        "max_age_days": 60,
    },
}


def fetch_series(series_id, max_age_days):
    url = FRED_URL + series_id

    request = urllib.request.Request(
        url,
        headers={"User-Agent": "TA-ALPHA-GOLD-AI/1.0"},
    )

    with urllib.request.urlopen(request, timeout=30) as response:
        content = response.read().decode("utf-8-sig")

    reader = csv.DictReader(io.StringIO(content))
    rows = []

    for row in reader:
        date_value = row.get("observation_date") or row.get("DATE")
        value_text = row.get(series_id)

        if not date_value or not value_text:
            continue

        if value_text.strip() in ("", "."):
            continue

        try:
            value = float(value_text)
            date = datetime.strptime(
                date_value.strip(), "%Y-%m-%d"
            ).date()
        except (ValueError, TypeError):
            continue

        rows.append({
            "date": date.isoformat(),
            "value": value,
        })

    rows.sort(key=lambda item: item["date"])

    if len(rows) < 2:
        raise ValueError("Not enough valid observations")

    latest = rows[-1]
    previous = rows[-2]

    latest_date = datetime.strptime(
        latest["date"], "%Y-%m-%d"
    ).date()

    age_days = (
        datetime.now(timezone.utc).date() - latest_date
    ).days

    if age_days < 0 or age_days > max_age_days:
        raise ValueError(
            f"Stale or future data: {latest['date']}"
        )

    change = latest["value"] - previous["value"]

    return {
        "status": "OK",
        "series_id": series_id,
        "latest_date": latest["date"],
        "latest_value": latest["value"],
        "previous_date": previous["date"],
        "previous_value": previous["value"],
        "change": round(change, 6),
        "age_days": age_days,
        "source": "FRED",
    }


def fetch_macro_data():
    results = {}
    errors = []

    for name, settings in SERIES.items():
        try:
            results[name] = fetch_series(
                settings["id"],
                settings["max_age_days"],
            )
        except Exception as error:
            results[name] = {
                "status": "UNKNOWN",
                "series_id": settings["id"],
                "error": str(error),
            }
            errors.append(name)

    return {
        "status": "OK" if not errors else "PARTIAL",
        "retrieved_at": datetime.now(
            timezone.utc
        ).isoformat(),
        "source": "FRED",
        "data": results,
        "errors": errors,
    }


if __name__ == "__main__":
    import json

    report = fetch_macro_data()

    print(json.dumps(
        report,
        indent=2,
        ensure_ascii=False,
    ))
