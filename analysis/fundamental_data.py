
"""Historical US economic data for T.A ALPHA - GOLD AI."""

import json
import urllib.request
from datetime import datetime, timezone


BLS_API_URL = "https://api.bls.gov/publicAPI/v1/timeseries/data/"

BLS_SERIES = {
    "CPI": "CUUR0000SA0",
    "UNEMPLOYMENT": "LNS14000000",
    "NONFARM_PAYROLLS": "CES0000000001",
}


def fetch_bls_data():
    """Fetch and analyze historical US economic indicators."""

    current_year = datetime.now(timezone.utc).year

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
            result = json.loads(response.read().decode("utf-8"))

        if result.get("status") != "REQUEST_SUCCEEDED":
            return {
                "status": "ERROR",
                "reason": str(result.get("message")),
            }

        output = {}

        for series in result["Results"]["series"]:
            series_id = series["seriesID"]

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

            for item in series.get("data", []):
                period = item.get("period", "")

                if not (
                    period.startswith("M")
                    and period[1:].isdigit()
                    and 1 <= int(period[1:]) <= 12
                ):
                    continue

                try:
                    year = int(item["year"])
                    month = int(period[1:])
                    value = float(item["value"])
                except (ValueError, TypeError, KeyError):
                    continue

                observations.append({
                    "year": year,
                    "month": month,
                    "date": f"{year:04d}-{month:02d}",
                    "value": value,
                })

            observations.sort(
                key=lambda x: (x["year"], x["month"])
            )

            # Keep the latest 13 monthly observations.
            observations = observations[-13:]

            if observations:
                output[name] = {
                    "series_id": series_id,
                    "observations": observations,
                    "latest": observations[-1],
                    "previous": (
                        observations[-2]
                        if len(observations) >= 2
                        else None
                    ),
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

            cpi["monthly_change_percent"] = None
            cpi["yearly_change_percent"] = None

            if previous and previous["value"] != 0:
                cpi["monthly_change_percent"] = round(
                    (
                        latest["value"] / previous["value"] - 1
                    ) * 100,
                    3,
                )

            year_ago = next(
                (
                    item for item in cpi["observations"]
                    if item["year"] == latest["year"] - 1
                    and item["month"] == latest["month"]
                ),
                None,
            )

            if year_ago and year_ago["value"] != 0:
                cpi["yearly_change_percent"] = round(
                    (
                        latest["value"] / year_ago["value"] - 1
                    ) * 100,
                    3,
                )

        # Unemployment calculations.
        if "UNEMPLOYMENT" in output:
            unemployment = output["UNEMPLOYMENT"]
            latest = unemployment["latest"]
            previous = unemployment["previous"]

            unemployment["monthly_change_percentage_points"] = None

            if previous:
                unemployment["monthly_change_percentage_points"] = round(
                    latest["value"] - previous["value"],
                    3,
                )

        # Nonfarm payroll calculations.
        if "NONFARM_PAYROLLS" in output:
            payrolls = output["NONFARM_PAYROLLS"]
            latest = payrolls["latest"]
            previous = payrolls["previous"]

            payrolls["monthly_change_thousands"] = None

            if previous:
                payrolls["monthly_change_thousands"] = round(
                    latest["value"] - previous["value"],
                    3,
                )

        return {
            "status": "PARTIAL" if missing else "OK",
            "retrieved_at": datetime.now(timezone.utc).isoformat(),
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
            print("HISTORY COUNT:", len(item["observations"]))

            if name == "CPI":
                print("MONTHLY CHANGE %:", item["monthly_change_percent"])
                print("YEARLY CHANGE %:", item["yearly_change_percent"])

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
