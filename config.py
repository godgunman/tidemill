"""
Tidemill - Configuration

Supports multiple LLM providers. Set via:
  - CLI:  python main.py --provider openai --model gpt-4o
  - Env:  export AI_PROVIDER=openai  export AI_MODEL=gpt-4o
  - Or just edit the defaults below.
"""

# === LLM Provider ===
# Options: "claude-code", "anthropic", "openai", "ollama"
#   claude-code  → uses `claude` CLI, no API key needed
#   anthropic    → uses anthropic SDK, needs ANTHROPIC_API_KEY
#   openai       → uses openai SDK, needs OPENAI_API_KEY
#   ollama       → uses local Ollama, no API key needed
DEFAULT_PROVIDER = "auto"  # "auto" will detect what's available

# === Model per Provider ===
MODELS = {
    "claude-code": "claude-sonnet-4-20250514",
    "anthropic":   "claude-sonnet-4-20250514",
    "openai":      "gpt-4o",
    "ollama":      "llama3.1:70b",
}

# === Backtesting ===
INITIAL_CAPITAL = 10_000  # USD
TRADING_FEE = 0.001       # 0.1% per trade (typical crypto exchange fee)
SLIPPAGE = 0.0005         # 0.05% slippage estimate

# === Data ===
DEFAULT_SYMBOL = "BTC/USDT"
DEFAULT_EXCHANGE = "binance"
DEFAULT_TIMEFRAME = "1h"
DEFAULT_DAYS = 90          # How many days of historical data to fetch

# === AI Loop ===
MAX_ITERATIONS = 5         # How many generate→backtest→improve cycles to run
MIN_SHARPE_RATIO = 1.0     # Target Sharpe ratio to consider a strategy "good"
