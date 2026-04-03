"""
Tidemill - Main Loop
The core loop: Generate → Backtest → Evaluate → Improve → Repeat

Usage:
    # Auto-detect provider (Claude Code → OpenAI → Anthropic → Ollama)
    python main.py

    # Specify provider and model
    python main.py --provider openai --model gpt-4o
    python main.py --provider anthropic --model claude-sonnet-4-20250514
    python main.py --provider ollama --model llama3.1:70b

    # Custom settings
    python main.py --provider openai -n 10 --symbol ETH/USDT --days 60
"""

import argparse
import os
from datetime import datetime

from data_fetcher import fetch_ohlcv, save_data, load_data
from backtester import run_backtest, format_results
from strategy_generator import init_llm, generate_strategy, execute_strategy, evaluate_results
from research_logger import ResearchLogger
from config import MAX_ITERATIONS, MIN_SHARPE_RATIO, DEFAULT_SYMBOL, DEFAULT_DAYS


def run_loop(
    iterations: int = MAX_ITERATIONS,
    symbol: str = DEFAULT_SYMBOL,
    days: int = DEFAULT_DAYS,
    data_file: str = None,
    provider: str = "auto",
    model: str = None,
):
    """
    Main AI strategy research loop.
    """
    print("=" * 60)
    print("  Tidemill")
    print("  Generate → Backtest → Evaluate → Improve")
    print("=" * 60)

    # === Initialize LLM ===
    llm = init_llm(provider=provider, model=model)

    # === Initialize logger ===
    logger = ResearchLogger()
    print(f"\n📂 Run directory: {logger.run_dir}")

    # Load knowledge from previous runs (if any)
    prior_knowledge = logger.load_knowledge_base()
    if prior_knowledge:
        print(f"🧠 Loaded knowledge base ({len(prior_knowledge)} chars from previous runs)")
    else:
        print("🧠 No previous knowledge base found — starting fresh")

    # === Step 1: Get data ===
    if data_file and os.path.exists(data_file):
        df = load_data(data_file)
    else:
        print(f"\nFetching {days} days of {symbol} data...")
        df = fetch_ohlcv(symbol=symbol, days=days)
        save_data(df, "data.csv")

    print(f"\nData shape: {df.shape}")
    print(f"Price range: ${df['close'].min():,.2f} — ${df['close'].max():,.2f}\n")

    # === Step 2: Run the loop ===
    best_strategy = None
    best_sharpe = float("-inf")
    previous_results_text = ""

    # Include prior knowledge in the first prompt context
    knowledge_context = ""
    if prior_knowledge:
        # Extract just the learnings, not the full file
        knowledge_context = (
            "\n\nLearnings from previous research runs:\n"
            f"{prior_knowledge[-2000:]}"  # Last 2000 chars to avoid token bloat
        )

    for i in range(iterations):
        iter_num = i + 1
        print(f"\n{'='*60}")
        print(f"  Iteration {iter_num}/{iterations}")
        print(f"{'='*60}")

        # Generate strategy
        print("\n🤖 Asking Claude to generate a strategy...")
        try:
            context = (
                f"{symbol} hourly candles, {days} days, "
                f"price range ${df['close'].min():,.0f}-${df['close'].max():,.0f}"
            )
            if i == 0 and knowledge_context:
                context += knowledge_context

            code = generate_strategy(
                context=context,
                previous_results=previous_results_text,
                iteration=i,
            )
        except Exception as e:
            print(f"❌ Strategy generation failed: {e}")
            logger.log_error(iter_num, str(e))
            continue

        print(f"\n📝 Generated strategy code ({len(code)} chars):")
        print("-" * 40)
        print(code[:500] + ("..." if len(code) > 500 else ""))
        print("-" * 40)

        # Execute strategy
        print("\n⚡ Executing strategy...")
        try:
            signals = execute_strategy(code, df)
            long_pct = (signals == 1).mean() * 100
            short_pct = (signals == -1).mean() * 100
            flat_pct = (signals == 0).mean() * 100
            print(f"   Signals: {long_pct:.1f}% long, {short_pct:.1f}% short, {flat_pct:.1f}% flat")
        except RuntimeError as e:
            print(f"❌ Strategy execution failed: {e}")
            logger.log_error(iter_num, str(e), code)
            previous_results_text = (
                f"ERROR: The strategy code failed to execute.\n"
                f"Error: {e}\n"
                f"Please fix the code and try a different approach."
            )
            continue

        # Run backtest
        print("\n📊 Running backtest...")
        results = run_backtest(df, signals)
        results_text = format_results(results)
        print(results_text)

        # Evaluate with AI
        print("🧠 AI evaluating results...")
        try:
            evaluation = evaluate_results(results)
            print(f"\n💡 AI Analysis:\n{evaluation}\n")
        except Exception as e:
            evaluation = "Evaluation failed."
            print(f"⚠️  Evaluation failed: {e}")

        # Log this iteration (saves .py file + updates results.json)
        logger.log_iteration(
            iteration=iter_num,
            code=code,
            results=results,
            evaluation=evaluation,
        )

        # Track best
        if results["sharpe_ratio"] > best_sharpe:
            best_sharpe = results["sharpe_ratio"]
            best_strategy = code
            print(f"🏆 New best strategy! Sharpe: {best_sharpe}")

        # Prepare feedback for next iteration
        previous_results_text = results_text + f"\n\nAI Evaluation:\n{evaluation}"

        # Early stopping if we hit our target
        if results["sharpe_ratio"] >= MIN_SHARPE_RATIO:
            print(f"\n✅ Target Sharpe ratio ({MIN_SHARPE_RATIO}) reached! Stopping early.")
            break

    # === Step 3: Generate outputs ===
    print("\n" + "=" * 60)
    print("  FINAL SUMMARY")
    print("=" * 60)

    # Print summary table
    print("\nIteration History:")
    print(f"{'#':<4} {'Strategy':<25} {'Sharpe':<10} {'Return':<10} {'MaxDD':<10}")
    print("-" * 60)
    for h in logger.history:
        if "error" in h:
            print(f"{h['iteration']:<4} {'ERROR':<25} {'—':<10} {'—':<10} {'—':<10}")
        else:
            m = h["metrics"]
            print(
                f"{h['iteration']:<4} {h['strategy_name']:<25} "
                f"{m['sharpe_ratio']:<10} {m['total_return']}%{'':<4} "
                f"{m['max_drawdown']}%"
            )

    # Write research journal
    logger.write_journal(symbol=symbol, days=days)

    # Update knowledge base with learnings from this run
    run_summary = logger.get_run_summary_for_knowledge()
    logger.update_knowledge_base(run_summary)

    # Print locations of all outputs
    print(f"\n📁 All outputs in: {logger.run_dir}/")
    print(f"   📓 journal.md     — Human-readable research report")
    print(f"   📊 results.json   — Machine-readable full history")
    print(f"   📂 strategies/    — Individual strategy .py files")
    print(f"   🧠 ../knowledge_base.md — Cumulative cross-run learnings")

    return logger.history, best_strategy


