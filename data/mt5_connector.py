
import MetaTrader5 as mt5
import pandas as pd

from config import SYMBOL, DEMO_MODE


def connect_mt5():
    """Connect to MT5 in read-only analysis mode."""

    if not mt5.initialize():
        raise RuntimeError(
            f"MT5 connection failed: {mt5.last_error()}"
        )

    account = mt5.account_info()

    if account is None:
        mt5.shutdown()
        raise RuntimeError("Unable to read MT5 account information.")

    if DEMO_MODE and account.trade_mode != mt5.ACCOUNT_TRADE_MODE_DEMO:
        mt5.shutdown()
        raise RuntimeError("Safety check failed: Demo account required.")

    return {
        "login": account.login,
        "server": account.server,
        "currency": account.currency,
        "balance": account.balance,
        "equity": account.equity,
        "company": account.company,
    }


def get_market_data(timeframe, bars=300):
    """Read historical candles from MT5. No orders are sent."""

    if not mt5.terminal_info():
        raise RuntimeError("MT5 is not connected.")

    timeframe_map = {
        "M15": mt5.TIMEFRAME_M15,
        "H1": mt5.TIMEFRAME_H1,
        "H4": mt5.TIMEFRAME_H4,
        "D1": mt5.TIMEFRAME_D1,
        "W1": mt5.TIMEFRAME_W1,
        "MN1": mt5.TIMEFRAME_MN1,
    }

    if timeframe not in timeframe_map:
        raise ValueError("Unsupported timeframe.")

    if not mt5.symbol_select(SYMBOL, True):
        raise RuntimeError(f"Symbol unavailable: {SYMBOL}")

    rates = mt5.copy_rates_from_pos(
        SYMBOL,
        timeframe_map[timeframe],
        0,
        bars
    )

    if rates is None or len(rates) == 0:
        raise RuntimeError("No market data received.")

    data = pd.DataFrame(rates)
    data["time"] = pd.to_datetime(data["time"], unit="s")

    return data


def disconnect_mt5():
    mt5.shutdown()
