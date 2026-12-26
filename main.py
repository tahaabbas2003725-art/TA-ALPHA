"""Main controller for T.A ALPHA - GOLD AI."""

from data.mt5_connector import (
    connect_mt5,
    get_market_data,
    get_symbol_metadata,
    get_daily_trade_history,
    disconnect_mt5,
)

from analysis.technical import analyze_trend
from analysis.fundamental import create_fundamental_report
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

        if account["balance"] <= 0:
            raise RuntimeError("Invalid account balance.")

        if account["equity"] <= 0:
            raise RuntimeError("Invalid account equity.")

        symbol_info = get_symbol_metadata()

        print("\nSYMBOL:", symbol_info["symbol"])
        print("Digits:", symbol_info["digits"])
        print("Tick size:", symbol_info["tick_size"])
        print("Tick value:", symbol_info["tick_value"])
        print("Minimum volume:", symbol_info["volume_min"])
        print("Maximum volume:", symbol_info["volume_max"])
        print("Volume step:", symbol_info["volume_step"])

        # Read completed candles only.
        h1_data = get_market_data("H1", bars=300)
        m15_data = get_market_data("M15", bars=300)

        h1_analysis = analyze_trend(h1_data)
        m15_analysis = analyze_trend(m15_data)

        # Fundamental analysis.
        fundamental = create_fundamental_report()

        # Economic calendar analysis.
        calendar_data = fetch_economic_calendar()
        calendar_analysis = analyze_calendar_report(calendar_data)

        # Read daily trading history from MT5.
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

        # No BUY or SELL signal is authorized at this stage.
        signal = "WAIT"
        reasons = []

        if daily_history.get("status") != "OK":
            reasons.append(
                "Daily trading history is unavailable or uncertain."
            )
            reasons.append(
                daily_history.get("reason", "Unknown history error.")
            )
        else:
            reasons.append(
                "Daily trading history retrieved from MT5."
            )

        reasons.append(
            "Fundamental analysis is connected; its data coverage must be reviewed."
        )

        if calendar_analysis.get("calendar_data_valid") is True:
            reasons.append(
                "Economic calendar data passed validation."
            )
        else:
            reasons.append(
                "Economic calendar is invalid or unavailable; trading is blocked."
            )

        reasons.append(
            "Entry confirmation engine is not implemented yet."
        )
        reasons.append(
            "No BUY or SELL signal is authorized at this stage."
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

        print("\nH1 RSI:", h1_analysis["rsi"])
        print("M15 RSI:", m15_analysis["rsi"])

        print("\nFUNDAMENTAL COVERAGE:", fundamental["coverage"], "%")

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

        print("\nDAILY LIMIT STATUS:", daily_limits["status"])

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
