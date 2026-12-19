
from data.mt5_connector import (
    connect_mt5,
    get_market_data,
    disconnect_mt5,
)

from analysis.technical import analyze_trend
from analysis.fundamental import create_fundamental_report
from risk.risk_manager import check_daily_limits
from reports.trade_report import generate_trade_report


def run_analysis():
    print("=" * 50)
    print("       T.A ALPHA - GOLD AI")
    print("       XAUUSD ANALYSIS SYSTEM")
    print("=" * 50)

    try:
        account = connect_mt5()

        print("\nMT5 CONNECTION: SUCCESS")
        print("Account:", account["login"])
        print("Server:", account["server"])
        print("Currency:", account["currency"])
        print("Balance:", account["balance"])

        if account["currency"] != "USC":
            raise RuntimeError(
                "Expected a Cent account with USC currency."
            )

        if account["balance"] < 1000:
            print("WARNING: Balance differs from expected 1000 USC.")

        h1_data = get_market_data("H1")
        m15_data = get_market_data("M15")

        h1_analysis = analyze_trend(h1_data)
        m15_analysis = analyze_trend(m15_data)

        fundamental = create_fundamental_report()

        daily_limits = check_daily_limits(
            trades_today=0,
            losses_today=0,
        )

        signal = "WAIT"
        reasons = [
            "Fundamental data is not connected yet.",
            "Entry confirmation engine is not implemented yet.",
            "Risk and trade limits must be verified.",
        ]

        if not daily_limits["allowed"]:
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
        )

        print("\nDECISION:", report["decision"])
        print("CONFIDENCE:", report["confidence_percent"], "%")
        print("\nH1 TREND:", h1_analysis["trend"])
        print("M15 TREND:", m15_analysis["trend"])
        print("\nFUNDAMENTAL COVERAGE:", fundamental["coverage"], "%")

        print("\nREASONS:")
        for reason in report["reasons"]:
            print("-", reason)

        print("\nMANUAL TRADING ONLY")
        print("No orders have been sent to MT5.")

    except Exception as error:
        print("\nSYSTEM ERROR:", error)

    finally:
        disconnect_mt5()


if __name__ == "__main__":
    run_analysis()
