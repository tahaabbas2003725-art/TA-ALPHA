
"""Read-only MetaTrader 5 connector."""

import MetaTrader5 as mt5
import pandas as pd

from config import SYMBOL, DEMO_MODE

def connect_mt5():
    if not mt5.initialize():
        raise RuntimeError(
            f"MT5 initialization failed: {mt5.last_error()}"
        )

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

    # Read symbol specifications.
    info = mt5.symbol_info(SYMBOL)

    if info is None:
        raise RuntimeError(
            f"Cannot read symbol specifications: {mt5.last_error()}"
        )

    tick_value = float(info.trade_tick_value)
    tick_value_profit = float(info.trade_tick_value_profit)
    tick_value_loss = float(info.trade_tick_value_loss)

    # Use profit/loss tick values if the generic value is unavailable.
    if tick_value <= 0:
        available_values = [
            value
            for value in (tick_value_profit, tick_value_loss)
            if value > 0
        ]

        if available_values:
            tick_value = sum(available_values) / len(available_values)

    return {
        "symbol": SYMBOL,
        "digits": info.digits,
        "point": info.point,
        "tick_size": info.trade_tick_size,
        "tick_value": tick_value,
        "tick_value_profit": tick_value_profit,
        "tick_value_loss": tick_value_loss,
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
        bars,
    )

    if rates is None or len(rates) == 0:
        raise RuntimeError(
            f"No market data: {mt5.last_error()}"
        )

    data = pd.DataFrame(rates)
    data["time"] = pd.to_datetime(
        data["time"],
        unit="s",
        utc=True,
    )

    return data.sort_values("time").reset_index(drop=True)

def disconnect_mt5():
    mt5.shutdown()

def get_daily_trade_history():
    """Read today's closed trading positions using the broker's D1 candle."""

    from datetime import datetime, timezone, timedelta
    from collections import defaultdict

    if not mt5.terminal_info():
        return {
            "status": "UNKNOWN",
            "reason": "MT5 is not connected.",
        }

    # Read the current broker D1 candle.
    daily_rates = mt5.copy_rates_from_pos(
        SYMBOL,
        mt5.TIMEFRAME_D1,
        0,
        1,
    )

    if daily_rates is None or len(daily_rates) == 0:
        return {
            "status": "UNKNOWN",
            "reason": (
                f"Cannot read broker D1 candle: {mt5.last_error()}"
            ),
        }

    day_start = datetime.fromtimestamp(
        int(daily_rates[0]["time"]),
        timezone.utc,
    )

    utc_now = datetime.now(timezone.utc)

    if day_start > utc_now or day_start < utc_now - timedelta(days=2):
        return {
            "status": "UNKNOWN",
            "reason": "Invalid broker trading-day boundary.",
        }

    deals = mt5.history_deals_get(day_start, utc_now)

    if deals is None:
        return {
            "status": "UNKNOWN",
            "reason": (
                f"Cannot read daily deal history: {mt5.last_error()}"
            ),
        }

    # Ignore deposits, withdrawals and other balance operations.
    trade_types = (
        mt5.DEAL_TYPE_BUY,
        mt5.DEAL_TYPE_SELL,
    )

    exit_entries = (
        mt5.DEAL_ENTRY_OUT,
        mt5.DEAL_ENTRY_OUT_BY,
        mt5.DEAL_ENTRY_INOUT,
    )

    positions = defaultdict(
        lambda: {
            "net": 0.0,
            "has_exit": False,
        }
    )

    for deal in deals:
        if deal.type not in trade_types:
            continue

        if deal.entry not in exit_entries:
            continue

        position_id = int(deal.position_id)

        if position_id <= 0:
            continue

        net_result = (
            float(deal.profit)
            + float(deal.commission)
            + float(deal.swap)
            + float(deal.fee)
        )

        positions[position_id]["net"] += net_result
        positions[position_id]["has_exit"] = True

    closed_positions = {
        position_id: result
        for position_id, result in positions.items()
        if result["has_exit"]
    }

    trades_today = len(closed_positions)

    losses_today = sum(
        1
        for result in closed_positions.values()
        if result["net"] < 0
    )

    return {
        "status": "OK",
        "trades_today": trades_today,
        "losses_today": losses_today,
        "broker_day_start_utc": day_start.isoformat(),
        "reason": "Daily closed trading positions read successfully.",
    }
