
"""Historical US economic data for T.A ALPHA - GOLD AI."""

import json
import math
import urllib.request
from datetime import datetime, timezone


BLS_API_URL = "https://api.bls.gov/publicAPI/v1/timeseries/data/"

BLS_SERIES = {
    "CPI": "CUUR0000SA0",
    "UNEMPLOYMENT": "LNS14000000",
    "NONFARM_PAYROLLS": "CES0000000001",
}

MAX_DATA_AGE_MONTHS = 2
HISTORY_MONTHS = 13


def _month_index(year, month):
    return year * 12 + month


def _valid_observation(item, current_year, current_month):
    """Validate one monthly BLS observation."""

    try:
        year = int(item["year"])
        period = str(item["period"])
        value = float(item["value"])

        if not period.startswith("M"):
            return None

        if not period[1:].isdigit():
            return None

        month = int(period[1:])

    except (ValueError, TypeError, KeyError, IndexError):
        return None

    if not 1 <= month <= 12:
        return None

    if not math.isfinite(value):
        return None

    if _month_index(year, month) > _month_index(
        current_year, current_month
    ):
        return None

    footnotes = item.get("footnotes", [])
    notes = [
        note.get("text", "")
        for note in footnotes
        if isinstance(note, dict) and note.get("text")
    ]

    return {
        "year": year,
        "month": month,
        "date": f"{year:04d}-{month:02d}",
        "value": value,
        "notes": notes,
    }


def _month_age(observation, current_year, current_month):
    return (
        _month_index(current_year, current_month)
        - _month_index(
            observation["year"],
            observation["month"],
        )
    )


def fetch_bls_data():
    """Fetch and validate historical US economic indicators."""

    now = datetime.now(timezone.utc)
    current_year = now.year
    current_month = now.month

    payload = {
        "seriesid": list(BLS_SERIES.values()),
        "startyear": str(current_year - 2),
        "endyear": str(current_year),
    }

    request = urllib.request.Request(
        BLS_API_URL,
        data=json.dumps(payload).encode("utf-8"),
        headers={"Content-Type": "application/json"},
        method="POST",
    )

    try:
        with urllib.request.urlopen(request, timeout=30) as response:
            result = json.loads(
                response.read().decode("utf-8")
            )

        if result.get("status") != "REQUEST_SUCCEEDED":
            return {
                "status": "ERROR",
                "reason": str(result.get("message")),
            }

        series_list = result.get("Results", {}).get("series")

        if not isinstance(series_list, list):
            return {
                "status": "ERROR",
                "reason": "Invalid BLS response structure.",
            }

        output = {}

        for series in series_list:
            series_id = series.get("seriesID")

            name = next(
                (
                    key for key, value in BLS_SERIES.items()
                    if value == series_id
                ),
                None,
            )

            if name is None:
                continue

            observations = []
            seen_months = set()
            invalid_months = []

            for item in series.get("data", []):
                period = str(item.get("period", ""))

                # Ignore annual averages and non-monthly periods.
                if not (
                    period.startswith("M")
                    and period[1:].isdigit()
                    and 1 <= int(period[1:]) <= 12
                ):
                    continue

                year_text = item.get("year")

                try:
                    year = int(year_text)
                    month = int(period[1:])
                except (ValueError, TypeError):
                    invalid_months.append(
                        f"{year_text}-{period}"
                    )
                    continue

                date = f"{year:04d}-{month:02d}"

                # Ignore unavailable historical observations.
                try:
                    float(item.get("value"))
                except (ValueError, TypeError):
                    continue

                observation = _valid_observation(
                    item,
                    current_year,
                    current_month,
                )

                if observation is None:
                    invalid_months.append(date)
                    continue

                if date in seen_months:
                    invalid_months.append(date)
                    continue

                seen_months.add(date)
                observations.append(observation)

            observations.sort(
                key=lambda x: (x["year"], x["month"])
            )

            observations = observations[-HISTORY_MONTHS:]

            if len(observations) < 2:
                continue

            latest = observations[-1]
            previous = observations[-2]

            latest_age = _month_age(
                latest,
                current_year,
                current_month,
            )

            consecutive = (
                _month_index(latest["year"], latest["month"])
                - _month_index(previous["year"], previous["month"])
                == 1
            )

            if latest_age > MAX_DATA_AGE_MONTHS:
                continue

            if not consecutive:
                continue

            output[name] = {
                "series_id": series_id,
                "observations": observations,
                "latest": latest,
                "previous": previous,
                "age_months": latest_age,
                "invalid_months": invalid_months,
            }

        missing = [
            name for name in BLS_SERIES
            if name not in output
        ]

        # CPI calculations.
        if "CPI" in output:
            cpi = output["CPI"]
            latest = cpi["latest"]
            previous = cpi["previous"]

            cpi["monthly_change_percent"] = (
                round(
                    (
                        latest["value"] / previous["value"] - 1
                    ) * 100,
                    3,
                )
                if previous["value"] != 0
                else None
            )

            year_ago = next(
                (
                    item for item in cpi["observations"]
                    if item["year"] == latest["year"] - 1
                    and item["month"] == latest["month"]
                ),
                None,
            )

            cpi["yearly_change_percent"] = (
                round(
                    (
                        latest["value"] / year_ago["value"] - 1
                    ) * 100,
                    3,
                )
                if year_ago and year_ago["value"] != 0
                else None
            )

        # Unemployment calculations.
        if "UNEMPLOYMENT" in output:
            unemployment = output["UNEMPLOYMENT"]

            unemployment["monthly_change_percentage_points"] = round(
                unemployment["latest"]["value"]
                - unemployment["previous"]["value"],
                3,
            )

        # Nonfarm payroll calculations.
        if "NONFARM_PAYROLLS" in output:
            payrolls = output["NONFARM_PAYROLLS"]

            payrolls["monthly_change_thousands"] = round(
                payrolls["latest"]["value"]
                - payrolls["previous"]["value"],
                3,
            )

        return {
            "status": "PARTIAL" if missing else "OK",
            "retrieved_at": now.isoformat(),
            "source": "US Bureau of Labor Statistics",
            "data": output,
            "missing": missing,
        }

    except Exception as error:
        return {
            "status": "ERROR",
            "reason": str(error),
        }


if __name__ == "__main__":
    report = fetch_bls_data()

    print("=" * 50)
    print("T.A ALPHA - ECONOMIC HISTORY")
    print("=" * 50)
    print("STATUS:", report["status"])

    if report["status"] in ("OK", "PARTIAL"):
        for name, item in report["data"].items():
            print("\nINDICATOR:", name)
            print("LATEST:", item["latest"])
            print("PREVIOUS:", item["previous"])
            print("AGE MONTHS:", item["age_months"])
            print("HISTORY COUNT:", len(item["observations"]))
            print("INVALID MONTHS:", item["invalid_months"])

            if name == "CPI":
                print(
                    "MONTHLY CHANGE %:",
                    item["monthly_change_percent"],
                )
                print(
                    "YEARLY CHANGE %:",
                    item["yearly_change_percent"],
                )

            elif name == "UNEMPLOYMENT":
                print(
                    "MONTHLY CHANGE (POINTS):",
                    item["monthly_change_percentage_points"],
                )

            elif name == "NONFARM_PAYROLLS":
                print(
                    "MONTHLY CHANGE (THOUSANDS):",
                    item["monthly_change_thousands"],
                )

        print("\nMISSING:", report["missing"])

    else:
        print("ERROR:", report["reason"])
