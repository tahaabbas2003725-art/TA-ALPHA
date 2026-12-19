
import numpy as np
import pandas as pd


def calculate_indicators(data):
    """Calculate core technical indicators."""

    df = data.copy()

    # Moving averages
    df["EMA20"] = df["close"].ewm(span=20).mean()
    df["EMA50"] = df["close"].ewm(span=50).mean()
    df["EMA200"] = df["close"].ewm(span=200).mean()

    # RSI
    delta = df["close"].diff()
    gain = delta.clip(lower=0)
    loss = -delta.clip(upper=0)

    avg_gain = gain.ewm(alpha=1/14, adjust=False).mean()
    avg_loss = loss.ewm(alpha=1/14, adjust=False).mean()

    rs = avg_gain / avg_loss.replace(0, np.nan)
    df["RSI"] = 100 - (100 / (1 + rs))

    # MACD
    ema12 = df["close"].ewm(span=12).mean()
    ema26 = df["close"].ewm(span=26).mean()

    df["MACD"] = ema12 - ema26
    df["MACD_SIGNAL"] = df["MACD"].ewm(span=9).mean()
    df["MACD_HIST"] = df["MACD"] - df["MACD_SIGNAL"]

    # Bollinger Bands
    middle = df["close"].rolling(20).mean()
    std = df["close"].rolling(20).std()

    df["BB_MIDDLE"] = middle
    df["BB_UPPER"] = middle + (2 * std)
    df["BB_LOWER"] = middle - (2 * std)

    # ATR
    previous_close = df["close"].shift(1)

    true_range = pd.concat([
        df["high"] - df["low"],
        (df["high"] - previous_close).abs(),
        (df["low"] - previous_close).abs()
    ], axis=1).max(axis=1)

    df["ATR"] = true_range.ewm(
        alpha=1/14,
        adjust=False
    ).mean()

    return df


def analyze_trend(data):
    """Identify the trend using moving averages."""

    df = calculate_indicators(data)
    last = df.iloc[-1]

    if last["EMA20"] > last["EMA50"] > last["EMA200"]:
        trend = "BULLISH"
    elif last["EMA20"] < last["EMA50"] < last["EMA200"]:
        trend = "BEARISH"
    else:
        trend = "SIDEWAYS_OR_UNCONFIRMED"

    return {
        "trend": trend,
        "close": float(last["close"]),
        "rsi": float(last["RSI"]),
        "macd": float(last["MACD"]),
        "atr": float(last["ATR"]),
        "ema20": float(last["EMA20"]),
        "ema50": float(last["EMA50"]),
        "ema200": float(last["EMA200"]),
    }