def main():
    parser = argparse.ArgumentParser(
        description="Tidemill — AI-powered crypto strategy research",
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog="""
Examples:
  python main.py                                        # auto-detect provider
  python main.py --provider openai --model gpt-4o       # use OpenAI
  python main.py --provider anthropic                   # use Anthropic SDK
  python main.py --provider ollama --model llama3.1:70b  # use local Ollama
  python main.py --provider openai -n 10 -s ETH/USDT    # custom run
        """,
    )
    parser.add_argument("--provider", "-p", type=str, default="auto",
                        choices=["auto", "claude-code", "anthropic", "openai", "ollama"],
                        help="LLM provider (default: auto-detect)")
    parser.add_argument("--model", "-m", type=str, default=None,
                        help="Model name override (e.g., gpt-4o, claude-sonnet-4-20250514)")
    parser.add_argument("--iterations", "-n", type=int, default=MAX_ITERATIONS,
                        help="Number of iterations")
    parser.add_argument("--symbol", "-s", type=str, default=DEFAULT_SYMBOL,
                        help="Trading pair (e.g., BTC/USDT)")
    parser.add_argument("--days", "-d", type=int, default=DEFAULT_DAYS,
                        help="Days of historical data")
    parser.add_argument("--data", type=str, default=None,
                        help="Path to existing CSV data file")
    args = parser.parse_args()

    run_loop(
        iterations=args.iterations,
        symbol=args.symbol,
        days=args.days,
        data_file=args.data,
        provider=args.provider,
        model=args.model,
    )


if __name__ == "__main__":
    main()
