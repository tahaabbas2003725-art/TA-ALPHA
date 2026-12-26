
"""Main controller for T.A ALPHA - GOLD AI."""

from data.mt5_connector import (
    connect_mt5,
    get_market_data,
    get_symbol_metadata,
    get_daily_trade_history,
    disconnect_mt5,
)

from analysis.technical import analyze_trend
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
            raise RuntimeError("Invalid account balance or equity.")

        symbol_info = get_symbol_metadata()

        print("\nSYMBOL:", symbol_info["symbol"])
        print("Digits:", symbol_info["digits"])
        print("Tick size:", symbol_info["tick_size"])
        print("Tick value:", symbol_info["tick_value"])
        print("Minimum volume:", symbol_info["volume_min"])
        print("Maximum volume:", symbol_info["volume_max"])
        print("Volume step:", symbol_info["volume_step"])

        # Technical analysis
        h1_data = get_market_data("H1", bars=300)
        m15_data = get_market_data("M15", bars=300)

        h1_analysis = analyze_trend(h1_data)
        m15_analysis = analyze_trend(m15_data)

        # Integrated fundamental analysis
        bls_data = fetch_bls_data()
        macro_data = fetch_macro_data()
        fundamental = score_fundamental_data(bls_data, macro_data)

        # Economic calendar
        calendar_data = fetch_economic_calendar()
        calendar_analysis = analyze_calendar_report(calendar_data)

        # Daily trading history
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

        # Analysis only. No trading signals are authorized.
        signal = "WAIT"
        reasons = [
            "Fundamental analysis uses live BLS and FRED data.",
            "Fundamental scoring is preliminary and requires calibration.",
            "No BUY or SELL signal is authorized at this stage.",
            "Entry confirmation engine is not implemented yet.",
        ]

        if fundamental.get("status") != "OK":
            reasons.append("Fundamental data is incomplete or unavailable.")

        if daily_history.get("status") != "OK":
            reasons.append("Daily trading history is unavailable or uncertain.")
            reasons.append(
                daily_history.get("reason", "Unknown history error.")
            )
        else:
            reasons.append("Daily trading history retrieved from MT5.")

        if calendar_analysis.get("calendar_data_valid") is True:
            reasons.append("Economic calendar data passed validation.")
        else:
            reasons.append(
                "Economic calendar is invalid or unavailable; trading is blocked."
            )

        reasons.append(daily_limits["reason"])

        report = generate_trade_report(
            technical={
                "H1": h1_analysis,
                "M15": m15_analysis,
            },
            fundamental=fundamental,
            risk=daily_limits,
            signal=signal,
            confidence=0,
            reasons=reasons,
            economic_calendar=calendar_analysis,
        )

        print("\nDECISION:", report["decision"])
        print("CONFIDENCE:", report["confidence_percent"], "%")

        print("\nH1 TREND:", h1_analysis["trend"])
        print("M15 TREND:", m15_analysis["trend"])
        print("H1 RSI:", h1_analysis["rsi"])
        print("M15 RSI:", m15_analysis["rsi"])

        print("\nFUNDAMENTAL ANALYSIS")
        print("Status:", fundamental.get("status"))
        print("Coverage:", fundamental.get("available_weight", 0) * 100, "%")
        print("Factor count:", fundamental.get("factor_count"))
        print("Score:", fundamental.get("score"))
        print("Economic bias:", fundamental.get("economic_bias"))

        print("\nECONOMIC CALENDAR")
        print("Provider status:", calendar_data.get("status"))
        print("Source:", calendar_data.get("source"))
        print("Updated at:", calendar_data.get("updated_at"))
        print("Calendar valid:", calendar_analysis.get("calendar_data_valid"))
        print("Calendar risk:", calendar_analysis.get("highest_risk"))
        print("Calendar decision:", calendar_analysis.get("decision"))
        print("Event count:", calendar_analysis.get("event_count"))

        print("\nDAILY HISTORY STATUS:", daily_history.get("status"))
        print("TRADES TODAY:", daily_history.get("trades_today", "UNKNOWN"))
        print("LOSSES TODAY:", daily_history.get("losses_today", "UNKNOWN"))
        print("DAILY LIMIT STATUS:", daily_limits["status"])

        print("\nREASONS:")
        for reason in report["reasons"]:
            print("-", reason)

        print("\nMANUAL TRADING ONLY")
        print("Automatic trading: DISABLED")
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
