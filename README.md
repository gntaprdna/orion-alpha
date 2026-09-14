<div align="center">

# 🤖 Orion Alpha `v3.0`
### *Quantitative Swing-Trading Engine for Indonesia Stock Exchange (IDX / BEI)*

Automated 15-detector algorithmic swing system, walkforward backtested edge, official BEI tick-size precision, and multi-agent AI assistant.

[![Telegram Bot](https://img.shields.io/badge/Telegram-@orion__idx__bot-2CA5E0?style=for-the-badge&logo=telegram&logoColor=white)](https://t.me/orion_idx_bot)
[![Discord Community](https://img.shields.io/badge/Discord-Join%20Community-5865F2?style=for-the-badge&logo=discord&logoColor=white)](https://discord.gg/rSAPFDgewe)
[![Python Version](https://img.shields.io/badge/Python-3.10+-3776AB?style=for-the-badge&logo=python&logoColor=white)](https://www.python.org/)
[![Tests](https://img.shields.io/badge/Tests-220%20Passed-00D4AA?style=for-the-badge&logo=pytest&logoColor=white)](tests/)
[![License](https://img.shields.io/badge/License-MIT-blue?style=for-the-badge)](LICENSE)

[📱 Try Live Bot](https://t.me/orion_idx_bot) • [💬 Discord](https://discord.gg/rSAPFDgewe) • [📊 Strategy Docs](docs/strategy.md) • [🧪 Backtest Report](docs/backtest.md)

---

</div>

## 🌟 Overview

**Orion Alpha** is an institutional-grade, automated swing-trading platform built specifically for the **Indonesian Equity Market (IDX / BEI)**. It combines algorithmic setup detection, strict risk management, official exchange tick rules, and state-of-the-art AI narration into a lightweight, high-performance bot engine.

```
                         ┌─────────────────────────┐
                         │   15-Min Market Feed    │
                         └────────────┬────────────┘
                                      │
                                      ▼
┌───────────────────────────────────────────────────────────────────────────┐
│                           ORION SIGNAL ENGINE                             │
│                                                                           │
│   1. Technical Matrix (13+ Indicators: RSI, MACD, Ichimoku, ADX, ATR...)   │
│   2. 15 Setup Detectors (Donchian, VCP, Wyckoff Spring, Stage 2, etc.)   │
│   3. Dynamic S/R Levels & Market Regime Context (Bull / Bear / Range)     │
│   4. BEI Official Tick Size Rounding (Rp 1 / 2 / 5 / 10 / 25)             │
│   5. Risk/Reward Calculation (Entry Zone, Dynamic SL, TP1-TP3)            │
└─────────────────────────────────────┬─────────────────────────────────────┘
                                      │
               ┌──────────────────────┼──────────────────────┐
               ▼                      ▼                      ▼
        📱 Telegram Bot        💬 Discord Bot         📊 API / Export
```

---

## ⚡ Key Highlights

| Feature | Description |
| :--- | :--- |
| 🎯 **15 Algorithmic Setups** | Detects Pullback-Uptrend, Donchian Breakout, VCP, EMA200 Bounce, Wyckoff Spring, Pocket Pivot, Stage 2 Breakout, High-Tight Flag, and more. |
| 🇮🇩 **Official BEI Tick Sizes** | Every price level (Entry, SL, TP1–TP3) automatically conforms to Indonesia Stock Exchange fractional price steps (Rp 1, 2, 5, 10, 25). |
| 🧪 **Walkforward Backtested** | 4-fold rolling walkforward validation across 1,000+ historical trades with positive edge across all detectors. |
| 🤖 **Multi-Model AI Agents** | Powered by Google Gemini 2.5 Flash and local Qwen 2.5 3B for market regime analysis, portfolio tracking, and natural language trading. |
| 📈 **TradingView-Style Charts** | High-resolution candlestick charts with pattern shading, entry zones, target levels, and setup trigger markers. |
| 💼 **Smart Portfolio & Journal** | Natural-language position logger, auto fee calculation (0.15%), trailing SL alerts, and formatted XLSX export. |

---

## 🤖 Bot Commands

<details open>
<summary><b>📊 Market Analysis & Free Commands</b></summary>
<br>

| Command | Description |
| :--- | :--- |
| `/signal <KODE>` | Full technical signal analysis + Entry / SL / TP + interactive chart buttons |
| `/today` | Top 5 swing setup digest from scanned watchlists |
| `/price <KODE>` | Instant live price quotes and intraday movement |
| `/ihsg` | IHSG composite overview + macro correlation (USD/IDR, Gold, Oil) |
| `/regime` | Market regime detector (Bull/Bear/Sideways) with AI narrative |
| `/scan [sektor]` | Watchlist scanner across 10 IDX industry sectors |
| `/news [sumber]` | Real-time financial feeds (Global & Indonesia: CNBC, Bisnis, Kontan) |

</details>

<details>
<summary><b>💎 Starter Tier Features</b></summary>
<br>

| Command | Description |
| :--- | :--- |
| `/chart <KODE> [tgl]` | HD Candlestick chart with visual Entry/SL/TP zones & pattern overlays |
| `/fa <KODE>` | Fundamental scoring (0–100) on Valuation, Profitability, Growth + Graham Number |
| `/swing <KODE>` | 15-setup screener breakdown with quality score (0–100) |
| `/sizing <KODE>` | Position sizing risk calculator based on account equity |
| `/fascan` | Top 10 undervalued stocks filtered from active watchlist |
| `/fascreen` | Custom fundamental query filter (e.g. `pe<15 roe>15 score>60`) |
| `/kalkulator` | Average Down / Up, Position Size, and Multi-lot Portfolio Average calculator |
| `/alert` | Custom price alert monitor with automated triggers |
| `/watchlist` | Personal stock watchlist manager (up to 50 tickers) |
| `/edu [topik]` | Trading educational guides + dictionary of 30+ financial terms |
| 🔔 **Auto Broadcast** | 15-minute swing alerts during market hours + 16:15 WIB Closing Digest |

</details>

<details>
<summary><b>⚡ Pro Tier & Historical Testing</b></summary>
<br>

| Command | Description |
| :--- | :--- |
| `/backtest <KODE> [1y/2y/3y]` | Full historical simulation of swing engine rules |
| `/wfbt <KODE>` | Walkforward (rolling Out-Of-Sample) backtest report |
| `/share <KODE>` | Social-ready PNG signal card with clean branding |
| ✨ **Unlimited Access** | Unlimited daily signals, charts, and screeners |

</details>

<details>
<summary><b>👤 Portfolio AI & Owner Suite</b></summary>
<br>

| Command | Description |
| :--- | :--- |
| `/portfolio` | Natural language trade logger (`beli BBCA 10 lot 9400 sl 9200 tp1 9700`) |
| `/debrief` | Performance dashboard: Win Rate, Profit Factor, and Setup breakdown |
| `/export` | Export portfolio ledger to formatted, color-coded XLSX |
| `/prefs` | Customize default capital, risk %, broker fees, and chart styles |
| `/ai` | Interactive AI market assistant |
| `/content` | Automated market summary & social media draft generator |

</details>

---

## 🔔 Broadcast Schedule (WIB / UTC+7)

| Time Window | Event | Frequency | Target Audience |
| :--- | :--- | :--- | :--- |
| **09:00 – 16:00** | Algorithmic Swing Signals | Every 15 minutes | Starter & Pro Tiers |
| **09:00 – 16:00** | Price Alert Notifications | Real-time trigger | All Active Users |
| **09:00 – 16:00** | Portfolio SL/TP Proximity Warning | Every 15 minutes | Position Holders |
| **16:15** | Daily Market Closing Digest | Daily | All Users |

---

## 🏗️ Architecture & Project Structure

```
orion-alpha/
├── core/                        # Platform-agnostic analytical core
│   ├── signal_engine.py         # Signal orchestrator & rule execution
│   ├── swing.py                 # Setup dispatcher & SL/TP price calculator
│   ├── swing_setups.py          # 15 active algorithmic setup detectors
│   ├── data.py                  # Market data ingestion & BEI tick-size engine
│   ├── yf_proxy.py              # Cloudflare Worker proxy resilience layer
│   ├── indicators.py            # Technical indicator mathematical library
│   ├── patterns.py              # Chart pattern recognition (Cup & Handle, Flag)
│   ├── market.py                # Market regime scoring & adaptive weightings
│   ├── fundamental.py           # Fundamental scoring & Graham Number formulas
│   ├── backtest.py              # Walkforward simulation & trade modeling
│   ├── charts.py                # Matplotlib / mplfinance TradingView styler
│   ├── portfolio.py             # Transaction tracking & fee-adjusted P&L
│   └── tier_config.py           # SaaS tier definitions & feature gates
│
├── ai/                          # Multi-agent LLM intelligence
│   ├── agent.py                 # Orion Alpha general market assistant
│   ├── portfolio_agent.py       # Conversational portfolio agent
│   ├── portfolio_parser.py      # Ultra-fast sub-100ms regex parser
│   ├── content_agent.py         # Automated financial copywriter
│   └── regime_narrator.py       # Market regime qualitative synthesizer
│
├── telegram_bot/                # Telegram frontend (python-telegram-bot v21+)
│   ├── main.py                  # Async event loop & long-polling entry point
│   ├── broadcast.py             # Automated market-hours broadcast scheduler
│   └── handlers/                # 18 modular command & callback handlers
│
├── discord_bot/                 # Discord interface (discord.py Cogs)
├── tests/                       # 220 pure unit tests (~5s run time)
└── docs/                        # Formal strategy & backtest documentation
```

---

## 🚀 Quick Start

### 1. Prerequisites & Installation

```bash
# Clone the repository
git clone https://github.com/gencode22/orion-alpha.git
cd orion-alpha

# Set up Python virtual environment
python3 -m venv venv
source venv/bin/activate       # On Windows: venv\Scripts\activate

# Install dependencies
pip install -r requirements.txt
```

### 2. Environment Configuration

```bash
cp .env.example .env
```

Edit `.env` with your preferred credentials:

```env
# Core Bot Tokens
TELEGRAM_TOKEN=your_bot_token_from_botfather
OWNER_TELEGRAM_ID=your_telegram_numeric_id

# Optional: AI Engine
GEMINI_API_KEY=your_gemini_api_key

# Optional: Cloudflare Worker Proxy (for restricted VPS IPs)
YF_PROXY_BASE=https://your-worker.workers.dev
YF_PROXY_SECRET=optional_shared_secret

# Optional: Discord Bot
DISCORD_TOKEN=your_discord_bot_token
```

### 3. Launch Services

```bash
# Run Telegram Bot
python -m telegram_bot.main

# Or run all services with process management
./run.sh
```

### 4. Run Test Suite

```bash
pytest tests/ -q
# Output: 220 passed in ~5s (100% isolated, zero network calls required)
```

---

## 🛡️ Reliability & Security

- **Zero-Data Loss Architecture:** SQLite databases automatically backup to `data/backups/` upon startup with rolling 7-day retention.
- **Failover & Proxies:** Automatic 3x exponential backoff retry with Cloudflare Worker proxy support for uninterrupted Yahoo Finance feeds.
- **Deduplication Engine:** Persistent state logging prevents duplicate broadcast triggers across bot restarts.
- **Deterministic Testing:** 220 automated unit tests run in memory-isolated environments without touching production databases.

---

## 🛠️ Tech Stack

<div align="center">

| Component | Stack |
| :--- | :--- |
| **Core & Quant** | Python 3.10+, NumPy, pandas, mplfinance, matplotlib |
| **Messaging** | `python-telegram-bot` 21+ (Asyncio), `discord.py` 2.3+ |
| **AI / LLM** | Google Gemini 2.5 Flash, Ollama / Qwen 2.5 3B |
| **Data Engine** | Yahoo Finance (OHLCV IDX), Cloudflare Workers |
| **Storage** | SQLite with Schema Migrations (`PRAGMA user_version`) |
| **Testing** | Pytest (220 tests, ~5s execution, pure offline) |

</div>

---

## ⚠️ Disclaimer

> **Educational and Informational Purposes Only.** All trading signals and algorithmic outputs produced by Orion Alpha are intended solely for educational analysis and research. They do not constitute financial, investment, or legal advice. Always conduct your own research (DYOR) and apply personal risk management before making investment decisions. Market data feeds reflect standard ~15-minute exchange delays.

---

## 📄 License

Distributed under the **MIT License**. See [LICENSE](LICENSE) for more information.

<div align="center">
<sub>Built with ⚡ by <a href="https://github.com/gencode22">gencode22</a></sub>
</div>
