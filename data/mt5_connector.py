
"""Read-only MetaTrader 5 connector."""
import MetaTrader5 as mt5
import pandas as pd

from config import SYMBOL, DEMO_MODE


def connect_mt5():
    if not mt5.initialize():
        raise RuntimeError(f"MT5 initialization failed: {mt5.last_error()}")

    account = mt5.account_info()

    if account is None:
        mt5.shutdown()
        raise RuntimeError("Cannot read MT5 account.")

    if DEMO_MODE and account.trade_mode != mt5.ACCOUNT_TRADE_MODE_DEMO:
        mt5.shutdown()
        raise RuntimeError("DEMO account required. Connection rejected.")

    return {
        "login": account.login,
        "server": account.server,
        "currency": account.currency,
        "balance": float(account.balance),
        "equity": float(account.equity),
        "company": account.company,
        "trade_mode": int(account.trade_mode),
    }


def get_symbol_metadata():
    if not mt5.symbol_select(SYMBOL, True):
        raise RuntimeError(f"Symbol unavailable: {SYMBOL}")

    info = mt5.symbol_info(SYMBOL)

    if info is None:
        raise RuntimeError("Cannot read symbol specifications.")

    return {
        "symbol": SYMBOL,
        "digits": info.digits,
        "point": info.point,
        "tick_size": info.trade_tick_size,
        "tick_value": info.trade_tick_value,
        "volume_min": info.volume_min,
        "volume_max": info.volume_max,
        "volume_step": info.volume_step,
        "contract_size": info.trade_contract_size,
    }


def get_market_data(timeframe, bars=300):
    if not mt5.terminal_info():
        raise RuntimeError("MT5 is not connected.")

    timeframe_map = {
        "M5": mt5.TIMEFRAME_M5,
        "M15": mt5.TIMEFRAME_M15,
        "H1": mt5.TIMEFRAME_H1,
        "H4": mt5.TIMEFRAME_H4,
        "D1": mt5.TIMEFRAME_D1,
        "W1": mt5.TIMEFRAME_W1,
        "MN1": mt5.TIMEFRAME_MN1,
    }

    if timeframe not in timeframe_map:
        raise ValueError("Unsupported timeframe.")

    if not isinstance(bars, int) or bars < 2:
        raise ValueError("bars must be at least 2.")

    if not mt5.symbol_select(SYMBOL, True):
        raise RuntimeError(f"Symbol unavailable: {SYMBOL}")

    # Start at position 1 to exclude the incomplete candle.
    rates = mt5.copy_rates_from_pos(
        SYMBOL,
        timeframe_map[timeframe],
        1,
        bars
    )

    if rates is None or len(rates) == 0:
        raise RuntimeError(f"No market data: {mt5.last_error()}")

    data = pd.DataFrame(rates)
    data["time"] = pd.to_datetime(data["time"], unit="s", utc=True)

    return data.sort_values("time").reset_index(drop=True)


def disconnect_mt5():
    mt5.shutdown()



def get_daily_trade_history():
    """Read trading deals only. Ignore deposits and withdrawals."""

    from datetime import datetime, timezone, timedelta

    utc_now = datetime.now(timezone.utc)

    deals = mt5.history_deals_get(
        utc_now - timedelta(days=10),
        utc_now
    )

    if deals is None:
        return {
            "status": "UNKNOWN",
            "reason": f"MT5 history error: {mt5.last_error()}",
        }

    # Keep trading deals only. Ignore deposits, withdrawals and balance operations.
    trading_entries = (
        mt5.DEAL_ENTRY_IN,
        mt5.DEAL_ENTRY_OUT,
        mt5.DEAL_ENTRY_INOUT,
        mt5.DEAL_ENTRY_OUT_BY,
    )

    trading_deals = [
        deal for deal in deals
        if deal.type in (
            mt5.DEAL_TYPE_BUY,
            mt5.DEAL_TYPE_SELL,
        )
        and deal.entry in trading_entries
    ]

    if not trading_deals:
        return {
            "status": "OK",
            "trades_today": 0,
            "losses_today": 0,
            "reason": "No trading deals found in the retrieved history.",
        }

    return {
        "status": "UNKNOWN",
        "reason": "Trading deals found, but daily position grouping is not implemented yet.",
        "trading_deals_found": len(trading_deals),
    }
