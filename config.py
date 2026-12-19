
# T.A ALPHA - GOLD AI
# Main project configuration

PROJECT_NAME = "T.A ALPHA - GOLD AI"

# Market
SYMBOL = "XAUUSD.c"
TIMEFRAMES = {
    "trend": "H1",
    "entry": "M15",
    "confirmation": "H4",
}

# Account settings - Demo only
DEMO_MODE = True
ACCOUNT_TYPE = "CENT DEMO"
EXPECTED_BALANCE_USC = 1000

# Risk management
RISK_PER_TRADE_PERCENT = 2.0
MAX_DAILY_TRADES = 3
MAX_DAILY_LOSSES = 2
RISK_LEVEL = "MEDIUM"

# Signal settings
SIGNALS = ["BUY", "SELL", "WAIT"]
REQUIRE_TECHNICAL_CONFIRMATION = True
REQUIRE_FUNDAMENTAL_ANALYSIS = True

# Safety
AUTOMATIC_TRADING = False
ALLOW_ORDER_EXECUTION = False
