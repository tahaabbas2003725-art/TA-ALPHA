
"""Unit tests for T.A ALPHA - GOLD AI."""

import unittest
import numpy as np
import pandas as pd

from analysis.technical import (
    calculate_indicators,
    analyze_trend,
)

from risk.risk_manager import (
    calculate_position_risk,
    check_daily_limits,
)

from reports.trade_report import generate_trade_report


def create_test_market_data(count=300):
    """Generate deterministic sample OHLC data."""

    close = np.linspace(2600, 2700, count)

    return pd.DataFrame({
        "open": close - 0.5,
        "high": close + 2,
        "low": close - 2,
        "close": close,
        "time": pd.date_range(
            "2026-01-01",
            periods=count,
            freq="h",
        ),
    })


class TestTechnicalAnalysis(unittest.TestCase):

    def test_indicators_are_created(self):
        data = create_test_market_data()
        result = calculate_indicators(data)

        for column in [
            "EMA20",
            "EMA50",
            "EMA200",
            "RSI",
            "MACD",
            "MACD_SIGNAL",
            "ATR",
            "BB_UPPER",
            "BB_LOWER",
        ]:
            self.assertIn(column, result.columns)

    def test_trend_analysis(self):
        data = create_test_market_data()
        result = analyze_trend(data)

        self.assertIn(
            result["trend"],
            [
                "BULLISH",
                "BEARISH",
                "SIDEWAYS_OR_UNCONFIRMED",
            ],
        )

        self.assertTrue(np.isfinite(result["rsi"]))
        self.assertTrue(np.isfinite(result["atr"]))

    def test_insufficient_data_is_rejected(self):
        data = create_test_market_data(100)

        with self.assertRaises(ValueError):
            calculate_indicators(data)

    def test_invalid_prices_are_rejected(self):
        data = create_test_market_data()
        data.loc[10, "close"] = np.nan

        with self.assertRaises(ValueError):
            calculate_indicators(data)


class TestRiskManagement(unittest.TestCase):

    def test_risk_amount(self):
        result = calculate_position_risk(
            balance=1000,
            entry_price=2700,
            stop_loss=2690,
            risk_percent=2,
        )

        self.assertEqual(result["risk_amount"], 20)
        self.assertEqual(result["stop_distance"], 10)

    def test_risk_above_two_percent_is_rejected(self):
        with self.assertRaises(ValueError):
            calculate_position_risk(
                balance=1000,
                entry_price=2700,
                stop_loss=2690,
                risk_percent=3,
            )

    def test_unknown_daily_history_blocks_trading(self):
        result = check_daily_limits(None, None)

        self.assertFalse(result["allowed"])
        self.assertEqual(result["status"], "UNKNOWN")

    def test_two_losses_block_trading(self):
        result = check_daily_limits(2, 2)

        self.assertFalse(result["allowed"])


class TestTradeReport(unittest.TestCase):

    def test_wait_removes_trade_plan(self):
        report = generate_trade_report(
            technical={},
            fundamental={},
            risk={"allowed": False},
            signal="WAIT",
            entry=2700,
            stop_loss=2690,
            take_profit=2720,
            confidence=80,
        )

        self.assertEqual(report["decision"], "WAIT")
        self.assertIsNone(report["trade_plan"]["entry"])
        self.assertEqual(report["confidence_percent"], 0)

    def test_buy_without_risk_permission_becomes_wait(self):
        report = generate_trade_report(
            technical={},
            fundamental={},
            risk={"allowed": False},
            signal="BUY",
            entry=2700,
            stop_loss=2690,
            take_profit=2720,
            confidence=80,
        )

        self.assertEqual(report["decision"], "WAIT")
        self.assertFalse(report["risk_authorized"])

    def test_automatic_trading_is_disabled(self):
        report = generate_trade_report(
            technical={},
            fundamental={},
            risk={"allowed": False},
        )

        self.assertFalse(report["automatic_trading"])
        self.assertFalse(report["orders_sent"])


if __name__ == "__main__":
    unittest.main(verbosity=2)
