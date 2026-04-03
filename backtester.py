"""
Tidemill - Simple Vectorized Backtester
A pandas-based backtester that can execute strategy signals and compute performance metrics.
"""

import pandas as pd
import numpy as np
from config import INITIAL_CAPITAL, TRADING_FEE, SLIPPAGE


def run_backtest(
    df: pd.DataFrame,
    signals: pd.Series,
    initial_capital: float = INITIAL_CAPITAL,
    fee: float = TRADING_FEE,
    slippage: float = SLIPPAGE,
) -> dict:
    """
    Run a backtest given OHLCV data and a signal Series.

    Args:
        df: DataFrame with OHLCV data (must have 'close' column)
        signals: Series of positions — 1 (long), 0 (flat), -1 (short)
                 Must have the same index as df.
        initial_capital: Starting capital in USD
        fee: Trading fee per trade (fraction)
        slippage: Slippage per trade (fraction)

    Returns:
        dict with performance metrics and equity curve DataFrame.
    """
    # Align signals with data
    signals = signals.reindex(df.index).fillna(0).astype(int)
    signals = signals.clip(-1, 1)

    close = df["close"].copy()

    # Calculate returns
    price_returns = close.pct_change().fillna(0)

    # Detect trade events (when position changes)
    position_changes = signals.diff().fillna(0).abs()
    trade_cost = position_changes * (fee + slippage)

    # Strategy returns = position * price return - trade costs
    strategy_returns = (signals.shift(1).fillna(0) * price_returns) - trade_cost

    # Build equity curve
    equity = initial_capital * (1 + strategy_returns).cumprod()

    # === Performance Metrics ===
    total_return = (equity.iloc[-1] / initial_capital) - 1
    days = (df.index[-1] - df.index[0]).days
    annual_factor = 365 / max(days, 1)

    annualized_return = (1 + total_return) ** annual_factor - 1

    # Sharpe Ratio (annualized, assuming ~8760 hourly candles/year for 1h data)
    periods_per_year = len(df) / max(days, 1) * 365
    excess_returns = strategy_returns
    sharpe = (
        excess_returns.mean() / excess_returns.std() * np.sqrt(periods_per_year)
        if excess_returns.std() > 0
        else 0
    )

    # Max Drawdown
    cummax = equity.cummax()
    drawdown = (equity - cummax) / cummax
    max_drawdown = drawdown.min()

    # Trade stats
    trades = position_changes[position_changes > 0]
    num_trades = len(trades)

    # Win rate (simplified: compare return on each holding period)
    holding_returns = strategy_returns[signals.shift(1).fillna(0) != 0]
    win_rate = (holding_returns > 0).mean() if len(holding_returns) > 0 else 0

    # Buy & Hold comparison
    bnh_return = (close.iloc[-1] / close.iloc[0]) - 1

    results = {
        "total_return": round(total_return * 100, 2),
        "annualized_return": round(annualized_return * 100, 2),
        "sharpe_ratio": round(sharpe, 3),
        "max_drawdown": round(max_drawdown * 100, 2),
        "num_trades": num_trades,
        "win_rate": round(win_rate * 100, 2),
        "buy_hold_return": round(bnh_return * 100, 2),
        "final_equity": round(equity.iloc[-1], 2),
        "initial_capital": initial_capital,
    }

    # Attach equity curve for further analysis
    results["_equity_curve"] = pd.DataFrame(
        {"equity": equity, "drawdown": drawdown, "signal": signals}, index=df.index
    )

    return results


def format_results(results: dict) -> str:
    """Format backtest results as a readable string for AI consumption."""
    return f"""=== Backtest Results ===
Total Return:      {results['total_return']}%
Annualized Return: {results['annualized_return']}%
Sharpe Ratio:      {results['sharpe_ratio']}
Max Drawdown:      {results['max_drawdown']}%
Number of Trades:  {results['num_trades']}
Win Rate:          {results['win_rate']}%
Buy & Hold Return: {results['buy_hold_return']}%
Final Equity:      ${results['final_equity']:,.2f} (from ${results['initial_capital']:,.2f})
"""
