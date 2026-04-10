# SignalBot IDX — CLAUDE.md

## Project Overview

**SignalBot IDX** is a Discord bot for Indonesian stock market (BEI/IDX) analysis. It provides technical analysis, fundamental analysis, market monitoring, news aggregation, and financial education via Discord commands and automated broadcasts.

- Tracks **60 stocks** across 9 sectors
- All code lives in a **single file**: `bot.py` (~6350+ lines)
- Targets Indonesian retail investors; UI text is in **Indonesian**

## Tech Stack

- **Language**: Python 3.10+
- **Framework**: discord.py 2.3.0+
- **Data**: yfinance (OHLCV, delayed ~15 min), pandas, numpy
- **Charts**: mplfinance, matplotlib
- **Other**: python-dotenv, pytz (WIB/Asia/Jakarta), requests (RSS feeds)

## Project Structure

```
signalbot-idx/
├── bot.py              # All bot logic (~6350 lines)
├── requirements.txt
├── .env                # Discord token + channel IDs (not committed)
├── .env.example        # Template
├── README.md           # Docs in Indonesian
└── venv/               # Virtual environment
```

## Setup & Run

```bash
# Install dependencies
source venv/bin/activate
pip install -r requirements.txt

# Configure
cp .env.example .env
# Edit .env: DISCORD_TOKEN, SIGNAL_CHANNEL_ID, BRIEF_CHANNEL_ID, EDU_CHANNEL_ID, ALERT_CHANNEL_ID

# Run
python bot.py
```

## Architecture — bot.py Sections

| Lines | Section |
|-------|---------|
| 1–615 | Config: watchlist (60 stocks by sector), IDX30/LQ45 lists, tips/lessons, env vars |
| 618–810 | Data fetchers & helpers: `get_df()`, `get_price()`, `get_macro()`, RSS news aggregators (`get_global_news()`, `get_indonesia_news()`, `get_emiten_news()`) |
| 817–995 | Technical indicators: RSI, MACD, BB, Stochastic, ADX, ATR, OBV, MFI, CMF, Supertrend, Parabolic SAR, Ichimoku, StochRSI, S/R, divergences, candlestick patterns |
| 998–1590 | Chart pattern detection: Double Top/Bottom, Triangle, Head & Shoulders, Channel, Wedge, Flag/Pennant, Cup & Handle, Rectangle + `detect_chart_patterns()` |
| 1643–2400 | Chart generators: `generate_pattern_chart()`, `generate_full_chart()` |
| 2401–2460 | Market helpers: `get_vwap_intraday()`, `get_market_regime()`, `calc_confluence()` |
| 2478–2575 | Breakout detection: `detect_breakout()`, daily state reset |
| 2576–2910 | Swing screener: `analyze_swing()`, `breakout_embed()`, `swing_embed()`, `swing_scan_embed()` |
| 2913–3115 | Signal & analysis: `generate_signal()`, `mtf_signal()`, `analyze_sr()` |
| 3119–3195 | Chart generation: `generate_chart()` (candlestick + indicators PNG) |
| 3197–3350 | UI components: `SignalView`, `FAView`, `QuizView` (discord.py Views/Buttons) |
| 3354–3475 | Embed builders: `signal_embed()`, `sr_embed()`, score/confluence bar helpers |
| 3478–3735 | Fundamental analysis: `get_fundamental()`, `analyze_fundamental()`, `fundamental_embed()`, `build_weekly_brief()` |
| 3784–3912 | Auto broadcast builders: `build_morning_brief()`, `build_midday_brief()`, `build_closing_brief()` |
| 3915–6215 | Discord commands: `!help`, `!signal`, `!chart`, `!sr`, `!mtf`, `!price`, `!ihsg`, `!scan`, `!brief`, `!news`, `!watchlist`, `!fa`, `!compare`, `!fascan`, `!weeklybrief`, `!edu`, `!kamus`, `!quiz`, `!regime`, `!sizing`, `!trail`, `!correlasi`, `!backtest`, `!btswing`, `!swing`, `!breakout`, `!fullchart`, `!pattern`, `!volume`, `!dividend`, `!replay`, `!ping` |
| 6221–6340 | Background loops: `auto_signal_loop`, `market_brief_loop`, `edu_loop`, `breakout_alert_loop` |
| 6343–6356 | Error handler + `bot.run()` |

## Key Design Patterns

### Signal Scoring (Confluence)
- Each indicator contributes ±1 to ±2 points
- Total ≥+4 = STRONG BUY, ≥+2 = BUY, ≤-4 = STRONG SELL, ≤-2 = SELL, else = HOLD
- Confluence score 0–12 shows indicator alignment

### Fundamental Scoring
- 0–100 scale: Valuation (P/E, P/B, PEG) + Profitability (ROE, Net Margin, ROA) + Health (D/E, Current Ratio) + Growth (EPS/Revenue CAGR)
- Graham Number calculated for margin of safety

### Tickers
- Yahoo Finance format with `.JK` suffix (e.g., `BBCA.JK`)

### Timezone
- All schedules in **WIB (Asia/Jakarta, UTC+7)**
- Market hours: 09:00–16:00 Mon–Fri

### Scheduled Tasks (WIB)
| Time | Task |
|------|------|
| 07:30 | Daily tip |
| Mon 08:00 | Weekly lesson |
| Mon 08:30 | Weekly brief |
| 08:45 | Morning brief |
| 09:15 & 15:45 | Auto signal scan |
| Every 15 min (09:00–16:00) | Breakout alert scan |
| 12:15 | Midday brief |
| 13:00 | Daily quiz |
| 16:15 | Closing brief |

### News Sources
- Global: Reuters, Investing.com (RSS)
- Indonesia: CNBC ID, Bisnis.com, Kontan (RSS)
- Company news: yfinance news API

## Important Notes

- **Single-file codebase** — avoid splitting unless necessary; the existing pattern is intentional
- **Educational purpose only** — bot includes disclaimer: not official investment advice
- **Data is delayed ~15 min** (yfinance free tier)
- All user-facing text and embeds are in **Indonesian (Bahasa Indonesia)**
