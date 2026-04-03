# Tidemill

Crypto trading strategy 自動研究系統。AI 生成策略 → 回測 → 評估 → 改進，循環迭代。

## 快速執行

```bash
# 安裝依賴
pip install -r requirements.txt
# 如果要用 OpenAI：pip install openai
# 如果要用 Anthropic SDK：pip install anthropic

# 執行主迴圈（auto-detect provider）
python main.py

# 指定 provider
python main.py --provider openai --model gpt-4o
python main.py --provider anthropic --model claude-sonnet-4-20250514
python main.py --provider claude-code
python main.py --provider ollama --model llama3.1:70b

# 完整參數
python main.py --provider openai -n 10 --symbol ETH/USDT --days 60 --data data.csv
```

## 專案結構

```
tidemill/
├── main.py                 # 入口。主迴圈 orchestrator
├── config.py               # 所有設定（provider、model、資金、手續費）
├── llm_router.py           # LLM 統一路由層（Claude Code / Anthropic / OpenAI / Ollama）
├── strategy_generator.py   # 策略生成、程式碼執行、結果評估
├── backtester.py           # 向量化回測引擎（pandas-based）
├── data_fetcher.py         # 透過 ccxt 抓交易所 OHLCV K 線
├── research_logger.py      # 研究日誌、策略存檔、跨次知識累積
├── requirements.txt
└── runs/                   # 執行產出（自動建立）
    ├── knowledge_base.md   # 跨次執行累積的知識
    └── run_YYYYMMDD_HHMMSS/
        ├── strategies/     # 每輪策略獨立 .py 檔
        ├── journal.md      # Markdown 研究報告
        └── results.json    # 完整歷史 JSON
```

## 模組職責與呼叫關係

```
main.py
  ├→ init_llm()              (strategy_generator.py → llm_router.py)
  ├→ fetch_ohlcv()           (data_fetcher.py → ccxt)
  ├→ generate_strategy()     (strategy_generator.py → LLMRouter.call())
  ├→ execute_strategy()      (strategy_generator.py — exec 生成的 code)
  ├→ run_backtest()          (backtester.py — 純 pandas 運算)
  ├→ evaluate_results()      (strategy_generator.py → LLMRouter.call())
  └→ ResearchLogger          (research_logger.py — 存檔與知識累積)
```

## 關鍵設計決策

### LLM 路由（llm_router.py）
- `LLMRouter` class 統一所有 provider 的介面，只暴露 `call(prompt, system, max_tokens)` 方法
- `auto` 偵測順序：claude-code CLI → OPENAI_API_KEY → ANTHROPIC_API_KEY → ollama CLI
- 新增 provider 只需加一個 `_call_xxx` 方法 + 更新 `dispatch` dict 和 `_auto_detect`
- Ollama 透過 OpenAI-compatible endpoint (localhost:11434/v1) 呼叫，共用 openai SDK

### 策略生成（strategy_generator.py）
- LLM 必須回傳包含 `generate_signals(df)` 函數的 Python code block
- `execute_strategy()` 用 `exec()` 在受限 namespace 執行（只有 pd、np）
- 策略的 input 是 OHLCV DataFrame，output 是 signal Series（1=long, 0=flat, -1=short）
- `extract_code()` 從 markdown code block 中提取 Python code

### 回測（backtester.py）
- 向量化計算，不是逐 bar 模擬
- 費用模型：`position_changes * (fee + slippage)`
- 指標：Sharpe Ratio（年化）、Max Drawdown、Win Rate、Total Return
- `results["_equity_curve"]` 存有完整 equity DataFrame 供進階分析

### 資料（data_fetcher.py）
- 使用單一交易所資料（預設 Binance），非聚合市場資料
- 分頁拉取（每次 1000 根 K 線），自動處理去重和排序
- 支援存檔為 CSV 和從 CSV 載入，避免重複請求

### 研究日誌（research_logger.py）
- 每輪策略獨立存為 `.py` 檔（含 docstring 記錄指標）
- 策略命名自動從 code 中辨識指標關鍵字（RSI、MACD、Bollinger 等）
- `knowledge_base.md` 跨次累積，下次執行時餵給 LLM 避免重複犯錯
- `results.json` 每輪都寫入（crash-safe）

## 開發指引

### 修改策略生成邏輯
編輯 `strategy_generator.py` 中的 `SYSTEM_PROMPT` 來改變 AI 生成策略的方向和約束。

### 新增 LLM Provider
1. 在 `llm_router.py` 的 `LLMRouter` class 加 `_call_newprovider()` 方法
2. 在 `dispatch` dict 加入對應 entry
3. 在 `_auto_detect()` 和 `_validate()` 加入偵測/驗證邏輯
4. 在 `config.py` 的 `MODELS` dict 加預設 model 名
5. 在 `main.py` 的 argparse `choices` 加入新 provider 名稱

### 修改回測引擎
`backtester.py` 的 `run_backtest()` 接受 signals Series（1/0/-1），回傳 dict。
新增指標只需在 results dict 加欄位，同時更新 `format_results()` 的格式化字串。

### 環境變數
- `ANTHROPIC_API_KEY` — Anthropic SDK 用
- `OPENAI_API_KEY` — OpenAI SDK 用（也用於 Ollama 的 OpenAI-compatible mode）
- Claude Code 的 `claude` CLI 使用自身認證，不需額外 key

## 常見任務

```bash
# 只抓資料不跑策略
python data_fetcher.py

# 用已有資料跑（跳過重新抓取）
python main.py --data data.csv

# 查看某次 run 的研究日誌
cat runs/run_*/journal.md

# 查看跨次累積知識
cat runs/knowledge_base.md

# 直接用某個歷史策略回測
python -c "
from data_fetcher import load_data
from backtester import run_backtest, format_results
from strategy_generator import execute_strategy
df = load_data('data.csv')
code = open('runs/run_xxx/strategies/iter_01_xxx.py').read()
signals = execute_strategy(code, df)
print(format_results(run_backtest(df, signals)))
"
```
