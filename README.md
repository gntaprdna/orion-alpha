# 🤖 SignalBot IDX v2.0.6

> Bot Discord untuk analisis teknikal & fundamental saham Bursa Efek Indonesia (BEI/IDX) — dilengkapi Web Dashboard real-time.

![Python](https://img.shields.io/badge/Python-3.10+-3776AB?style=flat&logo=python&logoColor=white)
![discord.py](https://img.shields.io/badge/discord.py-2.3+-5865F2?style=flat&logo=discord&logoColor=white)
![FastAPI](https://img.shields.io/badge/FastAPI-0.110+-009688?style=flat&logo=fastapi&logoColor=white)
![License](https://img.shields.io/badge/license-MIT-green?style=flat)
![Status](https://img.shields.io/badge/status-active-brightgreen?style=flat)

---

## ✨ Fitur Utama

| Kategori | Fitur |
|----------|-------|
| 📊 **Teknikal** | RSI, MACD, Bollinger Band, EMA, Supertrend, Ichimoku, ADX, ATR, OBV, MFI, CMF, Stochastic, PSAR |
| 🔍 **Swing Screener** | 16 setup otomatis: VCP, Donchian, Pullback, Flat Base, Cup & Handle, Flag, dll |
| 📈 **Chart** | Candlestick + indikator PNG, Full Chart, Pattern Chart |
| 🧮 **Fundamental** | Scoring 0–100: Valuasi, Profitabilitas, Kesehatan, Growth + Graham Number |
| 🔬 **Strategy Lab** | Backtest & bandingkan 11 strategi TA dengan biaya IDX realistis |
| 🔔 **Alert Otomatis** | Breakout resistance/support setiap 15 menit jam bursa |
| 📰 **News** | RSS global (Reuters, Investing.com) + Indonesia (CNBC ID, Bisnis.com, Kontan) |
| 📚 **Edukasi** | 30 topik (teknikal, fundamental, makro, corporate action, strategi trading), kamus 30+ istilah |
| 📝 **Journal** | Log sinyal otomatis + evaluasi akurasi harian |
| 🌐 **Web Dashboard** | Dashboard real-time 60 saham: harga, signal, score, confluence, RSI, ADX, Supertrend |

---

## 🌐 Web Dashboard

Dashboard web berbasis FastAPI yang berjalan di `http://localhost:8000`, terpisah dari bot Discord.

**Fitur dashboard:**
- Tabel 60 saham watchlist dengan signal BUY/SELL/NETRAL real-time
- Score 0–100 & Confluence 0–12 (identik dengan `!signal`)
- Data makro: IHSG, USD/IDR, Gold, Oil
- Market Regime: BULL / BEAR / KOREKSI / SIDEWAYS
- Filter per sektor, sort per kolom, search kode
- Auto-refresh setiap 5 menit, cache 5 menit

---

## 📋 Command List

```
!signal [KODE]           → Full TA: 12 indikator + scoring + SL/TP
!chart [KODE] [period]   → Candlestick chart PNG
!sr [KODE]               → Support & Resistance
!mtf [KODE]              → Multi-Timeframe (Daily/Weekly/4H)
!scan [sektor]           → Scan 60 saham watchlist
!swing [KODE]            → Swing screener 16 setup
!fa [KODE]               → Analisis fundamental scoring 0-100
!compare [K1] [K2]       → Perbandingan fundamental 2 saham
!fascan                  → Scan undervalue seluruh watchlist
!lab [KODE] [period]     → Strategy Lab backtest 11 strategi
!volume [KODE]           → Scan volume spike
!dividend [KODE]         → Info dividen lengkap
!regime                  → Kondisi pasar IHSG saat ini
!sizing [KODE] [modal]   → Kalkulasi position sizing
!news [KODE/global/id]   → Berita pasar & emiten
!edu [topik]             → Materi edukasi 30 topik (rsi, vcp, ipo, waran, trend...)
!replay [KODE]           → Validasi akurasi sinyal historis
!help                    → Daftar lengkap command
```

---

## ⚙️ Setup

### 1. Clone & Install

```bash
git clone https://github.com/gencode22/signalbot-idx.git
cd signalbot-idx
python -m venv venv
source venv/bin/activate  # Windows: venv\Scripts\activate
pip install -r requirements.txt
```

### 2. Konfigurasi `.env`

```bash
cp .env.example .env
```

Edit `.env`:

```env
DISCORD_TOKEN=your_bot_token_here
SIGNAL_CHANNEL_ID=123456789
BRIEF_CHANNEL_ID=123456789
EDU_CHANNEL_ID=123456789
ALERT_CHANNEL_ID=123456789
JOURNAL_CHANNEL_ID=123456789
```

### 3. Jalankan

**Semua sekaligus (bot + dashboard):**

```bash
./run.sh
# Pilih [1] untuk jalankan keduanya
# Buka http://localhost:8000 untuk dashboard
```

**Atau terpisah:**

```bash
# Terminal 1 — bot Discord
python bot.py

# Terminal 2 — web dashboard
uvicorn dashboard.server:app --host 127.0.0.1 --port 8000 --reload
```

---

## 📁 Struktur Project

```
signalbot-idx/
├── bot.py              # Bot Discord (semua logika ~7000+ baris)
├── run.sh              # Launcher: jalankan bot + dashboard sekaligus
├── requirements.txt
├── .env.example
├── dashboard/
│   ├── server.py       # FastAPI web dashboard
│   └── templates/
│       └── index.html  # UI dashboard
├── data/
│   └── signals.db      # Signal journal (SQLite, auto-generated)
└── venv/               # Virtual environment
```

---

## 🕐 Jadwal Otomatis (WIB)

| Waktu | Tugas |
|-------|-------|
| 07:30 | Tip Pagi harian |
| 08:00 Senin | Weekly Lesson |
| 08:30 Senin | Weekly Fundamental Brief |
| 08:45 | Morning Brief (IHSG, makro, top pick) |
| 09:15 & 15:45 | Auto Signal Scan (top 5 BUY) |
| 09:00–16:00 | Breakout Alert setiap 15 menit |
| 12:15 | Midday Brief |
| 16:15 | Closing Brief |
| 16:30 | Evaluasi Journal |

---

## 🛠 Tech Stack

- **Python 3.10+** — core language
- **discord.py 2.3+** — Discord bot framework
- **FastAPI + uvicorn** — web dashboard server
- **yfinance** — data OHLCV IDX (delay ~15 menit)
- **pandas / numpy** — kalkulasi indikator
- **mplfinance / matplotlib** — chart generation
- **SQLite** — signal journal storage
- **pytz** — timezone WIB (Asia/Jakarta)

---

## ⚠️ Disclaimer

> Bot ini dibuat untuk tujuan **edukasi** semata. Sinyal yang dihasilkan **bukan rekomendasi investasi resmi**. Selalu lakukan riset mandiri (DYOR) sebelum mengambil keputusan investasi.

---

## 📄 License

MIT License — feel free to fork & modify.
