
"""Technical indicators and trend analysis for T.A ALPHA."""

import numpy as np
import pandas as pd


REQUIRED_COLUMNS = {"open", "high", "low", "close"}


def calculate_indicators(data):
    """Calculate validated technical indicators."""

    if not isinstance(data, pd.DataFrame):
        raise TypeError("Market data must be a pandas DataFrame.")

    missing = REQUIRED_COLUMNS - set(data.columns)
    if missing:
        raise ValueError(f"Missing market columns: {sorted(missing)}")

    if len(data) < 200:
        raise ValueError("At least 200 candles are required.")

    df = data.copy()

    for column in REQUIRED_COLUMNS:
        df[column] = pd.to_numeric(df[column], errors="coerce")

    if df[list(REQUIRED_COLUMNS)].isna().any().any():
        raise ValueError("Market data contains missing or invalid prices.")

    if not np.isfinite(df[list(REQUIRED_COLUMNS)].to_numpy()).all():
        raise ValueError("Market data contains non-finite prices.")

    if (df["high"] < df["low"]).any():
        raise ValueError("Invalid candle: high is below low.")

    if (
        (df["high"] < df[["open", "close"]].max(axis=1)).any()
        or (df["low"] > df[["open", "close"]].min(axis=1)).any()
    ):
        raise ValueError("Invalid OHLC candle values.")

    # Moving averages
    df["EMA20"] = df["close"].ewm(
        span=20, adjust=False, min_periods=20
    ).mean()

    df["EMA50"] = df["close"].ewm(
        span=50, adjust=False, min_periods=50
    ).mean()

    df["EMA200"] = df["close"].ewm(
        span=200, adjust=False, min_periods=200
    ).mean()

    # RSI (Wilder's smoothing)
    delta = df["close"].diff()
    gain = delta.clip(lower=0)
    loss = -delta.clip(upper=0)

    avg_gain = gain.ewm(
        alpha=1 / 14, adjust=False, min_periods=14
    ).mean()

    avg_loss = loss.ewm(
        alpha=1 / 14, adjust=False, min_periods=14
    ).mean()

    rs = avg_gain / avg_loss.replace(0, np.nan)
    rsi = 100 - (100 / (1 + rs))

    rsi = rsi.mask((avg_loss == 0) & (avg_gain > 0), 100)
    rsi = rsi.mask((avg_loss == 0) & (avg_gain == 0), 50)

    df["RSI"] = rsi

    # MACD
    ema12 = df["close"].ewm(
        span=12, adjust=False, min_periods=12
    ).mean()

    ema26 = df["close"].ewm(
        span=26, adjust=False, min_periods=26
    ).mean()

    df["MACD"] = ema12 - ema26

    df["MACD_SIGNAL"] = df["MACD"].ewm(
        span=9, adjust=False, min_periods=9
    ).mean()

    df["MACD_HIST"] = df["MACD"] - df["MACD_SIGNAL"]

    # Bollinger Bands
    middle = df["close"].rolling(
        window=20, min_periods=20
    ).mean()

    std = df["close"].rolling(
        window=20, min_periods=20
    ).std()

    df["BB_MIDDLE"] = middle
    df["BB_UPPER"] = middle + (2 * std)
    df["BB_LOWER"] = middle - (2 * std)

    # ATR (Wilder's smoothing)
    previous_close = df["close"].shift(1)

    true_range = pd.concat(
        [
            df["high"] - df["low"],
            (df["high"] - previous_close).abs(),
            (df["low"] - previous_close).abs(),
        ],
        axis=1,
    ).max(axis=1)

    df["ATR"] = true_range.ewm(
        alpha=1 / 14, adjust=False, min_periods=14
    ).mean()

    return df


def analyze_trend(data):
    """Identify trend and return validated latest indicators."""

    df = calculate_indicators(data)
    last = df.iloc[-1]

    required = [
        "EMA20", "EMA50", "EMA200",
        "RSI", "MACD", "MACD_SIGNAL",
        "MACD_HIST", "ATR",
        "BB_UPPER", "BB_LOWER",
    ]

    if last[required].isna().any():
        raise ValueError("Latest technical indicators are incomplete.")

    if not np.isfinite(last[required].to_numpy(dtype=float)).all():
        raise ValueError("Latest indicators contain invalid values.")

    if last["ATR"] <= 0:
        raise ValueError("ATR must be positive.")

    if last["EMA20"] > last["EMA50"] > last["EMA200"]:
        trend = "BULLISH"
    elif last["EMA20"] < last["EMA50"] < last["EMA200"]:
        trend = "BEARISH"
    else:
        trend = "SIDEWAYS_OR_UNCONFIRMED"

    return {
        "trend": trend,
        "candle_time": str(last["time"]) if "time" in df.columns else None,
        "close": float(last["close"]),
        "rsi": float(last["RSI"]),
        "macd": float(last["MACD"]),
        "macd_signal": float(last["MACD_SIGNAL"]),
        "macd_hist": float(last["MACD_HIST"]),
        "atr": float(last["ATR"]),
        "ema20": float(last["EMA20"]),
        "ema50": float(last["EMA50"]),
        "ema200": float(last["EMA200"]),
        "bb_upper": float(last["BB_UPPER"]),
        "bb_lower": float(last["BB_LOWER"]),
    }
