
"""Unit tests for T.A ALPHA - GOLD AI."""

import unittest
from datetime import datetime, timezone, timedelta
from types import SimpleNamespace
from unittest.mock import patch

import numpy as np
import pandas as pd

from analysis.technical import (
    calculate_indicators,
    analyze_trend,
)

from analysis.fundamental_scoring import (
    score_fundamental_data,
    _extract_bls_values,
)

from risk.risk_manager import (
    calculate_position_risk,
    calculate_position_size,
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

def last_completed_month():
    """Return the last completed calendar month."""

    return (
        datetime.now(timezone.utc).replace(day=1)
        - timedelta(days=1)
    )

def create_test_bls_item(latest_value, previous_value, stale=False):
    """Create BLS data matching the production format."""

    latest_month = last_completed_month()
    previous_month = latest_month.replace(day=1) - timedelta(days=1)

    if stale:
        latest_date = "2020-02"
        previous_date = "2020-01"
    else:
        latest_date = latest_month.strftime("%Y-%m")
        previous_date = previous_month.strftime("%Y-%m")

    return {
        "latest": {
            "date": latest_date,
            "value": latest_value,
        },
        "previous": {
            "date": previous_date,
            "value": previous_value,
        },
    }

def create_test_fundamental_data():
    """Create valid macro and BLS test reports."""

    macro_data = {}

    for name in [
        "USD_INDEX",
        "TREASURY_2Y",
        "TREASURY_10Y",
        "FED_FUNDS",
    ]:
        macro_data[name] = {
            "status": "OK",
            "age_days": 1,
            "change": 0.0,
        }

    latest_month = last_completed_month()

    economic_data = {
        "UNEMPLOYMENT": create_test_bls_item(4.2, 4.1),
        "NONFARM_PAYROLLS": create_test_bls_item(
            159000,
            159010,
        ),
        "CPI": {
            "latest": {
                "date": latest_month.strftime("%Y-%m"),
                "value": 300.0,
            }
        },
    }

    return (
        {
            "status": "OK",
            "missing": [],
            "data": economic_data,
        },
        {
            "status": "OK",
            "data": macro_data,
        },
    )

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

    def test_bullish_trend_is_identified(self):
        data = create_test_market_data()

        result = analyze_trend(data)

        self.assertEqual(result["trend"], "BULLISH")

    def test_bearish_trend_is_identified(self):
        close = np.linspace(2700, 2600, 300)

        data = pd.DataFrame({
            "open": close + 0.5,
            "high": close + 2,
            "low": close - 2,
            "close": close,
        })

        result = analyze_trend(data)

        self.assertEqual(result["trend"], "BEARISH")

    def test_sideways_trend_is_identified(self):
        close = np.full(300, 2650.0)

        data = pd.DataFrame({
            "open": close,
            "high": close + 2,
            "low": close - 2,
            "close": close,
        })

        result = analyze_trend(data)

        self.assertEqual(
            result["trend"],
            "SIDEWAYS_OR_UNCONFIRMED",
        )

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

    @patch("risk.risk_manager.mt5.order_calc_profit")
    @patch("risk.risk_manager.mt5.symbol_info")
    def test_position_size_stays_within_risk_budget(
        self,
        mock_symbol_info,
        mock_order_calc_profit,
    ):
        mock_symbol_info.return_value = SimpleNamespace(
            volume_min=0.01,
            volume_max=100.0,
            volume_step=0.01,
        )

        mock_order_calc_profit.side_effect = (
            lambda action, symbol, volume, entry, stop:
            -abs(entry - stop) * volume * 100
        )

        result = calculate_position_size(
            symbol="XAUUSD.c",
            order_type="BUY",
            entry_price=2700,
            stop_loss=2690,
            balance=1000,
            risk_percent=2,
        )

        self.assertEqual(result["status"], "CALCULATED")
        self.assertGreater(result["volume"], 0)
        self.assertLessEqual(
            result["estimated_loss"],
            result["risk_budget"],
        )

    @patch("risk.risk_manager.mt5.order_calc_profit")
    @patch("risk.risk_manager.mt5.symbol_info")
    def test_position_size_rejected_when_minimum_lot_exceeds_risk(
        self,
        mock_symbol_info,
        mock_order_calc_profit,
    ):
        mock_symbol_info.return_value = SimpleNamespace(
            volume_min=0.01,
            volume_max=100.0,
            volume_step=0.01,
        )

        mock_order_calc_profit.return_value = -25.0

        result = calculate_position_size(
            symbol="XAUUSD.c",
            order_type="BUY",
            entry_price=2700,
            stop_loss=2690,
            balance=1000,
            risk_percent=2,
        )

        self.assertEqual(result["status"], "REJECTED")
        self.assertEqual(result["volume"], 0)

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

    def test_ok_fundamental_status_has_no_incomplete_warning(self):
        report = generate_trade_report(
            technical={},
            fundamental={"status": "OK"},
            risk={"allowed": False},
        )

        self.assertEqual(report["fundamental_status"], "OK")
        self.assertNotIn(
            "Fundamental data is incomplete or requires validation.",
            report["warnings"],
        )

    def test_unknown_fundamental_status_produces_warning(self):
        report = generate_trade_report(
            technical={},
            fundamental={"status": "UNKNOWN"},
            risk={"allowed": False},
        )

        self.assertIn(
            "Fundamental data is incomplete or requires validation.",
            report["warnings"],
        )

class TestFundamentalScoring(unittest.TestCase):

    def test_all_seven_factors_are_detected(self):
        economic, macro = create_test_fundamental_data()

        result = score_fundamental_data(economic, macro)

        self.assertEqual(result["factor_count"], 7)
        self.assertEqual(result["available_weight"], 0.85)
        self.assertEqual(result["status"], "OK")

    def test_unemployment_increase_is_bullish(self):
        economic, macro = create_test_fundamental_data()

        result = score_fundamental_data(economic, macro)

        self.assertEqual(
            result["factors"]["UNEMPLOYMENT"]["direction"],
            "BULLISH",
        )

    def test_payroll_decrease_is_bullish(self):
        economic, macro = create_test_fundamental_data()

        result = score_fundamental_data(economic, macro)

        self.assertEqual(
            result["factors"]["NONFARM_PAYROLLS"]["direction"],
            "BULLISH",
        )

    def test_stale_macro_data_is_rejected(self):
        economic, macro = create_test_fundamental_data()

        macro["data"]["USD_INDEX"]["age_days"] = 30

        result = score_fundamental_data(economic, macro)

        self.assertNotIn("USD_INDEX", result["factors"])
        self.assertEqual(result["status"], "PARTIAL")

    def test_stale_bls_data_is_rejected(self):
        economic, macro = create_test_fundamental_data()

        economic["data"]["UNEMPLOYMENT"] = (
            create_test_bls_item(4.2, 4.1, stale=True)
        )

        result = score_fundamental_data(economic, macro)

        self.assertNotIn(
            "UNEMPLOYMENT",
            result["factors"],
        )

    def test_invalid_macro_status_is_rejected(self):
        economic, macro = create_test_fundamental_data()

        macro["data"]["USD_INDEX"]["status"] = "ERROR"

        result = score_fundamental_data(economic, macro)

        self.assertNotIn("USD_INDEX", result["factors"])

    def test_unchanged_fed_funds_is_neutral(self):
        economic, macro = create_test_fundamental_data()

        result = score_fundamental_data(economic, macro)

        self.assertEqual(
            result["factors"]["FED_FUNDS"]["direction"],
            "NEUTRAL",
        )

    def test_cpi_unknown_is_not_counted_in_score_weight(self):
        economic, macro = create_test_fundamental_data()

        result = score_fundamental_data(economic, macro)

        self.assertEqual(
            result["factors"]["CPI"]["direction"],
            "UNKNOWN",
        )

        self.assertEqual(result["available_weight"], 0.85)

    def test_fundamental_engine_never_authorizes_trading(self):
        economic, macro = create_test_fundamental_data()

        result = score_fundamental_data(economic, macro)

        self.assertEqual(result["decision"], "WAIT")
        self.assertEqual(
            result["trading_decision"],
            "NOT_AUTHORIZED",
        )

        self.assertFalse(result["automatic_trading"])
        self.assertFalse(result["orders_sent"])

    def test_missing_data_produces_partial_status(self):
        economic, macro = create_test_fundamental_data()

        del macro["data"]["USD_INDEX"]

        result = score_fundamental_data(economic, macro)

        self.assertEqual(result["status"], "PARTIAL")

        self.assertIn(
            "USD_INDEX: missing, stale, or invalid data.",
            result["warnings"],
        )

    # Additional data-validation tests.

    def test_future_bls_date_is_rejected(self):
        future_month = (
            datetime.now(timezone.utc).replace(day=1)
            + timedelta(days=32)
        ).replace(day=1).strftime("%Y-%m")

        item = {
            "latest": {
                "date": future_month,
                "value": 4.2,
            },
            "previous": {
                "date": "2026-01",
                "value": 4.1,
            },
        }

        self.assertIsNone(_extract_bls_values(item))

    def test_invalid_bls_date_is_rejected(self):
        item = {
            "latest": {
                "date": "2026-13",
                "value": 4.2,
            },
            "previous": {
                "date": "2026-01",
                "value": 4.1,
            },
        }

        self.assertIsNone(_extract_bls_values(item))

    def test_same_bls_observation_month_is_rejected(self):
        item = {
            "latest": {
                "date": "2026-05",
                "value": 4.2,
            },
            "previous": {
                "date": "2026-05",
                "value": 4.1,
            },
        }

        self.assertIsNone(_extract_bls_values(item))

    def test_nan_bls_value_is_rejected(self):
        item = create_test_bls_item(float("nan"), 4.1)

        self.assertIsNone(_extract_bls_values(item))

    def test_out_of_order_observations_are_rejected(self):
        item = {
            "observations": [
                {
                    "date": "2026-05",
                    "value": 4.1,
                },
                {
                    "date": "2026-04",
                    "value": 4.2,
                },
            ]
        }

        self.assertIsNone(_extract_bls_values(item))

    def test_future_observation_is_rejected(self):
        future_month = (
            datetime.now(timezone.utc).replace(day=1)
            + timedelta(days=32)
        ).replace(day=1).strftime("%Y-%m")

        item = {
            "observations": [
                {
                    "date": "2026-01",
                    "value": 4.1,
                },
                {
                    "date": future_month,
                    "value": 4.2,
                },
            ]
        }

        self.assertIsNone(_extract_bls_values(item))

    def test_bls_error_report_is_rejected(self):
        economic, macro = create_test_fundamental_data()

        economic["status"] = "ERROR"

        result = score_fundamental_data(economic, macro)

        self.assertNotIn("UNEMPLOYMENT", result["factors"])
        self.assertNotIn("NONFARM_PAYROLLS", result["factors"])
        self.assertNotIn("CPI", result["factors"])
        self.assertEqual(result["status"], "PARTIAL")

    def test_incomplete_bls_report_is_rejected(self):
        economic, macro = create_test_fundamental_data()

        economic["missing"] = ["CPI"]

        result = score_fundamental_data(economic, macro)

        self.assertNotIn("UNEMPLOYMENT", result["factors"])
        self.assertNotIn("NONFARM_PAYROLLS", result["factors"])
        self.assertNotIn("CPI", result["factors"])

    def test_nan_cpi_value_is_rejected(self):
        economic, macro = create_test_fundamental_data()

        economic["data"]["CPI"]["latest"]["value"] = float("nan")

        result = score_fundamental_data(economic, macro)

        self.assertNotIn("CPI", result["factors"])

    def test_future_cpi_date_is_rejected(self):
        economic, macro = create_test_fundamental_data()

        future_month = (
            datetime.now(timezone.utc).replace(day=1)
            + timedelta(days=32)
        ).replace(day=1).strftime("%Y-%m")

        economic["data"]["CPI"]["latest"]["date"] = future_month

        result = score_fundamental_data(economic, macro)

        self.assertNotIn("CPI", result["factors"])

    def test_nan_macro_change_is_rejected(self):
        economic, macro = create_test_fundamental_data()

        macro["data"]["USD_INDEX"]["change"] = float("nan")

        result = score_fundamental_data(economic, macro)

        self.assertNotIn("USD_INDEX", result["factors"])

    def test_negative_macro_age_is_rejected(self):
        economic, macro = create_test_fundamental_data()

        macro["data"]["USD_INDEX"]["age_days"] = -1

        result = score_fundamental_data(economic, macro)

        self.assertNotIn("USD_INDEX", result["factors"])

if __name__ == "__main__":
    unittest.main(verbosity=2)