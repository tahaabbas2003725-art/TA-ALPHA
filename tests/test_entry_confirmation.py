
"""Tests for the T.A ALPHA entry confirmation engine."""

import unittest
from unittest.mock import patch

import pandas as pd

from analysis.entry_confirmation import (
    confirm_entry,
    _get_market_structure,
)


def make_market_data():
    """Create synthetic OHLC candles with confirmed swing levels."""

    rows = []

    for i in range(250):
        rows.append({
            "open": 2024.95,
            "high": 2026.0,
            "low": 2024.0,
            "close": 2025.0,
        })

    # Confirmed swing support.
    rows[-12]["low"] = 2020.0

    # Confirmed swing resistance.
    rows[-6]["high"] = 2030.0

    return pd.DataFrame(rows)


def make_analysis(
    trend="BULLISH",
    close=2025.0,
    rsi=60.0,
    macd=2.0,
    macd_signal=1.0,
    macd_hist=1.0,
    atr=2.0,
):
    return {
        "trend": trend,
        "close": close,
        "rsi": rsi,
        "macd": macd,
        "macd_signal": macd_signal,
        "macd_hist": macd_hist,
        "atr": atr,
    }


class TestEntryConfirmation(unittest.TestCase):

    def setUp(self):
        self.h4_data = make_market_data()
        self.h1_data = make_market_data()
        self.m15_data = make_market_data()

        self.bullish = make_analysis()

        self.bearish = make_analysis(
            trend="BEARISH",
            rsi=40.0,
            macd=-2.0,
            macd_signal=-1.0,
            macd_hist=-1.0,
        )

    def run_engine(self, h4, h1, m15):
        with patch(
            "analysis.entry_confirmation.analyze_trend",
            side_effect=[h4, h1, m15],
        ):
            return confirm_entry(
                self.h4_data,
                self.h1_data,
                self.m15_data,
            )

    def test_bullish_alignment(self):
        result = self.run_engine(
            self.bullish,
            self.bullish,
            self.bullish,
        )

        self.assertEqual(result["decision"], "BUY")
        self.assertGreater(result["confidence"], 0)
        self.assertLessEqual(result["confidence"], 100)

    def test_bearish_alignment(self):
        result = self.run_engine(
            self.bearish,
            self.bearish,
            self.bearish,
        )

        self.assertEqual(result["decision"], "SELL")

    def test_mixed_trends_return_wait(self):
        result = self.run_engine(
            self.bullish,
            self.bearish,
            self.bullish,
        )

        self.assertEqual(result["decision"], "WAIT")
        self.assertEqual(result["confidence"], 0.0)

    def test_sideways_trend_returns_wait(self):
        sideways = make_analysis(trend="SIDEWAYS")

        result = self.run_engine(
            sideways,
            sideways,
            sideways,
        )

        self.assertEqual(result["decision"], "WAIT")

    def test_macd_disagreement_returns_wait(self):
        weak_momentum = make_analysis(
            macd=0.5,
            macd_signal=1.0,
            macd_hist=-0.5,
        )

        result = self.run_engine(
            self.bullish,
            self.bullish,
            weak_momentum,
        )

        self.assertEqual(result["decision"], "WAIT")

    def test_rsi_outside_buy_range_returns_wait(self):
        overbought = make_analysis(rsi=75.0)

        result = self.run_engine(
            self.bullish,
            self.bullish,
            overbought,
        )

        self.assertEqual(result["decision"], "WAIT")

    def test_rsi_boundary_returns_wait(self):
        boundary = make_analysis(rsi=50.0)

        result = self.run_engine(
            self.bullish,
            self.bullish,
            boundary,
        )

        self.assertEqual(result["decision"], "WAIT")

    def test_invalid_atr_returns_wait(self):
        invalid_atr = make_analysis(atr=0.0)

        with self.assertRaises(ValueError):
            self.run_engine(
                invalid_atr,
                self.bullish,
                self.bullish,
            )

    def test_invalid_rsi_returns_wait(self):
        invalid_rsi = make_analysis(rsi=150.0)

        with self.assertRaises(ValueError):
            self.run_engine(
                self.bullish,
                invalid_rsi,
                self.bullish,
            )

    def test_missing_analysis_field_raises_error(self):
        invalid = make_analysis()
        del invalid["macd_hist"]

        with self.assertRaises(ValueError):
            self.run_engine(
                invalid,
                self.bullish,
                self.bullish,
            )

    def test_no_automatic_execution(self):
        result = self.run_engine(
            self.bullish,
            self.bullish,
            self.bullish,
        )

        self.assertTrue(result["analysis_only"])
        self.assertFalse(result["automatic_trading"])
        self.assertFalse(result["orders_sent"])

    def test_buy_stop_and_target_are_correct(self):
        result = self.run_engine(
            self.bullish,
            self.bullish,
            self.bullish,
        )

        self.assertEqual(result["decision"], "BUY")

        self.assertLess(
            result["stop_loss"],
            result["entry"],
        )

        self.assertGreater(
            result["take_profit"],
            result["entry"],
        )

        self.assertEqual(
            result["risk_reward_ratio"],
            2.0,
        )

    def test_sell_stop_and_target_are_correct(self):
        result = self.run_engine(
            self.bearish,
            self.bearish,
            self.bearish,
        )

        self.assertEqual(result["decision"], "SELL")

        self.assertGreater(
            result["stop_loss"],
            result["entry"],
        )

        self.assertLess(
            result["take_profit"],
            result["entry"],
        )

        self.assertEqual(
            result["risk_reward_ratio"],
            2.0,
        )

    # Market structure tests.

    def test_buy_market_structure_finds_support(self):
        data = make_market_data()

        support = _get_market_structure(
            data,
            "BUY",
        )

        self.assertEqual(support, 2020.0)

    def test_sell_market_structure_finds_resistance(self):
        data = make_market_data()

        resistance = _get_market_structure(
            data,
            "SELL",
        )

        self.assertEqual(resistance, 2030.0)

    def test_unknown_trend_returns_wait(self):
        unknown = make_analysis(
            trend="SIDEWAYS_OR_UNCONFIRMED"
        )

        result = self.run_engine(
            unknown,
            unknown,
            unknown,
        )

        self.assertEqual(result["decision"], "WAIT")

    def test_missing_market_structure_column_raises_error(self):
        data = make_market_data().drop(
            columns=["high"]
        )

        with self.assertRaises(ValueError):
            _get_market_structure(data, "BUY")

    def test_insufficient_market_structure_data_raises_error(self):
        data = make_market_data().tail(10)

        with self.assertRaises(ValueError):
            _get_market_structure(data, "BUY")

    def test_invalid_market_structure_direction_raises_error(self):
        data = make_market_data()

        with self.assertRaises(ValueError):
            _get_market_structure(data, "HOLD")


if __name__ == "__main__":
    unittest.main()
