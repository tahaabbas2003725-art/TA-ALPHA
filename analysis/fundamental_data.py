
"""Free US economic data collector for T.A ALPHA - GOLD AI."""

import json
import urllib.request
from datetime import datetime, timezone


BLS_API_URL = (
    "https://api.bls.gov/publicAPI/v1/timeseries/data/"
)

BLS_SERIES = {
    "CPI": "CUUR0000SA0",
    "UNEMPLOYMENT": "LNS14000000",
    "NONFARM_PAYROLLS": "CES0000000001",
}


def fetch_bls_data():
    """Fetch official US CPI, unemployment and payroll data."""

    payload = {
        "seriesid": list(BLS_SERIES.values())
    }

    request = urllib.request.Request(
        BLS_API_URL,
        data=json.dumps(payload).encode("utf-8"),
        headers={
            "Content-Type": "application/json",
            "User-Agent": "TA-ALPHA-GOLD-AI/1.0",
        },
        method="POST",
    )

    try:
        with urllib.request.urlopen(
            request,
            timeout=25,
        ) as response:
            result = json.loads(
                response.read().decode("utf-8")
            )

        if result.get("status") != "REQUEST_SUCCEEDED":
            return {
                "status": "ERROR",
                "reason": str(result.get("message")),
                "source": "US Bureau of Labor Statistics",
            }

        series_results = result["Results"]["series"]

        output = {}

        for series in series_results:

            series_id = series["seriesID"]

            factor_name = next(
                (
                    name
                    for name, code in BLS_SERIES.items()
                    if code == series_id
                ),
                None,
            )

            if factor_name is None:
                continue

            observations = []

            for item in series.get("data", []):

                period = item.get("period", "")

                # Ignore annual averages and non-monthly periods.
                if not (
                    period.startswith("M")
                    and period[1:].isdigit()
                    and 1 <= int(period[1:]) <= 12
                ):
                    continue

                try:
                    value = float(item["value"])
                    year = int(item["year"])
                    month = int(period[1:])
                except (ValueError, TypeError, KeyError):
                    continue

                observations.append({
                    "year": year,
                    "month": month,
                    "period": item.get("periodName"),
                    "value": value,
                    "observation_date": (
                        f"{year:04d}-{month:02d}"
                    ),
                    "footnotes": item.get("footnotes", []),
                })

            observations.sort(
                key=lambda item: (
                    item["year"],
                    item["month"],
                ),
                reverse=True,
            )

            if observations:
                output[factor_name] = {
                    "series_id": series_id,
                    "latest": observations[0],
                    "previous": (
                        observations[1]
                        if len(observations) > 1
                        else None
                    ),
                    "source": (
                        "US Bureau of Labor Statistics (BLS)"
                    ),
                }

        missing = [
            name
            for name in BLS_SERIES
            if name not in output
        ]

        return {
            "status": "PARTIAL" if missing else "OK",
            "retrieved_at": datetime.now(
                timezone.utc
            ).isoformat(),
            "source": "US Bureau of Labor Statistics",
            "data": output,
            "missing": missing,
        }

    except Exception as error:
        return {
            "status": "ERROR",
            "reason": str(error),
            "source": "US Bureau of Labor Statistics",
        }


if __name__ == "__main__":

    report = fetch_bls_data()

    print("=" * 50)
    print("T.A ALPHA - US ECONOMIC DATA")
    print("=" * 50)

    print("STATUS:", report["status"])

    if report["status"] in ("OK", "PARTIAL"):

        for name, item in report["data"].items():

            latest = item["latest"]

            print("\nINDICATOR:", name)
            print("VALUE:", latest["value"])
            print("PERIOD:", latest["observation_date"])
            print("SOURCE:", item["source"])

            if item["previous"]:
                print(
                    "PREVIOUS:",
                    item["previous"]["value"],
                )

        if report["missing"]:
            print("\nMISSING:", report["missing"])

    else:
        print("ERROR:", report["reason"])
