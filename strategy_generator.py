"""
Tidemill - Strategy Generator
Uses LLM Router to generate, evaluate, and improve trading strategies.
Supports Claude (API / CLI), OpenAI, and Ollama — see llm_router.py.
"""

import re
import pandas as pd
import numpy as np
from typing import Optional

from llm_router import LLMRouter


SYSTEM_PROMPT = """You are a quantitative trading researcher specializing in cryptocurrency markets.
Your job is to generate trading strategies as Python code that can be backtested.

RULES:
1. You must write a function called `generate_signals(df)` that takes a pandas DataFrame
   with columns: open, high, low, close, volume (DatetimeIndex).
2. The function must return a pandas Series of integer signals: 1 (long), 0 (flat), -1 (short).
3. The Series must have the same index as the input DataFrame.
4. You may use pandas, numpy, and standard math operations. No external libraries.
5. Include helpful comments explaining your logic.
6. Avoid lookahead bias — only use data available up to the current bar.
7. Be creative but grounded in proven quantitative concepts.

IMPORTANT: Return ONLY the Python code inside a ```python code block. No other text before or after."""


# Module-level LLM instance, initialized by init_llm() or lazily on first call.
_llm: Optional[LLMRouter] = None


def init_llm(provider: str = "auto", model: str = None):
    """
    Initialize the LLM router. Call this once from main.py.
    If never called, a default auto-detect router is created on first use.
    """
    global _llm
    _llm = LLMRouter(provider=provider, model=model)
    return _llm


def get_llm() -> LLMRouter:
    """Get (or lazily create) the LLM router instance."""
    global _llm
    if _llm is None:
        _llm = LLMRouter()
    return _llm


# === Strategy Generation ===

def generate_strategy(
    context: str = "",
    previous_results: str = "",
    iteration: int = 0,
) -> str:
    """
    Ask the LLM to generate a trading strategy.

    Returns:
        Python code string containing the generate_signals function.
    """
    llm = get_llm()

    if iteration == 0:
        user_message = f"""Generate a creative crypto trading strategy.

Market context: {context or 'BTC/USDT 1-hour candles, ~90 days of data'}

Think about what kind of strategy might work well in crypto markets — consider volatility,
momentum, mean reversion, volume patterns, or any combination. Be creative."""
    else:
        user_message = f"""Here are the backtest results from your previous strategy (iteration {iteration}):

{previous_results}

Analyze what went wrong or could be improved. Then generate an IMPROVED strategy.

Consider:
- If Sharpe ratio is low, think about better entry/exit timing or risk management
- If max drawdown is too high, add stop-loss logic or position sizing
- If win rate is low, consider more selective entry conditions
- If too few trades, loosen entry criteria; if too many, tighten them
- If it underperforms buy & hold, think about whether the market was trending

Generate a completely new or significantly modified strategy. Don't just tweak parameters."""

    response = llm.call(user_message, system=SYSTEM_PROMPT)
    code = extract_code(response)
    return code


def extract_code(response_text: str) -> str:
    """Extract Python code from the LLM's response."""
    pattern = r"```python\s*\n(.*?)```"
    matches = re.findall(pattern, response_text, re.DOTALL)
    if matches:
        return matches[0].strip()

    pattern = r"```\s*\n(.*?)```"
    matches = re.findall(pattern, response_text, re.DOTALL)
    if matches:
        return matches[0].strip()

    return response_text.strip()


def execute_strategy(code: str, df: pd.DataFrame) -> pd.Series:
    """
    Safely execute the generated strategy code and return signals.

    Returns:
        pandas Series of signals (1, 0, -1)
    """
    namespace = {
        "pd": pd,
        "np": np,
        "DataFrame": pd.DataFrame,
        "Series": pd.Series,
    }

    try:
        exec(code, namespace)
    except Exception as e:
        raise RuntimeError(f"Failed to compile strategy code: {e}\n\nCode:\n{code}")

    if "generate_signals" not in namespace:
        raise RuntimeError(
            "Strategy code must define a `generate_signals(df)` function.\n\n"
            f"Code:\n{code}"
        )

    try:
        signals = namespace["generate_signals"](df.copy())
    except Exception as e:
        raise RuntimeError(f"Strategy execution failed: {e}\n\nCode:\n{code}")

    if not isinstance(signals, pd.Series):
        raise RuntimeError("generate_signals must return a pandas Series")

    signals = signals.clip(-1, 1).fillna(0).astype(int)
    return signals


def evaluate_results(results: dict) -> str:
    """Ask the LLM to analyze backtest results and provide commentary."""
    from backtester import format_results

    llm = get_llm()

    prompt = f"""Analyze these backtest results and provide a brief assessment:

{format_results(results)}

In 3-4 sentences, explain:
1. Is this strategy good, mediocre, or bad? Why?
2. What's the most critical weakness?
3. What specific direction should the next iteration explore?"""

    return llm.call(prompt, max_tokens=500)
