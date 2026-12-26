
"""Tests for T.A ALPHA economic calendar."""

import unittest
from datetime import datetime, timezone, timedelta

from analysis.economic_calendar import (
    analyze_calendar,
    analyze_calendar_report,
    compare_event_data,
)


class TestEconomicCalendar(unittest.TestCase):

    def setUp(self):
        self.now = datetime(
            2026, 12, 24, 12, 0,
            tzinfo=timezone.utc,
        )

    def make_event(self, event_type="CPI", minutes=20):
        return {
            "type": event_type,
            "datetime": (
                self.now + timedelta(minutes=minutes)
            ).isoformat(),
        }

    def make_calendar_report(
        self,
        events=None,
        updated_at=None,
        retrieved_at=None,
    ):
        return {
            "status": "OK",
            "source": "XOOMAR",
            "updated_at": (
                updated_at or self.now.isoformat()
            ),
            "retrieved_at": (
                retrieved_at or self.now.isoformat()
            ),
            "events": (
                events if events is not None
                else [self.make_event("CPI", 120)]
            ),
        }

    # Basic event risk tests

    def test_fomc_approaching_is_critical(self):
        event = self.make_event("FOMC", 20)
        event["source_title"] = "FOMC Interest Rate Decision"

        report = analyze_calendar(
            [event],
            now=self.now,
        )

        self.assertEqual(report["highest_risk"], "CRITICAL")
        self.assertEqual(report["decision"], "WAIT")

    def test_fomc_minutes_approaching_is_high(self):
        event = self.make_event("FOMC", 20)
        event["source_title"] = "FOMC Minutes"

        report = analyze_calendar(
            [event],
            now=self.now,
        )

        self.assertEqual(report["highest_risk"], "HIGH")
        self.assertEqual(report["decision"], "WAIT")
        self.assertEqual(
            report["events"][0]["subtype"],
            "MINUTES",
        )

    def test_fomc_policy_decision_is_critical(self):
        event = self.make_event("FOMC", 20)
        event["source_title"] = "FOMC Interest Rate Decision"

        report = analyze_calendar(
            [event],
            now=self.now,
        )

        self.assertEqual(report["highest_risk"], "CRITICAL")
        self.assertEqual(
            report["events"][0]["subtype"],
            "POLICY_DECISION",
        )

    def test_cpi_approaching_is_high(self):
        report = analyze_calendar(
            [self.make_event("CPI", 20)],
            now=self.now,
        )

        self.assertEqual(report["highest_risk"], "HIGH")
        self.assertEqual(report["decision"], "WAIT")

    def test_event_after_release_is_critical(self):
        report = analyze_calendar(
            [self.make_event("CPI", -10)],
            now=self.now,
        )

        self.assertEqual(report["highest_risk"], "CRITICAL")
        self.assertEqual(report["decision"], "WAIT")

    def test_event_after_protection_window_is_low(self):
        report = analyze_calendar(
            [self.make_event("CPI", -40)],
            now=self.now,
        )

        self.assertEqual(report["highest_risk"], "LOW")
        self.assertEqual(
            report["decision"],
            "CONTINUE_ANALYSIS",
        )

    def test_event_outside_warning_window_is_low(self):
        report = analyze_calendar(
            [self.make_event("NFP", 120)],
            now=self.now,
        )

        self.assertEqual(report["highest_risk"], "LOW")

    def test_all_supported_events_are_accepted(self):
        events = [
            self.make_event("CPI", 120),
            self.make_event("PCE", 120),
            self.make_event("NFP", 120),
            self.make_event("FOMC", 120),
        ]

        report = analyze_calendar(
            events,
            now=self.now,
        )

        self.assertEqual(report["event_count"], 4)
        self.assertEqual(report["status"], "OK")

    # Invalid event tests

    def test_unknown_event_is_ignored(self):
        event = {
            "type": "UNKNOWN",
            "datetime": self.now.isoformat(),
        }

        report = analyze_calendar(
            [event],
            now=self.now,
        )

        self.assertEqual(report["event_count"], 0)
        self.assertTrue(report["warnings"])

    def test_invalid_datetime_is_ignored(self):
        event = {
            "type": "CPI",
            "datetime": "invalid-date",
        }

        report = analyze_calendar(
            [event],
            now=self.now,
        )

        self.assertEqual(report["event_count"], 0)
        self.assertTrue(report["warnings"])

    def test_timezone_is_required(self):
        event = {
            "type": "CPI",
            "datetime": "2026-12-24T12:20:00",
        }

        report = analyze_calendar(
            [event],
            now=self.now,
        )

        self.assertEqual(report["event_count"], 0)

    # Calendar provider validation tests

    def test_valid_calendar_report_is_analyzed(self):
        report = analyze_calendar_report(
            self.make_calendar_report(),
            now=self.now,
        )

        self.assertEqual(report["status"], "OK")
        self.assertTrue(report["calendar_data_valid"])
        self.assertEqual(
            report["decision"],
            "CONTINUE_ANALYSIS",
        )

    def test_provider_error_forces_wait(self):
        calendar = self.make_calendar_report()
        calendar["status"] = "ERROR"

        report = analyze_calendar_report(
            calendar,
            now=self.now,
        )

        self.assertEqual(report["decision"], "WAIT")
        self.assertEqual(report["highest_risk"], "UNKNOWN")
        self.assertFalse(report["calendar_data_valid"])

    def test_empty_calendar_forces_wait(self):
        report = analyze_calendar_report(
            self.make_calendar_report(events=[]),
            now=self.now,
        )

        self.assertEqual(report["decision"], "WAIT")
        self.assertEqual(report["highest_risk"], "UNKNOWN")

    def test_stale_calendar_forces_wait(self):
        old_time = (
            self.now - timedelta(hours=49)
        ).isoformat()

        report = analyze_calendar_report(
            self.make_calendar_report(
                retrieved_at=old_time
            ),
            now=self.now,
        )

        self.assertEqual(report["status"], "STALE")
        self.assertEqual(report["decision"], "WAIT")
        self.assertFalse(report["calendar_data_valid"])

    def test_future_calendar_timestamp_forces_wait(self):
        future_time = (
            self.now + timedelta(hours=1)
        ).isoformat()

        report = analyze_calendar_report(
            self.make_calendar_report(
                retrieved_at=future_time
            ),
            now=self.now,
        )

        self.assertEqual(report["decision"], "WAIT")
        self.assertFalse(report["calendar_data_valid"])

    def test_missing_calendar_timestamp_forces_wait(self):
        calendar = self.make_calendar_report()
        calendar["updated_at"] = None

        report = analyze_calendar_report(
            calendar,
            now=self.now,
        )

        self.assertEqual(report["decision"], "WAIT")
        self.assertFalse(report["calendar_data_valid"])

    def test_invalid_calendar_report_forces_wait(self):
        report = analyze_calendar_report(
            None,
            now=self.now,
        )

        self.assertEqual(report["decision"], "WAIT")
        self.assertEqual(report["highest_risk"], "UNKNOWN")

    # Trading safety tests

    def test_automatic_trading_is_disabled(self):
        report = analyze_calendar(
            [self.make_event("FOMC", 20)],
            now=self.now,
        )

        self.assertFalse(report["automatic_trading"])
        self.assertFalse(report["orders_sent"])
        self.assertEqual(
            report["trading_decision"],
            "NOT_AUTHORIZED",
        )

    def test_calendar_report_never_authorizes_trading(self):
        report = analyze_calendar_report(
            self.make_calendar_report(),
            now=self.now,
        )

        self.assertFalse(report["automatic_trading"])
        self.assertFalse(report["orders_sent"])
        self.assertEqual(
            report["trading_decision"],
            "NOT_AUTHORIZED",
        )

    # Economic data comparison tests

    def test_compare_event_data(self):
        result = compare_event_data(3.2, 3.0, 3.1)

        self.assertEqual(result["status"], "OK")
        self.assertAlmostEqual(result["surprise"], 0.2)
        self.assertAlmostEqual(
            result["previous_change"],
            0.1,
        )

    def test_missing_actual_returns_unknown(self):
        result = compare_event_data(None, 3.0, 3.1)

        self.assertEqual(result["status"], "UNKNOWN")
        self.assertIsNone(result["surprise"])

    def test_missing_previous_is_supported(self):
        result = compare_event_data(3.2, 3.0, None)

        self.assertEqual(result["status"], "OK")
        self.assertIsNone(result["previous_change"])

    def test_boolean_values_are_rejected(self):
        with self.assertRaises(ValueError):
            compare_event_data(True, 3.0, 3.1)

    def test_negative_warning_window_is_rejected(self):
        with self.assertRaises(ValueError):
            analyze_calendar(
                [],
                now=self.now,
                before_minutes=-10,
            )


if __name__ == "__main__":
    unittest.main()
