"""
Tidemill - Research Logger
Records every iteration as individual files + a cumulative Markdown research journal.
Also maintains a knowledge base that persists across runs.

Directory structure:
  runs/
    run_20260403_153000/
      strategies/
        iter_01_momentum_breakout.py
        iter_02_mean_reversion_bb.py
        ...
      journal.md            ← Human-readable research report for this run
      results.json           ← Machine-readable full history
    run_20260403_160000/
      ...
  knowledge_base.md          ← Cumulative learnings across ALL runs
"""

import json
import os
from datetime import datetime
from typing import Optional


class ResearchLogger:
    """Manages per-run logging and cross-run knowledge accumulation."""

    def __init__(self, base_dir: str = "runs"):
        self.base_dir = base_dir
        self.timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
        self.run_dir = os.path.join(base_dir, f"run_{self.timestamp}")
        self.strategies_dir = os.path.join(self.run_dir, "strategies")
        self.journal_path = os.path.join(self.run_dir, "journal.md")
        self.results_path = os.path.join(self.run_dir, "results.json")
        self.knowledge_base_path = os.path.join(base_dir, "knowledge_base.md")

        os.makedirs(self.strategies_dir, exist_ok=True)

        self.history = []

    # ── Per-Iteration Recording ─────────────────────────────────

    def log_iteration(
        self,
        iteration: int,
        code: str,
        results: dict,
        evaluation: str,
        strategy_name: str = "",
    ):
        """
        Record one full iteration: strategy code, backtest results, AI evaluation.
        """
        # Auto-generate a strategy name from the code if not provided
        if not strategy_name:
            strategy_name = _extract_strategy_name(code, iteration)

        # 1. Save strategy as standalone .py file
        safe_name = strategy_name.lower().replace(" ", "_").replace("-", "_")
        filename = f"iter_{iteration:02d}_{safe_name}.py"
        filepath = os.path.join(self.strategies_dir, filename)

        with open(filepath, "w") as f:
            f.write(f'"""\n')
            f.write(f"Strategy: {strategy_name}\n")
            f.write(f"Iteration: {iteration}\n")
            f.write(f"Generated: {datetime.now().isoformat()}\n")
            f.write(f"Sharpe Ratio: {results.get('sharpe_ratio', 'N/A')}\n")
            f.write(f"Total Return: {results.get('total_return', 'N/A')}%\n")
            f.write(f"Max Drawdown: {results.get('max_drawdown', 'N/A')}%\n")
            f.write(f'"""\n\n')
            f.write("import pandas as pd\nimport numpy as np\n\n")
            f.write(code)

        # 2. Store in history
        record = {
            "iteration": iteration,
            "strategy_name": strategy_name,
            "strategy_file": filename,
            "timestamp": datetime.now().isoformat(),
            "code": code,
            "evaluation": evaluation,
            "metrics": {
                "sharpe_ratio": results.get("sharpe_ratio"),
                "total_return": results.get("total_return"),
                "annualized_return": results.get("annualized_return"),
                "max_drawdown": results.get("max_drawdown"),
                "num_trades": results.get("num_trades"),
                "win_rate": results.get("win_rate"),
                "buy_hold_return": results.get("buy_hold_return"),
                "final_equity": results.get("final_equity"),
            },
        }
        self.history.append(record)

        # 3. Update results.json after each iteration (crash-safe)
        with open(self.results_path, "w") as f:
            json.dump(self.history, f, indent=2, default=str)

        print(f"  📁 Strategy saved: {filepath}")
        return record

    def log_error(self, iteration: int, error: str, code: str = ""):
        """Record a failed iteration."""
        record = {
            "iteration": iteration,
            "strategy_name": "ERROR",
            "timestamp": datetime.now().isoformat(),
            "error": error,
            "code": code,
        }
        self.history.append(record)

        with open(self.results_path, "w") as f:
            json.dump(self.history, f, indent=2, default=str)

    # ── Journal Generation ──────────────────────────────────────

    def write_journal(self, symbol: str = "", days: int = 0):
        """
        Generate a human-readable Markdown research journal for this run.
        """
        lines = []
        lines.append(f"# Tidemill — Research Journal")
        lines.append(f"")
        lines.append(f"**Run ID:** `{self.timestamp}`")
        lines.append(f"**Date:** {datetime.now().strftime('%Y-%m-%d %H:%M')}")
        if symbol:
            lines.append(f"**Symbol:** {symbol}")
        if days:
            lines.append(f"**Data Period:** {days} days")
        lines.append(f"**Total Iterations:** {len(self.history)}")
        lines.append(f"")

        # Summary table
        lines.append(f"## Performance Summary")
        lines.append(f"")
        lines.append(f"| # | Strategy | Sharpe | Return | MaxDD | Trades | Win Rate |")
        lines.append(f"|---|----------|--------|--------|-------|--------|----------|")

        best_sharpe = float("-inf")
        best_idx = -1

        for i, h in enumerate(self.history):
            if "error" in h:
                lines.append(f"| {h['iteration']} | ❌ ERROR | — | — | — | — | — |")
                continue

            m = h["metrics"]
            sharpe = m.get("sharpe_ratio", 0) or 0
            if sharpe > best_sharpe:
                best_sharpe = sharpe
                best_idx = i

            star = " ⭐" if i == best_idx else ""
            lines.append(
                f"| {h['iteration']} | {h['strategy_name']}{star} "
                f"| {m.get('sharpe_ratio', '—')} "
                f"| {m.get('total_return', '—')}% "
                f"| {m.get('max_drawdown', '—')}% "
                f"| {m.get('num_trades', '—')} "
                f"| {m.get('win_rate', '—')}% |"
            )

        lines.append(f"")

        # Detailed iteration logs
        lines.append(f"## Iteration Details")
        lines.append(f"")

        for h in self.history:
            lines.append(f"### Iteration {h['iteration']}: {h.get('strategy_name', 'Unknown')}")
            lines.append(f"")

            if "error" in h:
                lines.append(f"**Status:** Failed")
                lines.append(f"```\n{h['error']}\n```")
                lines.append(f"")
                continue

            m = h["metrics"]
            lines.append(f"**Sharpe:** {m.get('sharpe_ratio')} | "
                         f"**Return:** {m.get('total_return')}% | "
                         f"**MaxDD:** {m.get('max_drawdown')}% | "
                         f"**Trades:** {m.get('num_trades')} | "
                         f"**Win Rate:** {m.get('win_rate')}%")
            lines.append(f"")

            # AI's evaluation / reasoning
            if h.get("evaluation"):
                lines.append(f"**AI Analysis:**")
                lines.append(f"")
                lines.append(h["evaluation"])
                lines.append(f"")

            # Strategy code (collapsed for readability)
            lines.append(f"<details>")
            lines.append(f"<summary>View strategy code ({h.get('strategy_file', '')})</summary>")
            lines.append(f"")
            lines.append(f"```python")
            lines.append(h.get("code", "# No code recorded"))
            lines.append(f"```")
            lines.append(f"</details>")
            lines.append(f"")

        # Write journal
        with open(self.journal_path, "w") as f:
            f.write("\n".join(lines))

        print(f"\n📓 Research journal saved: {self.journal_path}")
        return self.journal_path

    # ── Cross-Run Knowledge Base ────────────────────────────────

    def load_knowledge_base(self) -> str:
        """Load existing knowledge base for AI to reference."""
        if os.path.exists(self.knowledge_base_path):
            with open(self.knowledge_base_path, "r") as f:
                return f.read()
        return ""

    def update_knowledge_base(self, new_learnings: str):
        """
        Append new learnings to the knowledge base.
        Called at the end of each run with a summary of what was discovered.
        """
        existing = self.load_knowledge_base()

        entry = f"\n\n---\n\n### Run {self.timestamp}\n\n{new_learnings}\n"

        if not existing:
            header = "# Tidemill — Knowledge Base\n\n"
            header += "Cumulative learnings from all strategy research runs.\n"
            header += "This file is automatically read by the AI at the start of each new run.\n"
            content = header + entry
        else:
            content = existing + entry

        with open(self.knowledge_base_path, "w") as f:
            f.write(content)

        print(f"🧠 Knowledge base updated: {self.knowledge_base_path}")

    def get_run_summary_for_knowledge(self) -> str:
        """Generate a concise summary of this run for the knowledge base."""
        if not self.history:
            return "No successful iterations."

        successful = [h for h in self.history if "error" not in h]
        if not successful:
            return "All iterations failed."

        best = max(successful, key=lambda h: h["metrics"].get("sharpe_ratio", 0))
        worst = min(successful, key=lambda h: h["metrics"].get("sharpe_ratio", 0))

        summary = f"**{len(self.history)} iterations** ({len(successful)} successful)\n\n"
        summary += f"- Best: **{best['strategy_name']}** "
        summary += f"(Sharpe {best['metrics']['sharpe_ratio']}, "
        summary += f"Return {best['metrics']['total_return']}%)\n"
        summary += f"- Worst: **{worst['strategy_name']}** "
        summary += f"(Sharpe {worst['metrics']['sharpe_ratio']})\n\n"

        # Collect all evaluations as learnings
        evaluations = [h.get("evaluation", "") for h in successful if h.get("evaluation")]
        if evaluations:
            summary += "**Key observations:**\n\n"
            for i, ev in enumerate(evaluations, 1):
                # Take first sentence of each evaluation as a learning
                first_line = ev.strip().split("\n")[0]
                summary += f"{i}. {first_line}\n"

        return summary


# ── Helpers ─────────────────────────────────────────────────────

def _extract_strategy_name(code: str, iteration: int) -> str:
    """Try to guess a strategy name from the code comments or logic."""
    code_lower = code.lower()

    indicators = []
    if "rsi" in code_lower:
        indicators.append("RSI")
    if "macd" in code_lower:
        indicators.append("MACD")
    if "bollinger" in code_lower or "bb_" in code_lower:
        indicators.append("Bollinger")
    if "ema" in code_lower or "sma" in code_lower:
        indicators.append("MA")
    if "volume" in code_lower and "vol_" in code_lower:
        indicators.append("Volume")
    if "atr" in code_lower:
        indicators.append("ATR")
    if "momentum" in code_lower:
        indicators.append("Momentum")
    if "mean_reversion" in code_lower or "mean reversion" in code_lower:
        indicators.append("MeanReversion")
    if "breakout" in code_lower:
        indicators.append("Breakout")
    if "vwap" in code_lower:
        indicators.append("VWAP")

    if indicators:
        return "_".join(indicators[:3])
    else:
        return f"strategy_v{iteration}"
