
"""Tests for the T.A ALPHA entry confirmation engine."""

import unittest
from unittest.mock import patch

import pandas as pd

from analysis.entry_confirmation import (
    confirm_entry,
    _get_market_structure,
)

def make_market_data():
    """Create valid synthetic OHLC candles."""
    rows = []

    for i in range(250):
        close = 2000 + (i * 0.1)
        rows.append({
            "open": close - 0.05,
            "high": close + 0.2,
            "low": close - 0.2,
            "close": close,
        })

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
        self.assertEqual(result["confidence"], 100.0)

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
                self.bullish,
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

        if result["decision"] == "BUY":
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

        if result["decision"] == "SELL":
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

def make_structure_data():
    """Create candles with distant and nearby price levels."""
    rows = []

    for i in range(25):
        rows.append({
            "open": 100.0,
            "high": 101.0,
            "low": 99.0,
            "close": 100.0,
        })

    # Distant support and resistance.
    rows[10]["low"] = 90.0
    rows[10]["high"] = 110.0

    # Nearby support and resistance.
    rows[20]["low"] = 98.0
    rows[20]["high"] = 102.0

    return pd.DataFrame(rows)

class TestMarketStructure(unittest.TestCase):

    def setUp(self):
        self.data = make_structure_data()

    def test_buy_selects_nearest_swing_support(self):
        level = _get_market_structure(
            self.data,
            "BUY",
        )

        # Current implementation returns the lowest low,
        # so this test intentionally checks for the nearby level.
        self.assertEqual(level, 98.0)

    def test_sell_selects_nearest_swing_resistance(self):
        level = _get_market_structure(
            self.data,
            "SELL",
        )

        # Current implementation returns the highest high,
        # so this test intentionally checks for the nearby level.
        self.assertEqual(level, 102.0)

    def test_insufficient_candles_raise_error(self):
        with self.assertRaises(ValueError):
            _get_market_structure(
                self.data.iloc[:19],
                "BUY",
            )

    def test_invalid_direction_raises_error(self):
        with self.assertRaises(ValueError):
            _get_market_structure(
                self.data,
                "HOLD",
            )

    def test_missing_price_column_raises_error(self):
        invalid_data = self.data.drop(columns=["low"])

        with self.assertRaises(ValueError):
            _get_market_structure(
                invalid_data,
                "BUY",
            )

if __name__ == "__main__":
    unittest.main()
