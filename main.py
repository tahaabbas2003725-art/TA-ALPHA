
"""Main controller for T.A ALPHA - GOLD AI.

Analysis only.
Manual trading only.
No automatic order execution.
"""

from data.mt5_connector import (
    connect_mt5,
    get_market_data,
    get_symbol_metadata,
    get_daily_trade_history,
    disconnect_mt5,
)

from analysis.technical import analyze_trend
from analysis.entry_confirmation import confirm_entry

from analysis.fundamental_data import fetch_bls_data
from analysis.macro_data import fetch_macro_data
from analysis.fundamental_scoring import score_fundamental_data

from analysis.calendar_data import fetch_economic_calendar
from analysis.economic_calendar import analyze_calendar_report

from risk.risk_manager import check_daily_limits
from reports.trade_report import generate_trade_report

def run_analysis():
    connected = False

    print("=" * 50)
    print("       T.A ALPHA - GOLD AI")
    print("       XAUUSD ANALYSIS SYSTEM")
    print("=" * 50)

    try:
        # Step 1: Connect to MT5.
        account = connect_mt5()
        connected = True

        print("\nMT5 CONNECTION: SUCCESS")
        print("Account:", account["login"])
        print("Server:", account["server"])
        print("Currency:", account["currency"])
        print("Balance:", account["balance"])
        print("Equity:", account["equity"])
        print("Trade mode:", account["trade_mode"])

        if account["balance"] <= 0 or account["equity"] <= 0:
            raise RuntimeError(
                "Invalid account balance or equity."
            )

        # Step 2: Read symbol specifications.
        symbol_info = get_symbol_metadata()

        print("\nSYMBOL:", symbol_info["symbol"])
        print("Digits:", symbol_info["digits"])
        print("Tick size:", symbol_info["tick_size"])
        print("Tick value:", symbol_info["tick_value"])
        print("Minimum volume:", symbol_info["volume_min"])
        print("Maximum volume:", symbol_info["volume_max"])
        print("Volume step:", symbol_info["volume_step"])

        # Step 3: Retrieve closed candles.
        h4_data = get_market_data("H4", bars=300)
        h1_data = get_market_data("H1", bars=300)
        m15_data = get_market_data("M15", bars=300)

        # Step 4: Technical analysis.
        h4_analysis = analyze_trend(h4_data)
        h1_analysis = analyze_trend(h1_data)
        m15_analysis = analyze_trend(m15_data)

        technical = {
            "H4": h4_analysis,
            "H1": h1_analysis,
            "M15": m15_analysis,
        }

        # Step 5: Entry confirmation.
        entry_result = confirm_entry(
            h4_data,
            h1_data,
            m15_data,
        )

        signal = entry_result["decision"]
        confidence = entry_result["confidence"]

        entry = entry_result["entry"]
        stop_loss = entry_result["stop_loss"]
        take_profit = entry_result["take_profit"]

        reasons = list(entry_result["reasons"])

        # Step 6: Fundamental analysis.
        bls_data = fetch_bls_data()
        macro_data = fetch_macro_data()

        fundamental = score_fundamental_data(
            bls_data,
            macro_data,
        )

        # Incomplete fundamental data blocks BUY/SELL ideas.
        if fundamental.get("status") != "OK":
            signal = "WAIT"
            confidence = 0
            entry = None
            stop_loss = None
            take_profit = None

            reasons.append(
                "BUY/SELL blocked: fundamental data is incomplete."
            )

        # Step 7: Economic calendar.
        calendar_data = fetch_economic_calendar()

        calendar_analysis = analyze_calendar_report(
            calendar_data
        )

        # Step 8: Daily trading history.
        daily_history = get_daily_trade_history()

        if daily_history.get("status") == "OK":
            daily_limits = check_daily_limits(
                trades_today=daily_history["trades_today"],
                losses_today=daily_history["losses_today"],
            )
        else:
            daily_limits = check_daily_limits(
                trades_today=None,
                losses_today=None,
            )

        # Step 9: Generate final report.
        report = generate_trade_report(
            technical=technical,
            fundamental=fundamental,
            risk=daily_limits,
            signal=signal,
            entry=entry,
            stop_loss=stop_loss,
            take_profit=take_profit,
            confidence=confidence,
            reasons=reasons,
            economic_calendar=calendar_analysis,
        )

        # Step 10: Display final decision.
        print("\nENTRY CONFIRMATION")
        print("Decision:", entry_result["decision"])
        print("Confidence:", entry_result["confidence"], "%")
        print("Entry:", entry_result["entry"])
        print("Stop loss:", entry_result["stop_loss"])
        print("Take profit:", entry_result["take_profit"])
        print("Risk/reward:", entry_result["risk_reward_ratio"])

        print("\nTECHNICAL ANALYSIS")
        print("H4 TREND:", h4_analysis["trend"])
        print("H1 TREND:", h1_analysis["trend"])
        print("M15 TREND:", m15_analysis["trend"])
        print("H1 RSI:", h1_analysis["rsi"])
        print("M15 RSI:", m15_analysis["rsi"])

        print("\nFUNDAMENTAL ANALYSIS")
        print("Status:", fundamental.get("status"))
        print(
            "Coverage:",
            fundamental.get("available_weight", 0) * 100,
            "%",
        )
        print("Factor count:", fundamental.get("factor_count"))
        print("Score:", fundamental.get("score"))
        print("Economic bias:", fundamental.get("economic_bias"))

        print("\nECONOMIC CALENDAR")
        print("Provider status:", calendar_data.get("status"))
        print("Source:", calendar_data.get("source"))
        print("Updated at:", calendar_data.get("updated_at"))
        print(
            "Calendar valid:",
            calendar_analysis.get("calendar_data_valid"),
        )
        print(
            "Calendar risk:",
            calendar_analysis.get("highest_risk"),
        )
        print(
            "Calendar decision:",
            calendar_analysis.get("decision"),
        )
        print(
            "Event count:",
            calendar_analysis.get("event_count"),
        )

        print("\nDAILY HISTORY")
        print("Status:", daily_history.get("status"))
        print(
            "Trades today:",
            daily_history.get("trades_today", "UNKNOWN"),
        )
        print(
            "Losses today:",
            daily_history.get("losses_today", "UNKNOWN"),
        )
        print("Daily limit status:", daily_limits["status"])

        print("\nFINAL REPORT")
        print("DECISION:", report["decision"])
        print("CONFIDENCE:", report["confidence_percent"], "%")
        print("TRADE PLAN:", report["trade_plan"])

        print("\nREASONS:")
        for reason in report["reasons"]:
            print("-", reason)

        if report["warnings"]:
            print("\nWARNINGS:")
            for warning in report["warnings"]:
                print("-", warning)

        print("\nMANUAL TRADING ONLY")
        print("Automatic trading: DISABLED")
        print("Order execution: NOT IMPLEMENTED")
        print("No orders have been sent to MT5.")

    except Exception as error:
        print("\nSYSTEM ERROR:", error)
        print("DECISION: WAIT")
        print("No trading action is authorized.")

    finally:
        if connected:
            disconnect_mt5()
            print("\nMT5 CONNECTION: CLOSED")

if __name__ == "__main__":
    run_analysis()
