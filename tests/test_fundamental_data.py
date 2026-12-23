
"""Unit tests for T.A ALPHA BLS historical data."""

import unittest
from unittest.mock import patch
from datetime import datetime, timezone
import json

from analysis.fundamental_data import (
    fetch_bls_data,
    BLS_SERIES,
)


def make_observation(year, month, value, notes=None):
    return {
        "year": str(year),
        "period": f"M{month:02d}",
        "value": str(value),
        "footnotes": [
            {"text": note} for note in (notes or [])
        ],
    }


def make_bls_response(data_by_name):
    series = []

    for name, series_id in BLS_SERIES.items():
        series.append({
            "seriesID": series_id,
            "data": data_by_name.get(name, []),
        })

    return {
        "status": "REQUEST_SUCCEEDED",
        "Results": {"series": series},
    }


class FakeResponse:
    def __init__(self, payload):
        self.payload = json.dumps(payload).encode("utf-8")

    def __enter__(self):
        return self

    def __exit__(self, *args):
        return False

    def read(self):
        return self.payload


class TestFundamentalData(unittest.TestCase):

    def setUp(self):
        self.fixed_now = datetime(
            2026, 12, 15, tzinfo=timezone.utc
        )

        self.months = [
            (2026, 11),
            (2026, 10),
            (2026, 9),
            (2026, 8),
            (2026, 7),
            (2026, 6),
            (2026, 5),
            (2026, 4),
            (2026, 3),
            (2026, 2),
            (2026, 1),
            (2025, 12),
            (2025, 11),
        ]

        self.data = {
            "CPI": [
                make_observation(y, m, 330 + i)
                for i, (y, m) in enumerate(
                    reversed(self.months)
                )
            ],
            "UNEMPLOYMENT": [
                make_observation(y, m, 4.0 + i * 0.1)
                for i, (y, m) in enumerate(
                    reversed(self.months)
                )
            ],
            "NONFARM_PAYROLLS": [
                make_observation(y, m, 159000 + i * 10)
                for i, (y, m) in enumerate(
                    reversed(self.months)
                )
            ],
        }

    def run_with_data(self, data):
        payload = make_bls_response(data)

        with patch(
            "analysis.fundamental_data.datetime"
        ) as mock_datetime:
            mock_datetime.now.return_value = self.fixed_now
            mock_datetime.timezone = timezone

            with patch(
                "analysis.fundamental_data.urllib.request.urlopen",
                return_value=FakeResponse(payload),
            ):
                return fetch_bls_data()

    def test_valid_data_returns_ok(self):
        result = self.run_with_data(self.data)

        self.assertEqual(result["status"], "OK")
        self.assertEqual(result["missing"], [])
        self.assertEqual(len(result["data"]), 3)

    def test_history_contains_thirteen_observations(self):
        result = self.run_with_data(self.data)

        for item in result["data"].values():
            self.assertEqual(
                len(item["observations"]), 13
            )

    def test_unavailable_old_observation_is_ignored(self):
        data = {
            key: list(value)
            for key, value in self.data.items()
        }

        data["CPI"].append({
            "year": "2025",
            "period": "M10",
            "value": "-",
            "footnotes": [
                {"text": "Data unavailable"}
            ],
        })

        result = self.run_with_data(data)

        self.assertEqual(result["status"], "OK")
        self.assertEqual(
            result["data"]["CPI"]["latest"]["date"],
            "2026-11",
        )

    def test_nan_observation_is_rejected(self):
        data = {
            key: list(value)
            for key, value in self.data.items()
        }

        data["CPI"].append(
            make_observation(2026, 11, "NaN")
        )

        result = self.run_with_data(data)

        self.assertEqual(result["status"], "OK")
        self.assertIn(
            "2026-11",
            result["data"]["CPI"]["invalid_months"],
        )

    def test_infinite_observation_is_rejected(self):
        data = {
            key: list(value)
            for key, value in self.data.items()
        }

        data["CPI"].append(
            make_observation(2026, 11, "inf")
        )

        result = self.run_with_data(data)

        self.assertEqual(result["status"], "OK")
        self.assertIn(
            "2026-11",
            result["data"]["CPI"]["invalid_months"],
        )

    def test_future_observation_is_rejected(self):
        data = {
            key: list(value)
            for key, value in self.data.items()
        }

        data["CPI"].append(
            make_observation(2027, 1, 340)
        )

        result = self.run_with_data(data)

        self.assertEqual(result["status"], "OK")
        self.assertNotIn(
            "2027-01",
            [
                x["date"]
                for x in result["data"]["CPI"]["observations"]
            ],
        )

    def test_stale_data_is_missing(self):
        old_data = {
            key: [
                make_observation(2026, 8, 100),
                make_observation(2026, 7, 99),
            ]
            for key in BLS_SERIES
        }

        result = self.run_with_data(old_data)

        self.assertEqual(result["status"], "PARTIAL")
        self.assertEqual(
            set(result["missing"]),
            set(BLS_SERIES.keys()),
        )

    def test_non_consecutive_latest_months_are_missing(self):
        data = {
            key: [
                make_observation(2026, 11, 100),
                make_observation(2026, 9, 99),
            ]
            for key in BLS_SERIES
        }

        result = self.run_with_data(data)

        self.assertEqual(result["status"], "PARTIAL")

    def test_preliminary_note_is_preserved(self):
        data = {
            key: list(value)
            for key, value in self.data.items()
        }

        data["NONFARM_PAYROLLS"][-1] = (
            make_observation(
                2026, 11, 159209,
                notes=["preliminary"],
            )
        )

        result = self.run_with_data(data)

        self.assertIn(
            "preliminary",
            result["data"]["NONFARM_PAYROLLS"]["latest"]["notes"],
        )

    def test_cpi_calculations(self):
        data = {
            key: list(value)
            for key, value in self.data.items()
        }

        data["CPI"] = [
            make_observation(2025, 11, 320),
            make_observation(2025, 12, 321),
        ] + [
            make_observation(2026, month, 322 + month)
            for month in range(1, 12)
        ]

        result = self.run_with_data(data)
        cpi = result["data"]["CPI"]

        self.assertEqual(
            cpi["latest"]["date"], "2026-11"
        )

        self.assertEqual(
            cpi["previous"]["date"], "2026-10"
        )

        self.assertAlmostEqual(
            cpi["monthly_change_percent"],
            round((333 / 332 - 1) * 100, 3),
        )

        self.assertAlmostEqual(
            cpi["yearly_change_percent"],
            round((333 / 320 - 1) * 100, 3),
        )

    def test_unemployment_calculation(self):
        data = {
            key: list(value)
            for key, value in self.data.items()
        }

        data["UNEMPLOYMENT"] = [
            make_observation(2026, 10, 4.1),
            make_observation(2026, 11, 4.0),
        ]

        result = self.run_with_data(data)

        self.assertEqual(
            result["data"]["UNEMPLOYMENT"][
                "monthly_change_percentage_points"
            ],
            -0.1,
        )

    def test_payroll_calculation(self):
        data = {
            key: list(value)
            for key, value in self.data.items()
        }

        data["NONFARM_PAYROLLS"] = [
            make_observation(2026, 10, 159215),
            make_observation(2026, 11, 159209),
        ]

        result = self.run_with_data(data)

        self.assertEqual(
            result["data"]["NONFARM_PAYROLLS"][
                "monthly_change_thousands"
            ],
            -6.0,
        )

    def test_api_failure_returns_error(self):
        with patch(
            "analysis.fundamental_data.datetime"
        ) as mock_datetime:
            mock_datetime.now.return_value = self.fixed_now
            mock_datetime.timezone = timezone

            with patch(
                "analysis.fundamental_data.urllib.request.urlopen",
                side_effect=TimeoutError("Connection timeout"),
            ):
                result = fetch_bls_data()

        self.assertEqual(result["status"], "ERROR")
        self.assertIn("reason", result)

    def test_invalid_api_status_returns_error(self):
        payload = {
            "status": "REQUEST_FAILED",
            "message": ["Invalid request"],
        }

        with patch(
            "analysis.fundamental_data.datetime"
        ) as mock_datetime:
            mock_datetime.now.return_value = self.fixed_now
            mock_datetime.timezone = timezone

            with patch(
                "analysis.fundamental_data.urllib.request.urlopen",
                return_value=FakeResponse(payload),
            ):
                result = fetch_bls_data()

        self.assertEqual(result["status"], "ERROR")


if __name__ == "__main__":
    unittest.main()
