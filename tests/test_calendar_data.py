
"""Tests for the economic calendar data provider."""

import unittest
from datetime import datetime, timezone, timedelta

from analysis.calendar_data import (
    normalize_calendar,
    _parse_timestamp,
    _parse_number,
)

class TestCalendarData(unittest.TestCase):

    def setUp(self):
        self.now = datetime.now(timezone.utc)

        self.payload = {
            "updatedAt": self.now.isoformat(),
            "data": [
                {
                    "source": "bls",
                    "eventName": "CPI (Consumer Price Index)",
                    "importance": "high",
                    "scheduledAt": "2027-01-13T13:30:00.000Z",
                    "previous": "3.7000",
                    "forecast": None,
                    "actual": None,
                    "unit": "% y/y",
                },
                {
                    "source": "bls",
                    "eventName": "Nonfarm Payrolls (Employment Situation)",
                    "importance": "high",
                    "scheduledAt": "2027-01-08T13:30:00.000Z",
                    "previous": "-6.0000",
                    "forecast": None,
                    "actual": None,
                    "unit": "thousands",
                },
                {
                    "source": "bea",
                    "eventName": "Personal Income and Outlays (PCE)",
                    "importance": "high",
                    "scheduledAt": "2026-12-23T13:30:00.000Z",
                    "previous": "3.9000",
                    "forecast": None,
                    "actual": "3.8000",
                    "unit": "% y/y",
                },
                {
                    "source": "fed",
                    "eventName": "FOMC Minutes",
                    "importance": "med",
                    "scheduledAt": "2026-12-30T19:00:00.000Z",
                    "previous": None,
                    "forecast": None,
                    "actual": None,
                    "unit": None,
                },
            ],
        }

    def test_all_four_event_types_are_detected(self):
        result = normalize_calendar(self.payload)

        self.assertEqual(result["status"], "OK")
        self.assertEqual(
            set(result["coverage"]),
            {"CPI", "NFP", "PCE", "FOMC"},
        )
        self.assertEqual(result["event_count"], 4)

    def test_events_are_sorted_by_datetime(self):
        result = normalize_calendar(self.payload)

        dates = [
            event["datetime"]
            for event in result["events"]
        ]

        self.assertEqual(dates, sorted(dates))

    def test_missing_forecast_remains_none(self):
        result = normalize_calendar(self.payload)

        for event in result["events"]:
            self.assertIsNone(event["forecast"])

    def test_actual_and_previous_are_converted(self):
        result = normalize_calendar(self.payload)

        pce = next(
            event for event in result["events"]
            if event["type"] == "PCE"
        )

        self.assertEqual(pce["actual"], 3.8)
        self.assertEqual(pce["previous"], 3.9)

    def test_source_attribution_is_present(self):
        result = normalize_calendar(self.payload)

        self.assertEqual(
            result["attribution"],
            "Data: XOOMAR",
        )

    def test_unknown_events_are_ignored(self):
        payload = self.payload.copy()
        payload["data"] = self.payload["data"] + [
            {
                "eventName": "Initial Jobless Claims",
                "scheduledAt": "2027-01-01T13:30:00Z",
            }
        ]

        result = normalize_calendar(payload)

        self.assertEqual(result["event_count"], 4)

    def test_invalid_event_datetime_is_ignored(self):
        payload = self.payload.copy()
        payload["data"] = [
            {
                "eventName": "CPI (Consumer Price Index)",
                "scheduledAt": "invalid-date",
            }
        ]

        with self.assertRaises(ValueError):
            normalize_calendar(payload)

    def test_missing_update_timestamp_is_rejected(self):
        payload = self.payload.copy()
        payload["updatedAt"] = None

        with self.assertRaises(ValueError):
            normalize_calendar(payload)

    def test_future_update_timestamp_is_rejected(self):
        payload = self.payload.copy()
        payload["updatedAt"] = (
            self.now + timedelta(days=1)
        ).isoformat()

        with self.assertRaises(ValueError):
            normalize_calendar(payload)

    def test_empty_calendar_is_rejected(self):
        payload = self.payload.copy()
        payload["data"] = []

        with self.assertRaises(ValueError):
            normalize_calendar(payload)

    def test_invalid_payload_is_rejected(self):
        with self.assertRaises(ValueError):
            normalize_calendar(None)

    def test_nan_and_infinity_are_rejected(self):
        self.assertIsNone(_parse_number("NaN"))
        self.assertIsNone(_parse_number("Infinity"))
        self.assertIsNone(_parse_number("-Infinity"))

    def test_boolean_is_not_a_number(self):
        self.assertIsNone(_parse_number(True))
        self.assertIsNone(_parse_number(False))

    def test_timezone_is_required(self):
        self.assertIsNone(
            _parse_timestamp("2027-01-13T13:30:00")
        )

    def test_utc_timestamp_is_parsed(self):
        result = _parse_timestamp(
            "2027-01-13T13:30:00Z"
        )

        self.assertIsNotNone(result)
        self.assertEqual(result.tzinfo, timezone.utc)

if __name__ == "__main__":
    unittest.main()
