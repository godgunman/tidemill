# Tidemill

讓 AI 自動想策略、回測、評估、改進的循環系統。支援多種 LLM provider。

## 架構

```
LLM (Claude / OpenAI / Ollama)     你的電腦
┌──────────────────┐              ┌──────────────────┐
│  生成策略代碼      │──code──→    │ execute_strategy() │
│  評估回測結果      │←─results──  │ run_backtest()     │
│  提出改進方向      │              │ OHLCV data (ccxt)  │
└──────────────────┘              └──────────────────┘
        ↑                                │
        └────────── loop ────────────────┘
```

## 支援的 LLM Provider

| Provider | 需要 | 適合場景 |
|----------|------|---------|
| `claude-code` | 安裝 Claude Code CLI | 不用設 API key，最方便 |
| `openai` | `OPENAI_API_KEY` + `pip install openai` | 用 GPT-4o 跑策略 |
| `anthropic` | `ANTHROPIC_API_KEY` + `pip install anthropic` | 用 Claude API 跑 |
| `ollama` | 安裝 Ollama + 下載模型 | 免費、本地跑、適合大量實驗 |

系統預設 `auto` 模式，會依序偵測可用的 provider：Claude Code → OpenAI → Anthropic → Ollama。

## 快速開始

```bash
pip install -r requirements.txt

# 自動偵測 provider
python main.py

# 指定 provider 和 model
python main.py --provider openai --model gpt-4o
python main.py --provider anthropic --model claude-sonnet-4-20250514
python main.py --provider ollama --model llama3.1:70b

# 完整自訂
python main.py --provider openai --model gpt-4o -n 10 --symbol ETH/USDT --days 60
```

### 各 Provider 環境設定

```bash
# Claude Code（不需要 API key）
# 確認已安裝: https://docs.claude.com/en/docs/claude-code

# OpenAI
pip install openai
export OPENAI_API_KEY="sk-..."

# Anthropic
pip install anthropic
export ANTHROPIC_API_KEY="sk-ant-..."

# Ollama（本地免費）
# 安裝: https://ollama.com
ollama pull llama3.1:70b
ollama serve
```

## 檔案說明

| 檔案 | 功能 |
|------|------|
| `config.py` | 設定：provider、model、資金、手續費、迴圈次數 |
| `llm_router.py` | LLM 統一路由層，支援多 provider 切換 |
| `strategy_generator.py` | 策略生成/執行/評估，透過 llm_router 呼叫 AI |
| `data_fetcher.py` | 透過 ccxt 從交易所抓歷史 K 線資料 |
| `backtester.py` | 簡易向量化回測引擎，計算 Sharpe、MaxDD 等指標 |
| `research_logger.py` | 研究日誌、每輪策略存檔、跨次知識累積 |
| `main.py` | 主迴圈：生成 → 回測 → 評估 → 改進 |

## 產出結構

```
runs/
  run_20260403_153000/
    strategies/
      iter_01_MA_Crossover.py      ← 每輪策略獨立 .py 檔
      iter_02_RSI_Bollinger.py
    journal.md                      ← Markdown 研究報告
    results.json                    ← 完整歷史紀錄
  knowledge_base.md                 ← 跨次執行知識累積
```

## 下一步可以做的改進

- **Walk-forward validation** — 分割 train/test 資料避免過擬合
- **多幣種測試** — 同一策略跑多個幣種看泛化能力
- **多交易所驗證** — 同一策略在 Binance、OKX、Bybit 上交叉驗證
- **風險限制** — 加入最大持倉、每日停損等約束條件
- **策略組合** — 讓 AI 把多個策略組合成 ensemble
- **即時通知** — 接 Telegram bot 回報結果
