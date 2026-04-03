"""
Tidemill - LLM Router
Unified interface for calling different LLM providers.

Supported providers:
  claude-code  → `claude -p` CLI (no API key, uses your Claude Code subscription)
  anthropic    → anthropic Python SDK (needs ANTHROPIC_API_KEY)
  openai       → openai Python SDK (needs OPENAI_API_KEY)
  ollama       → local Ollama server (no API key, needs `ollama serve` running)

Usage:
    from llm_router import LLMRouter

    llm = LLMRouter(provider="openai", model="gpt-4o")
    response = llm.call("Write me a trading strategy", system="You are a quant.")

    # Or auto-detect:
    llm = LLMRouter()  # picks the first available provider
"""

import os
import shutil
import subprocess
from typing import Optional

from config import MODELS, DEFAULT_PROVIDER


class LLMRouter:
    """Routes LLM calls to the appropriate provider."""

    def __init__(
        self,
        provider: str = DEFAULT_PROVIDER,
        model: Optional[str] = None,
    ):
        """
        Args:
            provider: "claude-code", "anthropic", "openai", "ollama", or "auto"
            model: Model name override. If None, uses the default from config.MODELS.
        """
        if provider == "auto":
            provider = self._auto_detect()

        self.provider = provider
        self.model = model or MODELS.get(provider, "")

        # Validate early
        self._validate()
        print(f"[LLM Router] Provider: {self.provider} | Model: {self.model}")

    # ── Auto Detection ──────────────────────────────────────────

    @staticmethod
    def _auto_detect() -> str:
        """Try providers in order of preference: claude-code → openai → anthropic → ollama."""
        if shutil.which("claude"):
            return "claude-code"
        if os.environ.get("OPENAI_API_KEY"):
            return "openai"
        if os.environ.get("ANTHROPIC_API_KEY"):
            return "anthropic"
        # Check if Ollama is running locally
        if shutil.which("ollama"):
            return "ollama"
        raise RuntimeError(
            "No LLM provider available. Set up one of the following:\n"
            "  1. Install Claude Code:  https://docs.claude.com/en/docs/claude-code\n"
            "  2. Set OPENAI_API_KEY:   export OPENAI_API_KEY='sk-...'\n"
            "  3. Set ANTHROPIC_API_KEY: export ANTHROPIC_API_KEY='sk-ant-...'\n"
            "  4. Install Ollama:        https://ollama.com"
        )

    def _validate(self):
        """Check that the selected provider is actually usable."""
        if self.provider == "claude-code" and not shutil.which("claude"):
            raise RuntimeError("Provider 'claude-code' selected but `claude` CLI not found in PATH.")
        if self.provider == "anthropic" and not os.environ.get("ANTHROPIC_API_KEY"):
            raise RuntimeError("Provider 'anthropic' selected but ANTHROPIC_API_KEY not set.")
        if self.provider == "openai" and not os.environ.get("OPENAI_API_KEY"):
            raise RuntimeError("Provider 'openai' selected but OPENAI_API_KEY not set.")
        if self.provider == "ollama" and not shutil.which("ollama"):
            raise RuntimeError("Provider 'ollama' selected but `ollama` not found in PATH.")

    # ── Unified Call ────────────────────────────────────────────

    def call(
        self,
        prompt: str,
        system: str = "",
        max_tokens: int = 2000,
    ) -> str:
        """
        Send a prompt to the configured LLM and return the response text.

        Args:
            prompt: User message
            system: System prompt (instruction)
            max_tokens: Max response length (ignored by some providers)

        Returns:
            Response text string
        """
        dispatch = {
            "claude-code": self._call_claude_code,
            "anthropic": self._call_anthropic,
            "openai": self._call_openai,
            "ollama": self._call_ollama,
        }

        fn = dispatch.get(self.provider)
        if not fn:
            raise ValueError(f"Unknown provider: {self.provider}")

        return fn(prompt, system, max_tokens)

    # ── Provider Implementations ────────────────────────────────

    def _call_claude_code(self, prompt: str, system: str, max_tokens: int) -> str:
        """Claude Code CLI — no API key needed. Retries on empty responses."""
        cmd = ["claude", "-p", "--model", self.model]

        # Combine system + user prompt via stdin to avoid issues with
        # --system-prompt silently returning empty on long text.
        if system:
            full_prompt = f"[System Instructions]\n{system}\n\n[User Request]\n{prompt}"
        else:
            full_prompt = prompt

        max_retries = 3
        for attempt in range(max_retries):
            result = subprocess.run(
                cmd,
                input=full_prompt,
                capture_output=True,
                text=True,
                timeout=120,
            )

            if result.returncode != 0:
                raise RuntimeError(f"claude CLI error: {result.stderr}")

            output = result.stdout.strip()
            if output:
                return output

            if attempt < max_retries - 1:
                print(f"  ⚠️  Empty response from claude CLI, retrying ({attempt + 2}/{max_retries})...")

        return output

    def _call_anthropic(self, prompt: str, system: str, max_tokens: int) -> str:
        """Anthropic SDK — needs ANTHROPIC_API_KEY."""
        import anthropic

        client = anthropic.Anthropic()
        kwargs = {
            "model": self.model,
            "max_tokens": max_tokens,
            "messages": [{"role": "user", "content": prompt}],
        }
        if system:
            kwargs["system"] = system

        response = client.messages.create(**kwargs)
        return response.content[0].text

    def _call_openai(self, prompt: str, system: str, max_tokens: int) -> str:
        """OpenAI SDK — needs OPENAI_API_KEY."""
        from openai import OpenAI

        client = OpenAI()
        messages = []
        if system:
            messages.append({"role": "system", "content": system})
        messages.append({"role": "user", "content": prompt})

        response = client.chat.completions.create(
            model=self.model,
            messages=messages,
            max_tokens=max_tokens,
        )

        return response.choices[0].message.content

    def _call_ollama(self, prompt: str, system: str, max_tokens: int) -> str:
        """Ollama local — no API key, uses OpenAI-compatible endpoint."""
        from openai import OpenAI

        client = OpenAI(
            base_url="http://localhost:11434/v1",
            api_key="ollama",  # Ollama doesn't need a real key
        )

        messages = []
        if system:
            messages.append({"role": "system", "content": system})
        messages.append({"role": "user", "content": prompt})

        response = client.chat.completions.create(
            model=self.model,
            messages=messages,
        )

        return response.choices[0].message.content

    # ── Info ────────────────────────────────────────────────────

    def info(self) -> dict:
        """Return current router configuration."""
        return {
            "provider": self.provider,
            "model": self.model,
        }

    def __repr__(self) -> str:
        return f"LLMRouter(provider='{self.provider}', model='{self.model}')"
