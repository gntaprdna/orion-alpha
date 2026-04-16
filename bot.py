#!/usr/bin/env python3
"""
SignalBot IDX v2.0.6 — Full Edition
════════════════════════════════════════════════════════════

ANALISIS TEKNIKAL
  - !signal [KODE]  → Full TA: RSI/MACD/BB/EMA/ATR/OBV/MFI/CMF/Supertrend/PSAR/Divergence/Candle
  - !chart [KODE]   → Candlestick + EMA + BB + Supertrend + Volume + RSI + MACD (PNG)
  - !sr [KODE]      → Support & Resistance + 52-Week Range
  - !mtf [KODE]     → Multi-Timeframe (Daily / Weekly / 4H)
  - !scan [sektor]  → Scan 60 saham watchlist, filter per sektor
  - !swing [KODE/sektor/idx30/lq45] → Swing screener 1 minggu–1 bulan
  - !pattern [KODE] [period]  → Chart pattern: Double Top/Bottom, Triangle + gambar
  - !fullchart [KODE] [period] → Chart gabungan: teknikal + pattern dalam 1 gambar
  - Buttons interaktif: [Chart] [S&R] [MTF] [Scan Sektor] di setiap signal

ANALISIS FUNDAMENTAL
  - !fa [KODE]         → Scoring 0-100: Valuasi / Profitabilitas / Kesehatan / Growth + Graham Number
  - !compare [K1] [K2] → Perbandingan fundamental 2 saham side-by-side
  - !fascan [filter]   → Scan undervalue seluruh watchlist (filter: under/over/sektor)
  - !weeklybrief       → Digest mingguan top undervalue dari watchlist
  - Buttons FAView: [Chart] [Signal TA] [News] [FA Sektor]

MARKET BRIEF OTOMATIS (BRIEF_CHANNEL)
  - 08:30 Senin → Weekly Fundamental Brief
  - 08:45 harian → Morning Brief: IHSG, Makro, Top Pick, News Global+Indonesia
  - 12:15 harian → Midday Brief: Update sesi pagi
  - 16:15 harian → Closing Brief: Penutupan, Watchlist besok, News per emiten

NEWS
  - !news            → News pasar Global + Indonesia (RSS + yfinance)
  - !news global     → Hanya Reuters / Investing.com
  - !news id         → Hanya CNBC Indonesia / Bisnis.com / Kontan
  - !news [KODE]     → News emiten: yfinance + RSS keyword search
  - Sumber: Reuters, Investing.com, CNBC Indonesia, Bisnis.com, Kontan

EDUKASI (EDU_CHANNEL)
  - 07:30 harian → Tip Pagi (rotasi: Makro/Fundamental/Teknikal/Mikro/Mindset)
  - Senin 08:00  → Weekly Lesson (topik berputar tiap minggu)
  - 13:00 harian → Quiz Siang interaktif
  - !edu [topik]     → Materi lengkap (30 topik: teknikal, fundamental, makro, corporate action, strategi)
  - !kamus [istilah] → Definisi 30+ istilah keuangan
  - !edu [topik]     → Materi edukasi 30 topik (teknikal, fundamental, strategi, corporate action)

VOLUME & DIVIDEN
  - !volume [KODE/sektor/idx30/lq45] → Scan volume spike >2x (akumulasi/distribusi)
  - !dividend [KODE]                 → Info dividen: yield, payout ratio, history, simulasi

SIGNAL REPLAY
  - !replay [KODE] [period]  → Validasi akurasi signal historis (1mo/3mo/6mo)

LAINNYA
  - !price [KODE]  → Harga terkini
  - !ihsg          → Info IHSG
  - !watchlist     → Daftar 60 saham per sektor
  - !brief         → Trigger manual market brief
  - !ping          → Cek latensi
  - Status bot rotasi otomatis
  - Footnote edukatif acak di setiap signal
"""
import os, asyncio, io, discord, random, statistics
from discord.ext import commands, tasks
from discord import ui
from dotenv import load_dotenv
import yfinance as yf
import pandas as pd
import numpy as np
from datetime import datetime, timedelta
import pytz
import matplotlib
matplotlib.use("Agg")  # Non-GUI backend — aman untuk thread
import mplfinance as mpf
import matplotlib.pyplot as plt
import matplotlib.gridspec as gridspec
import matplotlib.patches as mpatches
import sqlite3
from pathlib import Path
import warnings
warnings.filterwarnings("ignore", category=UserWarning, message=".*Glyph.*")

load_dotenv()
DISCORD_TOKEN       = os.getenv("DISCORD_TOKEN")
SIGNAL_CHANNEL      = int(os.getenv("SIGNAL_CHANNEL_ID", "0"))
BRIEF_CHANNEL       = int(os.getenv("BRIEF_CHANNEL_ID", "0"))
EDU_CHANNEL         = int(os.getenv("EDU_CHANNEL_ID", "0"))
ALERT_CHANNEL       = int(os.getenv("ALERT_CHANNEL_ID", "0"))  # channel breakout alert
JOURNAL_CHANNEL_ID  = int(os.getenv("JOURNAL_CHANNEL_ID", os.getenv("JOURNAL_CHANNEL", "0")))
JOURNAL_DB_PATH     = Path("data/signals.db")
WIB = pytz.timezone("Asia/Jakarta")

# ── EIDO (iShares MSCI Indonesia ETF) — leading indicator untuk IHSG ─────────
# Overnight move ≥ threshold ini akan trigger flag di !regime + morning brief.
# Ubah di sini kalau mau lebih sensitif (mis. 0.010) atau lebih konservatif (0.020).
EIDO_OVERNIGHT_THRESHOLD = 0.015  # ±1.5%

# ── Watchlist 60 Saham ────────────────────────────────────────────────────────
WATCHLIST = {
    "Perbankan":         ["BBCA","BBRI","BMRI","BBNI","BBTN","BRIS"],
    "Energi & Tambang":  ["ADRO","AADI","BUMI","PTBA","MEDC","ITMG","INCO","RAJA","PGEO","PTRO",
                          "BIPI","DEWA","ENRG","HRUM","CUAN"],
    "Industri":          ["ASII","UNTR","SMSM","SMGR","INTP"],
    "Telko & Teknologi": ["TLKM","EXCL","GOTO","EMTK","MTEL"],
    "Consumer & Ritel":  ["ICBP","INDF","AMRT","UNVR","MAPI","ACES","SIDO","KLBF","MINA","TAPG"],
    "Emas & Mineral":    ["ARCI","EMAS","BRMS","ANTM","HRTA","MBMA","NCKL","PSAB"],
    "EBT & Renewables":  ["BREN","TPIA","PGAS","PGEO"],
    "Properti":          ["BSDE","PWON","PANI","SMRA","BUVA"],
    "Keuangan":          ["BBTN","PNLF","ADMF","PADI"],
    "Logistik":          ["RAJA","LEAD","BULL"],
}
WATCHLIST_FLAT = list(dict.fromkeys(c for codes in WATCHLIST.values() for c in codes))
SEKTOR_MAP = {
    "perbankan": ["BBCA","BBRI","BMRI","BBNI","BBTN","BRIS"],
    "energi":    ["ADRO","AADI","BUMI","PTBA","MEDC","ITMG","INCO","RAJA","PGEO","PTRO",
                  "BIPI","DEWA","ENRG","HRUM","CUAN"],
    "industri":  ["ASII","UNTR","SMSM","SMGR","INTP"],
    "telko":     ["TLKM","EXCL","GOTO","EMTK","MTEL"],
    "consumer":  ["ICBP","INDF","AMRT","UNVR","MAPI","ACES","SIDO","KLBF","MINA","TAPG"],
    "emas":      ["ARCI","EMAS","BRMS","ANTM","HRTA","MBMA","NCKL","PSAB"],
    "ebt":       ["BREN","TPIA","PGAS","PGEO"],
    "properti":  ["BSDE","PWON","PANI","SMRA","BUVA"],
    "keuangan":  ["BBTN","PNLF","ADMF","PADI"],
    "logistik":  ["RAJA","LEAD","BULL"],
}

# ── IDX30 & LQ45 ─────────────────────────────────────────────────────────────
IDX30 = [
    "ACES","ADRO","AMRT","ANTM","ASII","BBCA","BBNI","BBRI","BBTN","BMRI",
    "BREN","BRPT","BSDE","CPIN","EMTK","EXCL","GOTO","ICBP","INCO","INDF",
    "KLBF","MAPI","MDKA","MEDC","PGAS","SMGR","TLKM","TPIA","UNTR","UNVR",
]
LQ45 = [
    "ACES","ADRO","AADI","AMRT","ANTM","ASII","BBCA","BBNI","BBRI","BBTN",
    "BMRI","BREN","BRMS","BRPT","BSDE","CPIN","EMTK","EXCL","GOTO","ICBP",
    "INCO","INDF","INKP","ITMG","KLBF","MAPI","MDKA","MEDC","MTEL","PANI",
    "PGAS","PGEO","PTBA","PTRO","PWON","SIDO","SMGR","SMRA","SMSM","TINS",
    "TLKM","TPIA","UNTR","UNVR","MYOR",
]

# ── Daftar saham IDX komprehensif (IDX80 + LQ45 + liquid stocks) ─────────────
ALL_IDX_STOCKS = sorted(set([
    # LQ45 & IDX30
    "ACES","ADRO","AADI","AMRT","ANTM","ASII","BBCA","BBNI","BBRI","BBTN",
    "BMRI","BREN","BRMS","BRPT","BSDE","CPIN","EMTK","EXCL","GOTO","ICBP",
    "INCO","INDF","INKP","ITMG","KLBF","MAPI","MDKA","MEDC","MTEL","PANI",
    "PGAS","PGEO","PTBA","PTRO","PWON","SIDO","SMGR","SMRA","SMSM","TINS",
    "TLKM","TPIA","UNTR","UNVR","MYOR",
    # IDX80 tambahan
    "ADHI","ADMF","ADMR","AGII","AKRA","ARNA","ASRI","AUTO","BBKP","BDMN",
    "BFIN","BIRD","BJTM","BKSL","BMTR","BSSR","BTPS","BUKA","CLEO","CTRA",
    "CUAN","DMAS","DOID","DSNG","ELSA","ERAA","ESSA","FILM","GGRM","GIAA",
    "HEAL","HEXA","HMSP","HRTA","HRUM","IATA","IMAS","INTP","ISAT","JPFA",
    "JSMR","KAEF","LEAD","LPPF","LSIP","MAIN","MBMA","MEGA","MIKA","MNCN",
    "MPMX","NISP","PNBN","PNLF","PTPP","RAJA","RALS","SCMA","SILO","SMDR",
    "SRTG","SSIA","TBIG","TKIM","TOWR","VKTR","WIKA","WOOD","WTON","EMAS",
    "ARCI","BUMI",
    # Populer / liquid lainnya
    "TAPG","NCKL","BRIS","ARTO","BBYB","BBHI","BCIC","DEWA","ENRG","GJTL",
    "INDY","KKGI","LPKR","LSIP","MAPA","MCOL","MDLN","MFIN","MSIN","MTDL",
    "MYOH","PNLF","PSAB","RATU","SMCB","SSMS","TARA","TELE","TRIM","TSPC",
    "ULTJ","WIFI","WMUU","ZINC",
]))

# ── Footnote Edukatif ─────────────────────────────────────────────────────────
TIPS = [
    "💡 RSI < 30 = Oversold, potensi rebound naik",
    "💡 RSI > 70 = Overbought, hati-hati pembalikan",
    "💡 Volume tinggi mengkonfirmasi kekuatan sinyal",
    "💡 EMA 200 adalah penentu trend jangka panjang",
    "💡 ATR tinggi = volatilitas tinggi, perlebar Stop Loss",
    "💡 Divergence RSI adalah sinyal reversal paling kuat",
    "💡 MACD golden cross = momentum bullish mulai",
    "💡 Supertrend + EMA200 = kombinasi filter terbaik",
    "💡 CMF > 0.1 artinya uang masuk ke saham tersebut",
    "💡 Harga di atas 4/4 EMA = trend bullish sangat kuat",
    "💡 Parabolic SAR di bawah harga = sinyal bullish",
    "💡 Bollinger Band menyempit = siap-siap breakout",
    "💡 Risk:Reward minimal 1:2 sebelum entry",
    "💡 Net Foreign Buy = institusi asing akumulasi",
    "💡 ADX > 25 berarti trend sedang kuat",
]

# ── Konten Edukasi ────────────────────────────────────────────────────────────
EDU_TOPICS = {
    # ── TEKNIKAL ──────────────────────────────────────────────────────────────
    "rsi": {
        "emoji": "📉", "color": 0x4f98a3, "kategori": "Analisis Teknikal",
        "judul": "RSI — Relative Strength Index",
        "deskripsi": "RSI mengukur kecepatan dan perubahan pergerakan harga dalam skala 0–100. Digunakan untuk mengidentifikasi kondisi overbought dan oversold.",
        "poin": [
            "**RSI < 30** → Oversold — potensi rebound naik",
            "**RSI > 70** → Overbought — hati-hati pembalikan",
            "**RSI 40–60** → Zona netral, tunggu konfirmasi",
            "**Divergence bullish** → Harga turun tapi RSI naik = sinyal reversal kuat",
            "**Divergence bearish** → Harga naik tapi RSI turun = potensi koreksi",
        ],
        "contoh": "Saham A turun ke RSI 28 dengan volume besar → potensi rebound jangka pendek",
        "terkait": ["macd", "divergence", "volume"],
    },
    "macd": {
        "emoji": "📊", "color": 0x7c4dff, "kategori": "Analisis Teknikal",
        "judul": "MACD — Moving Average Convergence Divergence",
        "deskripsi": "MACD mengukur momentum dengan melihat selisih dua EMA. Terdiri dari garis MACD, garis Signal, dan histogram.",
        "poin": [
            "**Golden Cross** → MACD memotong Signal dari bawah = sinyal BUY",
            "**Death Cross** → MACD memotong Signal dari atas = sinyal SELL",
            "**Histogram positif** → Momentum bullish menguat",
            "**Histogram negatif** → Momentum bearish menguat",
            "**Zero line cross** → Konfirmasi perubahan trend jangka menengah",
        ],
        "contoh": "MACD golden cross di atas zero line + RSI 45 = sinyal beli yang valid",
        "terkait": ["rsi", "ema", "volume"],
    },
    "ema": {
        "emoji": "📈", "color": 0x00bcd4, "kategori": "Analisis Teknikal",
        "judul": "EMA — Exponential Moving Average",
        "deskripsi": "EMA adalah rata-rata bergerak yang memberikan bobot lebih besar pada harga terbaru. Digunakan untuk mengidentifikasi trend dan area support/resistance dinamis.",
        "poin": [
            "**EMA 20** → Trend jangka pendek (swing trading)",
            "**EMA 50** → Trend jangka menengah",
            "**EMA 200** → Trend jangka panjang — penentu bull/bear market",
            "**Harga di atas EMA 200** → Uptrend struktural",
            "**Golden Cross EMA 50/200** → Sinyal bullish jangka panjang yang kuat",
            "**4 EMA stacked (20>50>100>200)** → Trend bullish sangat kuat",
        ],
        "contoh": "Harga di atas EMA 20, 50, 100, 200 yang berurutan = kondisi ideal untuk BUY",
        "terkait": ["supertrend", "support_resistance", "macd"],
    },
    "bollinger": {
        "emoji": "🎯", "color": 0xf06292, "kategori": "Analisis Teknikal",
        "judul": "Bollinger Bands",
        "deskripsi": "Bollinger Bands terdiri dari 3 garis: Middle Band (EMA 20), Upper Band, dan Lower Band (±2 standar deviasi). Mengukur volatilitas dan potensi breakout.",
        "poin": [
            "**Band menyempit (Squeeze)** → Volatilitas rendah, breakout akan datang",
            "**Harga menyentuh Lower Band** → Potensi rebound (tapi bukan jaminan)",
            "**Harga menyentuh Upper Band** → Potensi koreksi jangka pendek",
            "**Harga keluar Upper Band** → Momentum bullish sangat kuat",
            "**%B < 0** → Harga di bawah Lower Band = sangat oversold",
        ],
        "contoh": "Bollinger Squeeze selama 2 minggu → breakout dengan volume besar ke atas = sinyal kuat",
        "terkait": ["volume", "rsi", "atr"],
    },
    "support_resistance": {
        "emoji": "📐", "color": 0xff7043, "kategori": "Analisis Teknikal",
        "judul": "Support & Resistance",
        "deskripsi": "Support adalah level harga di mana permintaan cukup kuat untuk menghentikan penurunan. Resistance adalah level di mana penawaran cukup kuat untuk menghentikan kenaikan.",
        "poin": [
            "**Support** → Level beli potensial, rawan rebound",
            "**Resistance** → Level jual potensial, rawan koreksi",
            "**Break Support** → Support berubah jadi Resistance (role reversal)",
            "**Break Resistance** → Resistance berubah jadi Support",
            "**Semakin sering diuji** → Level semakin kuat",
            "**Konfirmasi volume** → Volume tinggi saat break = sinyal valid",
        ],
        "contoh": "Harga 3x memantul dari Rp 1.500 → Support kuat. Break dengan volume besar = sinyal bahaya",
        "terkait": ["volume", "ema", "candlestick"],
    },
    "candlestick": {
        "emoji": "🕯", "color": 0xffa726, "kategori": "Analisis Teknikal",
        "judul": "Pola Candlestick",
        "deskripsi": "Candlestick menggambarkan pergerakan harga (Open, High, Low, Close) dalam satu periode. Pola tertentu memberikan sinyal reversal atau kelanjutan trend.",
        "poin": [
            "**Hammer** → Ekor bawah panjang = potensi reversal bullish",
            "**Shooting Star** → Ekor atas panjang = potensi reversal bearish",
            "**Doji** → Open ≈ Close = keraguan pasar, potensi pembalikan",
            "**Engulfing Bullish** → Candle hijau menelan candle merah = sinyal beli",
            "**Engulfing Bearish** → Candle merah menelan candle hijau = sinyal jual",
            "**Morning Star** → 3 candle reversal bullish yang kuat",
        ],
        "contoh": "Hammer di area support + RSI 30 + volume tinggi = setup beli yang baik",
        "terkait": ["volume", "support_resistance", "rsi"],
    },
    "volume": {
        "emoji": "📦", "color": 0x26a69a, "kategori": "Analisis Teknikal",
        "judul": "Analisis Volume",
        "deskripsi": "Volume adalah jumlah saham yang diperdagangkan dalam satu periode. Volume mengkonfirmasi kekuatan atau kelemahan pergerakan harga.",
        "poin": [
            "**Volume tinggi + harga naik** → Akumulasi kuat, bullish valid",
            "**Volume tinggi + harga turun** → Distribusi, waspadai penurunan lanjutan",
            "**Volume rendah + harga naik** → Kenaikan lemah, rawan reversal",
            "**OBV naik** → Uang masuk (akumulasi)",
            "**CMF > 0.1** → Aliran uang positif ke saham",
            "**Volume spike** → Sering menandai titik balik harga",
        ],
        "contoh": "Breakout resistance + volume 3x rata-rata = sinyal breakout valid dan kuat",
        "terkait": ["obv", "support_resistance", "macd"],
    },
    # ── FUNDAMENTAL ───────────────────────────────────────────────────────────
    "pe": {
        "emoji": "💰", "color": 0x66bb6a, "kategori": "Analisis Fundamental",
        "judul": "P/E Ratio — Price to Earnings",
        "deskripsi": "P/E Ratio menunjukkan berapa kali investor bersedia membayar untuk setiap Rp 1 laba perusahaan. Digunakan untuk menilai apakah saham mahal atau murah relatif terhadap labanya.",
        "poin": [
            "**P/E = Harga Saham ÷ EPS (laba per saham)**",
            "**P/E < 10** → Sangat murah (perlu cek apakah ada masalah)",
            "**P/E 10–15** → Murah hingga wajar",
            "**P/E 15–25** → Wajar untuk saham growth",
            "**P/E > 30** → Mahal, harga sudah memproyeksikan pertumbuhan tinggi",
            "**Bandingkan dengan sektor** → P/E bank 10 vs tech 30 = berbeda konteks",
        ],
        "contoh": "BBCA P/E 20x: wajar untuk bank terbaik Indonesia dengan ROE konsisten 20%+",
        "terkait": ["pb", "peg", "eps", "graham"],
    },
    "pb": {
        "emoji": "📚", "color": 0x42a5f5, "kategori": "Analisis Fundamental",
        "judul": "P/B Ratio — Price to Book Value",
        "deskripsi": "P/B membandingkan harga pasar saham dengan nilai buku (aset bersih) per saham. Menunjukkan berapa kali pasar menghargai aset perusahaan.",
        "poin": [
            "**P/B = Harga Saham ÷ Book Value per Share**",
            "**P/B < 1** → Harga di bawah nilai buku = potensi undervalue",
            "**P/B 1–2** → Wajar untuk industri padat modal",
            "**P/B > 3** → Mahal, pasar mengharapkan pertumbuhan tinggi",
            "**P/B rendah tapi ROE tinggi** → Tanda saham sangat menarik",
            "**Berguna untuk bank, properti, industri** → Kurang relevan untuk tech",
        ],
        "contoh": "Saham bank P/B 0.8x + ROE 15% = sangat menarik, harga di bawah nilai buku",
        "terkait": ["pe", "roe", "graham"],
    },
    "roe": {
        "emoji": "🏆", "color": 0xffd54f, "kategori": "Analisis Fundamental",
        "judul": "ROE — Return on Equity",
        "deskripsi": "ROE mengukur seberapa efisien perusahaan menghasilkan laba dari modal pemegang saham. Indikator kualitas manajemen dan daya saing bisnis.",
        "poin": [
            "**ROE = Laba Bersih ÷ Ekuitas × 100%**",
            "**ROE > 20%** → Sangat baik, bisnis efisien",
            "**ROE 15–20%** → Baik",
            "**ROE 10–15%** → Rata-rata",
            "**ROE < 10%** → Perlu evaluasi",
            "**ROE konsisten 5 tahun** → Lebih berharga dari ROE tinggi sesaat",
            "**Waspada ROE tinggi dari leverage tinggi** → Bisa semu",
        ],
        "contoh": "BBCA ROE 18% konsisten 10 tahun = bisnis berkualitas tinggi, justifikasi premium P/E",
        "terkait": ["roa", "net_margin", "pe", "pb"],
    },
    "graham": {
        "emoji": "🧮", "color": 0x8d6e63, "kategori": "Analisis Fundamental",
        "judul": "Graham Number — Nilai Wajar Benjamin Graham",
        "deskripsi": "Graham Number adalah formula valuasi dari Benjamin Graham (mentor Warren Buffett) untuk menentukan harga maksimum wajar sebuah saham berdasarkan EPS dan Book Value.",
        "poin": [
            "**Formula: √(22.5 × EPS × Book Value per Share)**",
            "**Jika harga < Graham Number** → Saham undervalued (Margin of Safety)",
            "**Margin of Safety > 30%** → Zona aman untuk beli",
            "**22.5 = 15 (max P/E) × 1.5 (max P/B)** — standar Graham",
            "**Berlaku terbaik untuk saham value** → Kurang cocok untuk growth/tech",
            "**MoS = (Graham Number - Harga) / Graham Number × 100%**",
        ],
        "contoh": "EPS Rp 500, BV Rp 4.000 → Graham Number = √(22.5×500×4.000) = Rp 6.708. Jika harga Rp 4.500 → MoS 33%",
        "terkait": ["pe", "pb", "eps", "fa"],
    },
    "lapkeu": {
        "emoji": "📋", "color": 0x26c6da, "kategori": "Analisis Fundamental",
        "judul": "Membaca Laporan Keuangan",
        "deskripsi": "Laporan keuangan terdiri dari 3 dokumen utama: Laba Rugi, Neraca, dan Arus Kas. Ketiganya saling melengkapi untuk menilai kesehatan finansial perusahaan.",
        "poin": [
            "**Laba Rugi** → Pendapatan, biaya, dan laba bersih",
            "**Neraca** → Aset, liabilitas, dan ekuitas (snapshot waktu tertentu)",
            "**Arus Kas** → Aliran uang tunai masuk/keluar (paling sulit dimanipulasi)",
            "**Laba bersih positif tapi arus kas negatif** → Waspadai!",
            "**Revenue growth + margin stabil** → Bisnis sehat",
            "**Utang > 3x EBITDA** → Beban finansial berat",
        ],
        "contoh": "Perusahaan laba Rp 1T tapi arus kas operasi -Rp 500M → laba mungkin dari akrual, bukan uang nyata",
        "terkait": ["roe", "pe", "dividen"],
    },
    "dividen": {
        "emoji": "💸", "color": 0xa5d6a7, "kategori": "Analisis Fundamental",
        "judul": "Analisis Dividen",
        "deskripsi": "Dividen adalah pembagian laba perusahaan kepada pemegang saham. Saham dividen menarik untuk investor jangka panjang yang mencari passive income.",
        "poin": [
            "**Dividend Yield = Dividen per Saham ÷ Harga × 100%**",
            "**Yield > 5%** → Menarik jika bisnis stabil",
            "**Payout Ratio 30–60%** → Sehat (sisanya untuk reinvestasi)",
            "**Payout Ratio > 80%** → Rawan dipotong jika laba turun",
            "**Dividend Growth** → Dividen naik tiap tahun = tanda bisnis kuat",
            "**Cum Date** → Tanggal batas kepemilikan untuk dapat dividen",
        ],
        "contoh": "BBCA yield 2%, PTBA yield 8% — PTBA menarik tapi perlu cek keberlanjutan bisnis batu bara",
        "terkait": ["lapkeu", "roe", "pb"],
    },
    # ── MAKRO EKONOMI ─────────────────────────────────────────────────────────
    "inflasi": {
        "emoji": "🌡", "color": 0xef5350, "kategori": "Makro Ekonomi",
        "judul": "Inflasi & Dampaknya ke Pasar Saham",
        "deskripsi": "Inflasi adalah kenaikan harga barang dan jasa secara umum. Inflasi memengaruhi nilai riil investasi, kebijakan suku bunga, dan profitabilitas perusahaan.",
        "poin": [
            "**Inflasi rendah (1–3%)** → Kondisi ideal untuk pasar saham",
            "**Inflasi tinggi** → BI naikkan suku bunga → saham tertekan",
            "**Saham consumer goods & energi** → Biasanya diuntungkan inflasi",
            "**Saham utilitas & properti** → Biasanya dirugikan inflasi tinggi",
            "**Inflasi inti** → Lebih stabil, excludes pangan & energi yang volatile",
            "**Target inflasi BI: 2.5% ± 1%**",
        ],
        "contoh": "Inflasi AS 9% (2022) → Fed agresif naikkan suku bunga → IHSG koreksi 15%",
        "terkait": ["suku_bunga", "fed", "nilai_tukar"],
    },
    "suku_bunga": {
        "emoji": "🏦", "color": 0xab47bc, "kategori": "Makro Ekonomi",
        "judul": "Suku Bunga BI & Dampaknya",
        "deskripsi": "Bank Indonesia (BI) menetapkan suku bunga acuan (BI Rate) untuk mengendalikan inflasi dan pertumbuhan ekonomi. Kebijakan ini berdampak langsung ke pasar saham.",
        "poin": [
            "**Suku bunga naik** → Obligasi lebih menarik → saham tertekan",
            "**Suku bunga turun** → Modal mengalir ke saham → pasar naik",
            "**Saham bank** → Sensitif terhadap perubahan suku bunga",
            "**Net Interest Margin (NIM)** → Spread bank, naik saat bunga naik",
            "**BI Rate vs Fed Rate** → Selisih terlalu kecil → rupiah tertekan",
            "**Rapat BI** → Biasanya setiap bulan, watch market reaction",
        ],
        "contoh": "BI potong suku bunga 25 bps → sektor properti dan consumer biasanya rally",
        "terkait": ["inflasi", "nilai_tukar", "fed"],
    },
    "fed": {
        "emoji": "🇺🇸", "color": 0x1565c0, "kategori": "Makro Ekonomi",
        "judul": "The Fed & Pengaruhnya ke IHSG",
        "deskripsi": "Federal Reserve (The Fed) adalah bank sentral Amerika Serikat. Kebijakan suku bunga Fed sangat memengaruhi aliran modal global, termasuk ke pasar saham Indonesia.",
        "poin": [
            "**Fed hawkish** → Suku bunga naik → modal keluar dari EM termasuk Indonesia",
            "**Fed dovish** → Suku bunga turun/stabil → modal masuk EM → IHSG naik",
            "**FOMC Meeting** → 8x setahun — momen volatile untuk semua pasar",
            "**Fed Funds Rate** → Acuan suku bunga jangka pendek AS",
            "**DXY (Dollar Index) naik** → Tekanan ke IHSG dan rupiah",
            "**Net Foreign Flow** → Cermin langsung sentimen investor asing",
        ],
        "contoh": "Fed pivot 2024 (tanda akan turunkan bunga) → IHSG rally, foreign buy masuk",
        "terkait": ["suku_bunga", "nilai_tukar", "inflasi"],
    },
    "nilai_tukar": {
        "emoji": "💱", "color": 0x00897b, "kategori": "Makro Ekonomi",
        "judul": "Nilai Tukar Rupiah & Pasar Saham",
        "deskripsi": "Nilai tukar USD/IDR memengaruhi daya beli, biaya impor, dan arus modal asing di pasar saham Indonesia.",
        "poin": [
            "**Rupiah melemah** → Saham eksportir untung (ADRO, PTBA, INCO)",
            "**Rupiah melemah** → Saham importer rugi (UNVR, ICBP, AALI)",
            "**USD/IDR > 16.000** → Level psikologis tekanan tinggi",
            "**Intervensi BI** → Jual dolar/naikkan bunga untuk jaga rupiah",
            "**Current Account Deficit** → Tekan rupiah jangka panjang",
            "**Cadangan devisa** → Amunisi BI untuk stabilisasi rupiah",
        ],
        "contoh": "Rupiah melemah ke 16.500 → ADRO, PTBA outperform karena pendapatan dolar",
        "terkait": ["fed", "suku_bunga", "komoditas"],
    },
    "komoditas": {
        "emoji": "⛏", "color": 0xff7043, "kategori": "Makro Ekonomi",
        "judul": "Harga Komoditas & Saham Indonesia",
        "deskripsi": "Indonesia adalah eksportir besar komoditas (batu bara, CPO, nikel, emas). Harga komoditas global sangat memengaruhi kinerja saham-saham berbasis komoditas di BEI.",
        "poin": [
            "**Batu bara naik** → ADRO, PTBA, ITMG, BUMI outperform",
            "**Nikel naik** → INCO, ANTM naik",
            "**CPO naik** → Saham perkebunan kelapa sawit naik",
            "**Emas naik** → ANTM, ARCI, BRMS naik",
            "**Minyak (Brent) naik** → MEDC, PGAS, RIDA naik",
            "**Supercycle komoditas** → Periode panjang harga tinggi, jarang terjadi",
        ],
        "contoh": "Harga batu bara 2022 tembus $400/ton → ADRO, PTBA cetak laba record → sahamnya naik 3–5x",
        "terkait": ["nilai_tukar", "inflasi", "ihsg"],
    },
    # ── MIKRO / EMITEN ────────────────────────────────────────────────────────
    "moat": {
        "emoji": "🏰", "color": 0x5c6bc0, "kategori": "Mikro Ekonomi / Emiten",
        "judul": "Economic Moat — Keunggulan Kompetitif",
        "deskripsi": "Moat adalah keunggulan kompetitif berkelanjutan yang melindungi bisnis dari pesaing. Istilah dipopulerkan Warren Buffett. Semakin lebar moat, semakin tahan bisnis.",
        "poin": [
            "**Network Effect** → Makin banyak pengguna → makin valuable (GOTO, TLKM)",
            "**Switching Cost** → Sulit berpindah ke kompetitor (software, bank)",
            "**Cost Advantage** → Biaya produksi paling rendah di industri",
            "**Intangible Asset** → Merek, paten, lisensi (ICBP, UNVR)",
            "**Efficient Scale** → Pasar terbatas hanya cukup untuk 1–2 pemain",
            "**Moat lebar + harga murah** → Setup investasi ideal",
        ],
        "contoh": "BBCA: switching cost tinggi (nasabah jarang pindah bank), network effect, merek terkuat → moat lebar",
        "terkait": ["pe", "roe", "lapkeu"],
    },
    "manajemen": {
        "emoji": "👔", "color": 0x78909c, "kategori": "Mikro Ekonomi / Emiten",
        "judul": "Menilai Kualitas Manajemen",
        "deskripsi": "Manajemen yang baik adalah aset tak terlihat yang sangat berharga. Investor bijak menilai track record, integritas, dan kebijakan manajemen sebelum berinvestasi.",
        "poin": [
            "**Track record** → Apakah target konsisten tercapai?",
            "**Capital allocation** → Apakah laba diinvestasikan dengan bijak?",
            "**Insider ownership** → Direksi/komisaris pegang banyak saham = aligned",
            "**Transparansi** → Laporan keuangan tepat waktu, tidak banyak restated",
            "**Hindari** → Manajemen yang sering jual saham, ganti auditor, atau banyak RPT",
            "**Related Party Transaction (RPT)** → Transaksi dengan pihak terafiliasi, rawan konflik kepentingan",
        ],
        "contoh": "Manajemen BBCA konsisten 20+ tahun: ROE tinggi, NIM terjaga, ekspansi terukur = kualitas premium",
        "terkait": ["roe", "lapkeu", "moat"],
    },
    # ── CORPORATE ACTION ──────────────────────────────────────────────────────
    "corporate_action": {
        "emoji": "🏢", "color": 0x5c6bc0, "kategori": "Corporate Action IDX",
        "judul": "Corporate Action — Aksi Korporasi Emiten",
        "deskripsi": "Corporate action adalah tindakan resmi perusahaan yang berdampak langsung pada harga saham dan hak pemegang saham. Memahami ini wajib sebelum investasi.",
        "poin": [
            "**Dividen** → Pembagian laba ke pemegang saham (cash atau saham)",
            "**Rights Issue (HMETD)** → Penerbitan saham baru, pemegang saham lama punya hak beli duluan",
            "**Stock Split** → Pemecahan saham (misal 1:5), harga turun tapi jumlah saham naik",
            "**Reverse Split** → Penggabungan saham, harga naik tapi jumlah saham berkurang",
            "**Buyback** → Perusahaan beli kembali sahamnya sendiri di pasar",
            "**Bonus Share** → Saham gratis dari kapitalisasi laba ditahan, bukan dilusi",
            "**Merger & Akuisisi** → Penggabungan atau pengambilalihan perusahaan",
            "**Delisting** → Saham dihapus dari bursa — risiko terbesar pemegang saham",
        ],
        "contoh": "BBRI rights issue 2021: harga HMETD lebih murah dari pasar → pemegang lama untung jika ikut",
        "terkait": ["rights_issue", "buyback", "stock_split", "waran", "dividen"],
    },
    "rights_issue": {
        "emoji": "📋", "color": 0x26a69a, "kategori": "Corporate Action IDX",
        "judul": "Rights Issue & HMETD",
        "deskripsi": "Rights Issue adalah penerbitan saham baru yang ditawarkan terlebih dahulu kepada pemegang saham lama (HMETD — Hak Memesan Efek Terlebih Dahulu). Tujuannya untuk menghimpun dana segar.",
        "poin": [
            "**HMETD** → Hak yang diberikan ke pemegang saham lama untuk beli saham baru",
            "**Rasio Rights** → Misal 1:3 artinya tiap 1 saham lama dapat hak beli 3 saham baru",
            "**Harga Pelaksanaan** → Biasanya di bawah harga pasar (diskon 10–30%)",
            "**TERP** → Theoretical Ex-Rights Price = estimasi harga setelah rights issue",
            "**TERP = (harga × jumlah lama + harga rights × jumlah baru) ÷ total saham baru**",
            "**Ikut rights** → Hindari dilusi, bisa untung jika harga exercise jauh di bawah pasar",
            "**Tidak ikut** → Saham terdiluisi, persentase kepemilikan turun",
            "**HMETD bisa diperdagangkan** → Jika tidak mau ikut, jual hak di pasar",
        ],
        "contoh": "Rights Issue BREN: harga exercise Rp 1.000, harga pasar Rp 4.500 → HMETD sangat berharga, wajib ikut",
        "terkait": ["corporate_action", "stock_split", "waran", "dividen"],
    },
    "waran": {
        "emoji": "🎫", "color": 0xf06292, "kategori": "Corporate Action IDX",
        "judul": "Waran — Warrant IDX",
        "deskripsi": "Waran adalah efek yang memberi pemegang hak (bukan kewajiban) untuk membeli saham induk pada harga tertentu (exercise price) dalam periode tertentu. Biasanya diterbitkan gratis bersamaan rights issue.",
        "poin": [
            "**Exercise Price** → Harga yang dibayar saat waran dieksekusi jadi saham",
            "**Periode Waran** → Waran punya tanggal kadaluarsa, setelah itu tidak bernilai",
            "**Premium Waran** → Selisih harga waran + exercise price vs harga saham induk",
            "**Leverage tinggi** → Waran bisa naik 2–5x lebih cepat dari saham induknya",
            "**Risiko tinggi** → Bisa hangus 100% jika harga saham di bawah exercise price saat expire",
            "**Harga waran = (Harga Saham - Exercise Price) × Rasio + Time Value**",
            "**Rasio Waran** → Misal 1:1 artinya 1 waran = 1 saham baru saat exercise",
            "**Cek volume waran** → Waran yang tidak likuid sangat berbahaya",
        ],
        "contoh": "Waran BREN-W: exercise price Rp 1.000, saham induk Rp 4.500 → nilai intrinsik Rp 3.500/waran = sangat menarik",
        "terkait": ["rights_issue", "corporate_action", "stock_split"],
    },
    "stock_split": {
        "emoji": "✂️", "color": 0x00bcd4, "kategori": "Corporate Action IDX",
        "judul": "Stock Split & Reverse Split",
        "deskripsi": "Stock Split adalah pemecahan nilai saham menjadi lebih kecil sehingga harga per lembar turun dan jumlah saham beredar bertambah. Tidak mengubah nilai total investasi.",
        "poin": [
            "**Stock Split** → Harga turun, jumlah saham naik. Misal split 1:5: harga Rp 5.000 → Rp 1.000",
            "**Tujuan split** → Meningkatkan likuiditas, harga jadi terjangkau retail",
            "**Nilai investasi tidak berubah** → 1 lembar Rp 5.000 = 5 lembar Rp 1.000",
            "**Reverse Split** → Penggabungan saham. Misal 10:1: 10 lembar Rp 100 → 1 lembar Rp 1.000",
            "**Tujuan reverse split** → Menaikkan harga agar tidak terkesan 'gorengan' atau memenuhi syarat BEI",
            "**Dampak psikologis** → Split sering diikuti kenaikan harga (lebih banyak pembeli retail)",
            "**Perhatikan fraksi harga BEI** → Harga < Rp 200 masuk fraksi Rp 1, spread ketat",
        ],
        "contoh": "BBCA split 1:5 (2021): harga Rp 35.000 → Rp 7.000. Volume harian meningkat 3–4x setelah split",
        "terkait": ["corporate_action", "waran", "rights_issue"],
    },
    "buyback": {
        "emoji": "🔄", "color": 0x66bb6a, "kategori": "Corporate Action IDX",
        "judul": "Buyback — Pembelian Kembali Saham",
        "deskripsi": "Buyback adalah tindakan perusahaan membeli kembali sahamnya sendiri dari pasar. Saham yang dibeli kembali disebut treasury stock dan tidak punya hak voting maupun dividen.",
        "poin": [
            "**Mengapa bullish?** → Mengurangi saham beredar → EPS naik → harga saham terdorong",
            "**Sinyal kepercayaan** → Manajemen merasa sahamnya undervalued sehingga beli sendiri",
            "**Batasan OJK** → Buyback maks 10% modal disetor, tidak boleh ganggu likuiditas",
            "**Window buyback** → Biasanya saat pasar turun signifikan (buyback oportunistik)",
            "**Buyback vs dividen** → Buyback lebih efisien pajak, dividen lebih pasti untuk investor",
            "**Treasury stock** → Saham hasil buyback bisa dijual kembali (treasury sale) → hati-hati dilusi",
            "**Cek SIER** → Announcement buyback wajib diumumkan ke BEI",
        ],
        "contoh": "BBCA buyback saat IHSG crash 2020 → manajemen beli saat murah → confidence booster → saham recovery lebih cepat",
        "terkait": ["corporate_action", "dividen", "lapkeu"],
    },
    "ipo": {
        "emoji": "🚀", "color": 0xffa726, "kategori": "Corporate Action IDX",
        "judul": "IPO — Initial Public Offering",
        "deskripsi": "IPO adalah proses pertama kali perusahaan menjual sahamnya ke publik di bursa efek. Di Indonesia, proses IPO diawasi OJK dan dilaksanakan melalui BEI.",
        "poin": [
            "**Book Building** → Proses penawaran awal untuk menentukan harga IPO",
            "**Harga IPO** → Ditetapkan berdasarkan valuasi dan permintaan investor institusi",
            "**Allotment** → Jika oversubscribed, saham dibagi proporsional. Sisa dana dikembalikan",
            "**Refund** → Dana yang tidak teralokasi dikembalikan dalam 2–5 hari kerja",
            "**Lock-up Period** → Pemegang saham lama (founder/PE) dilarang jual selama 6–12 bulan",
            "**IPO pop** → Kenaikan harga di hari pertama perdagangan (bisa +50% hingga +ARA)",
            "**Risiko IPO** → Harga bisa turun di bawah harga IPO jika valuasi terlalu tinggi",
            "**Cara apply** → Via aplikasi sekuritas: e-IPO, RHB Tradesmart, Stockbit, dll",
            "**Prospektus** → Wajib dibaca sebelum invest — berisi lapkeu, bisnis, risiko",
        ],
        "contoh": "IPO GOTO 2022: oversubscribed besar, harga Rp 338. Setelah lock-up berakhir, harga turun signifikan — risiko post-lock-up nyata",
        "terkait": ["corporate_action", "pe", "lapkeu", "waran"],
    },
    # ── STRATEGI TRADING ──────────────────────────────────────────────────────
    "trend_following": {
        "emoji": "📈", "color": 0x4caf50, "kategori": "Strategi Trading",
        "judul": "Trend Following — Ikuti Tren, Bukan Prediksi",
        "deskripsi": "Trend following adalah strategi yang mengikuti arah tren yang sudah terbentuk, bukan menebak pembalikan. Prinsipnya: 'The trend is your friend until it ends.'",
        "poin": [
            "**Aturan #1** → Jangan melawan tren. Beli hanya saat tren naik terkonfirmasi",
            "**Konfirmasi tren** → Harga di atas EMA 20/50/200, Supertrend bullish, ADX > 25",
            "**Entry** → Masuk saat breakout atau pullback ke support tren (EMA/Supertrend)",
            "**Cut loss disiplin** → Satu-satunya keharusan: potong rugi saat tren patah",
            "**Let profit run** → Jangan exit terlalu cepat. Pindahkan SL trailing mengikuti harga",
            "**Position sizing** → Risiko per trade max 1–2% modal agar bisa survive drawdown",
            "**Trend bisa panjang** → Saham komoditas sering tren 6–18 bulan. Sabar adalah edge",
            "**Tidak perlu 100% benar** → WR 40% tapi RRR 1:3 tetap profitable jangka panjang",
        ],
        "contoh": "ADRO uptrend 2021–2022: beli saat breakout Rp 1.500 dengan SL di Rp 1.350 → tren berlanjut ke Rp 3.800 tanpa cut sebelumnya",
        "terkait": ["swing_setup", "breakout_trading", "pullback_entry", "risk_management"],
    },
    "swing_setup": {
        "emoji": "🎯", "color": 0x7c4dff, "kategori": "Strategi Trading",
        "judul": "16 Swing Setup — Screener Bot",
        "deskripsi": "Bot ini menggunakan 16 swing setup yang telah terbukti di pasar IDX. Setiap setup memiliki kriteria spesifik, quality score (0–100), dan kalkulasi SL/TP otomatis.",
        "poin": [
            "**VCP (Volatility Contraction Pattern)** → Volume turun + range menyempit → breakout energetik",
            "**Donchian Breakout (Turtle)** → Close > 20-hari high + volume ≥1.2x — strategi trend following klasik",
            "**Pullback in Uptrend** → EMA stack 20>50>100, harga tarik ke EMA20, RSI 38–62",
            "**Breakout + Volume** → Close > 20-bar high setelah BB squeeze + volume surge ≥1.5x",
            "**Flat Base** → Konsolidasi ketat ≤3% selama 5–15 bar, breakout dari pola",
            "**Cup & Handle** → Pola cup 6–65 bar diikuti handle koreksi kecil < 15%",
            "**Bull Flag** → Konsolidasi counter-tren setelah kenaikan kuat (tiang bendera)",
            "**Weakness Recovery** → Koreksi ≥5%, lalu fresh golden cross EMA20×EMA50",
            "**Quality Score** → 0–100 gabungan: tren, momentum, volume, volatilitas",
            "**SL/TP otomatis** → SL berbasis ATR, TP berbasis RRR 1:2 atau 1:3",
        ],
        "contoh": "!swing ADRO → lihat setup aktif, quality score, dan level SL/TP yang disarankan bot",
        "terkait": ["trend_following", "breakout_trading", "pullback_entry", "vcp"],
    },
    "breakout_trading": {
        "emoji": "💥", "color": 0xff5722, "kategori": "Strategi Trading",
        "judul": "Breakout Trading — Entry Saat Momentum Tertinggi",
        "deskripsi": "Breakout trading adalah strategi masuk posisi saat harga menembus level resistance kunci disertai volume tinggi. Ini adalah setup dengan win rate rendah tapi profit potensial besar.",
        "poin": [
            "**Breakout valid** → Close di atas resistance + volume ≥1.5x rata-rata 20 hari",
            "**False breakout** → Harga tembus lalu balik — jebakan! Selalu tunggu close candle",
            "**Konfirmasi volume** → Tanpa volume, breakout sangat rawan false signal",
            "**Level kunci** → Resistance multi-bulan / all-time high lebih kuat dari resistance minor",
            "**BB Squeeze + Breakout** → Volatilitas rendah → meledak ke atas = setup terbaik",
            "**Retest breakout** → Setelah breakout, resistance lama jadi support → entry lebih aman",
            "**Stop loss** → Di bawah level breakout (atau low candle breakout)",
            "**IDX spesifik** → Waspada pump-and-dump di saham kecil, fokus saham LQ45/IDX30",
        ],
        "contoh": "ADRO breakout Rp 2.500 (resistance 3 bulan) + volume 2.5x rata-rata → SL Rp 2.350, TP Rp 3.000",
        "terkait": ["trend_following", "swing_setup", "support_resistance", "volume"],
    },
    "pullback_entry": {
        "emoji": "🔵", "color": 0x2196f3, "kategori": "Strategi Trading",
        "judul": "Pullback Entry — Beli di Harga Lebih Baik",
        "deskripsi": "Pullback entry adalah teknik masuk posisi setelah tren terbentuk dan harga menarik diri sementara ke level support (EMA/Fibonacci). Memberikan risk lebih kecil dibanding buy breakout.",
        "poin": [
            "**Syarat utama** → Tren naik terkonfirmasi: harga di atas EMA 20, 50, 200",
            "**EMA stack** → EMA 20 > EMA 50 > EMA 100 = tren bullish berlapis",
            "**Zona pullback ideal** → Harga retest EMA 20 atau EMA 50 dengan RSI 40–55",
            "**Volume pullback** → Volume saat turun lebih rendah dari volume saat naik = sehat",
            "**Fibonacci entry** → Pullback 38.2% atau 50% dari swing naik terakhir",
            "**Konfirmasi reversal** → Hammer / bullish engulfing di zona pullback = sinyal entry",
            "**SL** → Di bawah EMA 50 atau low pullback terbaru",
            "**Risiko** → Jika EMA 50 tembus dan ditutup di bawahnya → tren mungkin berakhir",
        ],
        "contoh": "BBCA uptrend, harga pullback ke EMA 20 (RSI 48) + hammer candle → entry dengan SL di bawah EMA 50",
        "terkait": ["trend_following", "ema", "support_resistance", "risk_management"],
    },
    "risk_management": {
        "emoji": "🛡", "color": 0xef5350, "kategori": "Strategi Trading",
        "judul": "Risk Management — Kunci Bertahan di Pasar",
        "deskripsi": "Risk management adalah fondasi trading yang profitable. Trader terbaik bukan yang paling sering benar, tapi yang paling pintar mengelola kerugian. Tanpa ini, semua strategi akan gagal.",
        "poin": [
            "**Risk per trade** → Maksimal 1–2% dari total modal per posisi",
            "**RRR (Risk Reward Ratio)** → Minimal 1:2. Risiko Rp 500 → harus potensi profit Rp 1.000",
            "**Stop Loss wajib** → Tentukan SL sebelum entry, bukan setelahnya",
            "**Trailing Stop** → Geser SL mengikuti harga naik untuk kunci profit",
            "**Max drawdown** → Jika portofolio turun 20%, evaluasi ulang strategi",
            "**Diversifikasi** → Jangan taruh semua di 1 saham. Maks 20–25% per posisi",
            "**Cut loss = sayang modal** → Bukan kalah, tapi melindungi sisa modal untuk peluang berikutnya",
            "**Position sizing** → Ukuran posisi = (Modal × % Risk) ÷ Jarak SL per lembar",
        ],
        "contoh": "Modal Rp 10jt, risk 2% = Rp 200rb per trade. SL jarak Rp 100/lembar → beli maks 2.000 lembar",
        "terkait": ["position_sizing", "trend_following", "swing_setup"],
    },
    "position_sizing": {
        "emoji": "⚖️", "color": 0x9c27b0, "kategori": "Strategi Trading",
        "judul": "Position Sizing — Berapa Banyak yang Harus Dibeli?",
        "deskripsi": "Position sizing menentukan berapa lembar saham yang dibeli berdasarkan modal, toleransi risiko, dan jarak stop loss. Ini adalah satu-satunya variabel yang 100% bisa dikontrol trader.",
        "poin": [
            "**Formula dasar** → Lot = (Modal × % Risiko) ÷ (Harga Entry - Harga SL) ÷ 100",
            "**% Risiko** → Konservatif: 1%, Moderat: 2%, Agresif: maks 3%",
            "**ATR-based SL** → SL = Entry - (1.5 × ATR). Lebih objektif dari SL arbitrary",
            "**Jangan samakan semua posisi** → Saham volatile = ukuran lebih kecil",
            "**Maks posisi** → Usahakan tidak lebih dari 5–7 posisi aktif sekaligus",
            "**Full position vs scale in** → Scale in: beli bertahap saat tren menguat",
            "**Gunakan !sizing** → Bot menghitung lot dan risiko otomatis: `!sizing BBCA 10000000`",
        ],
        "contoh": "Modal Rp 50jt, risk 1.5% = Rp 750rb. Entry ADRO Rp 2.500, SL Rp 2.350 → jarak Rp 150 → maks 5.000 lembar (50 lot)",
        "terkait": ["risk_management", "trend_following", "atr"],
    },
    "vcp": {
        "emoji": "📐", "color": 0xff9800, "kategori": "Strategi Trading",
        "judul": "VCP — Volatility Contraction Pattern",
        "deskripsi": "VCP adalah pola swing favorit Mark Minervini. Terjadi saat saham dalam uptrend mengalami serangkaian koreksi dengan magnitude dan volume yang semakin menyusut — tanda akumulasi institusi.",
        "poin": [
            "**Struktur VCP** → 3–4 pivot: setiap koreksi lebih kecil dari sebelumnya (mis: -15%, -8%, -4%)",
            "**Volume kontraksi** → Volume saat turun makin kecil = distribusi berkurang, supply habis",
            "**Pivot terakhir** → Koreksi terkecil dan terpendek = supply hampir habis",
            "**Breakout VCP** → Harga tembus resistance pivot terakhir + volume surge = sinyal entry",
            "**Dikenal juga sebagai** → Flat Base, Tight Area, Handle dari Cup & Handle",
            "**Timeframe** → Paling efektif di daily/weekly chart untuk swing trade",
            "**Screening** → Cari saham yang 'diam' volume kecil setelah naik = kandidat VCP",
            "**Stop loss** → Di bawah low pivot terakhir (area tightest)",
        ],
        "contoh": "ITMG setelah naik ke Rp 30.000: koreksi -12%, -6%, -3% dengan volume turun → breakout dari pivot terakhir = entry",
        "terkait": ["swing_setup", "breakout_trading", "volume", "trend_following"],
    },
}

# Mapping alias untuk kemudahan akses
EDU_ALIASES = {
    "bollinger band": "bollinger", "bb": "bollinger",
    "sr": "support_resistance", "s&r": "support_resistance", "support": "support_resistance",
    "candle": "candlestick", "candlestick pattern": "candlestick",
    "vol": "volume", "obv": "volume",
    "p/e": "pe", "per": "pe", "price earning": "pe",
    "p/b": "pb", "pbv": "pb", "price book": "pb",
    "return on equity": "roe",
    "graham number": "graham", "benjamin graham": "graham",
    "laporan keuangan": "lapkeu", "finansial": "lapkeu",
    "dividend": "dividen",
    "inflation": "inflasi",
    "interest rate": "suku_bunga", "bi rate": "suku_bunga",
    "federal reserve": "fed", "fomc": "fed",
    "usd idr": "nilai_tukar", "kurs": "nilai_tukar", "rupiah": "nilai_tukar",
    "commodity": "komoditas", "batubara": "komoditas", "nikel": "komoditas",
    "competitive advantage": "moat", "keunggulan": "moat",
    "management": "manajemen",
    # Corporate Action
    "aksi korporasi": "corporate_action", "corporate": "corporate_action",
    "rights": "rights_issue", "hmetd": "rights_issue", "right issue": "rights_issue",
    "warrant": "waran", "warrants": "waran",
    "split": "stock_split", "reverse split": "stock_split", "pemecahan saham": "stock_split",
    "buy back": "buyback", "treasury": "buyback", "beli kembali": "buyback",
    "initial public offering": "ipo", "listing": "ipo", "ipo saham": "ipo",
    # Strategi Trading
    "trend": "trend_following", "trend follow": "trend_following", "tren": "trend_following",
    "swing": "swing_setup", "setup": "swing_setup", "16 setup": "swing_setup",
    "breakout": "breakout_trading", "bo": "breakout_trading",
    "pullback": "pullback_entry", "retracement": "pullback_entry",
    "risk": "risk_management", "manajemen risiko": "risk_management", "stop loss": "risk_management",
    "sizing": "position_sizing", "lot": "position_sizing", "ukuran posisi": "position_sizing",
    "volatility contraction": "vcp", "minervini": "vcp",
}

KAMUS = {
    "eps":          "**Earnings Per Share** — Laba bersih per lembar saham. Semakin tinggi dan konsisten, semakin baik.",
    "bvps":         "**Book Value Per Share** — Nilai buku (aset bersih) per lembar saham. Dasar perhitungan P/B dan Graham Number.",
    "pe":           "**Price to Earnings** — Harga saham dibagi EPS. Menunjukkan berapa kali investor bayar untuk Rp 1 laba.",
    "pb":           "**Price to Book** — Harga saham dibagi nilai buku. P/B < 1 = harga di bawah nilai aset.",
    "ps":           "**Price to Sales** — Harga saham dibagi revenue per saham. Berguna untuk perusahaan yang belum profit.",
    "peg":          "**PEG Ratio** — P/E dibagi pertumbuhan EPS (%). PEG < 1 = murah relatif terhadap growth.",
    "roe":          "**Return on Equity** — Laba bersih dibagi ekuitas. Mengukur efisiensi penggunaan modal.",
    "roa":          "**Return on Assets** — Laba bersih dibagi total aset. Mengukur efisiensi aset.",
    "ev_ebitda":    "**Enterprise Value / EBITDA** — Valuasi keseluruhan bisnis. Berguna untuk membandingkan perusahaan lintas struktur modal.",
    "ebitda":       "**EBITDA** — Laba sebelum bunga, pajak, depresiasi, dan amortisasi. Proxy arus kas operasi.",
    "nim":          "**Net Interest Margin** — Selisih bunga kredit dan bunga simpanan bank. Makin tinggi, makin menguntungkan.",
    "npf":          "**Non-Performing Financing** — Pembiayaan/kredit bermasalah. NPF tinggi = risiko kredit tinggi.",
    "npl":          "**Non-Performing Loan** — Kredit macet. NPL > 5% mulai mengkhawatirkan.",
    "de_ratio":     "**Debt to Equity** — Total utang dibagi ekuitas. DE > 1 berarti utang lebih besar dari modal sendiri.",
    "current_ratio":"**Current Ratio** — Aset lancar dibagi liabilitas lancar. CR > 1 = mampu bayar utang jangka pendek.",
    "quick_ratio":  "**Quick Ratio** — (Aset lancar - Inventori) ÷ Liabilitas lancar. Lebih konservatif dari Current Ratio.",
    "rsi":          "**Relative Strength Index** — Indikator momentum 0–100. <30 oversold, >70 overbought.",
    "macd":         "**Moving Average Convergence Divergence** — Indikator momentum dan trend. Golden cross = sinyal beli.",
    "ema":          "**Exponential Moving Average** — Rata-rata bergerak berbobot. EMA 200 = penentu trend utama.",
    "atr":          "**Average True Range** — Mengukur volatilitas harga rata-rata. Digunakan untuk penentuan Stop Loss.",
    "obv":          "**On Balance Volume** — Kumulatif volume naik/turun. OBV naik = akumulasi.",
    "mfi":          "**Money Flow Index** — RSI berbasis volume. >80 overbought, <20 oversold.",
    "cmf":          "**Chaikin Money Flow** — Aliran uang. CMF > 0.1 = uang masuk (bullish).",
    "supertrend":   "**Supertrend** — Indikator trend berbasis ATR. Harga di atas supertrend = bullish.",
    "psar":         "**Parabolic SAR** — Stop And Reverse. Titik di bawah harga = bullish, di atas = bearish.",
    "divergence":   "**Divergence** — Harga dan indikator bergerak berlawanan. Sinyal reversal paling kuat.",
    "fibonacci":    "**Fibonacci Retracement** — Level koreksi umum: 23.6%, 38.2%, 50%, 61.8%. Area entry potensial.",
    "mos":          "**Margin of Safety** — Selisih Graham Number dan harga pasar. MoS > 30% = zona aman beli.",
    "ihsg":         "**Indeks Harga Saham Gabungan** — Indeks acuan pasar saham Indonesia, berisi 400+ saham tercatat.",
    "lq45":         "**LQ45** — Indeks 45 saham paling likuid di BEI. Benchmark utama trader Indonesia.",
    "foreign_flow": "**Foreign Net Buy/Sell** — Aliran bersih dana asing. Net Buy = asing akumulasi = bullish signal.",
    "rights_issue": "**Rights Issue** — Penerbitan saham baru untuk existing shareholder. Bisa dilutif jika harga di bawah pasar.",
    "buyback":      "**Buyback** — Perusahaan membeli kembali sahamnya sendiri. Umumnya bullish untuk harga saham.",
}


# Tip harian per kategori (Senin–Jumat)
DAILY_TIPS = {
    0: [  # Senin — Makro
        ("🌍 Tip Makro", "Sebelum trading, cek **3 hal makro**: IHSG futures, USD/IDR, dan harga minyak. Ketiganya memberi gambaran sentimen awal pasar."),
        ("🌍 Tip Makro", "**Foreign net buy** adalah sinyal positif. Jika asing beli terus beberapa hari → institusi besar akumulasi, ikuti trennya."),
        ("🌍 Tip Makro", "Saat **Fed meeting** atau **rapat BI**, hindari posisi besar. Volatilitas bisa melonjak dan arahnya sulit diprediksi."),
        ("🌍 Tip Makro", "**Yield obligasi AS 10Y naik** = tekanan ke saham growth. Perhatikan US10Y sebagai barometer risiko global."),
        ("🌍 Tip Makro", "Komoditas seperti batu bara, nikel, dan emas punya siklus. Belajar siklus komoditas membantu timing investasi sektor terkait."),
    ],
    1: [  # Selasa — Fundamental
        ("🔬 Tip Fundamental", "Cari saham dengan **ROE > 15%** yang konsisten 5 tahun. Konsistensi lebih penting dari ROE tinggi satu tahun."),
        ("🔬 Tip Fundamental", "**P/B < 1 + ROE tinggi** = setup favorit value investor. Harga di bawah nilai buku tapi bisnis menguntungkan."),
        ("🔬 Tip Fundamental", "Selalu bandingkan **arus kas operasi** dengan laba bersih. Arus kas negatif saat laba positif = tanda bahaya."),
        ("🔬 Tip Fundamental", "**Payout ratio** ideal untuk dividen saham: 30–60%. Terlalu tinggi berarti dividen rawan dipotong saat laba turun."),
        ("🔬 Tip Fundamental", "Sebelum beli, hitung **Graham Number**. Beli hanya jika harga ≤ 70% Graham Number (MoS ≥ 30%)."),
    ],
    2: [  # Rabu — Teknikal
        ("📊 Tip Teknikal", "**Volume adalah raja**. Harga naik tanpa volume = sinyal lemah. Harga naik dengan volume besar = sinyal kuat."),
        ("📊 Tip Teknikal", "Jangan entry saat harga jauh di atas EMA 20. Tunggu **pullback ke EMA** untuk entry dengan risk lebih kecil."),
        ("📊 Tip Teknikal", "**RSI Divergence** adalah sinyal reversal paling kuat. Pelajari cara membacanya untuk menghindari jebakan bull/bear trap."),
        ("📊 Tip Teknikal", "Gunakan **multi-timeframe**: konfirmasi trend di weekly, timing entry di daily, eksekusi di H4."),
        ("📊 Tip Teknikal", "**Bollinger Band Squeeze** diikuti candle breakout besar + volume = setup breakout terbaik."),
    ],
    3: [  # Kamis — Mikro/Emiten
        ("🏢 Tip Emiten", "Investasi di bisnis yang **kamu mengerti**. Jika tidak bisa jelaskan cara perusahaan menghasilkan uang dalam 2 kalimat, jangan beli."),
        ("🏢 Tip Emiten", "Cek **insider ownership**. Jika direksi/komisaris pegang > 10% saham, kepentingan mereka selaras dengan pemegang saham minoritas."),
        ("🏢 Tip Emiten", "**Rights issue di bawah harga pasar** biasanya berdampak dilutif. Cek tujuan penggunaan dana sebelum memutuskan."),
        ("🏢 Tip Emiten", "Bandingkan **gross margin** suatu perusahaan dengan pesaing. Gross margin lebih tinggi = pricing power atau efisiensi lebih baik."),
        ("🏢 Tip Emiten", "**Debt/Equity > 2x** di sektor non-keuangan perlu dicermati. Utang besar = risiko tinggi saat siklus bisnis turun."),
    ],
    4: [  # Jumat — Review/Mindset
        ("🧠 Tip Mindset", "**Beli pelan-pelan, jual pelan-pelan**. Averaging down hanya untuk saham fundamental kuat yang turun karena sentimen, bukan fundamental."),
        ("🧠 Tip Mindset", "**Stop loss bukan kalah** — stop loss adalah manajemen risiko. Trader sukses membatasi kerugian kecil agar modal terjaga."),
        ("🧠 Tip Mindset", "**Risk:Reward minimal 1:2** sebelum entry. Jika potensi profit Rp 200, maksimal risiko Rp 100."),
        ("🧠 Tip Mindset", "Jangan **overtrading**. Kualitas transaksi lebih penting dari kuantitas. 3 trade bagus > 10 trade asal-asalan."),
        ("🧠 Tip Mindset", "**Catat semua transaksi** di jurnal trading. Review tiap minggu: apa yang benar, apa yang salah, apa yang bisa diperbaiki."),
    ],
}

intents = discord.Intents.default()
intents.message_content = True
bot = commands.Bot(command_prefix="!", intents=intents)
bot.remove_command("help")

# ═══════════════════════════════════════════════════════════════════════════════
# DATA FETCHER
# ═══════════════════════════════════════════════════════════════════════════════
def _safe_float(val):
    """Convert apapun dari pandas ke float — handle Series, ndarray, scalar."""
    if isinstance(val, pd.Series):
        return _safe_float(val.iloc[0]) if len(val) > 0 else 0.0
    if isinstance(val, np.ndarray):
        return float(val.flat[0]) if val.size > 0 else 0.0
    if isinstance(val, pd.DataFrame):
        return _safe_float(val.iloc[0, 0]) if val.size > 0 else 0.0
    return float(val)

def _flatten_yf(df):
    """Flatten yfinance MultiIndex columns & pastikan OHLCV = Series."""
    if df is None or df.empty:
        return df
    if isinstance(df.columns, pd.MultiIndex):
        df.columns = df.columns.droplevel(1)
    df = df.loc[:, ~df.columns.duplicated()]
    for col in ["Open", "High", "Low", "Close", "Volume"]:
        if col in df.columns and isinstance(df[col], pd.DataFrame):
            df[col] = df[col].iloc[:, 0]
    return df

def get_df(code, period="1y", interval="1d"):
    try:
        ticker = "^JKSE" if code.upper() in ("IHSG","^JKSE") else f"{code.upper()}.JK"
        # yfinance tidak support "3y", convert ke start date
        if period == "3y":
            start = (datetime.now() - timedelta(days=3*365)).strftime("%Y-%m-%d")
            df = yf.download(ticker, start=start,
                             interval=interval, progress=False, auto_adjust=True,
                             multi_level_index=False)
        else:
            df = yf.download(ticker, period=period,
                             interval=interval, progress=False, auto_adjust=True,
                             multi_level_index=False)
        if df.empty: return None
        df = _flatten_yf(df)
        df.dropna(inplace=True)
        return df
    except Exception as e:
        print(f"[ERR] {code}: {e}"); return None

def get_price(code):
    ticker = "^JKSE" if code.upper() in ("IHSG","^JKSE") else f"{code.upper()}.JK"
    try:
        t = yf.Ticker(ticker)
        # yfinance quirk: period=5d bisa NaN hari terakhir, tapi period=1d OK
        # Gabungkan keduanya agar dapat prev_close (dari 5d) + harga terbaru (dari 1d)
        frames = []
        for p in ["5d", "1d"]:
            h = t.history(period=p, interval="1d")
            if not h.empty:
                h = _flatten_yf(h)
                h = h.dropna(subset=["Close"])
                if not h.empty:
                    frames.append(h)
        if not frames: return None
        h = pd.concat(frames)
        h = h[~h.index.duplicated(keep='last')]
        h = h.sort_index()
        c0=_safe_float(h["Close"].iloc[-1]); c1=_safe_float(h["Close"].iloc[-2]) if len(h)>1 else c0
        chg=c0-c1
        vol_val = _safe_float(h["Volume"].iloc[-1]) if "Volume" in h.columns else 0
        return {"code":code.upper(),"price":c0,"prev":c1,"change":chg,
                "pct":chg/c1*100 if c1 else 0,"volume":int(vol_val)}
    except: return None

def get_macro():
    """Ambil data makro: IHSG, USD/IDR, Gold, Oil, CPO"""
    data = {}
    tickers = {"IHSG":"^JKSE","USDIDR":"USDIDR=X","GOLD":"GC=F","OIL":"BZ=F"}
    for k,t in tickers.items():
        try:
            h=yf.Ticker(t).history(period="2d",interval="1d")
            if h.empty: data[k]=None; continue
            h=_flatten_yf(h)
            c0=_safe_float(h["Close"].iloc[-1]); c1=_safe_float(h["Close"].iloc[-2]) if len(h)>1 else c0
            data[k]={"price":c0,"pct":(c0-c1)/c1*100 if c1 else 0,"change":c0-c1}
        except: data[k]=None
    return data

# ── RSS Feed Sources ──────────────────────────────────────────────────────────
RSS_GLOBAL = [
    ("Reuters",         "https://feeds.reuters.com/reuters/businessNews"),
    ("Reuters Markets", "https://feeds.reuters.com/reuters/UKmarkets"),
    ("Investing.com",   "https://www.investing.com/rss/news.rss"),
]
RSS_INDONESIA = [
    ("CNBC Indonesia",  "https://www.cnbcindonesia.com/investment/rss"),
    ("Bisnis.com",      "https://feeds.bisnis.com/bsnews/feed/rss"),
    ("Kontan",          "https://investasi.kontan.co.id/rss/investasi"),
]

import feedparser

def _fetch_rss(url, publisher, keyword=None, max_items=5):
    """Parse satu RSS feed, opsional filter keyword di judul/summary."""
    try:
        feed = feedparser.parse(url)
        result = []
        for entry in feed.entries:
            title = (entry.get("title") or "").strip()
            link  = (entry.get("link")  or "").strip()
            if not title:
                continue
            if keyword:
                haystack = (title + " " + (entry.get("summary") or "")).upper()
                if keyword.upper() not in haystack:
                    continue
            result.append({"title": title, "publisher": publisher, "link": link})
            if len(result) >= max_items:
                break
        return result
    except Exception as e:
        print(f"[RSS] {publisher}: {e}")
        return []

def _parse_yf_news_item(item):
    content = item.get("content", {})
    if content:
        title = (content.get("title") or "").strip()
        publisher = ((content.get("provider") or {}).get("displayName") or "").strip()
        url_obj = content.get("canonicalUrl") or content.get("clickThroughUrl") or {}
        link = (url_obj.get("url") if isinstance(url_obj, dict) else "").strip()
    else:
        title = (item.get("title") or "").strip()
        publisher = (item.get("publisher") or "").strip()
        link = (item.get("link") or "").strip()
    return title, publisher, link

def get_global_news(max_items=5):
    """Ambil berita pasar global: yfinance (primary) + RSS global (supplement)."""
    seen, result = set(), []

    # 1. yfinance — S&P500, DJI, Nikkei
    for sym in ["^GSPC", "^DJI", "^N225"]:
        try:
            for item in (yf.Ticker(sym).news or []):
                title, publisher, link = _parse_yf_news_item(item)
                if title and title not in seen:
                    seen.add(title)
                    result.append({"title": title, "publisher": publisher, "link": link})
                if len(result) >= max_items:
                    return result
        except Exception as e:
            print(f"[NEWS-YF-GLOBAL] {sym}: {e}")

    # 2. RSS global — suplemen jika yfinance kurang
    for publisher, url in RSS_GLOBAL:
        for item in _fetch_rss(url, publisher, max_items=max_items):
            if item["title"] not in seen:
                seen.add(item["title"])
                result.append(item)
            if len(result) >= max_items:
                return result

    return result

def get_emiten_news(code, max_items=3):
    """Ambil berita emiten: yfinance (primary) + RSS Indonesia keyword search (supplement)."""
    seen, result = set(), []

    # 1. yfinance
    sym = "^JKSE" if code.upper() in ("IHSG","^JKSE") else f"{code.upper()}.JK"
    try:
        for item in (yf.Ticker(sym).news or [])[:max_items]:
            title, publisher, link = _parse_yf_news_item(item)
            if title and title not in seen:
                seen.add(title)
                result.append({"title": title, "publisher": publisher, "link": link})
    except Exception as e:
        print(f"[NEWS-YF-EMITEN] {code}: {e}")

    # 2. RSS Indonesia — cari keyword kode saham
    if len(result) < max_items:
        for publisher, url in RSS_INDONESIA:
            for item in _fetch_rss(url, publisher, keyword=code, max_items=max_items):
                if item["title"] not in seen:
                    seen.add(item["title"])
                    result.append(item)
                if len(result) >= max_items:
                    return result

    return result[:max_items]

def get_indonesia_news(max_items=5):
    """Ambil berita pasar modal Indonesia dari RSS lokal."""
    seen, result = set(), []
    for publisher, url in RSS_INDONESIA:
        for item in _fetch_rss(url, publisher, max_items=max_items):
            if item["title"] not in seen:
                seen.add(item["title"])
                result.append(item)
            if len(result) >= max_items:
                return result
    return result

def fmt_news(news_list):
    if not news_list:
        return "_Tidak ada berita tersedia_"
    lines = []
    for n in news_list:
        title = n["title"][:80] + ("…" if len(n["title"]) > 80 else "")
        pub = f" _({n['publisher']})_" if n.get("publisher") else ""
        if n.get("link"):
            lines.append(f"📰 [{title}]({n['link']}){pub}")
        else:
            lines.append(f"📰 {title}{pub}")
    return "\n".join(lines)


# ── Batch Pre-Filter untuk scan seluruh IDX (swing trading) ──────────────────
def idx_prefilter_bullish_volume(stock_list=None, period="3mo", vol_min=1.3):
    """Batch download & pre-filter swing trading: return list of codes yg lolos.
    Sangat cepat (~5-10 detik untuk 150+ saham) karena pakai yf.download batch.

    Filter longgar — hanya buang saham yang jelas tidak aktif:
    1. Volume ≥ 1.3x avg 20 hari (satu-satunya hard gate — ada minat beli)
    2. RSI 25-82 (buang extreme oversold/overbought saja)
    3. MACD histogram positif ATAU baru naik (momentum tidak turun)
    Note: EMA20 distance & price>EMA20 dihapus — setup breakout (Donchian,
    52W-High, VCP, Flat-Base) justru terjadi saat harga jauh di atas EMA20.
    """
    codes = stock_list or ALL_IDX_STOCKS
    jk_tickers = [f"{c}.JK" for c in codes]
    try:
        df = yf.download(jk_tickers, period=period, interval="1d",
                         progress=False, auto_adjust=True,
                         group_by="ticker", threads=True)
    except Exception as e:
        print(f"[IDX_PREFILTER] Download error: {e}")
        return []

    hits = []
    for code in codes:
        tk = f"{code}.JK"
        try:
            close = df[(tk, "Close")].dropna()
            volume = df[(tk, "Volume")].dropna()
            if len(close) < 26:      # butuh minimal 26 bar untuk MACD
                continue
            price = float(close.iloc[-1])
            if price <= 0 or np.isnan(price):
                continue

            # ── EMA20 (untuk dist info saja, bukan filter) ──
            ema20 = float(close.ewm(span=20, adjust=False).mean().iloc[-1])
            dist_ema20_pct = (price - ema20) / ema20 * 100

            # ── RSI(14) ──
            _d = close.diff()
            _g = _d.clip(lower=0)
            _l = (-_d).clip(upper=0)
            _ag = _g.ewm(com=13, min_periods=14).mean()
            _al = _l.ewm(com=13, min_periods=14).mean()
            _rs = _ag / _al.replace(0, np.nan)
            rsi = float((100 - (100 / (1 + _rs))).iloc[-1])

            # 1) RSI 25-82 — buang extreme saja
            if not (25 <= rsi <= 82):
                continue

            # ── Volume ──
            vol_now = float(volume.iloc[-1])
            vol_avg = float(volume.iloc[-20:].mean()) if len(volume) >= 20 else float(volume.mean())
            vol_ratio = round(vol_now / vol_avg, 2) if vol_avg > 0 else 0

            # 2) Volume ≥ threshold — satu-satunya hard gate
            if vol_ratio < vol_min:
                continue

            # ── MACD histogram ──
            ema12 = close.ewm(span=12, adjust=False).mean()
            ema26 = close.ewm(span=26, adjust=False).mean()
            macd_line = ema12 - ema26
            macd_signal = macd_line.ewm(span=9, adjust=False).mean()
            macd_hist = float((macd_line - macd_signal).iloc[-1])
            macd_hist_prev = float((macd_line - macd_signal).iloc[-2])

            # 3) MACD histogram positif ATAU baru naik
            macd_ok = macd_hist > 0 or (macd_hist > macd_hist_prev)
            if not macd_ok:
                continue

            # ── Lolos semua filter ──
            chg_1d = round((price / float(close.iloc[-2]) - 1) * 100, 2) if len(close) > 1 else 0
            hits.append({
                "code": code,
                "price": price,
                "vol_ratio": vol_ratio,
                "chg_1d": chg_1d,
                "rsi": round(rsi, 1),
                "dist_ema20": round(dist_ema20_pct, 1),
                "macd_hist": round(macd_hist, 2),
                "macd_rising": macd_hist > macd_hist_prev,
            })
        except Exception:
            continue

    # Sort: RSI terendah (paling banyak ruang naik) lalu volume tertinggi
    hits.sort(key=lambda x: (-x["vol_ratio"], x["rsi"]))
    return hits


# ═══════════════════════════════════════════════════════════════════════════════
# INDIKATOR (sama seperti v1.3)
# ═══════════════════════════════════════════════════════════════════════════════
def calc_rsi(s, p=14):
    d=s.diff(); g=d.clip(lower=0); l=-d.clip(upper=0)
    return 100-(100/(1+g.ewm(com=p-1,min_periods=p).mean()/l.ewm(com=p-1,min_periods=p).mean()))

def calc_macd(s):
    m=s.ewm(span=12,adjust=False).mean()-s.ewm(span=26,adjust=False).mean()
    sg=m.ewm(span=9,adjust=False).mean(); return m,sg,m-sg

def calc_bb(s,w=20):
    sma=s.rolling(w).mean(); std=s.rolling(w).std()
    return sma+2*std, sma-2*std, sma

def calc_stoch(df,k=14):
    lo=df["Low"].rolling(k).min(); hi=df["High"].rolling(k).max()
    kv=100*(df["Close"]-lo)/(hi-lo); return kv, kv.rolling(3).mean()

def calc_adx(df,p=14):
    h,l,c=df["High"],df["Low"],df["Close"]
    tr=pd.concat([h-l,(h-c.shift()).abs(),(l-c.shift()).abs()],axis=1).max(axis=1)
    atr=tr.ewm(alpha=1/p,adjust=False).mean()
    pdm=((h.diff())>0)*(h.diff()).clip(lower=0)
    ndm=(((-l.diff()))>0)*(-l.diff()).clip(lower=0)
    pdi=100*pdm.ewm(alpha=1/p,adjust=False).mean()/atr
    ndi=100*ndm.ewm(alpha=1/p,adjust=False).mean()/atr
    dx=100*(pdi-ndi).abs()/(pdi+ndi)
    return dx.ewm(alpha=1/p,adjust=False).mean(), atr, pdi, ndi

def calc_atr(df,p=14):
    h,l,c=df["High"],df["Low"],df["Close"]
    tr=pd.concat([h-l,(h-c.shift()).abs(),(l-c.shift()).abs()],axis=1).max(axis=1)
    return tr.ewm(alpha=1/p,adjust=False).mean()

def calc_obv(df):
    obv=[0]
    for i in range(1,len(df)):
        if df["Close"].iloc[i]>df["Close"].iloc[i-1]: obv.append(obv[-1]+df["Volume"].iloc[i])
        elif df["Close"].iloc[i]<df["Close"].iloc[i-1]: obv.append(obv[-1]-df["Volume"].iloc[i])
        else: obv.append(obv[-1])
    return pd.Series(obv,index=df.index)

def calc_mfi(df,p=14):
    tp=(df["High"]+df["Low"]+df["Close"])/3
    rmf=tp*df["Volume"]
    pos=rmf.where(tp>tp.shift(1),0); neg=rmf.where(tp<tp.shift(1),0)
    mfr=pos.rolling(p).sum()/neg.rolling(p).sum().replace(0,np.nan)
    return 100-(100/(1+mfr))

def calc_cmf(df,p=20):
    mfv=((df["Close"]-df["Low"])-(df["High"]-df["Close"]))/(df["High"]-df["Low"]).replace(0,np.nan)*df["Volume"]
    return mfv.rolling(p).sum()/df["Volume"].rolling(p).sum()

def calc_supertrend(df,p=10,mult=3.0):
    atr=calc_atr(df,p); hl2=(df["High"]+df["Low"])/2
    ub=hl2+mult*atr; lb=hl2-mult*atr
    sup=lb.copy(); res=ub.copy()
    for i in range(1,len(df)):
        sup.iloc[i]=max(lb.iloc[i],sup.iloc[i-1]) if df["Close"].iloc[i-1]>sup.iloc[i-1] else lb.iloc[i]
        res.iloc[i]=min(ub.iloc[i],res.iloc[i-1]) if df["Close"].iloc[i-1]<res.iloc[i-1] else ub.iloc[i]
    trend=pd.Series(1,index=df.index)
    for i in range(1,len(df)):
        if trend.iloc[i-1]==1 and df["Close"].iloc[i]<sup.iloc[i]: trend.iloc[i]=-1
        elif trend.iloc[i-1]==-1 and df["Close"].iloc[i]>res.iloc[i]: trend.iloc[i]=1
        else: trend.iloc[i]=trend.iloc[i-1]
    return trend, sup, res

def calc_psar(df,af0=0.02,af_step=0.02,af_max=0.2):
    close=df["Close"].values; high=df["High"].values; low=df["Low"].values
    n=len(close); psar=close.copy(); bull=True; af=af0; ep=low[0]
    for i in range(2,n):
        if bull:
            psar[i]=psar[i-1]+af*(ep-psar[i-1]); psar[i]=min(psar[i],low[i-1],low[i-2])
            if low[i]<psar[i]: bull=False; psar[i]=ep; ep=low[i]; af=af0
            else:
                if high[i]>ep: ep=high[i]; af=min(af+af_step,af_max)
        else:
            psar[i]=psar[i-1]+af*(ep-psar[i-1]); psar[i]=max(psar[i],high[i-1],high[i-2])
            if high[i]>psar[i]: bull=True; psar[i]=ep; ep=high[i]; af=af0
            else:
                if low[i]<ep: ep=low[i]; af=min(af+af_step,af_max)
    return pd.Series(psar,index=df.index), bull

def detect_rsi_divergence(close, rsi_series, window=20):
    if len(close)<window: return None
    c_r=close.iloc[-window:]; r_r=rsi_series.iloc[-window:]
    c_min_i=c_r.idxmin(); c_max_i=c_r.idxmax()
    bull_div=(_safe_float(c_r.iloc[-1])<=_safe_float(c_r.min())*1.02 and
              _safe_float(r_r.iloc[-1])>_safe_float(r_r.loc[c_min_i])+3)
    bear_div=(_safe_float(c_r.iloc[-1])>=_safe_float(c_r.max())*0.98 and
              _safe_float(r_r.iloc[-1])<_safe_float(r_r.loc[c_max_i])-3)
    if bull_div: return "🟢 BULLISH DIVERGENCE (harga turun, RSI naik → potensi reversal naik)"
    if bear_div: return "🔴 BEARISH DIVERGENCE (harga naik, RSI turun → potensi reversal turun)"
    return None

def detect_candle_pattern(df):
    if len(df)<3: return []
    if "Open" not in df.columns: df["Open"]=df["Close"].shift(1).fillna(df["Close"])
    o,h,l,c=df["Open"],df["High"],df["Low"],df["Close"]
    o1,h1,l1,c1=_safe_float(o.iloc[-1]),_safe_float(h.iloc[-1]),_safe_float(l.iloc[-1]),_safe_float(c.iloc[-1])
    o2,h2,l2,c2=_safe_float(o.iloc[-2]),_safe_float(h.iloc[-2]),_safe_float(l.iloc[-2]),_safe_float(c.iloc[-2])
    o3,h3,l3,c3=_safe_float(o.iloc[-3]),_safe_float(h.iloc[-3]),_safe_float(l.iloc[-3]),_safe_float(c.iloc[-3])
    body1=abs(c1-o1); rng1=h1-l1 if h1-l1>0 else 0.001
    body2=abs(c2-o2); rng2=h2-l2 if h2-l2>0 else 0.001
    patterns=[]
    if c1>o1 and body1<rng1*0.35 and (o1-l1)>body1*2 and (h1-c1)<body1*0.5:
        patterns.append("🔨 Hammer (bullish reversal)")
    if c1<o1 and body1<rng1*0.35 and (h1-o1)>body1*2 and (c1-l1)<body1*0.5:
        patterns.append("⭐ Shooting Star (bearish reversal)")
    if c2<o2 and c1>o1 and c1>o2 and o1<c2:
        patterns.append("🟢 Bullish Engulfing")
    if c2>o2 and c1<o1 and c1<o2 and o1>c2:
        patterns.append("🔴 Bearish Engulfing")
    if body1<rng1*0.1:
        patterns.append("⚖️ Doji (ketidakpastian / potensi reversal)")
    if c3<o3 and body2<rng2*0.3 and c1>o1 and c1>(o3+c3)/2:
        patterns.append("🌅 Morning Star (bullish reversal kuat)")
    if c3>o3 and body2<rng2*0.3 and c1<o1 and c1<(o3+c3)/2:
        patterns.append("🌆 Evening Star (bearish reversal kuat)")
    return patterns

def find_sr_levels(df, window=10, n=5):
    highs,lows=[],[]
    high=df["High"].squeeze(); low=df["Low"].squeeze()
    for i in range(window,len(df)-window):
        if _safe_float(high.iloc[i])==_safe_float(high.iloc[i-window:i+window+1].max()): highs.append(_safe_float(high.iloc[i]))
        if _safe_float(low.iloc[i])==_safe_float(low.iloc[i-window:i+window+1].min()): lows.append(_safe_float(low.iloc[i]))
    def cluster(lvls):
        if not lvls: return []
        lvls=sorted(set(lvls),reverse=True); cls,cur=[],[lvls[0]]
        for v in lvls[1:]:
            if abs(v-cur[-1])/cur[-1]<0.015: cur.append(v)
            else: cls.append(round(float(np.mean(cur)),0)); cur=[v]
        cls.append(round(float(np.mean(cur)),0)); return cls
    return cluster(highs)[:n], cluster(lows)[:n]

def calc_stoch_rsi_series(close, period=14, smooth_k=3, smooth_d=3):
    """Stochastic RSI — return full Series (k, d) untuk backtest loop."""
    rsi = calc_rsi(close, period)
    rsi_min = rsi.rolling(period).min()
    rsi_max = rsi.rolling(period).max()
    rng = (rsi_max - rsi_min).replace(0, np.nan)
    stoch = (rsi - rsi_min) / rng
    k = stoch.rolling(smooth_k).mean() * 100
    d = k.rolling(smooth_d).mean()
    return k.fillna(50.0), d.fillna(50.0)

def calc_stoch_rsi(close, period=14, smooth_k=3, smooth_d=3):
    """Stochastic RSI — return scalar (kv, dv) untuk pemakaian titik terakhir."""
    k, d = calc_stoch_rsi_series(close, period, smooth_k, smooth_d)
    kv = _safe_float(k.iloc[-1]) if not pd.isna(k.iloc[-1]) else 50.0
    dv = _safe_float(d.iloc[-1]) if not pd.isna(d.iloc[-1]) else 50.0
    return round(kv, 2), round(dv, 2)

def calc_ichimoku(df):
    """Ichimoku Cloud — trend, support/resistance, momentum dalam satu indikator."""
    high = df["High"]; low = df["Low"]; close = df["Close"]
    tenkan  = (high.rolling(9).max()  + low.rolling(9).min())  / 2
    kijun   = (high.rolling(26).max() + low.rolling(26).min()) / 2
    senkou_a = ((tenkan + kijun) / 2).shift(26)
    senkou_b = ((high.rolling(52).max() + low.rolling(52).min()) / 2).shift(26)
    price = _safe_float(close.iloc[-1])
    t  = _safe_float(tenkan.iloc[-1])
    k  = _safe_float(kijun.iloc[-1])
    sa = _safe_float(senkou_a.iloc[-1]) if len(senkou_a.dropna()) > 0 and not pd.isna(senkou_a.iloc[-1]) else None
    sb = _safe_float(senkou_b.iloc[-1]) if len(senkou_b.dropna()) > 0 and not pd.isna(senkou_b.iloc[-1]) else None
    cloud_top = max(sa, sb) if sa and sb else None
    cloud_bot = min(sa, sb) if sa and sb else None
    above_cloud = (price > cloud_top) if cloud_top else None
    in_cloud    = (cloud_bot <= price <= cloud_top) if (cloud_top and cloud_bot) else None
    return {
        "tenkan":      round(t, 0),
        "kijun":       round(k, 0),
        "senkou_a":    round(sa, 0) if sa else None,
        "senkou_b":    round(sb, 0) if sb else None,
        "cloud_top":   round(cloud_top, 0) if cloud_top else None,
        "cloud_bot":   round(cloud_bot, 0) if cloud_bot else None,
        "above_cloud": above_cloud,
        "in_cloud":    in_cloud,
        "tk_bull":     t > k,          # Tenkan di atas Kijun = bullish
    }

def calc_pivot_points(df):
    """Hitung Pivot Points (Standard/Classic) dari data daily & weekly.

    Return dict:
      daily:  {pp, r1, r2, r3, s1, s2, s3}
      weekly: {pp, r1, r2, r3, s1, s2, s3}
      zone:   label posisi harga terhadap pivot
    """
    def _calc(h, l, c):
        pp = (h + l + c) / 3
        r1 = 2 * pp - l
        s1 = 2 * pp - h
        r2 = pp + (h - l)
        s2 = pp - (h - l)
        r3 = h + 2 * (pp - l)
        s3 = l - 2 * (h - pp)
        return {k: round(v, 0) for k, v in
                {"pp": pp, "r1": r1, "r2": r2, "r3": r3,
                 "s1": s1, "s2": s2, "s3": s3}.items()}

    high = df["High"].squeeze()
    low = df["Low"].squeeze()
    close = df["Close"].squeeze()
    price = _safe_float(close.iloc[-1])

    # Daily pivot: pakai data hari sebelumnya
    d_h = _safe_float(high.iloc[-2]) if len(high) > 1 else _safe_float(high.iloc[-1])
    d_l = _safe_float(low.iloc[-2]) if len(low) > 1 else _safe_float(low.iloc[-1])
    d_c = _safe_float(close.iloc[-2]) if len(close) > 1 else price
    daily = _calc(d_h, d_l, d_c)

    # Weekly pivot: cari data minggu lalu
    weekly = None
    try:
        df_w = df.resample("W").agg({"High": "max", "Low": "min", "Close": "last"}).dropna()
        if len(df_w) >= 2:
            w_h = _safe_float(df_w["High"].iloc[-2])
            w_l = _safe_float(df_w["Low"].iloc[-2])
            w_c = _safe_float(df_w["Close"].iloc[-2])
            weekly = _calc(w_h, w_l, w_c)
    except Exception:
        pass

    # Zona harga terhadap daily pivot
    dp = daily
    if price >= dp["r2"]:
        zone = "🟢 Di atas R2 — sangat bullish"
    elif price >= dp["r1"]:
        zone = "🟢 Di atas R1 — bullish"
    elif price >= dp["pp"]:
        zone = "🟡 Di atas Pivot — netral bullish"
    elif price >= dp["s1"]:
        zone = "🟡 Di bawah Pivot — netral bearish"
    elif price >= dp["s2"]:
        zone = "🔴 Di bawah S1 — bearish"
    else:
        zone = "🔴 Di bawah S2 — sangat bearish"

    return {"daily": daily, "weekly": weekly, "zone": zone, "price": price}


# ── Chart Pattern Detection ───────────────────────────────────────────────────
def find_peaks_troughs(close, order=10):
    """Deteksi puncak (peak) dan lembah (trough) lokal pada series harga."""
    peaks, troughs = [], []
    vals = close.values if hasattr(close, 'values') else close
    for i in range(order, len(vals) - order):
        if all(vals[i] >= vals[i-j] for j in range(1, order+1)) and \
           all(vals[i] >= vals[i+j] for j in range(1, order+1)):
            peaks.append(i)
        if all(vals[i] <= vals[i-j] for j in range(1, order+1)) and \
           all(vals[i] <= vals[i+j] for j in range(1, order+1)):
            troughs.append(i)
    return peaks, troughs


def detect_double_top(close, peaks, troughs, tol=0.03):
    """
    Deteksi Double Top: dua puncak di level mirip dengan lembah di antaranya.
    tol = toleransi selisih harga kedua puncak (3%).
    """
    vals = close.values if hasattr(close, 'values') else close
    price = float(vals[-1])
    results = []
    for i in range(len(peaks) - 1):
        p1_idx, p2_idx = peaks[i], peaks[i+1]
        p1_val, p2_val = float(vals[p1_idx]), float(vals[p2_idx])
        # Kedua puncak harus mirip levelnya
        if abs(p1_val - p2_val) / p1_val > tol:
            continue
        # Cari trough di antara kedua peak
        mid_troughs = [t for t in troughs if p1_idx < t < p2_idx]
        if not mid_troughs:
            continue
        neckline = float(vals[min(mid_troughs, key=lambda t: vals[t])])
        # Pattern valid jika harga saat ini di bawah atau dekat puncak
        if price > p1_val * 1.05:
            continue
        # Harus cukup recent (dalam 60 candle terakhir)
        if len(vals) - p2_idx > 60:
            continue
        confirmed = price < neckline
        target = neckline - (max(p1_val, p2_val) - neckline) if confirmed else None
        results.append({
            "pattern": "Double Top",
            "type": "bearish",
            "emoji": "🔻",
            "p1_idx": p1_idx, "p1_val": round(p1_val, 0),
            "p2_idx": p2_idx, "p2_val": round(p2_val, 0),
            "neckline": round(neckline, 0),
            "neckline_idx": min(mid_troughs, key=lambda t: vals[t]),
            "confirmed": confirmed,
            "target": round(target, 0) if target else None,
            "price": price,
        })
    return results[-1] if results else None


def detect_double_bottom(close, peaks, troughs, tol=0.03):
    """
    Deteksi Double Bottom: dua lembah di level mirip dengan puncak di antaranya.
    """
    vals = close.values if hasattr(close, 'values') else close
    price = float(vals[-1])
    results = []
    for i in range(len(troughs) - 1):
        t1_idx, t2_idx = troughs[i], troughs[i+1]
        t1_val, t2_val = float(vals[t1_idx]), float(vals[t2_idx])
        if abs(t1_val - t2_val) / t1_val > tol:
            continue
        mid_peaks = [p for p in peaks if t1_idx < p < t2_idx]
        if not mid_peaks:
            continue
        neckline = float(vals[max(mid_peaks, key=lambda p: vals[p])])
        if price < t1_val * 0.95:
            continue
        if len(vals) - t2_idx > 60:
            continue
        confirmed = price > neckline
        target = neckline + (neckline - min(t1_val, t2_val)) if confirmed else None
        results.append({
            "pattern": "Double Bottom",
            "type": "bullish",
            "emoji": "🔺",
            "p1_idx": t1_idx, "p1_val": round(t1_val, 0),
            "p2_idx": t2_idx, "p2_val": round(t2_val, 0),
            "neckline": round(neckline, 0),
            "neckline_idx": max(mid_peaks, key=lambda p: vals[p]),
            "confirmed": confirmed,
            "target": round(target, 0) if target else None,
            "price": price,
        })
    return results[-1] if results else None


def detect_triangle(close, peaks, troughs, min_points=2):
    """
    Deteksi Triangle pattern:
    - Ascending: higher lows + flat resistance
    - Descending: flat support + lower highs
    - Symmetrical: higher lows + lower highs (converging)
    """
    vals = close.values if hasattr(close, 'values') else close
    price = float(vals[-1])
    n = len(vals)

    # Butuh minimal 2 peak dan 2 trough yang recent (dalam 60 candle)
    recent_peaks = [p for p in peaks if n - p <= 60]
    recent_troughs = [t for t in troughs if n - t <= 60]
    if len(recent_peaks) < min_points or len(recent_troughs) < min_points:
        return None

    # Ambil 3-4 terakhir
    rp = recent_peaks[-4:]
    rt = recent_troughs[-4:]
    peak_vals = [float(vals[p]) for p in rp]
    trough_vals = [float(vals[t]) for t in rt]

    # Cek tren peak dan trough
    peak_slope = (peak_vals[-1] - peak_vals[0]) / max(peak_vals[0], 1)
    trough_slope = (trough_vals[-1] - trough_vals[0]) / max(trough_vals[0], 1)

    # Flat threshold: ±1.5%
    flat_thresh = 0.015
    peak_flat = abs(peak_slope) < flat_thresh
    trough_flat = abs(trough_slope) < flat_thresh
    peak_down = peak_slope < -flat_thresh
    trough_up = trough_slope > flat_thresh

    pattern = None
    direction = None

    if trough_up and peak_flat:
        pattern = "Ascending Triangle"
        direction = "bullish"
        emoji = "🔺"
    elif peak_down and trough_flat:
        pattern = "Descending Triangle"
        direction = "bearish"
        emoji = "🔻"
    elif trough_up and peak_down:
        pattern = "Symmetrical Triangle"
        direction = "netral"
        emoji = "🔶"
    else:
        return None

    # Hitung trendline (linear regression sederhana)
    resist_line = np.polyfit(rp, peak_vals, 1)
    support_line = np.polyfit(rt, trough_vals, 1)

    # Project target: tinggi triangle
    height = max(peak_vals) - min(trough_vals)
    if direction == "bullish":
        breakout_level = max(peak_vals)
        target = round(breakout_level + height * 0.6, 0)
    elif direction == "bearish":
        breakout_level = min(trough_vals)
        target = round(breakout_level - height * 0.6, 0)
    else:
        breakout_level = (max(peak_vals) + min(trough_vals)) / 2
        target = None

    return {
        "pattern": pattern,
        "type": direction,
        "emoji": emoji,
        "peaks_idx": rp, "peaks_val": [round(v, 0) for v in peak_vals],
        "troughs_idx": rt, "troughs_val": [round(v, 0) for v in trough_vals],
        "resist_line": resist_line,
        "support_line": support_line,
        "breakout_level": round(breakout_level, 0),
        "target": target,
        "price": price,
    }


def detect_head_shoulders(close, peaks, troughs, inverse=False):
    """
    Deteksi Head & Shoulders (bearish) atau Inverse H&S (bullish).
    H&S: tiga puncak — tengah paling tinggi (head), kiri-kanan mirip (shoulders).
    Inverse: tiga lembah — tengah paling rendah.
    """
    vals = close.values if hasattr(close, 'values') else close
    price = float(vals[-1])
    n = len(vals)
    points = troughs if inverse else peaks
    others = peaks if inverse else troughs

    results = []
    for i in range(len(points) - 2):
        l_idx, h_idx, r_idx = points[i], points[i+1], points[i+2]
        l_val, h_val, r_val = float(vals[l_idx]), float(vals[h_idx]), float(vals[r_idx])

        if n - r_idx > 60:
            continue

        if inverse:
            # Head harus paling rendah
            if h_val >= l_val or h_val >= r_val:
                continue
            # Shoulders harus mirip (toleransi 5%)
            if abs(l_val - r_val) / max(l_val, r_val) > 0.05:
                continue
            # Head harus signifikan lebih rendah (>3%)
            if (min(l_val, r_val) - h_val) / min(l_val, r_val) < 0.03:
                continue
            # Neckline dari peak antara shoulders
            mid_peaks = [p for p in others if l_idx < p < r_idx]
            if not mid_peaks:
                continue
            neckline_vals = [float(vals[p]) for p in mid_peaks]
            neckline = sum(neckline_vals) / len(neckline_vals)
            neckline_idx = mid_peaks[len(mid_peaks)//2]
            confirmed = price > neckline
            height = neckline - h_val
            target = round(neckline + height, 0) if confirmed else None
        else:
            # Head harus paling tinggi
            if h_val <= l_val or h_val <= r_val:
                continue
            if abs(l_val - r_val) / max(l_val, r_val) > 0.05:
                continue
            if (h_val - max(l_val, r_val)) / max(l_val, r_val) < 0.03:
                continue
            mid_troughs = [t for t in others if l_idx < t < r_idx]
            if not mid_troughs:
                continue
            neckline_vals = [float(vals[t]) for t in mid_troughs]
            neckline = sum(neckline_vals) / len(neckline_vals)
            neckline_idx = mid_troughs[len(mid_troughs)//2]
            confirmed = price < neckline
            height = h_val - neckline
            target = round(neckline - height, 0) if confirmed else None

        pname = "Inverse Head & Shoulders" if inverse else "Head & Shoulders"
        ptype = "bullish" if inverse else "bearish"
        emoji = "🔺" if inverse else "🔻"

        results.append({
            "pattern": pname, "type": ptype, "emoji": emoji,
            "left_idx": l_idx, "left_val": round(l_val, 0),
            "head_idx": h_idx, "head_val": round(h_val, 0),
            "right_idx": r_idx, "right_val": round(r_val, 0),
            "neckline": round(neckline, 0), "neckline_idx": neckline_idx,
            "confirmed": confirmed, "target": target, "price": price,
        })

    return results[-1] if results else None


def detect_channel(close, peaks, troughs, min_points=3):
    """
    Deteksi Channel (Up/Down):
    - Up Channel: higher highs + higher lows, garis paralel
    - Down Channel: lower highs + lower lows, garis paralel
    """
    vals = close.values if hasattr(close, 'values') else close
    price = float(vals[-1])
    n = len(vals)

    recent_peaks = [p for p in peaks if n - p <= 80]
    recent_troughs = [t for t in troughs if n - t <= 80]
    if len(recent_peaks) < min_points or len(recent_troughs) < min_points:
        return None

    rp = recent_peaks[-4:]
    rt = recent_troughs[-4:]
    peak_vals = [float(vals[p]) for p in rp]
    trough_vals = [float(vals[t]) for t in rt]

    # Linear regression
    resist_fit = np.polyfit(rp, peak_vals, 1)
    support_fit = np.polyfit(rt, trough_vals, 1)

    # Slopes harus searah (keduanya naik atau keduanya turun)
    if resist_fit[0] * support_fit[0] < 0:
        return None

    # Slopes harus cukup paralel (rasio slope 0.3–3.0)
    if resist_fit[0] == 0 or support_fit[0] == 0:
        return None
    slope_ratio = resist_fit[0] / support_fit[0]
    if slope_ratio < 0.3 or slope_ratio > 3.0:
        return None

    avg_slope = (resist_fit[0] + support_fit[0]) / 2

    # Harus ada kemiringan yang cukup (bukan rectangle/sideways)
    price_range = max(peak_vals) - min(trough_vals)
    if price_range == 0:
        return None
    slope_pct = abs(avg_slope * len(vals)) / price_range
    if slope_pct < 0.1:
        return None

    if avg_slope > 0:
        pattern = "Up Channel"
        direction = "bullish"
        emoji = "📈"
    else:
        pattern = "Down Channel"
        direction = "bearish"
        emoji = "📉"

    return {
        "pattern": pattern, "type": direction, "emoji": emoji,
        "peaks_idx": rp, "peaks_val": [round(v, 0) for v in peak_vals],
        "troughs_idx": rt, "troughs_val": [round(v, 0) for v in trough_vals],
        "resist_line": resist_fit, "support_line": support_fit,
        "price": price,
        "target": None,
    }


def detect_wedge(close, peaks, troughs, min_points=2):
    """
    Deteksi Wedge:
    - Rising Wedge: higher highs + higher lows tapi converging → bearish
    - Falling Wedge: lower highs + lower lows tapi converging → bullish
    """
    vals = close.values if hasattr(close, 'values') else close
    price = float(vals[-1])
    n = len(vals)

    recent_peaks = [p for p in peaks if n - p <= 70]
    recent_troughs = [t for t in troughs if n - t <= 70]
    if len(recent_peaks) < min_points or len(recent_troughs) < min_points:
        return None

    rp = recent_peaks[-4:]
    rt = recent_troughs[-4:]
    peak_vals = [float(vals[p]) for p in rp]
    trough_vals = [float(vals[t]) for t in rt]

    resist_fit = np.polyfit(rp, peak_vals, 1)
    support_fit = np.polyfit(rt, trough_vals, 1)

    # Keduanya harus naik atau keduanya turun
    if resist_fit[0] * support_fit[0] < 0:
        return None

    # Harus converging (slope berbeda magnitude) — support slope > resist slope (atau sebaliknya)
    # Rising wedge: keduanya naik tapi support naik lebih cepat
    # Falling wedge: keduanya turun tapi resistance turun lebih cepat
    both_up = resist_fit[0] > 0 and support_fit[0] > 0
    both_down = resist_fit[0] < 0 and support_fit[0] < 0

    if not (both_up or both_down):
        return None

    # Cek converging: jarak antara garis menyempit
    start_gap = abs(np.polyval(resist_fit, rp[0]) - np.polyval(support_fit, rt[0]))
    end_gap = abs(np.polyval(resist_fit, n-1) - np.polyval(support_fit, n-1))
    if start_gap == 0 or end_gap >= start_gap * 0.9:
        return None  # Tidak converging

    if both_up:
        pattern = "Rising Wedge"
        direction = "bearish"
        emoji = "🔻"
        height = max(peak_vals) - min(trough_vals)
        target = round(price - height * 0.5, 0)
    else:
        pattern = "Falling Wedge"
        direction = "bullish"
        emoji = "🔺"
        height = max(peak_vals) - min(trough_vals)
        target = round(price + height * 0.5, 0)

    return {
        "pattern": pattern, "type": direction, "emoji": emoji,
        "peaks_idx": rp, "peaks_val": [round(v, 0) for v in peak_vals],
        "troughs_idx": rt, "troughs_val": [round(v, 0) for v in trough_vals],
        "resist_line": resist_fit, "support_line": support_fit,
        "price": price, "target": target,
    }


def detect_flag_pennant(close, peaks, troughs):
    """
    Deteksi Flag / Pennant:
    - Bull Flag: rally tajam → konsolidasi menurun kecil (flag) → lanjut naik
    - Bear Flag: penurunan tajam → konsolidasi naik kecil → lanjut turun
    - Pennant: mirip flag tapi konsolidasi converging (segitiga kecil)
    """
    vals = close.values if hasattr(close, 'values') else close
    price = float(vals[-1])
    n = len(vals)
    if n < 40:
        return None

    recent_peaks = [p for p in peaks if n - p <= 40]
    recent_troughs = [t for t in troughs if n - t <= 40]
    if len(recent_peaks) < 2 or len(recent_troughs) < 2:
        return None

    # Cari pole: pergerakan tajam sebelum konsolidasi (30 candle sebelum area terakhir)
    pole_end = max(min(recent_peaks[0], recent_troughs[0]) - 2, 20)
    pole_start = max(pole_end - 20, 0)
    pole_move = float(vals[pole_end]) - float(vals[pole_start])
    pole_pct = pole_move / float(vals[pole_start]) if float(vals[pole_start]) > 0 else 0

    # Pole harus cukup besar (>5%)
    if abs(pole_pct) < 0.05:
        return None

    # Area konsolidasi (flag/pennant)
    flag_peaks = recent_peaks[-3:]
    flag_troughs = recent_troughs[-3:]
    fp_vals = [float(vals[p]) for p in flag_peaks]
    ft_vals = [float(vals[t]) for t in flag_troughs]

    # Range konsolidasi harus kecil vs pole (<50% dari pole)
    flag_range = max(fp_vals) - min(ft_vals)
    if flag_range > abs(pole_move) * 0.5:
        return None

    # Cek apakah pennant (converging) atau flag (parallel)
    if len(flag_peaks) >= 2 and len(flag_troughs) >= 2:
        resist_fit = np.polyfit(flag_peaks, fp_vals, 1)
        support_fit = np.polyfit(flag_troughs, ft_vals, 1)
        start_gap = abs(np.polyval(resist_fit, flag_peaks[0]) - np.polyval(support_fit, flag_troughs[0]))
        end_gap = abs(np.polyval(resist_fit, n-1) - np.polyval(support_fit, n-1))
        is_pennant = start_gap > 0 and end_gap < start_gap * 0.6
    else:
        is_pennant = False
        resist_fit = np.array([0, max(fp_vals)])
        support_fit = np.array([0, min(ft_vals)])

    if pole_pct > 0:
        pattern = "Bull Pennant" if is_pennant else "Bull Flag"
        direction = "bullish"
        emoji = "🏁"
        target = round(price + abs(pole_move) * 0.7, 0)
    else:
        pattern = "Bear Pennant" if is_pennant else "Bear Flag"
        direction = "bearish"
        emoji = "🚩"
        target = round(price - abs(pole_move) * 0.7, 0)

    return {
        "pattern": pattern, "type": direction, "emoji": emoji,
        "pole_start": pole_start, "pole_end": pole_end,
        "pole_pct": round(pole_pct * 100, 1),
        "peaks_idx": flag_peaks, "peaks_val": [round(v, 0) for v in fp_vals],
        "troughs_idx": flag_troughs, "troughs_val": [round(v, 0) for v in ft_vals],
        "resist_line": resist_fit, "support_line": support_fit,
        "is_pennant": is_pennant,
        "price": price, "target": target,
    }


def detect_cup_handle(close, troughs, peaks):
    """
    Deteksi Cup & Handle (bullish continuation):
    - Cup: penurunan bertahap → bottom rounded → naik kembali ke level awal
    - Handle: koreksi kecil setelah cup selesai
    """
    vals = close.values if hasattr(close, 'values') else close
    price = float(vals[-1])
    n = len(vals)
    if n < 60:
        return None

    # Cari cup: dua peak yang mirip levelnya dengan trough di antaranya
    for i in range(len(peaks) - 1):
        p1_idx, p2_idx = peaks[i], peaks[i+1]
        if n - p2_idx > 40:
            continue
        p1_val, p2_val = float(vals[p1_idx]), float(vals[p2_idx])

        # Kedua sisi cup harus mirip (toleransi 5%)
        if abs(p1_val - p2_val) / max(p1_val, p2_val) > 0.05:
            continue

        # Cup harus cukup lebar (minimal 20 candle)
        if p2_idx - p1_idx < 20:
            continue

        # Cari bottom cup
        mid_troughs = [t for t in troughs if p1_idx < t < p2_idx]
        if not mid_troughs:
            continue
        cup_bottom_idx = min(mid_troughs, key=lambda t: vals[t])
        cup_bottom = float(vals[cup_bottom_idx])
        rim = max(p1_val, p2_val)

        # Cup depth harus signifikan (>5%) tapi tidak terlalu dalam (< 40%)
        depth_pct = (rim - cup_bottom) / rim
        if depth_pct < 0.05 or depth_pct > 0.40:
            continue

        # Cek roundedness: bottom harus di sekitar tengah (bukan V-shape)
        mid_point = (p1_idx + p2_idx) // 2
        if abs(cup_bottom_idx - mid_point) > (p2_idx - p1_idx) * 0.3:
            continue

        # Cek handle: koreksi kecil setelah p2 (opsional)
        handle_troughs = [t for t in troughs if t > p2_idx and n - t <= 20]
        has_handle = False
        handle_low = None
        if handle_troughs:
            handle_low_idx = min(handle_troughs, key=lambda t: vals[t])
            handle_low = float(vals[handle_low_idx])
            handle_depth = (rim - handle_low) / rim
            if 0.01 < handle_depth < depth_pct * 0.5:
                has_handle = True

        confirmed = price >= rim
        target = round(rim + (rim - cup_bottom), 0) if confirmed else None

        return {
            "pattern": "Cup & Handle" if has_handle else "Cup",
            "type": "bullish", "emoji": "☕",
            "left_rim_idx": p1_idx, "left_rim_val": round(p1_val, 0),
            "right_rim_idx": p2_idx, "right_rim_val": round(p2_val, 0),
            "bottom_idx": cup_bottom_idx, "bottom_val": round(cup_bottom, 0),
            "rim": round(rim, 0),
            "has_handle": has_handle,
            "handle_low": round(handle_low, 0) if handle_low else None,
            "depth_pct": round(depth_pct * 100, 1),
            "confirmed": confirmed, "target": target, "price": price,
        }

    return None


def detect_rectangle(close, peaks, troughs, tol=0.02):
    """
    Deteksi Rectangle / Range:
    Harga bolak-balik antara resistance dan support yang relatif flat.
    """
    vals = close.values if hasattr(close, 'values') else close
    price = float(vals[-1])
    n = len(vals)

    recent_peaks = [p for p in peaks if n - p <= 70]
    recent_troughs = [t for t in troughs if n - t <= 70]
    if len(recent_peaks) < 2 or len(recent_troughs) < 2:
        return None

    rp = recent_peaks[-4:]
    rt = recent_troughs[-4:]
    peak_vals = [float(vals[p]) for p in rp]
    trough_vals = [float(vals[t]) for t in rt]

    # Peaks harus flat (semua dalam toleransi)
    peak_avg = sum(peak_vals) / len(peak_vals)
    peak_flat = all(abs(v - peak_avg) / peak_avg < tol for v in peak_vals)

    # Troughs harus flat
    trough_avg = sum(trough_vals) / len(trough_vals)
    trough_flat = all(abs(v - trough_avg) / trough_avg < tol for v in trough_vals)

    if not (peak_flat and trough_flat):
        return None

    # Range harus cukup besar (>3%)
    range_pct = (peak_avg - trough_avg) / trough_avg
    if range_pct < 0.03:
        return None

    resistance = round(peak_avg, 0)
    support = round(trough_avg, 0)

    # Breakout direction based on price position
    if price > resistance * 1.005:
        direction = "bullish"
        confirmed = True
        target = round(resistance + (resistance - support), 0)
    elif price < support * 0.995:
        direction = "bearish"
        confirmed = True
        target = round(support - (resistance - support), 0)
    else:
        direction = "netral"
        confirmed = False
        target = None

    return {
        "pattern": "Rectangle", "type": direction,
        "emoji": "⬜" if not confirmed else ("🔺" if direction == "bullish" else "🔻"),
        "peaks_idx": rp, "peaks_val": [round(v, 0) for v in peak_vals],
        "troughs_idx": rt, "troughs_val": [round(v, 0) for v in trough_vals],
        "resistance": resistance, "support": support,
        "range_pct": round(range_pct * 100, 1),
        "confirmed": confirmed, "target": target, "price": price,
    }


def detect_chart_patterns(code, period="6mo"):
    """Deteksi semua chart pattern untuk satu saham."""
    df = get_df(code, period, "1d")
    if df is None or len(df) < 60:
        return None, None

    close = df["Close"].squeeze()
    peaks, troughs = find_peaks_troughs(close, order=7)
    if len(peaks) < 2 or len(troughs) < 2:
        return df, []

    patterns = []

    dt = detect_double_top(close, peaks, troughs)
    if dt:
        patterns.append(dt)

    db = detect_double_bottom(close, peaks, troughs)
    if db:
        patterns.append(db)

    hs = detect_head_shoulders(close, peaks, troughs, inverse=False)
    if hs:
        patterns.append(hs)

    ihs = detect_head_shoulders(close, peaks, troughs, inverse=True)
    if ihs:
        patterns.append(ihs)

    tri = detect_triangle(close, peaks, troughs)
    if tri:
        patterns.append(tri)

    wedge = detect_wedge(close, peaks, troughs)
    if wedge:
        patterns.append(wedge)

    chan = detect_channel(close, peaks, troughs)
    if chan:
        patterns.append(chan)

    flag = detect_flag_pennant(close, peaks, troughs)
    if flag:
        patterns.append(flag)

    cup = detect_cup_handle(close, troughs, peaks)
    if cup:
        patterns.append(cup)

    rect = detect_rectangle(close, peaks, troughs)
    if rect:
        patterns.append(rect)

    return df, patterns


def generate_pattern_chart(code, period="6mo"):
    """Generate chart image dengan annotasi chart pattern."""
    df, patterns = detect_chart_patterns(code, period)
    if df is None:
        return None, []

    close = df["Close"].squeeze()
    vals = close.values
    n = len(df)

    style = mpf.make_mpf_style(
        base_mpf_style='nightclouds',
        facecolor='#1c1b19', gridcolor='#2d2c2a',
        figcolor='#171614', edgecolor='#393836',
        rc={'font.size': 8, 'axes.labelcolor': '#cdccca',
            'xtick.color': '#797876', 'ytick.color': '#797876',
            'figure.titlesize': 11, 'figure.titleweight': 'bold'}
    )

    period_label = {"3mo":"3 Bulan","6mo":"6 Bulan","1y":"1 Tahun"}.get(period, period)
    buf = io.BytesIO()
    fig, axes = mpf.plot(
        df, type='candle', style=style,
        volume=True, panel_ratios=(4, 1),
        title=f'\n  {code.upper()}  —  Chart Pattern  |  {period_label}',
        figsize=(13, 7), returnfig=True,
        volume_panel=1, tight_layout=False,
    )
    ax = axes[0]

    for pat in patterns:
        if pat["pattern"] in ("Double Top", "Double Bottom"):
            is_top = pat["pattern"] == "Double Top"
            color = '#ff1744' if is_top else '#00e676'
            marker = 'v' if is_top else '^'

            # Plot kedua titik puncak/lembah
            ax.plot(pat["p1_idx"], pat["p1_val"], marker=marker, color=color,
                    markersize=10, zorder=5)
            ax.plot(pat["p2_idx"], pat["p2_val"], marker=marker, color=color,
                    markersize=10, zorder=5)

            # Garis horizontal di level puncak/lembah
            ax.axhline(y=(pat["p1_val"] + pat["p2_val"]) / 2, color=color,
                       linestyle='--', linewidth=1, alpha=0.6)

            # Neckline
            ax.axhline(y=pat["neckline"], color='#ffc107', linestyle='-',
                       linewidth=1.2, alpha=0.8)
            ax.annotate(f'Neckline Rp {pat["neckline"]:,.0f}',
                        xy=(pat["neckline_idx"], pat["neckline"]),
                        fontsize=7, color='#ffc107',
                        xytext=(10, -15 if is_top else 15),
                        textcoords='offset points')

            # Label pattern
            label_idx = (pat["p1_idx"] + pat["p2_idx"]) // 2
            label_y = pat["p1_val"] * (1.02 if is_top else 0.98)
            status = "CONFIRMED ✓" if pat["confirmed"] else "FORMING"
            ax.annotate(f'{pat["emoji"]} {pat["pattern"]} ({status})',
                        xy=(label_idx, label_y),
                        fontsize=8, fontweight='bold', color=color,
                        ha='center', bbox=dict(boxstyle='round,pad=0.3',
                        facecolor='#1c1b19', edgecolor=color, alpha=0.85))

            # Target line
            if pat["target"]:
                ax.axhline(y=pat["target"], color=color, linestyle=':',
                           linewidth=1, alpha=0.5)
                ax.annotate(f'Target Rp {pat["target"]:,.0f}',
                            xy=(n - 1, pat["target"]),
                            fontsize=7, color=color,
                            xytext=(5, 0), textcoords='offset points')

        elif pat["pattern"] in ("Head & Shoulders", "Inverse Head & Shoulders"):
            is_inv = "Inverse" in pat["pattern"]
            color = '#00e676' if is_inv else '#ff1744'
            marker = '^' if is_inv else 'v'

            # Plot three points
            for idx, val, lbl in [(pat["left_idx"], pat["left_val"], "S"),
                                   (pat["head_idx"], pat["head_val"], "H"),
                                   (pat["right_idx"], pat["right_val"], "S")]:
                ax.plot(idx, val, marker=marker, color=color, markersize=10, zorder=5)
                ax.annotate(lbl, xy=(idx, val), fontsize=7, color=color,
                            ha='center', xytext=(0, -12 if not is_inv else 12),
                            textcoords='offset points', fontweight='bold')

            # Neckline
            ax.axhline(y=pat["neckline"], color='#ffc107', linestyle='-',
                       linewidth=1.2, alpha=0.8)
            ax.annotate(f'Neckline Rp {pat["neckline"]:,.0f}',
                        xy=(pat["neckline_idx"], pat["neckline"]),
                        fontsize=7, color='#ffc107',
                        xytext=(10, -12 if not is_inv else 12),
                        textcoords='offset points')

            # Label
            status = "CONFIRMED ✓" if pat["confirmed"] else "FORMING"
            ax.annotate(f'{pat["emoji"]} {pat["pattern"]} ({status})',
                        xy=(pat["head_idx"], pat["head_val"] * (1.02 if not is_inv else 0.98)),
                        fontsize=8, fontweight='bold', color=color,
                        ha='center', bbox=dict(boxstyle='round,pad=0.3',
                        facecolor='#1c1b19', edgecolor=color, alpha=0.85))

            if pat["target"]:
                ax.axhline(y=pat["target"], color=color, linestyle=':', linewidth=1, alpha=0.5)
                ax.annotate(f'Target Rp {pat["target"]:,.0f}',
                            xy=(n-1, pat["target"]), fontsize=7, color=color,
                            xytext=(5, 0), textcoords='offset points')

        elif pat["pattern"] in ("Cup & Handle", "Cup"):
            color = '#00e676'
            # Draw cup outline
            cup_x = list(range(pat["left_rim_idx"], pat["right_rim_idx"] + 1))
            cup_y = [float(vals[i]) for i in cup_x]
            ax.plot(cup_x, cup_y, color=color, linewidth=1.5, alpha=0.4)

            # Rim line
            ax.axhline(y=pat["rim"], color='#ffc107', linestyle='-', linewidth=1.2, alpha=0.7)
            ax.annotate(f'Rim Rp {pat["rim"]:,.0f}',
                        xy=(pat["right_rim_idx"], pat["rim"]),
                        fontsize=7, color='#ffc107',
                        xytext=(10, 10), textcoords='offset points')

            # Markers
            ax.plot(pat["left_rim_idx"], pat["left_rim_val"], marker='v',
                    color=color, markersize=8, zorder=5)
            ax.plot(pat["right_rim_idx"], pat["right_rim_val"], marker='v',
                    color=color, markersize=8, zorder=5)
            ax.plot(pat["bottom_idx"], pat["bottom_val"], marker='^',
                    color=color, markersize=10, zorder=5)

            # Label
            status = "CONFIRMED ✓" if pat["confirmed"] else "FORMING"
            mid_idx = (pat["left_rim_idx"] + pat["right_rim_idx"]) // 2
            ax.annotate(f'{pat["emoji"]} {pat["pattern"]} ({status})',
                        xy=(mid_idx, pat["bottom_val"] * 0.98),
                        fontsize=8, fontweight='bold', color=color,
                        ha='center', bbox=dict(boxstyle='round,pad=0.3',
                        facecolor='#1c1b19', edgecolor=color, alpha=0.85))

            if pat["target"]:
                ax.axhline(y=pat["target"], color=color, linestyle=':', linewidth=1, alpha=0.5)
                ax.annotate(f'Target Rp {pat["target"]:,.0f}',
                            xy=(n-1, pat["target"]), fontsize=7, color=color,
                            xytext=(5, 0), textcoords='offset points')

        elif pat["pattern"] == "Rectangle":
            color = '#00e676' if pat["type"] == "bullish" else \
                    '#ff1744' if pat["type"] == "bearish" else '#ffc107'

            # Draw resistance and support horizontal bands
            ax.axhline(y=pat["resistance"], color='#ff1744', linestyle='-',
                       linewidth=1.5, alpha=0.7)
            ax.axhline(y=pat["support"], color='#00e676', linestyle='-',
                       linewidth=1.5, alpha=0.7)

            # Shade the rectangle area
            start_x = min(pat["peaks_idx"][0], pat["troughs_idx"][0])
            ax.axhspan(pat["support"], pat["resistance"], xmin=start_x/n,
                       alpha=0.08, color='#ffc107')

            ax.annotate(f'R: Rp {pat["resistance"]:,.0f}',
                        xy=(n-1, pat["resistance"]), fontsize=7, color='#ff1744',
                        xytext=(5, 5), textcoords='offset points')
            ax.annotate(f'S: Rp {pat["support"]:,.0f}',
                        xy=(n-1, pat["support"]), fontsize=7, color='#00e676',
                        xytext=(5, -12), textcoords='offset points')

            # Label
            mid_idx = (pat["peaks_idx"][0] + pat["peaks_idx"][-1]) // 2
            mid_val = (pat["resistance"] + pat["support"]) / 2
            status = "BREAKOUT ✓" if pat["confirmed"] else f"Range {pat['range_pct']}%"
            ax.annotate(f'{pat["emoji"]} Rectangle ({status})',
                        xy=(mid_idx, mid_val),
                        fontsize=8, fontweight='bold', color=color,
                        ha='center', bbox=dict(boxstyle='round,pad=0.3',
                        facecolor='#1c1b19', edgecolor=color, alpha=0.85))

            if pat["target"]:
                ax.axhline(y=pat["target"], color=color, linestyle=':', linewidth=1, alpha=0.5)
                ax.annotate(f'Target Rp {pat["target"]:,.0f}',
                            xy=(n-1, pat["target"]), fontsize=7, color=color,
                            xytext=(5, 0), textcoords='offset points')

        elif pat["pattern"] in ("Bull Flag", "Bear Flag", "Bull Pennant", "Bear Pennant"):
            is_bull = "Bull" in pat["pattern"]
            color = '#00e676' if is_bull else '#ff1744'

            # Draw pole
            ax.plot([pat["pole_start"], pat["pole_end"]],
                    [float(vals[pat["pole_start"]]), float(vals[pat["pole_end"]])],
                    color=color, linewidth=2, alpha=0.6)
            ax.annotate(f'Pole ({pat["pole_pct"]:+.1f}%)',
                        xy=((pat["pole_start"]+pat["pole_end"])//2,
                            (float(vals[pat["pole_start"]])+float(vals[pat["pole_end"]]))/2),
                        fontsize=6, color=color, ha='center',
                        xytext=(0, 10), textcoords='offset points')

            # Draw flag/pennant trendlines
            for idx, val in zip(pat["peaks_idx"], pat["peaks_val"]):
                ax.plot(idx, val, marker='v', color='#ff1744', markersize=6, zorder=5)
            for idx, val in zip(pat["troughs_idx"], pat["troughs_val"]):
                ax.plot(idx, val, marker='^', color='#00e676', markersize=6, zorder=5)

            x_range = np.arange(pat["peaks_idx"][0], n)
            resist_y = np.polyval(pat["resist_line"], x_range)
            support_y = np.polyval(pat["support_line"], x_range)
            ax.plot(x_range, resist_y, color='#ff1744', linewidth=1.2, linestyle='--', alpha=0.7)
            ax.plot(x_range, support_y, color='#00e676', linewidth=1.2, linestyle='--', alpha=0.7)

            # Label
            mid_idx = (pat["peaks_idx"][0] + pat["peaks_idx"][-1]) // 2
            mid_val = (max(pat["peaks_val"]) + min(pat["troughs_val"])) / 2
            ax.annotate(f'{pat["emoji"]} {pat["pattern"]}',
                        xy=(mid_idx, mid_val),
                        fontsize=8, fontweight='bold', color=color,
                        ha='center', bbox=dict(boxstyle='round,pad=0.3',
                        facecolor='#1c1b19', edgecolor=color, alpha=0.85))

            if pat["target"]:
                ax.axhline(y=pat["target"], color=color, linestyle=':', linewidth=1, alpha=0.5)
                ax.annotate(f'Target Rp {pat["target"]:,.0f}',
                            xy=(n-1, pat["target"]), fontsize=7, color=color,
                            xytext=(5, 0), textcoords='offset points')

        elif "Triangle" in pat["pattern"] or "Wedge" in pat["pattern"] or "Channel" in pat["pattern"]:
            color = '#00e676' if pat["type"] == "bullish" else \
                    '#ff1744' if pat["type"] == "bearish" else '#ffc107'

            # Plot peak dan trough points
            for idx, val in zip(pat["peaks_idx"], pat["peaks_val"]):
                ax.plot(idx, val, marker='v', color='#ff1744', markersize=7, zorder=5)
            for idx, val in zip(pat["troughs_idx"], pat["troughs_val"]):
                ax.plot(idx, val, marker='^', color='#00e676', markersize=7, zorder=5)

            # Draw trendlines
            x_range = np.arange(min(pat["troughs_idx"][0], pat["peaks_idx"][0]), n)
            resist_y = np.polyval(pat["resist_line"], x_range)
            support_y = np.polyval(pat["support_line"], x_range)
            ax.plot(x_range, resist_y, color='#ff1744', linewidth=1.5,
                    linestyle='--', alpha=0.8)
            ax.plot(x_range, support_y, color='#00e676', linewidth=1.5,
                    linestyle='--', alpha=0.8)

            # Label
            mid_idx = (pat["peaks_idx"][0] + pat["peaks_idx"][-1]) // 2
            mid_val = (max(pat["peaks_val"]) + min(pat["troughs_val"])) / 2
            ax.annotate(f'{pat["emoji"]} {pat["pattern"]}',
                        xy=(mid_idx, mid_val),
                        fontsize=8, fontweight='bold', color=color,
                        ha='center', bbox=dict(boxstyle='round,pad=0.3',
                        facecolor='#1c1b19', edgecolor=color, alpha=0.85))

            # Breakout level (for triangle)
            if "breakout_level" in pat:
                ax.axhline(y=pat["breakout_level"], color=color, linestyle=':',
                           linewidth=1, alpha=0.6)
                ax.annotate(f'Breakout Rp {pat["breakout_level"]:,.0f}',
                            xy=(n - 1, pat["breakout_level"]),
                            fontsize=7, color=color,
                            xytext=(5, 0), textcoords='offset points')

            if pat.get("target"):
                ax.axhline(y=pat["target"], color=color, linestyle=':',
                           linewidth=1, alpha=0.4)
                ax.annotate(f'Target Rp {pat["target"]:,.0f}',
                            xy=(n - 1, pat["target"]),
                            fontsize=7, color=color,
                            xytext=(5, 10), textcoords='offset points')

    # Kalau tidak ada pattern, tambah note
    if not patterns:
        ax.annotate('Tidak ada chart pattern terdeteksi',
                    xy=(0.5, 0.95), xycoords='axes fraction',
                    fontsize=10, color='#797876', ha='center',
                    bbox=dict(boxstyle='round,pad=0.3',
                    facecolor='#1c1b19', edgecolor='#393836', alpha=0.85))

    fig.savefig(buf, format='png', dpi=130, bbox_inches='tight', facecolor='#171614')
    plt.close(fig)
    buf.seek(0)
    return buf, patterns


_BULLISH_PATTERNS = {
    "Double Bottom", "Inverse Head & Shoulders",
    "Bull Flag", "Bull Pennant",
    "Cup & Handle", "Cup",
    "Rectangle",  # neutral — bisa breakout dua arah, tampilkan tapi tanpa bias
    "Ascending Triangle", "Symmetrical Triangle",
    "Falling Wedge",
    "Rising Channel",
}
_BEARISH_PATTERNS = {
    "Double Top", "Head & Shoulders",
    "Bear Flag", "Bear Pennant",
    "Descending Triangle", "Rising Wedge", "Falling Channel",
}


def _annotate_patterns_on_ax(ax, patterns, n, vals):
    """
    Gambar annotasi chart pattern (bullish/neutral saja) di ax panel harga.
    Dipakai oleh generate_full_chart() — ringkas, tidak penuh marker seperti !pattern.
    """
    if not patterns:
        return

    drawn = 0
    for pat in patterns:
        pname = pat.get("pattern", "")
        ptype = pat.get("type", "")

        # Filter: skip bearish patterns
        if pname in _BEARISH_PATTERNS:
            continue
        if ptype == "bearish" and pname not in _BULLISH_PATTERNS:
            continue

        color = '#00e676'  # semua bullish/neutral = hijau

        try:
            # ── Double Bottom ───────────────────────────────────────────
            if pname == "Double Bottom":
                ax.axhline(y=pat["neckline"], color='#ffc107', linestyle='--',
                           linewidth=0.9, alpha=0.7)
                status = "✓" if pat.get("confirmed") else "forming"
                ax.annotate(f'{pat["emoji"]} Double Bottom ({status})',
                            xy=((pat["p1_idx"] + pat["p2_idx"]) // 2,
                                min(pat["p1_val"], pat["p2_val"]) * 0.985),
                            fontsize=7.5, fontweight='bold', color=color, ha='center',
                            bbox=dict(boxstyle='round,pad=0.25', facecolor='#0d1f0d',
                                      edgecolor=color, alpha=0.85))
                if pat.get("target"):
                    ax.axhline(y=pat["target"], color=color, linestyle=':', linewidth=0.8, alpha=0.5)

            # ── Inverse H&S ─────────────────────────────────────────────
            elif pname == "Inverse Head & Shoulders":
                ax.axhline(y=pat["neckline"], color='#ffc107', linestyle='--',
                           linewidth=0.9, alpha=0.7)
                status = "✓" if pat.get("confirmed") else "forming"
                ax.annotate(f'{pat["emoji"]} Inv H&S ({status})',
                            xy=(pat["head_idx"],
                                pat["head_val"] * 0.984),
                            fontsize=7.5, fontweight='bold', color=color, ha='center',
                            bbox=dict(boxstyle='round,pad=0.25', facecolor='#0d1f0d',
                                      edgecolor=color, alpha=0.85))
                if pat.get("target"):
                    ax.axhline(y=pat["target"], color=color, linestyle=':', linewidth=0.8, alpha=0.5)

            # ── Cup & Handle ─────────────────────────────────────────────
            elif pname in ("Cup & Handle", "Cup"):
                ax.axhline(y=pat["rim"], color='#ffc107', linestyle='--',
                           linewidth=0.9, alpha=0.7)
                status = "✓" if pat.get("confirmed") else "forming"
                mid_idx = (pat["left_rim_idx"] + pat["right_rim_idx"]) // 2
                ax.annotate(f'{pat["emoji"]} {pname} ({status})',
                            xy=(mid_idx, pat["bottom_val"] * 0.985),
                            fontsize=7.5, fontweight='bold', color=color, ha='center',
                            bbox=dict(boxstyle='round,pad=0.25', facecolor='#0d1f0d',
                                      edgecolor=color, alpha=0.85))
                if pat.get("target"):
                    ax.axhline(y=pat["target"], color=color, linestyle=':', linewidth=0.8, alpha=0.5)

            # ── Flag / Pennant (bullish only) ────────────────────────────
            elif pname in ("Bull Flag", "Bull Pennant"):
                # Trendlines konsolidasi
                if pat.get("resist_line") is not None and pat.get("support_line") is not None:
                    x_range = np.arange(pat["peaks_idx"][0], n)
                    ax.plot(x_range, np.polyval(pat["resist_line"], x_range),
                            color='#ff7043', linewidth=1.0, linestyle='--', alpha=0.65)
                    ax.plot(x_range, np.polyval(pat["support_line"], x_range),
                            color=color, linewidth=1.0, linestyle='--', alpha=0.65)
                mid_idx = (pat["peaks_idx"][0] + pat["peaks_idx"][-1]) // 2
                mid_val = (max(pat["peaks_val"]) + min(pat["troughs_val"])) / 2
                ax.annotate(f'{pat["emoji"]} {pname}',
                            xy=(mid_idx, mid_val), fontsize=7.5, fontweight='bold',
                            color=color, ha='center',
                            bbox=dict(boxstyle='round,pad=0.25', facecolor='#0d1f0d',
                                      edgecolor=color, alpha=0.85))
                if pat.get("target"):
                    ax.axhline(y=pat["target"], color=color, linestyle=':', linewidth=0.8, alpha=0.5)

            # ── Rectangle (neutral) ──────────────────────────────────────
            elif pname == "Rectangle":
                ax.axhline(y=pat["resistance"], color='#ff7043', linestyle='--',
                           linewidth=0.9, alpha=0.6)
                ax.axhline(y=pat["support"], color=color, linestyle='--',
                           linewidth=0.9, alpha=0.6)
                mid_idx = (pat["peaks_idx"][0] + pat["peaks_idx"][-1]) // 2
                mid_val = (pat["resistance"] + pat["support"]) / 2
                status = "breakout ✓" if pat.get("confirmed") else f"{pat.get('range_pct', '')}%"
                ax.annotate(f'{pat["emoji"]} Rectangle ({status})',
                            xy=(mid_idx, mid_val), fontsize=7.5, fontweight='bold',
                            color='#ffc107', ha='center',
                            bbox=dict(boxstyle='round,pad=0.25', facecolor='#1a1600',
                                      edgecolor='#ffc107', alpha=0.85))

            # ── Triangle / Wedge / Channel (bullish/neutral) ─────────────
            elif ("Triangle" in pname or "Wedge" in pname or "Channel" in pname):
                if ptype == "bearish":
                    continue
                if pat.get("resist_line") is not None and pat.get("support_line") is not None:
                    x0 = min(pat["troughs_idx"][0], pat["peaks_idx"][0])
                    x_range = np.arange(x0, n)
                    ax.plot(x_range, np.polyval(pat["resist_line"], x_range),
                            color='#ff7043', linewidth=1.0, linestyle='--', alpha=0.65)
                    ax.plot(x_range, np.polyval(pat["support_line"], x_range),
                            color=color, linewidth=1.0, linestyle='--', alpha=0.65)
                mid_idx = (pat["peaks_idx"][0] + pat["peaks_idx"][-1]) // 2
                mid_val = (max(pat["peaks_val"]) + min(pat["troughs_val"])) / 2
                ax.annotate(f'{pat["emoji"]} {pname}',
                            xy=(mid_idx, mid_val), fontsize=7.5, fontweight='bold',
                            color=color, ha='center',
                            bbox=dict(boxstyle='round,pad=0.25', facecolor='#0d1f0d',
                                      edgecolor=color, alpha=0.85))
                if pat.get("breakout_level"):
                    ax.axhline(y=pat["breakout_level"], color=color, linestyle=':',
                               linewidth=0.8, alpha=0.6)
                if pat.get("target"):
                    ax.axhline(y=pat["target"], color=color, linestyle=':', linewidth=0.8, alpha=0.5)

            drawn += 1
        except Exception:
            continue


def generate_full_chart(code, period="6mo"):
    """Chart decision-ready: 3 panel (Price/Volume/RSI) dengan level Entry/SL/TP menonjol."""
    # ── Fetch data — ambil lebih panjang untuk EMA200, lalu slice untuk display ──
    _fetch_map = {"3mo": "1y", "6mo": "2y", "1y": "2y", "ytd": "2y", "3y": "5y", "5y": "5y"}
    fetch_period = _fetch_map.get(period, "2y")
    df_full = get_df(code, period=fetch_period, interval="1d")
    if df_full is None or len(df_full) < 60:
        return None, [], {}

    # Pattern detection tetap pakai period asli
    _, patterns = detect_chart_patterns(code, period)
    if patterns is None:
        patterns = []

    # Slice df display sesuai period yang diminta
    df_display = get_df(code, period=period, interval="1d")
    if df_display is None or len(df_display) < 20:
        return None, [], {}

    # Hitung indikator dari data penuh, lalu slice
    close_full = df_full["Close"].squeeze()
    ema20_full  = close_full.ewm(span=20,  adjust=False).mean()
    ema50_full  = close_full.ewm(span=50,  adjust=False).mean()
    ema100_full = close_full.ewm(span=100, adjust=False).mean()
    ema200_full = close_full.ewm(span=200, adjust=False).mean()
    rsi_full = calc_rsi(close_full)
    st_trend_full, st_sup_full, st_res_full = calc_supertrend(df_full)

    # Slice ke display range
    df = df_display
    display_idx = df.index
    close = df["Close"].squeeze()
    opn = df["Open"].squeeze()
    high = df["High"].squeeze()
    low = df["Low"].squeeze()
    vol = df["Volume"].squeeze()
    n = len(df)
    price = _safe_float(close.iloc[-1])
    prev_close = _safe_float(close.iloc[-2]) if len(close) > 1 else price
    price_chg = round(price - prev_close, 2)
    price_chg_pct = round(price_chg / prev_close * 100, 2) if prev_close else 0
    # Supplement harga terbaru dari get_price()
    _gp = get_price(code)
    if _gp and _gp["price"] and not np.isnan(_gp["price"]):
        _gp_price = _gp["price"]
        if np.isnan(price) or price == 0 or abs(_gp_price - price) > 1:
            price = _gp_price
            prev_close = _gp.get("prev", prev_close)
            price_chg = round(_gp.get("change", price_chg), 2)
            price_chg_pct = round(_gp.get("pct", price_chg_pct), 2)

    ema20  = ema20_full.reindex(display_idx)
    ema50  = ema50_full.reindex(display_idx)
    ema100 = ema100_full.reindex(display_idx)
    ema200 = ema200_full.reindex(display_idx)
    rsi_s = rsi_full.reindex(display_idx)
    rsi_v = round(_safe_float(rsi_s.iloc[-1]), 2)
    st_trend = st_trend_full.reindex(display_idx)

    atr_s = calc_atr(df_full)
    atr_v = _safe_float(atr_s.iloc[-1])
    adx_s, _, pdi_s, ndi_s = calc_adx(df_full)
    adx_v = round(_safe_float(adx_s.iloc[-1]), 2)

    vol_avg = vol.rolling(20).mean()

    # ── Signal data untuk Entry/SL/TP ────────────────────────────────────
    try:
        sig_r = generate_signal(code)
    except Exception as _e:
        import traceback
        print(f"[FULLCHART] generate_signal({code}) error: {_e}")
        traceback.print_exc()
        sig_r = None
    if sig_r is None:
        print(f"[FULLCHART] generate_signal({code}) returned None")
        return None, [], {}

    sig_label = sig_r["signal"]
    sl = sig_r.get("sl", 0)
    tp1 = sig_r.get("tp1", 0)
    tp2 = sig_r.get("tp2", 0)
    rr = sig_r.get("rr", 0)
    confluence = sig_r.get("confluence", 0)
    pct_score = sig_r.get("score", 0)
    vol_ratio = sig_r.get("vol_ratio", 1.0)

    # ── Entry zone — gunakan setup engine entry_zone_lo/hi kalau ada (sama dengan !signal)
    _swing_setup = sig_r.get("swing_setup")
    if _swing_setup and "entry_zone_lo" in _swing_setup and "entry_zone_hi" in _swing_setup:
        entry_lo = _swing_setup["entry_zone_lo"]
        entry_hi = _swing_setup["entry_zone_hi"]
        # Pastikan lo < hi
        if entry_lo > entry_hi:
            entry_lo, entry_hi = entry_hi, entry_lo
        entry = (entry_lo + entry_hi) / 2  # midpoint untuk label
        entry_reason = _swing_setup.get("setup_name", "")
    else:
        # Fallback: sama dengan prioritas best_entry di !signal
        # Prioritas: swing support terdekat (P1) → EMA20 (P2) → best_entry
        _ema20_v = _safe_float(ema20.iloc[-1])
        _supports_chart = sig_r.get("support", [])
        _ns_chart = max([s for s in _supports_chart if s < price], default=None)
        if _ns_chart and (price - _ns_chart) / price <= 0.08:
            entry_lo = round(_ns_chart * 0.995, 0)
            entry_hi = round(_ns_chart * 1.005, 0)
        elif _ema20_v and _ema20_v < price:
            _atr = sig_r.get("atr", price * 0.02)
            entry_lo = round(_ema20_v - 0.1 * _atr, 0)
            entry_hi = round(_ema20_v + 0.3 * _atr, 0)
        else:
            _be = sig_r.get("best_entry", price)
            _atr = sig_r.get("atr", price * 0.02)
            entry_lo = round(_be - 0.2 * _atr, 0)
            entry_hi = round(_be + 0.2 * _atr, 0)
        entry = (entry_lo + entry_hi) / 2
        entry_reason = sig_r.get("best_entry_reason", "")

    # S/R
    resist, support = find_sr_levels(df_full)
    nr = min([r for r in resist if r > price], default=None)
    ns = max([s for s in support if s < price], default=None)

    regime_str = _get_cached_regime()

    # ── Y-axis range — pastikan SL dan TP2 terlihat ─────────────────────
    data_min = _safe_float(low.min())
    data_max = _safe_float(high.max())
    all_levels = [v for v in [price, sl, tp1, tp2] if v and v > 0]
    if nr: all_levels.append(nr)
    if ns: all_levels.append(ns)
    # Entry zone lo/hi juga harus masuk range
    if entry_lo > 0: all_levels.append(entry_lo)
    if entry_hi > 0: all_levels.append(entry_hi)
    y_min = min(data_min, min(all_levels)) * 0.97
    y_max = max(data_max, max(all_levels)) * 1.03

    # ── Matplotlib setup — Discord dark theme ────────────────────────────
    BG       = '#1a1b1e'
    BG_PANEL = '#1e1f23'
    EDGE     = '#2d2e33'
    GRID     = '#2a2b30'
    TEXT     = '#e4e4e7'
    TEXT_DIM = '#8b8d93'
    TEXT_MUT = '#5c5e66'
    GREEN    = '#22c55e'
    GREEN_DM = '#166534'
    RED      = '#ef4444'
    RED_DM   = '#7f1d1d'
    BLUE     = '#3b82f6'
    AMBER    = '#f59e0b'
    PURPLE   = '#a78bfa'
    CYAN     = '#22d3ee'

    plt.rcParams.update({
        'figure.facecolor': BG, 'axes.facecolor': BG_PANEL, 'axes.edgecolor': EDGE,
        'axes.labelcolor': TEXT_DIM, 'xtick.color': TEXT_MUT, 'ytick.color': TEXT_MUT,
        'grid.color': GRID, 'grid.alpha': 0.4, 'text.color': TEXT, 'font.size': 10,
    })

    # MACD & BB data for new panels
    macd_l_full, macd_sg_full, macd_h_full = calc_macd(close_full)
    macd_l_s = macd_l_full.reindex(display_idx)
    macd_sg_s = macd_sg_full.reindex(display_idx)
    macd_h_s = macd_h_full.reindex(display_idx)
    bb_u_full, bb_l_full, _ = calc_bb(close_full)
    bb_u_s = bb_u_full.reindex(display_idx)
    bb_l_s = bb_l_full.reindex(display_idx)

    fig = plt.figure(figsize=(18, 12), dpi=110)
    gs = gridspec.GridSpec(4, 1, height_ratios=[6, 1.2, 1.2, 1.2], hspace=0.06)
    ax_price = fig.add_subplot(gs[0])
    ax_vol   = fig.add_subplot(gs[1], sharex=ax_price)
    ax_macd  = fig.add_subplot(gs[2], sharex=ax_price)
    ax_rsi   = fig.add_subplot(gs[3], sharex=ax_price)

    x = np.arange(n)

    # ── PANEL 1: HARGA ───────────────────────────────────────────────────

    # 1) Supertrend background shading
    st_vals = st_trend.values
    _i = 0
    while _i < n:
        _bull = int(st_vals[_i]) == 1 if not (st_vals[_i] != st_vals[_i]) else True
        _j = _i
        while _j < n and ((int(st_vals[_j]) == 1) == _bull if not (st_vals[_j] != st_vals[_j]) else _bull):
            _j += 1
        color_shade = (*([c/255 for c in (34,197,94)]), 0.05) if _bull else (*([c/255 for c in (239,68,68)]), 0.05)
        ax_price.axvspan(_i - 0.5, _j - 0.5, color=color_shade)
        _i = _j

    # 2) Bollinger Bands — shaded fill
    ax_price.fill_between(x, bb_l_s.values, bb_u_s.values, alpha=0.06, color=CYAN, zorder=1)
    ax_price.plot(x, bb_u_s.values, color=CYAN, linewidth=0.6, alpha=0.3, zorder=2)
    ax_price.plot(x, bb_l_s.values, color=CYAN, linewidth=0.6, alpha=0.3, zorder=2)

    # 3) EMA lines
    _ema_cfg = [
        (ema20,  '#38bdf8', 1.2, 0.8, 'EMA20'),
        (ema50,  '#fbbf24', 1.2, 0.8, 'EMA50'),
        (ema100, PURPLE,    1.0, 0.6, 'EMA100'),
        (ema200, '#fb923c', 2.0, 0.9, 'EMA200'),
    ]
    for _ema_s, _ema_c, _ema_w, _ema_a, _ema_lbl in _ema_cfg:
        _ema_vals = _ema_s.values
        ax_price.plot(x, _ema_vals, color=_ema_c, linewidth=_ema_w, alpha=_ema_a, zorder=2)
        _last_v = _safe_float(_ema_s.iloc[-1])
        if not (_last_v != _last_v):
            ax_price.annotate(_ema_lbl, xy=(n - 1, _last_v),
                              fontsize=7, color=_ema_c, fontweight='bold',
                              xytext=(6, 0), textcoords='offset points', va='center',
                              bbox=dict(boxstyle='round,pad=0.15', facecolor=BG_PANEL, alpha=0.8, edgecolor='none'))

    # 4) Candlestick — hollow bullish, filled bearish
    _cw = 0.55
    for i in range(n):
        o_v = _safe_float(opn.iloc[i])
        c_v = _safe_float(close.iloc[i])
        h_v = _safe_float(high.iloc[i])
        l_v = _safe_float(low.iloc[i])
        is_bull = c_v >= o_v
        body_low = min(o_v, c_v)
        body_h = abs(c_v - o_v)
        if body_h < (y_max - y_min) * 0.001:
            body_h = (y_max - y_min) * 0.001
        if is_bull:
            ax_price.plot([i, i], [l_v, body_low], color=GREEN, linewidth=1.0, zorder=3)
            ax_price.plot([i, i], [body_low + body_h, h_v], color=GREEN, linewidth=1.0, zorder=3)
            ax_price.add_patch(plt.Rectangle((i - _cw/2, body_low), _cw, body_h,
                              facecolor=BG_PANEL, edgecolor=GREEN, linewidth=1.0, zorder=4))
        else:
            ax_price.plot([i, i], [l_v, h_v], color=RED, linewidth=1.0, zorder=3)
            ax_price.add_patch(plt.Rectangle((i - _cw/2, body_low), _cw, body_h,
                              facecolor=RED, edgecolor=RED, linewidth=0.5, zorder=4))

    # 5) Current price — glow dot + dashed line
    ax_price.plot(n - 1, price, marker='o', color=BLUE, markersize=6, zorder=7,
                  markeredgecolor='white', markeredgewidth=1.5)
    ax_price.axhline(y=price, color=BLUE, linewidth=0.5, linestyle=':', alpha=0.3, zorder=1)

    # 6) S/R lines
    if nr:
        ax_price.axhline(y=nr, color='#6b7280', linestyle='--', linewidth=1.0, alpha=0.6, zorder=2)
    if ns:
        ax_price.axhline(y=ns, color='#6b7280', linestyle='--', linewidth=1.0, alpha=0.6, zorder=2)

    # 6b) Pivot Points — daily PP, R1, S1
    _pvt = sig_r.get("pivot") or {}
    _dp = _pvt.get("daily") or {}
    if _dp:
        for _pk, _pc, _pl in [("pp", '#60a5fa', 'PP'), ("r1", '#4ade80', 'R1'), ("s1", '#f87171', 'S1')]:
            ax_price.axhline(y=_dp[_pk], color=_pc, linestyle='-.', linewidth=0.7, alpha=0.35, zorder=2)
            ax_price.annotate(_pl, xy=(1, _dp[_pk]), fontsize=6, color=_pc, alpha=0.6,
                              xytext=(-3, 0), textcoords='offset points', ha='right', va='center')

    # 7) Zone shading — entry zone + profit zone + risk zone
    # Entry zone: shaded band antara entry_lo dan entry_hi (biru, lebih gelap)
    ax_price.axhspan(entry_lo, entry_hi, alpha=0.15, color=BLUE, zorder=2)
    # Garis batas atas dan bawah entry zone
    ax_price.axhline(y=entry_lo, color=BLUE, linewidth=0.8, linestyle='--', alpha=0.6, zorder=4)
    ax_price.axhline(y=entry_hi, color=BLUE, linewidth=0.8, linestyle='--', alpha=0.6, zorder=4)
    if tp1 and sl:
        ax_price.axhspan(entry_hi, tp1, alpha=0.04, color=GREEN, zorder=1)
        ax_price.axhspan(sl, entry_lo, alpha=0.04, color=RED, zorder=1)

    # 8) Level lines
    sl_pct = round((price - sl) / price * 100, 1) if sl and price else 0
    tp1_pct = round((tp1 - price) / price * 100, 1) if tp1 and price else 0
    tp2_pct = round((tp2 - price) / price * 100, 1) if tp2 and price else 0

    if sl:
        ax_price.axhline(y=sl, color=RED, linewidth=1.8, alpha=0.9, zorder=5)
    if tp1:
        ax_price.axhline(y=tp1, color=GREEN, linewidth=1.8, alpha=0.9, zorder=5)
    if tp2:
        ax_price.axhline(y=tp2, color=GREEN, linewidth=1.2, linestyle='--', alpha=0.7, zorder=5)

    # 9) Anti-overlap labels — badge style
    _lbl_bbox = dict(boxstyle='round,pad=0.35', alpha=0.9)
    _raw_labels = []
    # Label entry zone: tampilkan midpoint dengan range
    _entry_zone_label = (f'IDEAL Rp {entry_lo:,.0f}  |  MAKS Rp {entry_hi:,.0f}'
                         if entry_lo != entry_hi else f'ENTRY  Rp {entry_lo:,.0f}')
    _raw_labels.append((entry, _entry_zone_label, BLUE, '#1e3a5f', 9))
    if sl:
        _raw_labels.append((sl, f'SL  Rp {sl:,.0f}  (-{sl_pct:.1f}%)', RED, RED_DM, 10))
    if tp1:
        _raw_labels.append((tp1, f'TP1  Rp {tp1:,.0f}  (+{tp1_pct:.1f}%)', GREEN, GREEN_DM, 10))
    if tp2:
        _raw_labels.append((tp2, f'TP2  Rp {tp2:,.0f}  (+{tp2_pct:.1f}%)', GREEN, GREEN_DM, 9))
    if nr:
        _raw_labels.append((nr, f'R  Rp {nr:,.0f}', '#9ca3af', '#374151', 9))
    if ns:
        _raw_labels.append((ns, f'S  Rp {ns:,.0f}', '#9ca3af', '#374151', 9))

    _raw_labels.sort(key=lambda t: t[0])
    _min_gap = (y_max - y_min) * 0.035
    _placed = []
    for _lv, _lt, _lc, _lbg, _lfs in _raw_labels:
        _y = _lv
        for _py in _placed:
            if abs(_y - _py) < _min_gap:
                _y = _py + _min_gap if _lv >= _py else _py - _min_gap
        _placed.append(_y)
        ax_price.annotate(_lt, xy=(n - 1, _lv), xytext=(8, (_y - _lv) / (y_max - y_min) * 600),
                          textcoords='offset points', fontsize=_lfs, fontweight='bold',
                          color=_lc, va='center',
                          bbox={**_lbl_bbox, 'facecolor': _lbg, 'edgecolor': _lc, 'linewidth': 0.8},
                          arrowprops=dict(arrowstyle='-', color=_lc, lw=0.6, alpha=0.4)
                          if abs(_y - _lv) > _min_gap * 0.5 else None)

    # 9) Pengecualian pattern: hanya 1 confirmed pattern pada STRONG signal
    if ("STRONG" in sig_label) and patterns:
        confirmed = [p for p in patterns if p.get("confirmed")]
        if confirmed:
            best_pat = confirmed[0]
            _pat_y = best_pat.get("neckline") or best_pat.get("breakout_level")
            if _pat_y:
                ax_price.axhline(y=_pat_y, color=AMBER, linewidth=1.2,
                                 linestyle='-.', alpha=0.5, zorder=3)
                ax_price.annotate(best_pat["pattern"], xy=(n // 2, _pat_y),
                                  fontsize=9, color=AMBER, ha='center', fontweight='bold',
                                  xytext=(0, 10), textcoords='offset points', alpha=0.8,
                                  bbox=dict(boxstyle='round,pad=0.2', facecolor=BG_PANEL, edgecolor=AMBER, alpha=0.8))

    # 10) R:R visual bar (pojok kiri bawah panel harga)
    if rr > 0:
        _rr_total = 1 + rr
        _risk_w = 1 / _rr_total * 0.15
        _rew_w = rr / _rr_total * 0.15
        _bar_y = 0.04
        _bar_h = 0.025
        ax_price.add_patch(plt.Rectangle((0.02, _bar_y), _risk_w, _bar_h,
                           transform=ax_price.transAxes, facecolor=RED, alpha=0.8, zorder=10))
        ax_price.add_patch(plt.Rectangle((0.02 + _risk_w, _bar_y), _rew_w, _bar_h,
                           transform=ax_price.transAxes, facecolor=GREEN, alpha=0.8, zorder=10))
        ax_price.text(0.02 + _risk_w + _rew_w + 0.01, _bar_y + _bar_h / 2,
                      f'R:R 1:{rr}', transform=ax_price.transAxes,
                      fontsize=9, color=TEXT_DIM, va='center', fontweight='bold')

    ax_price.set_ylim(y_min, y_max)
    ax_price.yaxis.set_major_formatter(plt.FuncFormatter(lambda v, _: f'{v:,.0f}'))
    ax_price.grid(True, axis='y', color=GRID, alpha=0.4, linewidth=0.4)
    ax_price.grid(True, axis='x', color=GRID, alpha=0.15, linewidth=0.3)
    for sp in ax_price.spines.values():
        sp.set_color(EDGE)
    ax_price.spines['top'].set_visible(False)
    ax_price.spines['right'].set_visible(False)
    ax_price.tick_params(labelbottom=False, length=0)

    # Setup name di kanan atas panel harga
    _setup_title = entry_reason if entry_reason else "No Setup Detected"
    ax_price.text(
        0.99, 1.01, _setup_title,
        transform=ax_price.transAxes,
        color=BLUE, fontsize=10, fontweight='bold',
        ha='right', va='bottom')

    # ── PANEL 2: VOLUME ──────────────────────────────────────────────────
    vol_vals = vol.values
    vol_avg_vals = vol_avg.values
    for i in range(n):
        o_v = _safe_float(opn.iloc[i])
        c_v = _safe_float(close.iloc[i])
        is_bull = c_v >= o_v
        vc = GREEN if is_bull else RED
        v_val = float(vol_vals[i]) if not (vol_vals[i] != vol_vals[i]) else 0
        is_spike = v_val > 2 * float(vol_avg_vals[i]) if not (vol_avg_vals[i] != vol_avg_vals[i]) else False
        _alpha = 0.85 if is_spike else 0.5
        ax_vol.bar(i, v_val, width=0.6, color=vc, alpha=_alpha, zorder=3, edgecolor='none')
        if is_spike:
            ax_vol.bar(i, v_val, width=0.6, color='none', edgecolor=AMBER,
                       linewidth=1.5, alpha=0.8, zorder=4)

    ax_vol.plot(x, vol_avg_vals, color=AMBER, linewidth=1, alpha=0.7, zorder=5)
    ax_vol.annotate('MA20', xy=(n - 1, _safe_float(vol_avg.iloc[-1])),
                    fontsize=7, color=AMBER, xytext=(5, 0), textcoords='offset points', va='center')

    _vol_max = float(np.nanmax(vol_vals)) if len(vol_vals) > 0 else 1
    if _vol_max >= 1e9:
        ax_vol.yaxis.set_major_formatter(plt.FuncFormatter(lambda v, _: f'{v/1e9:.1f}B'))
    else:
        ax_vol.yaxis.set_major_formatter(plt.FuncFormatter(lambda v, _: f'{v/1e6:.0f}M'))

    ax_vol.grid(True, axis='y', color=GRID, alpha=0.3, linewidth=0.3)
    for sp in ax_vol.spines.values():
        sp.set_color(EDGE)
    ax_vol.spines['top'].set_visible(False)
    ax_vol.spines['right'].set_visible(False)
    ax_vol.tick_params(labelbottom=False, length=0)
    ax_vol.set_ylabel('Vol', fontsize=8, color=TEXT_MUT)

    # ── PANEL 3: MACD ──────���─────────────────────────────────────────────
    _mh_vals = macd_h_s.values
    for i in range(n):
        v = float(_mh_vals[i]) if not (_mh_vals[i] != _mh_vals[i]) else 0
        _mc = GREEN if v >= 0 else RED
        _ma = 0.7 if (i > 0 and abs(v) > abs(float(_mh_vals[i-1]) if not (_mh_vals[i-1] != _mh_vals[i-1]) else 0)) else 0.4
        ax_macd.bar(i, v, width=0.5, color=_mc, alpha=_ma, zorder=3)
    ax_macd.plot(x, macd_l_s.values, color='#38bdf8', linewidth=1.2, alpha=0.9, zorder=4)
    ax_macd.plot(x, macd_sg_s.values, color='#fb923c', linewidth=1.0, alpha=0.8, zorder=4)
    ax_macd.axhline(0, color=TEXT_MUT, linewidth=0.5, alpha=0.4)
    _ml = _safe_float(macd_l_s.iloc[-1])
    ax_macd.annotate(f'{_ml:.0f}', xy=(n-1, _ml), fontsize=7, color='#38bdf8',
                     xytext=(5, 0), textcoords='offset points', va='center', fontweight='bold')
    ax_macd.grid(True, axis='y', color=GRID, alpha=0.3, linewidth=0.3)
    for sp in ax_macd.spines.values():
        sp.set_color(EDGE)
    ax_macd.spines['top'].set_visible(False)
    ax_macd.spines['right'].set_visible(False)
    ax_macd.tick_params(labelbottom=False, length=0)
    ax_macd.set_ylabel('MACD', fontsize=8, color=TEXT_MUT)

    # ── PANEL 3: RSI ─────────────────────────────────────────────────────
    rsi_vals = rsi_s.values
    ax_rsi.axhspan(70, 100, color=RED, alpha=0.04)
    ax_rsi.axhspan(0, 30, color=GREEN, alpha=0.04)
    ax_rsi.fill_between(x, 30, 70, alpha=0.03, color='white')
    ax_rsi.plot(x, rsi_vals, color=PURPLE, linewidth=1.5, zorder=3)
    ax_rsi.axhline(70, color=TEXT_MUT, linewidth=0.6, linestyle='--', alpha=0.5)
    ax_rsi.axhline(30, color=TEXT_MUT, linewidth=0.6, linestyle='--', alpha=0.5)
    ax_rsi.axhline(50, color=TEXT_MUT, linewidth=0.4, linestyle=':', alpha=0.3)

    rsi_color = RED if rsi_v > 70 else GREEN if rsi_v < 30 else TEXT
    ax_rsi.annotate(f'{rsi_v:.0f}', xy=(n - 1, rsi_v),
                    fontsize=10, fontweight='bold', color=rsi_color,
                    xytext=(6, 0), textcoords='offset points', va='center',
                    bbox=dict(boxstyle='round,pad=0.2', facecolor=BG_PANEL, edgecolor=rsi_color, alpha=0.8, linewidth=0.5))
    for _rv, _rl in [(70, '70'), (30, '30')]:
        ax_rsi.annotate(_rl, xy=(0, _rv), fontsize=7, color=TEXT_MUT, va='center',
                        xytext=(-4, 0), textcoords='offset points', ha='right')

    ax_rsi.set_ylim(0, 100)
    ax_rsi.grid(True, axis='y', color=GRID, alpha=0.2, linewidth=0.3)
    for sp in ax_rsi.spines.values():
        sp.set_color(EDGE)
    ax_rsi.spines['top'].set_visible(False)
    ax_rsi.spines['right'].set_visible(False)
    ax_rsi.set_ylabel('RSI', fontsize=8, color=TEXT_MUT)
    ax_rsi.tick_params(length=0)

    # ── X-axis: date labels ──────────────────────────────────────────────
    date_labels = [d.strftime('%d %b') for d in df.index]
    step = max(1, n // 10)
    tick_pos = list(range(0, n, step))
    ax_rsi.set_xticks(tick_pos)
    ax_rsi.set_xticklabels([date_labels[i] for i in tick_pos], fontsize=8, rotation=0)
    ax_rsi.set_xlim(-0.5, n + 8)

    # ── HEADER ───────────────────────────────────────────────────────────
    fig.subplots_adjust(top=0.88, bottom=0.13, left=0.06, right=0.94)

    _sig_color = GREEN if 'BUY' in sig_label else RED if 'SELL' in sig_label else AMBER
    _chg_sign = "+" if price_chg >= 0 else ""
    _chg_color = GREEN if price_chg > 0 else RED if price_chg < 0 else TEXT_DIM

    # Baris 1: Code + Price + Change | Signal
    fig.text(0.06, 0.97, f"{code.upper()}",
             fontsize=26, fontweight='bold', color=TEXT, va='top')
    fig.text(0.06, 0.945, f"Rp {price:,.0f}  ",
             fontsize=18, fontweight='bold', color=TEXT, va='top')
    fig.text(0.22, 0.945,
             f"{_chg_sign}{price_chg:,.0f} ({_chg_sign}{price_chg_pct:.2f}%)",
             fontsize=14, fontweight='bold', color=_chg_color, va='top')
    fig.text(0.50, 0.97, sig_label,
             fontsize=22, fontweight='bold', color=_sig_color, va='top')
    fig.text(0.50, 0.945,
             f"Score {pct_score:.0f}/100  \u00b7  Confluence {confluence}/12  \u00b7  R:R 1:{rr}",
             fontsize=12, color=TEXT_DIM, va='top')
    # Baris 2: Entry/SL/TP
    _entry_diff = f" ({(entry - price) / price * 100:+.1f}%)" if entry != price else ""
    fig.text(0.06, 0.915,
             f"Entry {entry:,.0f}{_entry_diff}  \u2192  TP1 {tp1:,.0f} (+{tp1_pct:.1f}%)  \u2192  TP2 {tp2:,.0f} (+{tp2_pct:.1f}%)  \u2192  SL {sl:,.0f} (-{sl_pct:.1f}%)",
             fontsize=11, color=TEXT_DIM, va='top')
    # Baris 3: Regime + Flow + Date
    _last_date = df.index[-1].strftime('%d %b %Y')
    _mf5 = sig_r.get("mf_5d", 0)
    _mf20 = sig_r.get("mf_20d", 0)
    if _mf5 > 0 and _mf20 > 0:
        _flow_lbl = "Akumulasi"; _flow_clr = GREEN
    elif _mf5 < 0 and _mf20 < 0:
        _flow_lbl = "Distribusi"; _flow_clr = RED
    elif _mf5 > 0 and _mf20 < 0:
        _flow_lbl = "Rev. Inflow"; _flow_clr = AMBER
    elif _mf5 < 0 and _mf20 > 0:
        _flow_lbl = "Rev. Outflow"; _flow_clr = AMBER
    else:
        _flow_lbl = "Netral"; _flow_clr = TEXT_DIM
    _mf5_str = _fmt_rupiah_short(_mf5)
    fig.text(0.06, 0.895,
             f"{regime_str}  \u00b7  ADX {adx_v:.0f}  \u00b7  Vol {vol_ratio}x  \u00b7  {_last_date}",
             fontsize=10, color=TEXT_MUT, va='top')
    fig.text(0.50, 0.895,
             f"Flow 5D: Rp {_mf5_str} ({_flow_lbl})",
             fontsize=10, fontweight='bold', color=_flow_clr, va='top')

    # ── BOTTOM-RIGHT INFO PANEL ─────────────────────────────────────────
    # 3 columns at the bottom: Key Levels | Indicators | Pivot
    _by = 0.10  # top of bottom info area
    _bl = 0.016  # line spacing
    _col1 = 0.55; _col2 = 0.73; _col3 = 0.88

    # Column 1: KEY LEVELS
    _cy = _by
    fig.text(_col1, _cy, "KEY LEVELS", fontsize=8, fontweight='bold', color=TEXT_DIM, va='top')
    _cy -= _bl
    for _txt, _clr in [
        (f"EMA20:  {_safe_float(ema20.iloc[-1]):,.0f}", '#38bdf8'),
        (f"EMA50:  {_safe_float(ema50.iloc[-1]):,.0f}", '#fbbf24'),
        (f"EMA100: {_safe_float(ema100.iloc[-1]):,.0f}", PURPLE),
        (f"EMA200: {_safe_float(ema200.iloc[-1]):,.0f}", '#fb923c'),
    ]:
        fig.text(_col1, _cy, _txt, fontsize=7.5, color=_clr, va='top', family='monospace')
        _cy -= _bl * 0.85

    # Column 2: INDICATORS
    _cy = _by
    fig.text(_col2, _cy, "INDICATORS", fontsize=8, fontweight='bold', color=TEXT_DIM, va='top')
    _cy -= _bl
    for _txt, _clr in [
        (f"RSI:  {rsi_v:.0f}", RED if rsi_v > 70 else GREEN if rsi_v < 30 else TEXT_DIM),
        (f"ADX:  {adx_v:.0f}", GREEN if adx_v > 25 else TEXT_DIM),
        (f"Vol:  {vol_ratio}x", GREEN if vol_ratio > 1.5 else RED if vol_ratio < 0.7 else TEXT_DIM),
        (f"ST:   {'BULL' if sig_r.get('st_bull') else 'BEAR'}",
         GREEN if sig_r.get('st_bull') else RED),
        (f"PSAR: {'BULL' if sig_r.get('psar_bull') else 'BEAR'}",
         GREEN if sig_r.get('psar_bull') else RED),
    ]:
        fig.text(_col2, _cy, _txt, fontsize=7.5, color=_clr, va='top', family='monospace')
        _cy -= _bl * 0.85

    # Column 3: PIVOT (D)
    if _dp:
        _cy = _by
        fig.text(_col3, _cy, "PIVOT (D)", fontsize=8, fontweight='bold', color=TEXT_DIM, va='top')
        _cy -= _bl
        for _pk, _pc in [("r2",'#4ade80'),("r1",'#4ade80'),("pp",'#60a5fa'),("s1",'#f87171'),("s2",'#f87171')]:
            fig.text(_col3, _cy, f"{_pk.upper():4s} {_dp[_pk]:>10,.0f}", fontsize=7.5, color=_pc, va='top', family='monospace')
            _cy -= _bl * 0.85

    # ── Chart Pattern Annotations (bullish/neutral only) ─────────────────
    if patterns:
        _annotate_patterns_on_ax(ax_price, patterns, n, close.values)

    # Footer
    fig.text(0.5, 0.008,
             f"SignalBot IDX  \u00b7  {_last_date}  \u00b7  Data delayed ~15min  \u00b7  Bukan rekomendasi investasi",
             fontsize=8, color=TEXT_MUT, ha='center', va='bottom', alpha=0.6)

    # ── Save ─────────────────────────────────────────────────────────────
    buf = io.BytesIO()
    fig.savefig(buf, format='png', dpi=100, bbox_inches='tight',
                facecolor=BG, edgecolor='none')
    plt.close(fig)
    buf.seek(0)

    # ── Levels dict (backward-compat with command handler) ───────────────
    st_bull = int(st_trend.iloc[-1]) == 1 if not (st_trend.iloc[-1] != st_trend.iloc[-1]) else False
    levels = {
        "entry": entry, "sl": sl, "tp1": tp1, "tp2": tp2, "rr": rr,
        "atr": round(atr_v, 0), "rsi": rsi_v, "st_bull": st_bull,
        "bias": "BUY" if "BUY" in sig_label else "SELL" if "SELL" in sig_label else "WAIT",
        "entry_note": sig_r.get("best_entry_reason", ""),
        "price": round(price, 0), "adx": adx_v,
        "pdi": round(_safe_float(pdi_s.iloc[-1]), 2),
        "ndi": round(_safe_float(ndi_s.iloc[-1]), 2),
        "vwap": 0,  # removed from chart, keep key for compat
        "mtf_weekly": None,  # embed handler checks .get()
    }

    return buf, patterns, levels


def get_vwap_intraday(code):
    """VWAP dari data 5-menit hari ini — referensi harga institusi."""
    try:
        sym = f"{code.upper()}.JK"
        df = yf.download(sym, period="1d", interval="5m", progress=False, auto_adjust=True, multi_level_index=False)
        if df.empty: return None
        df = _flatten_yf(df)
        tp = (df["High"] + df["Low"] + df["Close"]) / 3
        vwap = (tp * df["Volume"]).cumsum() / df["Volume"].cumsum()
        return round(_safe_float(vwap.iloc[-1]), 0)
    except:
        return None

def get_eido_data():
    """Ambil data EIDO (iShares MSCI Indonesia ETF, NYSE) sebagai leading indicator IHSG.
    EIDO close ~04:00 WIB, jadi data terbaru (overnight) bisa jadi early warning
    sentimen asing sebelum IHSG buka. Return dict atau None kalau gagal."""
    try:
        df = yf.download("EIDO", period="6mo", interval="1d", progress=False, auto_adjust=True, multi_level_index=False)
        if df is None or df.empty or len(df) < 30:
            return None
        df = _flatten_yf(df)
        close = df["Close"].squeeze()
        price = _safe_float(close.iloc[-1])
        prev  = _safe_float(close.iloc[-2])
        price_5d  = _safe_float(close.iloc[-6])  if len(close) >= 6  else None
        price_20d = _safe_float(close.iloc[-21]) if len(close) >= 21 else None

        pct_1d  = round((price - prev) / prev * 100, 2) if prev else 0.0
        pct_5d  = round((price - price_5d) / price_5d * 100, 2) if price_5d else None
        pct_20d = round((price - price_20d) / price_20d * 100, 2) if price_20d else None

        ema20  = _safe_float(close.ewm(span=20,  adjust=False).mean().iloc[-1])
        ema50  = _safe_float(close.ewm(span=50,  adjust=False).mean().iloc[-1])
        ema200 = _safe_float(close.ewm(span=200, adjust=False).mean().iloc[-1])

        try:
            adx_s, _, _, _ = calc_adx(df)
            adx_v = round(_safe_float(adx_s.iloc[-1]), 2)
        except Exception:
            adx_v = 0.0

        # Last trading date — yfinance pakai tanggal NYT (New York Time)
        # untuk label bar harian. NYSE close 16:00 NYT = ~04:00 WIB keesokan harinya.
        # Jadi kita tampilkan dua-duanya biar user tidak bingung kenapa tanggalnya "kemarin".
        _idx = df.index[-1] if len(df.index) else None
        if _idx is not None:
            last_date_nyt = _idx.strftime("%d %b %Y")
            # Close NYSE 16:00 NYT ≈ 04:00 WIB keesokan harinya
            wib_close = (_idx + timedelta(days=1)).strftime("%d %b %Y")
        else:
            last_date_nyt = "?"
            wib_close = "?"

        # Trend count (0–3) — berapa EMA yang ditembus ke atas
        trend_count = int(price > ema20) + int(price > ema50) + int(price > ema200)
        if trend_count == 3:
            trend_label = "🟢 Bullish (di atas EMA20/50/200)"
        elif trend_count == 0:
            trend_label = "🔴 Bearish (di bawah semua EMA)"
        elif trend_count == 2:
            trend_label = "🟡 Mild Bullish"
        else:
            trend_label = "🟡 Mixed"

        return {
            "price": round(price, 2),
            "prev": round(prev, 2),
            "pct_1d": pct_1d,
            "pct_5d": pct_5d,
            "pct_20d": pct_20d,
            "ema20": round(ema20, 2),
            "ema50": round(ema50, 2),
            "ema200": round(ema200, 2),
            "above_ema20": price > ema20,
            "above_ema50": price > ema50,
            "above_ema200": price > ema200,
            "adx": adx_v,
            "trend_count": trend_count,
            "trend_label": trend_label,
            "last_date_nyt": last_date_nyt,
            "wib_close_date": wib_close,
        }
    except Exception as e:
        print(f"[EIDO] {e}")
        return None

def _eido_ihsg_flags(ihsg_reg: dict, eido: dict):
    """Return list of warning/flag strings based on EIDO ↔ IHSG comparison.
    Non-override: label regime tetap dari IHSG, flag ini tambahan saja.
    - Overnight flag: |EIDO pct_1d| >= EIDO_OVERNIGHT_THRESHOLD
    - Divergence flag: IHSG bullish tapi EIDO di bawah semua EMA (atau sebaliknya)
    """
    flags = []
    if not eido:
        return flags
    threshold_pct = EIDO_OVERNIGHT_THRESHOLD * 100  # 1.5
    p1 = eido.get("pct_1d") or 0.0
    # 1) Overnight move signifikan
    if p1 <= -threshold_pct:
        flags.append(f"🔻 EIDO overnight **{p1:+.2f}%** — waspadai gap down / tekanan jual asing")
    elif p1 >= threshold_pct:
        flags.append(f"🔺 EIDO overnight **{p1:+.2f}%** — potensi gap up / sentimen asing positif")

    # 2) Divergence vs IHSG regime
    ihsg_bull = ihsg_reg.get("above200") and ihsg_reg.get("above50")
    ihsg_bear = (not ihsg_reg.get("above200")) and (not ihsg_reg.get("above50"))
    eido_bull = eido.get("trend_count", 0) == 3
    eido_bear = eido.get("trend_count", 0) == 0
    if ihsg_bull and eido_bear:
        flags.append("⚠️ **Divergen**: IHSG uptrend tapi EIDO bearish — foreign sentimen melemah, waspadai koreksi")
    elif ihsg_bear and eido_bull:
        flags.append("💡 **Divergen positif**: IHSG masih lemah tapi EIDO sudah bullish — potensi reversal")

    return flags

def get_market_regime():
    """Deteksi kondisi pasar IHSG: Bull / Bear / Sideways / Koreksi."""
    try:
        df = yf.download("^JKSE", period="1y", interval="1d", progress=False, auto_adjust=True, multi_level_index=False)
        if df.empty: return None
        df = _flatten_yf(df)
        close = df["Close"].squeeze()
        price   = _safe_float(close.iloc[-1])
        # Supplement harga terbaru dari get_price() — yf.download sering return
        # close hari sebelumnya. get_price() pakai Ticker.history() yang lebih akurat.
        _gp = get_price("IHSG")
        if _gp and _gp["price"] and not np.isnan(_gp["price"]):
            if np.isnan(price) or price == 0 or abs(_gp["price"] - price) > 1:
                price = _gp["price"]
        ema200  = _safe_float(close.ewm(span=200, adjust=False).mean().iloc[-1])
        ema50   = _safe_float(close.ewm(span=50,  adjust=False).mean().iloc[-1])
        adx_s, _, pdi_s, ndi_s = calc_adx(df)
        adx_v   = _safe_float(adx_s.iloc[-1])
        pdi_v   = _safe_float(pdi_s.iloc[-1])
        ndi_v   = _safe_float(ndi_s.iloc[-1])
        above200 = price > ema200
        above50  = price > ema50
        trending = adx_v > 20
        if above200 and above50 and trending and pdi_v > ndi_v:
            regime = "🟢 BULL MARKET"
            desc   = "Trend naik kuat. Fokus strategi BUY pada pullback ke EMA."
            color  = 0x00c853
        elif not above200 and not above50 and trending and ndi_v > pdi_v:
            regime = "🔴 BEAR MARKET"
            desc   = "Trend turun. Hindari BUY agresif. Prioritaskan cash/hedging."
            color  = 0xf44336
        elif above200 and not above50:
            regime = "🟠 KOREKSI DALAM UPTREND"
            desc   = "Uptrend jangka panjang masih intact, sedang koreksi. Waspadai."
            color  = 0xff9800
        elif not trending:
            regime = "🟡 SIDEWAYS / KONSOLIDASI"
            desc   = "ADX lemah — pasar konsolidasi. Sinyal teknikal rawan false signal."
            color  = 0xffc107
        else:
            regime = "🟡 MIXED"
            desc   = "Kondisi tidak jelas. Kurangi ukuran posisi, tunggu konfirmasi."
            color  = 0xffc107
        result = {
            "regime": regime, "desc": desc, "color": color,
            "ihsg": round(price, 2), "ema200": round(ema200, 2), "ema50": round(ema50, 2),
            "adx": round(adx_v, 2), "pdi": round(pdi_v, 2), "ndi": round(ndi_v, 2),
            "above200": above200, "above50": above50, "trending": trending,
        }
        # EIDO leading indicator (non-blocking — kalau gagal, regime tetap jalan)
        eido = get_eido_data()
        result["eido"] = eido
        result["eido_flags"] = _eido_ihsg_flags(result, eido) if eido else []
        return result
    except Exception as e:
        print(f"[REGIME] {e}"); return None

def calc_confluence_breakdown(r_data: dict, ichi: dict, srsi_k: float, srsi_d: float):
    """Return list of (label, passed) for the 12 confluence checks.
    Used both by calc_confluence (sum) and by signal_embed (checklist display)."""
    return [
        ("RSI < 50 (oversold zone)",      r_data["rsi"] < 50),
        ("MACD Hist > 0 (momentum bull)", r_data["macd_hist"] > 0),
        ("Harga > EMA200 (uptrend mayor)", r_data["price"] > r_data["ema200"]),
        ("Harga > EMA50 (uptrend menengah)", r_data["price"] > r_data["ema50"]),
        ("Supertrend BULL",               bool(r_data["st_bull"])),
        ("PSAR bullish",                  bool(r_data["psar_bull"])),
        ("CMF > 0 (uang masuk)",          r_data["cmf"] > 0),
        ("OBV konfirmasi tren",           bool(r_data["obv_confirm"])),
        ("ADX > 20 (trending)",           r_data["adx"] > 20),
        ("StochRSI K > D (cross bull)",   srsi_k > srsi_d),
        ("Harga di atas Cloud Ichimoku",  (ichi.get("above_cloud") is True) if ichi else False),
        ("Tenkan > Kijun (TK cross)",     (ichi.get("tk_bull") is True)     if ichi else False),
    ]

def calc_confluence(r_data: dict, ichi: dict, srsi_k: float, srsi_d: float) -> int:
    """Hitung jumlah indikator yang sepakat bullish (0–12)."""
    return sum(passed for _, passed in calc_confluence_breakdown(r_data, ichi, srsi_k, srsi_d))

# ── Breakout Alert State (reset harian) ──────────────────────────────────────
_SWING_ALERTED: dict = {}   # {code: {"date": str, "quality": int, "signal": str}}

# ── Persistent Cache — survive restart ────────────────────────────────────────
import json as _json
_CACHE_DIR = Path("data")
_CACHE_FILE = _CACHE_DIR / "cache.json"

def _cache_load():
    """Load persistent cache dari file. Dipanggil saat startup."""
    global _SWING_ALERTED, _REGIME_CACHE
    try:
        if not _CACHE_FILE.exists():
            return
        with open(_CACHE_FILE, "r") as f:
            data = _json.load(f)
        # Restore swing alerted — hanya data hari ini
        today = datetime.now(WIB).strftime("%Y-%m-%d")
        saved_alerted = data.get("swing_alerted", {})
        _SWING_ALERTED.update({
            k: v for k, v in saved_alerted.items()
            if v.get("date") == today
        })
        # Restore regime cache — hanya jika belum expired (30 menit)
        import time
        regime = data.get("regime_cache")
        if regime and (time.time() - regime.get("ts", 0)) < 1800:
            _REGIME_CACHE["regime"] = regime.get("regime")
            _REGIME_CACHE["data"]   = regime.get("data")
            _REGIME_CACHE["ts"]     = regime.get("ts", 0)
        print(f"[CACHE] Loaded: {len(_SWING_ALERTED)} alerted, regime={'yes' if _REGIME_CACHE.get('data') else 'no'}")
    except Exception as e:
        print(f"[CACHE] Load error: {e}")

def _cache_save():
    """Simpan cache ke file. Dipanggil periodik."""
    try:
        _CACHE_DIR.mkdir(parents=True, exist_ok=True)
        data = {
            "swing_alerted": _SWING_ALERTED,
            "regime_cache": {
                "regime": _REGIME_CACHE.get("regime"),
                "data":   _REGIME_CACHE.get("data"),
                "ts":     _REGIME_CACHE.get("ts", 0),
            },
            "saved_at": datetime.now(WIB).strftime("%Y-%m-%d %H:%M:%S WIB"),
        }
        with open(_CACHE_FILE, "w") as f:
            _json.dump(data, f, indent=2, default=str)
    except Exception as e:
        print(f"[CACHE] Save error: {e}")

def detect_breakout(code):
    """
    Deteksi breakout resistance atau breakdown support.
    Mengembalikan dict jika ada sinyal, None jika tidak.
    Tiga status:
      - "breakout"  : harga baru saja menembus resistance (close hari ini vs kemarin)
      - "breakdown" : harga baru saja tembus support ke bawah
      - "near_up"   : dalam 2% dari resistance (potensi breakout)
      - "near_down" : dalam 2% dari support (potensi breakdown)
    """
    df = get_df(code, "3mo", "1d")
    if df is None or len(df) < 30: return None

    close   = df["Close"].squeeze()
    vol     = df["Volume"].squeeze()
    price   = _safe_float(close.iloc[-1])
    prev    = _safe_float(close.iloc[-2])
    vol_avg = _safe_float(vol.iloc[-20:].mean()) if len(vol) >= 20 else _safe_float(vol.mean())
    vol_now = _safe_float(vol.iloc[-1])
    vol_ratio = round(vol_now / vol_avg, 2) if vol_avg else 1
    vol_ok  = vol_ratio >= 1.5

    adx_s, atr_s, pdi_s, ndi_s = calc_adx(df)
    adx_v = round(_safe_float(adx_s.iloc[-1]), 2)
    atr_v = round(_safe_float(atr_s.iloc[-1]), 0)
    resist, support = find_sr_levels(df)

    # ── Breakout Resistance ───────────────────────────────────────────────
    for lvl in resist:
        if lvl <= price * 0.98: continue          # sudah jauh di bawah, skip
        if prev < lvl and price >= lvl * 1.002:   # close hari ini tembus
            tp1 = round(price + 2 * atr_v, 0)
            sl  = round(lvl * 0.985, 0)           # SL di bawah level yang ditembus
            return {
                "code": code.upper(), "price": price, "prev": prev,
                "status": "breakout", "direction": "up",
                "type": "🚀 BREAKOUT RESISTANCE",
                "level": round(lvl, 0),
                "vol_ratio": vol_ratio, "vol_ok": vol_ok,
                "adx": adx_v, "atr": atr_v,
                "tp1": tp1, "sl": sl,
                "rr": round((tp1 - price) / (price - sl), 2) if (price - sl) > 0 else 0,
            }

    # ── Breakdown Support ─────────────────────────────────────────────────
    for lvl in support:
        if lvl >= price * 1.02: continue
        if prev > lvl and price <= lvl * 0.998:
            sl  = round(lvl * 1.015, 0)           # SL di atas level yang ditembus
            tp1 = round(price - 2 * atr_v, 0)
            return {
                "code": code.upper(), "price": price, "prev": prev,
                "status": "breakdown", "direction": "down",
                "type": "📉 BREAKDOWN SUPPORT",
                "level": round(lvl, 0),
                "vol_ratio": vol_ratio, "vol_ok": vol_ok,
                "adx": adx_v, "atr": atr_v,
                "tp1": tp1, "sl": sl,
                "rr": round((price - tp1) / (sl - price), 2) if (sl - price) > 0 else 0,
            }

    # ── Near Breakout (dalam 2% dari resistance) ──────────────────────────
    near_r = [r for r in resist if r > price and r <= price * 1.02]
    if near_r:
        lvl = min(near_r)
        pct = round((lvl - price) / price * 100, 2)
        return {
            "code": code.upper(), "price": price, "prev": prev,
            "status": "near_up", "direction": "up",
            "type": f"👀 MENDEKATI RESISTANCE",
            "level": round(lvl, 0), "pct_to_level": pct,
            "vol_ratio": vol_ratio, "vol_ok": vol_ok,
            "adx": adx_v, "atr": atr_v,
            "tp1": None, "sl": None, "rr": 0,
        }

    # ── Near Breakdown (dalam 2% dari support) ────────────────────────────
    near_s = [s for s in support if s < price and s >= price * 0.98]
    if near_s:
        lvl = max(near_s)
        pct = round((price - lvl) / price * 100, 2)
        return {
            "code": code.upper(), "price": price, "prev": prev,
            "status": "near_down", "direction": "down",
            "type": f"⚠️ MENDEKATI SUPPORT",
            "level": round(lvl, 0), "pct_to_level": pct,
            "vol_ratio": vol_ratio, "vol_ok": vol_ok,
            "adx": adx_v, "atr": atr_v,
            "tp1": None, "sl": None, "rr": 0,
        }

    return None


# ── Swing Screener ────────────────────────────────────────────────────────────
def analyze_swing(code):
    """
    Analisis swing trading 1 minggu–1 bulan.
    Return dict jika saham lolos filter, None jika tidak.
    Kriteria:
      - RSI 35–65 (masih ada ruang gerak)
      - MACD histogram positif atau baru golden cross
      - Harga di atas EMA 20
      - Volume di atas rata-rata 20 hari
      - Supertrend bullish
      - Dekat support (risk kecil) — opsional, menambah skor
    """
    df = get_df(code, "6mo", "1d")
    if df is None or len(df) < 60:
        return None

    close = df["Close"].squeeze()
    vol   = df["Volume"].squeeze()
    price = _safe_float(close.iloc[-1])

    # ── Indikator ────────────────────────────────────────────────────────
    rsi_s = calc_rsi(close)
    rsi_v = round(_safe_float(rsi_s.iloc[-1]), 2)

    macd_l, macd_sg, macd_h = calc_macd(close)
    macd_val  = _safe_float(macd_l.iloc[-1])
    macd_sig  = _safe_float(macd_sg.iloc[-1])
    macd_hist = _safe_float(macd_h.iloc[-1])
    macd_prev = _safe_float(macd_h.iloc[-2]) if len(macd_h) > 1 else 0
    golden_cross = macd_prev <= 0 and macd_hist > 0  # baru golden cross

    ema20  = _safe_float(close.ewm(span=20, adjust=False).mean().iloc[-1])
    ema50  = _safe_float(close.ewm(span=50, adjust=False).mean().iloc[-1])
    ema200 = _safe_float(close.ewm(span=200, adjust=False).mean().iloc[-1])

    vol_avg = _safe_float(vol.iloc[-20:].mean()) if len(vol) >= 20 else _safe_float(vol.mean())
    vol_now = _safe_float(vol.iloc[-1])
    vol_ratio = round(vol_now / vol_avg, 2) if vol_avg else 1.0

    st_trend, st_sup, st_res = calc_supertrend(df)
    st_bull = int(st_trend.iloc[-1]) == 1
    st_line = round(_safe_float(st_sup.iloc[-1]) if st_bull else _safe_float(st_res.iloc[-1]), 0)

    adx_s, atr_s, pdi_s, ndi_s = calc_adx(df)
    adx_v = round(_safe_float(adx_s.iloc[-1]), 2)
    atr_v = round(_safe_float(atr_s.iloc[-1]), 2)

    obv = calc_obv(df)
    obv_confirm = _safe_float(obv.iloc[-1]) > _safe_float(obv.ewm(span=20, adjust=False).mean().iloc[-1])

    cmf_v = round(_safe_float(calc_cmf(df).iloc[-1]), 4)

    resist, support = find_sr_levels(df)
    nr = min([r for r in resist if r > price], default=None)  # nearest resistance
    ns = max([s for s in support if s < price], default=None)  # nearest support

    bb_u, bb_l, bb_m = calc_bb(close)
    bb_upper = _safe_float(bb_u.iloc[-1])
    bb_lower = _safe_float(bb_l.iloc[-1])
    bb_width = round((bb_upper - bb_lower) / _safe_float(bb_m.iloc[-1]) * 100, 2) if _safe_float(bb_m.iloc[-1]) > 0 else 0

    candles = detect_candle_pattern(df)

    # ── Scoring swing (0–10) ─────────────────────────────────────────────
    score = 0
    reasons = []

    # RSI zona ideal swing (35–65)
    if 35 <= rsi_v <= 65:
        score += 1
        reasons.append(f"RSI {rsi_v} (zona swing)")
    else:
        return None  # di luar range, skip

    # MACD bullish
    if golden_cross:
        score += 2
        reasons.append("MACD golden cross ✨")
    elif macd_hist > 0 and macd_val > macd_sig:
        score += 1.5
        reasons.append("MACD bullish")
    elif macd_hist > 0:
        score += 1
        reasons.append("MACD hist positif")
    else:
        return None  # MACD bearish, skip

    # Harga di atas EMA 20
    if price > ema20:
        score += 1
        reasons.append(f"Di atas EMA20 ({ema20:,.0f})")
    else:
        return None  # di bawah EMA20, skip

    # Harga di atas EMA 50 (bonus)
    if price > ema50:
        score += 0.5
        reasons.append(f"Di atas EMA50")

    # Harga di atas EMA 200 (bonus)
    if price > ema200:
        score += 0.5
        reasons.append("Uptrend (>EMA200)")

    # Volume konfirmasi
    if vol_ratio >= 1.5:
        score += 1.5
        reasons.append(f"Volume spike {vol_ratio}x 🔥")
    elif vol_ratio >= 1.0:
        score += 0.5
        reasons.append(f"Volume OK ({vol_ratio}x)")
    else:
        score -= 0.5  # volume lemah

    # Supertrend bullish
    if st_bull:
        score += 1
        reasons.append("Supertrend bullish")
    else:
        return None  # Supertrend bearish, skip

    # ADX — trend kuat
    if adx_v >= 25:
        score += 0.5
        reasons.append(f"ADX {adx_v} (trend kuat)")

    # OBV konfirmasi
    if obv_confirm:
        score += 0.5
        reasons.append("OBV akumulasi")

    # CMF positif
    if cmf_v > 0.05:
        score += 0.5
        reasons.append(f"CMF {cmf_v:+.3f} (uang masuk)")

    # Dekat support (risk kecil)
    if ns and (price - ns) / price < 0.03:
        score += 0.5
        reasons.append(f"Dekat support Rp {ns:,.0f}")

    # Candle pattern bullish
    bullish_candles = [c for c in candles if c in ["Hammer","Engulfing Bullish","Morning Star","Dragonfly Doji"]]
    if bullish_candles:
        score += 0.5
        reasons.append(f"Pola: {', '.join(bullish_candles)}")

    # Bollinger squeeze (potensi breakout)
    if bb_width < 10:
        score += 0.5
        reasons.append("BB Squeeze (siap breakout)")

    # Minimum score untuk lolos
    if score < 5:
        return None

    # ── Entry, SL, TP ────────────────────────────────────────────────────
    sl = ns if ns and (price - ns) / price < 0.05 else round(price - 1.5 * atr_v, 0)
    sl = round(sl, 0)
    risk = price - sl
    tp1 = round(price + 2.0 * atr_v, 0)
    tp2 = nr if nr and nr > tp1 else round(price + 3.0 * atr_v, 0)
    tp2 = round(tp2, 0)
    rr = round((tp1 - price) / risk, 2) if risk > 0 else 0

    # ── Rating ────────────────────────────────────────────────────────────
    if score >= 8:
        rating = "⭐⭐⭐ STRONG"
    elif score >= 6.5:
        rating = "⭐⭐ GOOD"
    else:
        rating = "⭐ OK"

    return {
        "code": code.upper(), "price": price, "score": round(score, 1),
        "rating": rating, "reasons": reasons,
        "rsi": rsi_v, "macd_hist": round(macd_hist, 2), "golden_cross": golden_cross,
        "ema20": round(ema20, 0), "ema50": round(ema50, 0), "ema200": round(ema200, 0),
        "vol_ratio": vol_ratio, "adx": adx_v, "atr": round(atr_v, 0),
        "st_bull": st_bull, "st_line": st_line,
        "cmf": cmf_v, "obv_confirm": obv_confirm,
        "support": ns, "resist": nr,
        "sl": sl, "tp1": tp1, "tp2": tp2, "rr": rr,
        "candles": candles, "bb_width": bb_width,
    }


def breakout_embed(b, is_alert=False):
    """Embed untuk satu event breakout/near-breakout."""
    status = b["status"]
    color  = (0x00e676 if status == "breakout" else
              0xff1744 if status == "breakdown" else
              0xffa726 if status == "near_up"   else 0xef9a9a)
    now_str = datetime.now(WIB).strftime("%d %b %Y %H:%M WIB")
    prefix  = "🔔 **ALERT** — " if is_alert else ""

    pct_move = round((b["price"] - b["prev"]) / b["prev"] * 100, 2)
    e = discord.Embed(
        title=f"{prefix}{b['type']} — {b['code']}",
        description=(
            f"**Level:** Rp {b['level']:,.0f}\n"
            f"**Harga:** Rp {b['price']:,.0f}  "
            f"({'▲' if pct_move>=0 else '▼'} {abs(pct_move):.2f}% dari kemarin)"),
        color=color, timestamp=datetime.now())

    vol_str = f"{'✅' if b['vol_ok'] else '⚠️'} **{b['vol_ratio']}x** rata-rata 20 hari"
    adx_str = f"{'🟢 Kuat' if b['adx']>25 else '🟡 Sedang' if b['adx']>18 else '🔴 Lemah'} ({b['adx']})"

    e.add_field(name="📊 Konfirmasi", value=(
        f"• Volume: {vol_str}\n"
        f"• ADX: {adx_str}\n"
        f"• ATR(14): Rp {b['atr']:,.0f}"), inline=True)

    if status in ("breakout", "breakdown") and b.get("tp1") and b.get("sl"):
        e.add_field(name="🎯 Level Trading", value=(
            f"• TP1 (2×ATR): **Rp {b['tp1']:,.0f}**\n"
            f"• Stop Loss:   **Rp {b['sl']:,.0f}**\n"
            f"• Risk:Reward: **1:{b['rr']}**"), inline=True)
    elif b.get("pct_to_level"):
        direction = "resistance" if status == "near_up" else "support"
        e.add_field(name="📐 Jarak ke Level",
            value=f"**{b['pct_to_level']:.2f}%** dari {direction} Rp {b['level']:,.0f}",
            inline=True)

    # Panduan
    guides = {
        "breakout":  "✅ Volume konfirmasi breakout. Bisa entry dengan SL di bawah level lama.",
        "breakdown": "⚠️ Volume konfirmasi breakdown. Hindari BUY, waspadai penurunan lanjutan.",
        "near_up":   "👀 Harga mendekati resistance. Pantau volume, siap entry jika tembus.",
        "near_down": "⚠️ Harga mendekati support. Siap pantau apakah mantul atau jebol.",
    }
    if not b["vol_ok"] and status in ("breakout","breakdown"):
        guide = "⚠️ Volume LEMAH — breakout belum terkonfirmasi. Tunggu volume naik."
    else:
        guide = guides.get(status, "")
    e.add_field(name="💡 Panduan", value=guide, inline=False)
    e.set_footer(text=f"SignalBot IDX v2.0.6 • {now_str} • ⚠️ Bukan rekomendasi investasi")
    return e


def swing_embed(r):
    """Embed detail untuk satu saham hasil swing screener."""
    now_str = datetime.now(WIB).strftime("%d %b %Y %H:%M WIB")
    color = 0x00e676 if r["score"] >= 8 else 0x66bb6a if r["score"] >= 6.5 else 0xffc107
    e = discord.Embed(
        title=f"🔄 Swing Setup — {r['code']}",
        description=(
            f"**{r['rating']}** | Skor {r['score']}/10\n"
            f"Harga: **Rp {r['price']:,.0f}**"
        ),
        color=color, timestamp=datetime.now())

    # Alasan lolos filter
    e.add_field(name="✅ Alasan Swing",
        value="\n".join([f"• {rsn}" for rsn in r["reasons"]]),
        inline=False)

    # Indikator ringkas
    ema_status = []
    if r["price"] > r["ema20"]:  ema_status.append("EMA20 ✅")
    if r["price"] > r["ema50"]:  ema_status.append("EMA50 ✅")
    if r["price"] > r["ema200"]: ema_status.append("EMA200 ✅")
    _obv_lbl = "Akumulasi ✅ (uang masuk)" if r['obv_confirm'] else "Distribusi ⚠️ (uang keluar)"
    e.add_field(name="📊 Indikator", value=(
        f"• RSI: **{r['rsi']}**\n"
        f"• MACD Hist: **{r['macd_hist']:+.2f}** {'✨ Golden Cross' if r['golden_cross'] else ''}\n"
        f"• ADX: **{r['adx']}** {'🔥' if r['adx'] >= 25 else ''}\n"
        f"• Volume: **{r['vol_ratio']}x** avg\n"
        f"• Supertrend: **{'Bullish ✅' if r['st_bull'] else 'Bearish ❌'}** (Rp {r['st_line']:,.0f})\n"
        f"• CMF: **{r['cmf']:+.4f}** | OBV: **{_obv_lbl}**\n"
        f"• EMA: {' | '.join(ema_status)}"
    ), inline=False)

    # Entry plan
    risk_pct = round((r["price"] - r["sl"]) / r["price"] * 100, 1)
    tp1_pct = round((r["tp1"] - r["price"]) / r["price"] * 100, 1)
    tp2_pct = round((r["tp2"] - r["price"]) / r["price"] * 100, 1)
    e.add_field(name="🎯 Swing Plan", value=(
        f"• Entry: **Rp {r['price']:,.0f}**\n"
        f"• Stop Loss: **Rp {r['sl']:,.0f}** (-{risk_pct}%)\n"
        f"• Target 1: **Rp {r['tp1']:,.0f}** (+{tp1_pct}%)\n"
        f"• Target 2: **Rp {r['tp2']:,.0f}** (+{tp2_pct}%)\n"
        f"• R:R Ratio: **1:{r['rr']}**\n"
        f"• ATR: **Rp {r['atr']:,.0f}** (volatilitas harian)"
    ), inline=False)

    # S/R
    sr_lines = []
    if r["support"]:  sr_lines.append(f"Support: **Rp {r['support']:,.0f}**")
    if r["resist"]:   sr_lines.append(f"Resistance: **Rp {r['resist']:,.0f}**")
    if sr_lines:
        e.add_field(name="📐 Support & Resistance", value=" | ".join(sr_lines), inline=False)

    e.add_field(name="⏱ Timeframe", value="Swing **1 minggu – 1 bulan** (daily)", inline=False)
    e.set_footer(text=f"SignalBot IDX v2.0.6 • {now_str} • ⚠️ Bukan rekomendasi investasi • {random.choice(TIPS)}")
    return e


def swing_scan_embed(results, label):
    """Embed ringkasan hasil scan swing untuk banyak saham."""
    now_str = datetime.now(WIB).strftime("%d %b %Y %H:%M WIB")
    results = sorted(results, key=lambda x: x["score"], reverse=True)
    e = discord.Embed(
        title=f"🔄 Swing Screener — {label}",
        description=(
            f"{now_str} | **{len(results)}** saham lolos filter swing\n"
            f"Timeframe: 1 minggu – 1 bulan (daily)"
        ),
        color=0x66bb6a, timestamp=datetime.now())

    if results:
        lines = []
        for r in results[:15]:
            stars = "⭐⭐⭐" if r["score"] >= 8 else "⭐⭐" if r["score"] >= 6.5 else "⭐"
            rr_str = f"R:R 1:{r['rr']}" if r['rr'] > 0 else ""
            lines.append(
                f"`{r['code']}` Rp {r['price']:,.0f} | "
                f"Skor **{r['score']}** {stars} | "
                f"RSI {r['rsi']} | Vol {r['vol_ratio']}x | {rr_str}"
            )
        e.add_field(name="🟢 Swing Candidates", value="\n".join(lines), inline=False)

        # Top pick detail
        top = results[0]
        e.add_field(name=f"🏆 Top Pick: {top['code']}", value=(
            f"• Entry: Rp {top['price']:,.0f} → SL: Rp {top['sl']:,.0f} → TP: Rp {top['tp1']:,.0f}\n"
            f"• R:R **1:{top['rr']}** | {' | '.join(top['reasons'][:3])}"
        ), inline=False)
    else:
        e.add_field(name="", value="Tidak ada saham yang lolos filter swing saat ini.", inline=False)

    e.set_footer(text=f"⚠️ Bukan rekomendasi investasi • {random.choice(TIPS)}")
    return e


# ═══════════════════════════════════════════════════════════════════════════════
# SMART SL/TP — S/R-aware Stop Loss & Take Profit
# ═══════════════════════════════════════════════════════════════════════════════
def calc_smart_sltp(price, atr_v, support, resist):
    """Hitung SL/TP berdasarkan level S/R terdekat, fallback ke ATR."""
    # ── Stop Loss ────────────────────────────────────────────────────────
    sl_atr = round(price - 1.5 * atr_v, 0)
    sl = sl_atr
    sl_method = "ATR 1.5x"

    supports_below = sorted([s for s in support if s < price], reverse=True)
    if supports_below:
        ns = supports_below[0]
        if (price - ns) <= 2 * atr_v:
            sl_sr = round(ns * (1 - 0.008), 0)  # 0.8% di bawah support
            if sl_sr < price:                     # sanity: SL harus di bawah harga
                sl = sl_sr
                sl_method = f"Below Support Rp {ns:,.0f}"

    # ── Take Profit 1 — resistance terdekat (jarak ≤ 4×ATR) ─────────────
    tp1_atr = round(price + 2.0 * atr_v, 0)
    tp1 = tp1_atr
    tp1_method = "ATR 2x"

    resists_above = sorted([r for r in resist if r > price])
    if resists_above:
        nr = resists_above[0]
        if (nr - price) <= 4 * atr_v:
            tp1_sr = round(nr * (1 - 0.005), 0)  # 0.5% di bawah resistance
            if tp1_sr > price:                     # sanity: TP harus di atas harga
                tp1 = tp1_sr
                tp1_method = f"Below Resist Rp {nr:,.0f}"

    # ── Take Profit 2 — resistance kedua, fallback ATR 3x ───────────────
    tp2_atr = round(price + 3.0 * atr_v, 0)
    tp2 = tp2_atr

    if len(resists_above) >= 2:
        r2 = resists_above[1]
        tp2_sr = round(r2 * (1 - 0.005), 0)
        if tp2_sr > tp1:
            tp2 = tp2_sr

    # ── Risk : Reward ────────────────────────────────────────────────────
    rr = round((tp1 - price) / (price - sl), 2) if (price - sl) > 0 else 0

    return {"sl": sl, "tp1": tp1, "tp2": tp2, "rr": rr, "sl_method": sl_method}


# ═══════════════════════════════════════════════════════════════════════════════
# ADAPTIVE WEIGHTS — bobot berubah sesuai regime IHSG
# ═══════════════════════════════════════════════════════════════════════════════
_REGIME_CACHE = {"regime": None, "data": None, "ts": 0}

def _get_cached_regime():
    """Return regime string dari cache (30 menit), atau panggil get_market_regime()."""
    import time
    now = time.time()
    if _REGIME_CACHE["data"] is not None and (now - _REGIME_CACHE["ts"]) < 1800:
        return _REGIME_CACHE["regime"]
    result = get_market_regime()
    regime_str = result["regime"] if result else ""
    _REGIME_CACHE["regime"] = regime_str
    _REGIME_CACHE["data"] = result
    _REGIME_CACHE["ts"] = now
    _cache_save()
    return regime_str

def _get_cached_regime_data():
    """Return full dict dari get_market_regime() (cached 30 menit)."""
    _get_cached_regime()  # pastikan cache terisi
    return _REGIME_CACHE["data"]

_DEFAULT_WEIGHTS = {
    "rsi":0.12,"macd":0.12,"bb":0.08,"ema":0.16,"volume":0.12,
    "mfi":0.06,"cmf":0.06,"supertrend":0.09,"psar":0.04,"stoch":0.04,
    "adx_filter":0.05,"srsi":0.03,"ichi":0.03,
}

def get_adaptive_weights(regime: str) -> dict:
    """Return weights yang disesuaikan dengan market regime IHSG."""
    w = _DEFAULT_WEIGHTS.copy()
    r = regime.upper()
    if "BULL" in r:
        # Trend-following lebih diandalkan saat bull
        w["ema"]        = 0.20  # naik dari 0.16
        w["supertrend"] = 0.11  # naik dari 0.09
        w["rsi"]        = 0.08  # turun dari 0.12
        w["bb"]         = 0.06  # turun dari 0.08
        w["stoch"]      = 0.03  # turun dari 0.04
        w["macd"]       = 0.14  # naik dari 0.12
        w["volume"]     = 0.10  # turun dari 0.12
        w["psar"]       = 0.05  # naik dari 0.04
    elif "SIDEWAYS" in r or "KONSOLIDASI" in r:
        # Mean-reversion lebih diandalkan saat sideways
        w["rsi"]        = 0.16  # naik dari 0.12
        w["stoch"]      = 0.08  # naik dari 0.04
        w["bb"]         = 0.12  # naik dari 0.08
        w["srsi"]       = 0.05  # naik dari 0.03
        w["ema"]        = 0.08  # turun dari 0.16
        w["supertrend"] = 0.05  # turun dari 0.09
        w["macd"]       = 0.10  # turun dari 0.12
        w["psar"]       = 0.03  # turun dari 0.04
        w["volume"]     = 0.10  # turun dari 0.12
    elif "BEAR" in r:
        # Trend-following ketat, semua bobot trend naik
        w["ema"]        = 0.20  # naik dari 0.16
        w["supertrend"] = 0.12  # naik dari 0.09
        w["macd"]       = 0.14  # naik dari 0.12
        w["psar"]       = 0.06  # naik dari 0.04
        w["rsi"]        = 0.08  # turun dari 0.12
        w["bb"]         = 0.05  # turun dari 0.08
        w["stoch"]      = 0.03  # turun dari 0.04
        w["volume"]     = 0.09  # turun dari 0.12
        w["mfi"]        = 0.04  # turun dari 0.06
        w["srsi"]       = 0.02  # turun dari 0.03
    # KOREKSI / MIXED → gunakan default
    return w


# ═══════════════════════════════════════════════════════════════════════════════
# SIGNAL JOURNAL — SQLite storage + Discord channel view
# ═══════════════════════════════════════════════════════════════════════════════
def _journal_init_db():
    """Inisialisasi database jika belum ada. Idempotent."""
    conn = sqlite3.connect(JOURNAL_DB_PATH)
    c = conn.cursor()
    c.execute("""
        CREATE TABLE IF NOT EXISTS signals (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            timestamp TEXT NOT NULL,
            code TEXT NOT NULL,
            signal TEXT NOT NULL,
            raw_score REAL,
            pct_score REAL,
            confluence INTEGER,
            regime TEXT,
            entry_price REAL,
            sl REAL,
            tp1 REAL,
            tp2 REAL,
            tp3 REAL,
            rr REAL,
            atr REAL,
            rsi REAL,
            adx REAL,
            vol_ratio REAL,
            discord_message_id TEXT,
            outcome TEXT,
            outcome_price REAL,
            outcome_date TEXT,
            pnl_pct REAL,
            days_to_outcome INTEGER,
            created_at TEXT DEFAULT CURRENT_TIMESTAMP
        )
    """)
    c.execute("CREATE INDEX IF NOT EXISTS idx_code ON signals(code)")
    c.execute("CREATE INDEX IF NOT EXISTS idx_outcome ON signals(outcome)")
    c.execute("CREATE INDEX IF NOT EXISTS idx_timestamp ON signals(timestamp)")
    # ── Setup Memory table — simpan swing setup untuk re-entry alert ──
    c.execute("""
        CREATE TABLE IF NOT EXISTS setup_memory (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            code TEXT NOT NULL,
            setup_type TEXT NOT NULL,
            setup_name TEXT NOT NULL,
            quality INTEGER,
            signal TEXT,
            price_at_detect REAL,
            entry_zone_lo REAL,
            entry_zone_hi REAL,
            sl REAL,
            tp1 REAL,
            tp2 REAL,
            rr REAL,
            detected_date TEXT NOT NULL,
            expires_date TEXT NOT NULL,
            alerted_reentry INTEGER DEFAULT 0,
            status TEXT DEFAULT 'active',
            created_at TEXT DEFAULT CURRENT_TIMESTAMP
        )
    """)
    c.execute("CREATE INDEX IF NOT EXISTS idx_sm_code ON setup_memory(code)")
    c.execute("CREATE INDEX IF NOT EXISTS idx_sm_status ON setup_memory(status)")
    conn.commit()
    conn.close()

# ═══════════════════════════════════════════════════════════════════════════════
# SETUP MEMORY — simpan swing setup, alert saat harga kembali ke entry zone
# ═══════════════════════════════════════════════════════════════════════════════
SETUP_MEMORY_EXPIRY_DAYS = 10  # setup expired setelah 10 hari

def setup_memory_save(r):
    """Simpan swing setup yang terdeteksi ke database.
    Dipanggil dari generate_signal() via breakout_alert_loop / !signal.
    Skip jika setup yang sama sudah ada dan belum expired."""
    sw = r.get("swing_setup")
    if not sw:
        return None
    code = r.get("code", "").upper()
    if not code:
        return None

    now = datetime.now(WIB)
    detected = now.strftime("%Y-%m-%d")
    expires = (now + timedelta(days=SETUP_MEMORY_EXPIRY_DAYS)).strftime("%Y-%m-%d")

    conn = sqlite3.connect(JOURNAL_DB_PATH)
    c = conn.cursor()

    # Skip jika setup yang sama untuk saham yang sama masih aktif
    c.execute("""
        SELECT id FROM setup_memory
        WHERE code = ? AND setup_type = ? AND status = 'active'
        AND expires_date >= ?
    """, (code, sw.get("setup_type", ""), detected))
    if c.fetchone():
        conn.close()
        return None

    # Ambil SL/TP dari swing_build atau fallback dari r
    sb = r.get("swing_build") or {}
    sltp = sb.get("sltp", {})

    c.execute("""
        INSERT INTO setup_memory
        (code, setup_type, setup_name, quality, signal, price_at_detect,
         entry_zone_lo, entry_zone_hi, sl, tp1, tp2, rr,
         detected_date, expires_date)
        VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
    """, (
        code,
        sw.get("setup_type", ""),
        sw.get("setup_name", ""),
        sw.get("quality", 0),
        r.get("signal", ""),
        r.get("price", 0),
        sw.get("entry_zone_lo", r.get("best_entry", 0)),
        sw.get("entry_zone_hi", r.get("best_entry_hi", 0)),
        sltp.get("sl", r.get("sl", 0)),
        sltp.get("tp1", r.get("tp1", 0)),
        sltp.get("tp2", r.get("tp2", 0)),
        sltp.get("rr", r.get("rr", 0)),
        detected,
        expires,
    ))
    row_id = c.lastrowid
    conn.commit()
    conn.close()
    return row_id

def setup_memory_check_reentry():
    """Cek semua setup aktif: apakah harga saat ini sudah masuk entry zone?
    Return list of dict untuk alert."""
    now_str = datetime.now(WIB).strftime("%Y-%m-%d")
    conn = sqlite3.connect(JOURNAL_DB_PATH)
    conn.row_factory = sqlite3.Row
    c = conn.cursor()

    # Ambil setup aktif yang belum expired dan belum pernah alert re-entry
    c.execute("""
        SELECT * FROM setup_memory
        WHERE status = 'active'
        AND alerted_reentry = 0
        AND expires_date >= ?
        AND detected_date < ?
    """, (now_str, now_str))
    # detected_date < now: hanya alert untuk setup SEBELUM hari ini
    # (bukan setup yang baru terdeteksi hari ini)

    rows = c.fetchall()
    conn.close()

    if not rows:
        return []

    results = []
    for row in rows:
        code = row["code"]
        p = get_price(code)
        if not p or not p["price"]:
            continue
        price = p["price"]
        lo = row["entry_zone_lo"]
        hi = row["entry_zone_hi"]

        # Harga masuk entry zone? (antara lo dan hi, atau within 1% di bawah lo)
        margin = lo * 0.01  # 1% toleransi di bawah entry zone
        if (lo - margin) <= price <= hi:
            # Validasi setup asli masih valid
            setup_type = row["setup_type"]
            setup_valid = True
            invalid_reason = ""
            try:
                df = get_df(code, "6mo", "1d")
                if df is not None and len(df) >= 30:
                    close = df["Close"].squeeze()
                    ema20  = _safe_float(close.ewm(span=20, adjust=False).mean().iloc[-1])
                    ema50  = _safe_float(close.ewm(span=50, adjust=False).mean().iloc[-1])
                    ema200 = _safe_float(close.ewm(span=200, adjust=False).mean().iloc[-1])
                    st_t, _, _ = calc_supertrend(df)
                    st_bull = int(st_t.iloc[-1]) == 1

                    # Cek apakah kondisi dasar masih terjaga:
                    # 1. EMA stack belum collapse total (minimal masih di atas EMA50)
                    if price < ema50 * 0.97:  # 3% di bawah EMA50
                        setup_valid = False
                        invalid_reason = f"Harga jauh di bawah EMA50 ({ema50:,.0f})"
                    # 2. Supertrend belum flip ke bear (kecuali setup yg memang reversal)
                    if not st_bull and "Reversal" not in setup_type and "Recovery" not in setup_type:
                        setup_valid = False
                        invalid_reason = "Supertrend sudah flip ke BEAR"
                    # 3. Harga sudah break SL — setup invalidated
                    sl_price = row["sl"] or 0
                    if sl_price > 0 and price < sl_price:
                        setup_valid = False
                        invalid_reason = f"Harga sudah di bawah SL ({sl_price:,.0f})"
            except Exception:
                pass  # kalau validasi gagal, anggap masih valid

            if not setup_valid:
                # Auto-close setup yang sudah invalid
                try:
                    conn2 = sqlite3.connect(JOURNAL_DB_PATH)
                    c2 = conn2.cursor()
                    c2.execute("UPDATE setup_memory SET status = 'invalidated' WHERE id = ?",
                               (row["id"],))
                    conn2.commit()
                    conn2.close()
                except Exception:
                    pass
                continue

            results.append({
                "id": row["id"],
                "code": code,
                "price": price,
                "setup_type": setup_type,
                "setup_name": row["setup_name"],
                "quality": row["quality"],
                "signal": row["signal"],
                "price_at_detect": row["price_at_detect"],
                "entry_zone_lo": lo,
                "entry_zone_hi": hi,
                "sl": row["sl"],
                "tp1": row["tp1"],
                "tp2": row["tp2"],
                "rr": row["rr"],
                "detected_date": row["detected_date"],
                "expires_date": row["expires_date"],
                "days_ago": (datetime.now(WIB) - datetime.strptime(row["detected_date"], "%Y-%m-%d").replace(tzinfo=WIB)).days,
                "setup_still_valid": True,
            })
    return results

def setup_memory_mark_alerted(row_id):
    """Tandai setup sudah di-alert re-entry."""
    conn = sqlite3.connect(JOURNAL_DB_PATH)
    c = conn.cursor()
    c.execute("UPDATE setup_memory SET alerted_reentry = 1 WHERE id = ?", (row_id,))
    conn.commit()
    conn.close()

def setup_memory_expire_old():
    """Expire setup yang sudah lewat tanggal."""
    now_str = datetime.now(WIB).strftime("%Y-%m-%d")
    conn = sqlite3.connect(JOURNAL_DB_PATH)
    c = conn.cursor()
    c.execute("UPDATE setup_memory SET status = 'expired' WHERE expires_date < ? AND status = 'active'",
              (now_str,))
    conn.commit()
    conn.close()

def setup_memory_get_active(code=None):
    """Ambil semua setup aktif (opsional filter per kode)."""
    now_str = datetime.now(WIB).strftime("%Y-%m-%d")
    conn = sqlite3.connect(JOURNAL_DB_PATH)
    conn.row_factory = sqlite3.Row
    c = conn.cursor()
    if code:
        c.execute("""
            SELECT * FROM setup_memory
            WHERE code = ? AND status = 'active' AND expires_date >= ?
            ORDER BY detected_date DESC
        """, (code.upper(), now_str))
    else:
        c.execute("""
            SELECT * FROM setup_memory
            WHERE status = 'active' AND expires_date >= ?
            ORDER BY quality DESC, detected_date DESC
        """, (now_str,))
    rows = c.fetchall()
    conn.close()
    return rows

def setup_memory_close(code, reason="manual"):
    """Close setup manual (cut loss, TP hit, dll). Return jumlah yang di-close."""
    code = code.upper()
    now_str = datetime.now(WIB).strftime("%Y-%m-%d")
    conn = sqlite3.connect(JOURNAL_DB_PATH)
    c = conn.cursor()
    c.execute("""
        UPDATE setup_memory
        SET status = 'closed', alerted_reentry = 1
        WHERE code = ? AND status = 'active'
    """, (code,))
    count = c.rowcount
    conn.commit()
    conn.close()
    return count

def setup_memory_get_history(limit=20):
    """Ambil history setup (aktif + closed + expired) untuk evaluasi."""
    conn = sqlite3.connect(JOURNAL_DB_PATH)
    conn.row_factory = sqlite3.Row
    c = conn.cursor()
    c.execute("""
        SELECT sm.*,
            (SELECT price FROM (
                SELECT entry_price as price FROM signals
                WHERE code = sm.code
                ORDER BY timestamp DESC LIMIT 1
            )) as latest_signal_price
        FROM setup_memory sm
        ORDER BY detected_date DESC
        LIMIT ?
    """, (limit,))
    rows = c.fetchall()
    conn.close()
    return rows

def setup_memory_evaluate():
    """Evaluasi semua setup: apakah TP atau SL tercapai?
    Cek harga tertinggi & terendah sejak setup terdeteksi."""
    conn = sqlite3.connect(JOURNAL_DB_PATH)
    conn.row_factory = sqlite3.Row
    c = conn.cursor()
    c.execute("SELECT * FROM setup_memory WHERE status IN ('active', 'expired')")
    rows = c.fetchall()
    conn.close()

    results = []
    for row in rows:
        code = row["code"]
        try:
            df = get_df(code, "1mo", "1d")
            if df is None or df.empty:
                continue
            # Filter hanya data setelah detected_date
            detected = pd.Timestamp(row["detected_date"]).tz_localize(None)
            mask = df.index >= detected
            if mask.sum() == 0:
                continue
            subset = df[mask]
            high_since = float(subset["High"].squeeze().max())
            low_since  = float(subset["Low"].squeeze().min())
            current    = float(subset["Close"].squeeze().iloc[-1])

            tp1 = row["tp1"] or 0
            sl  = row["sl"]  or 0
            entry_lo = row["entry_zone_lo"] or 0

            tp_hit = tp1 > 0 and high_since >= tp1
            sl_hit = sl > 0 and low_since <= sl

            if tp_hit and sl_hit:
                # Keduanya kena — asumsi SL dulu jika low sebelum high
                outcome = "SL HIT (lalu recover)"
            elif tp_hit:
                outcome = "TP1 HIT"
            elif sl_hit:
                outcome = "SL HIT"
            else:
                pnl = round((current - entry_lo) / entry_lo * 100, 1) if entry_lo > 0 else 0
                outcome = f"Open ({pnl:+.1f}%)"

            results.append({
                "code": code,
                "setup_name": row["setup_name"],
                "quality": row["quality"],
                "detected_date": row["detected_date"],
                "status": row["status"],
                "entry_lo": entry_lo,
                "tp1": tp1,
                "sl": sl,
                "high_since": round(high_since, 0),
                "low_since": round(low_since, 0),
                "current": round(current, 0),
                "tp_hit": tp_hit,
                "sl_hit": sl_hit,
                "outcome": outcome,
            })
        except Exception:
            continue
    return results

def journal_insert_signal(r):
    """Insert sinyal ke SQLite, return row id. Hanya BUY (IDX long-only, no short)."""
    sig = r.get("signal", "")
    if "BUY" not in sig:
        return None
    if r.get("vetoed"):
        return None
    if r.get("quality_ok") is False:
        return None

    conn = sqlite3.connect(JOURNAL_DB_PATH)
    c = conn.cursor()
    c.execute("""
        INSERT INTO signals
        (timestamp, code, signal, raw_score, pct_score, confluence,
         regime, entry_price, sl, tp1, tp2, tp3, rr, atr, rsi, adx,
         vol_ratio)
        VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
    """, (
        datetime.now(WIB).isoformat(),
        r["code"], r["signal"], r.get("raw_score"), r.get("score"),
        r.get("confluence"), _get_cached_regime(),
        r.get("best_entry", r["price"]),  # entry_zone_lo (ideal limit entry)
        r.get("sl"), r.get("tp1"), r.get("tp2"), r.get("tp3"),
        r.get("rr"), r.get("atr"), r.get("rsi"), r.get("adx"),
        r.get("vol_ratio")
    ))
    row_id = c.lastrowid
    conn.commit()
    conn.close()
    return row_id

async def log_signal_to_journal(r, client):
    """Insert ke SQLite + post ke Discord journal channel."""
    row_id = journal_insert_signal(r)
    if row_id is None:
        return

    if JOURNAL_CHANNEL_ID == 0:
        return

    ch = client.get_channel(JOURNAL_CHANNEL_ID)
    if ch is None:
        print(f"[JOURNAL] Channel {JOURNAL_CHANNEL_ID} not found")
        return

    _je_lo = r.get("best_entry", r["price"])
    _je_hi = r.get("best_entry_hi", _je_lo)
    if _je_lo != _je_hi:
        _entry_str = f"Rp {_je_lo:,.0f} (ideal) | maks Rp {_je_hi:,.0f}"
    else:
        _entry_str = f"Rp {_je_lo:,.0f}"
    e = discord.Embed(
        title=f"\U0001f4dd #{row_id} \u00b7 {r['code']} \u00b7 {r['signal']}",
        description=(
            f"Entry Ideal: {_entry_str} \u00b7 "
            f"SL: Rp {r.get('sl', 0):,.0f} \u00b7 "
            f"TP1: Rp {r.get('tp1', 0):,.0f} \u00b7 "
            f"TP2: Rp {r.get('tp2', 0):,.0f}\n"
            f"R:R 1:{r.get('rr', 0)} \u00b7 "
            f"Score: {r.get('score', 0)}% \u00b7 "
            f"Confluence: {r.get('confluence', 0)}/12\n"
            f"Regime: {_get_cached_regime()}\n"
            f"\u23f3 Outcome: pending"
        ),
        color=0x95a5a6,
        timestamp=datetime.now(),
    )
    e.set_footer(text=f"Signal #{row_id} \u00b7 Journal")

    try:
        msg = await ch.send(embed=e)
        conn = sqlite3.connect(JOURNAL_DB_PATH)
        c = conn.cursor()
        c.execute("UPDATE signals SET discord_message_id = ? WHERE id = ?",
                  (str(msg.id), row_id))
        conn.commit()
        conn.close()
    except Exception as ex:
        print(f"[JOURNAL] Failed to post: {ex}")

def journal_evaluate_outcome(signal_row, df_post):
    """Evaluasi outcome dari row sinyal + df harga setelah entry.
    Return dict {outcome, outcome_price, outcome_date, pnl_pct, days_to_outcome}
    atau None jika masih pending."""
    sig = signal_row["signal"]
    entry = signal_row["entry_price"]
    sl = signal_row["sl"]
    tp1 = signal_row["tp1"]
    tp2 = signal_row["tp2"]
    tp3 = signal_row["tp3"]
    sig_date = datetime.fromisoformat(signal_row["timestamp"]).date()

    if entry is None or entry == 0:
        return None

    days_elapsed = (df_post.index[-1].date() - sig_date).days if len(df_post) > 0 else 0

    is_buy = "BUY" in sig
    high_col = df_post["High"].squeeze() if "High" in df_post.columns else df_post["Close"].squeeze()
    low_col = df_post["Low"].squeeze() if "Low" in df_post.columns else df_post["Close"].squeeze()
    close_col = df_post["Close"].squeeze()

    outcome = None
    outcome_price = None
    outcome_date = None

    for i in range(len(df_post)):
        day_high = _safe_float(high_col.iloc[i])
        day_low = _safe_float(low_col.iloc[i])
        day_date = df_post.index[i].strftime("%Y-%m-%d")
        days_since = (df_post.index[i].date() - sig_date).days

        if is_buy:
            # Cek SL dulu (konservatif)
            if sl and day_low <= sl:
                outcome = "sl_hit"
                outcome_price = sl
                outcome_date = day_date
                days_elapsed = days_since
                break
            # Cek TP
            if tp3 and day_high >= tp3:
                outcome = "tp3_hit"
                outcome_price = tp3
                outcome_date = day_date
                days_elapsed = days_since
                break
            if tp2 and day_high >= tp2:
                outcome = "tp2_hit"
                outcome_price = tp2
                outcome_date = day_date
                days_elapsed = days_since
                break
            if tp1 and day_high >= tp1:
                outcome = "tp1_hit"
                outcome_price = tp1
                outcome_date = day_date
                days_elapsed = days_since
                break
        else:  # SELL
            if sl and day_high >= sl:
                outcome = "sl_hit"
                outcome_price = sl
                outcome_date = day_date
                days_elapsed = days_since
                break
            if tp3 and day_low <= tp3:
                outcome = "tp3_hit"
                outcome_price = tp3
                outcome_date = day_date
                days_elapsed = days_since
                break
            if tp2 and day_low <= tp2:
                outcome = "tp2_hit"
                outcome_price = tp2
                outcome_date = day_date
                days_elapsed = days_since
                break
            if tp1 and day_low <= tp1:
                outcome = "tp1_hit"
                outcome_price = tp1
                outcome_date = day_date
                days_elapsed = days_since
                break

    # Expired setelah 10 hari tanpa outcome
    if outcome is None and days_elapsed > 10:
        outcome = "expired"
        outcome_price = _safe_float(close_col.iloc[-1])
        outcome_date = df_post.index[-1].strftime("%Y-%m-%d")

    if outcome is None:
        return None

    if is_buy:
        pnl_pct = round((outcome_price - entry) / entry * 100, 2)
    else:
        pnl_pct = round((entry - outcome_price) / entry * 100, 2)

    return {
        "outcome": outcome,
        "outcome_price": outcome_price,
        "outcome_date": outcome_date,
        "pnl_pct": pnl_pct,
        "days_to_outcome": days_elapsed,
    }

def _build_outcome_embed(row, result):
    """Build embed dengan outcome result untuk edit message journal."""
    outcome = result["outcome"]
    emoji = {"tp1_hit": "\u2705", "tp2_hit": "\u2705\u2705", "tp3_hit": "\U0001f3af",
             "sl_hit": "\u274c", "expired": "\u231b"}.get(outcome, "\u2753")
    color = {"tp3_hit": 0x00c853, "tp2_hit": 0x00c853,
             "tp1_hit": 0x8bc34a, "sl_hit": 0xf44336,
             "expired": 0x95a5a6}.get(outcome, 0x95a5a6)

    pnl = result["pnl_pct"]
    pnl_str = f"{'+' if pnl >= 0 else ''}{pnl:.2f}%"

    e = discord.Embed(
        title=f"\U0001f4dd #{row['id']} \u00b7 {row['code']} \u00b7 {row['signal']} \u00b7 {emoji}",
        description=(
            f"Entry: Rp {row['entry_price']:,.0f} \u2192 "
            f"Exit: Rp {result['outcome_price']:,.0f} ({pnl_str})\n"
            f"SL: Rp {row['sl']:,.0f} \u00b7 TP1: Rp {row['tp1']:,.0f}\n"
            f"Outcome: **{outcome}** setelah {result['days_to_outcome']} hari\n"
            f"Score: {row['pct_score']}% \u00b7 Confluence: {row['confluence']}/12\n"
            f"Regime: {row['regime']}"
        ),
        color=color,
        timestamp=datetime.now(),
    )
    e.set_footer(text=f"Signal #{row['id']} \u00b7 Evaluated")
    return e

async def evaluate_pending_signals(client):
    """Evaluasi semua sinyal pending, update DB + Discord."""
    conn = sqlite3.connect(JOURNAL_DB_PATH)
    conn.row_factory = sqlite3.Row
    c = conn.cursor()
    c.execute("SELECT * FROM signals WHERE outcome IS NULL")
    pending = c.fetchall()

    updated_count = 0
    for row in pending:
        try:
            df = get_df(row["code"], period="1mo", interval="1d")
            if df is None or len(df) < 2:
                continue
            sig_date = datetime.fromisoformat(row["timestamp"]).date()
            df_post = df[df.index.date > sig_date]
            if len(df_post) == 0:
                continue

            result = journal_evaluate_outcome(dict(row), df_post)
            if result is None:
                continue

            c2 = conn.cursor()
            c2.execute("""
                UPDATE signals
                SET outcome = ?, outcome_price = ?, outcome_date = ?,
                    pnl_pct = ?, days_to_outcome = ?
                WHERE id = ?
            """, (result["outcome"], result["outcome_price"],
                  result["outcome_date"], result["pnl_pct"],
                  result["days_to_outcome"], row["id"]))
            conn.commit()
            updated_count += 1

            if row["discord_message_id"] and JOURNAL_CHANNEL_ID != 0:
                ch = client.get_channel(JOURNAL_CHANNEL_ID)
                if ch:
                    try:
                        msg = await ch.fetch_message(int(row["discord_message_id"]))
                        new_embed = _build_outcome_embed(dict(row), result)
                        await msg.edit(embed=new_embed)
                    except Exception as ex:
                        print(f"[JOURNAL] Edit failed for {row['id']}: {ex}")
                    await asyncio.sleep(0.5)
        except Exception as ex:
            print(f"[JOURNAL] Eval error for {row['id']}: {ex}")

    conn.close()
    print(f"[JOURNAL] Evaluated {updated_count}/{len(pending)} signals")


# ═══════════════════════════════════════════════════════════════════════════════
# SIGNAL ENGINE (Weighted Scoring — v1.5)
# ═══════════════════════════════════════════════════════════════════════════════
def _rsi_score_adaptive(rsi_v, regime_str):
    """RSI scoring adaptive berdasar market regime IHSG."""
    r = (regime_str or "").upper()
    if "BULL" in r:
        if rsi_v < 40: return 1.0
        elif rsi_v < 50: return 0.5
        elif rsi_v > 80: return -1.0
        elif rsi_v > 70: return -0.3
        else: return 0
    elif "BEAR" in r:
        if rsi_v < 20: return 0.3
        elif rsi_v < 30: return 0
        elif rsi_v > 60: return -1.0
        elif rsi_v > 50: return -0.5
        else: return -0.2
    else:
        if rsi_v < 30: return 1.0
        elif rsi_v < 45: return 0.5
        elif rsi_v > 70: return -1.0
        elif rsi_v > 55: return -0.5
        else: return 0


# ═══════════════════════════════════════════════════════════════════════════════
# SWING SETUP ENGINE v2.0 — Setup-based technical analysis for IDX swing trading
# ═══════════════════════════════════════════════════════════════════════════════
# Philosophy: identify specific swing setups with statistical edge in IDX market,
# score each by its own checklist, pick the highest-quality one. More actionable
# than generic "sum-of-indicators" scoring.
#
# Supported setups (ordered by typical edge in IDX):
#   BULLISH: Pullback-in-Uptrend, Breakout+Volume, Golden Cross Fresh,
#            Reversal-from-Support, Ichimoku Cloud Breakout,
#            Cup & Handle, Flag/Pennant Continuation
#   BEARISH: Rejection-in-Downtrend, Breakdown+Volume, Reversal-from-Resistance
#
# IDX-specific context: foreign flow proxy, ARA/ARB awareness, sector relative
# strength, recent gap detection, position sizing.
# ═══════════════════════════════════════════════════════════════════════════════

# Default config untuk swing setup (user bisa override lewat command di masa depan)
SWING_DEFAULT_CAPITAL   = 50_000_000   # Rp 50 juta
SWING_DEFAULT_RISK_PCT  = 0.01         # 1% per trade
SWING_MIN_QUALITY       = 60           # quality minimum supaya setup dianggap valid
SWING_STRONG_QUALITY    = 80           # threshold untuk "STRONG BUY/SELL"


# ── IDX-SPECIFIC HELPERS ──────────────────────────────────────────────────────

def _get_sector_for_code(code):
    """Return sector name (lowercase key) untuk kode saham, atau None."""
    code_u = code.upper().replace(".JK", "")
    return next((k for k, v in SEKTOR_MAP.items() if code_u in v), None)


def _calc_relative_strength(code, period_days=20):
    """
    Relative strength stock vs sektornya.
    Return dict dengan stock_return, sector_avg, rs_diff, label.
    """
    sector = _get_sector_for_code(code)
    if sector is None:
        return {"stock_return": 0.0, "sector_avg": 0.0, "rs_diff": 0.0,
                "label": "N/A", "sector": None}

    peer_codes = [c for c in SEKTOR_MAP[sector] if c.upper() != code.upper().replace(".JK", "")]
    if not peer_codes:
        return {"stock_return": 0.0, "sector_avg": 0.0, "rs_diff": 0.0,
                "label": "N/A", "sector": sector}

    def _period_return(c):
        try:
            _df = get_df(c, "3mo", "1d")
            if _df is None or len(_df) < period_days + 1:
                return None
            _cl = _df["Close"].squeeze()
            _p0 = _safe_float(_cl.iloc[-(period_days + 1)])
            _p1 = _safe_float(_cl.iloc[-1])
            if _p0 <= 0:
                return None
            return (_p1 - _p0) / _p0 * 100
        except Exception:
            return None

    stock_ret = _period_return(code)
    if stock_ret is None:
        return {"stock_return": 0.0, "sector_avg": 0.0, "rs_diff": 0.0,
                "label": "N/A", "sector": sector}

    peer_rets = [_period_return(c) for c in peer_codes[:6]]  # cap 6 peers utk speed
    peer_rets = [r for r in peer_rets if r is not None]
    if not peer_rets:
        return {"stock_return": round(stock_ret, 2), "sector_avg": 0.0,
                "rs_diff": 0.0, "label": "N/A", "sector": sector}

    sector_avg = sum(peer_rets) / len(peer_rets)
    rs_diff = stock_ret - sector_avg
    if rs_diff >= 3:
        label = "🟢 LEADER"
    elif rs_diff >= 0:
        label = "🟡 IN-LINE"
    elif rs_diff >= -3:
        label = "🟠 LAGGARD"
    else:
        label = "🔴 WEAK"
    return {
        "stock_return": round(stock_ret, 2),
        "sector_avg": round(sector_avg, 2),
        "rs_diff": round(rs_diff, 2),
        "label": label,
        "sector": sector,
    }


def _detect_ara_arb(df):
    """
    Detect apakah kemarin/hari ini kena ARA (auto-reject atas) atau ARB (auto-reject bawah).
    Aturan IDX (simplified):
      - ARA: +20% (big cap) s/d +35% (low price) — pakai +20% sebagai trigger konservatif
      - ARB: -7% konsisten (atau -20% tergantung aturan)
    Return dict dengan flags + last_pct.
    """
    if df is None or len(df) < 2:
        return {"post_ara": False, "post_arb": False, "yday_pct": 0.0, "note": None}
    close = df["Close"].squeeze()
    p_yday = _safe_float(close.iloc[-2]) if len(close) >= 2 else 0
    p_2day = _safe_float(close.iloc[-3]) if len(close) >= 3 else p_yday
    if p_2day <= 0:
        return {"post_ara": False, "post_arb": False, "yday_pct": 0.0, "note": None}
    yday_pct = (p_yday - p_2day) / p_2day * 100
    post_ara = yday_pct >= 20.0
    post_arb = yday_pct <= -6.5
    note = None
    if post_ara:
        note = f"⚠️ Kemarin ARA (+{yday_pct:.1f}%) — risiko profit-taking/gap-down"
    elif post_arb:
        note = f"⚠️ Kemarin ARB ({yday_pct:.1f}%) — panic selling, tunggu stabilisasi"
    return {"post_ara": post_ara, "post_arb": post_arb,
            "yday_pct": round(yday_pct, 2), "note": note}


def _detect_recent_gap(df, days=20, threshold=0.03):
    """Cek apakah ada gap up/down > threshold dalam N bar terakhir."""
    if df is None or len(df) < days + 1:
        return {"has_gap": False, "gaps": []}
    _open = df["Open"].squeeze() if "Open" in df.columns else None
    close = df["Close"].squeeze()
    if _open is None:
        return {"has_gap": False, "gaps": []}
    gaps = []
    for i in range(max(1, len(df) - days), len(df)):
        prev_close = _safe_float(close.iloc[i - 1])
        curr_open = _safe_float(_open.iloc[i])
        if prev_close <= 0:
            continue
        gap_pct = (curr_open - prev_close) / prev_close
        if abs(gap_pct) >= threshold:
            gaps.append({"bars_ago": len(df) - 1 - i,
                         "pct": round(gap_pct * 100, 1),
                         "direction": "up" if gap_pct > 0 else "down"})
    return {"has_gap": len(gaps) > 0, "gaps": gaps}


def _calc_position_size(capital, risk_pct, entry, sl):
    """
    Hitung position sizing berdasarkan fixed-risk per trade.
    shares = (capital * risk_pct) / (entry - sl)
    Round ke lot 100 lembar (standar IDX).
    """
    if entry <= 0 or sl <= 0 or entry <= sl:
        return {"shares": 0, "lots": 0, "size_value": 0, "size_pct": 0.0,
                "risk_amount": 0, "valid": False}
    risk_amount = capital * risk_pct
    risk_per_share = entry - sl
    shares_raw = risk_amount / risk_per_share
    lots = max(int(shares_raw // 100), 1)
    shares = lots * 100
    size_value = shares * entry
    size_pct = size_value / capital * 100 if capital > 0 else 0
    # Cap size supaya tidak lebih dari 20% capital (diversifikasi)
    valid = size_pct <= 20.0
    return {
        "shares": shares,
        "lots": lots,
        "size_value": round(size_value, 0),
        "size_pct": round(size_pct, 1),
        "risk_amount": round(risk_amount, 0),
        "valid": valid,
    }


# ── TREND PROFILE & TRENDINESS (per-emiten trend-following core) ──────────────

def _classify_trend_profile(df, atr_v, adx_v, ema20, ema50, ema100, ema200, price):
    """
    Klasifikasi STATE trend saham saat ini (per-emiten, bukan generik).
    Output:
      - 💪 STRONG_UPTREND   : trend kuat, riding phase
      - 📈 EARLY_UPTREND    : baru mulai, best RR entry
      - ⚠️ LATE_UPTREND     : overextended, rawan koreksi
      - ↔️ RANGE            : ADX lemah, EMA flat — hindari trend-following
      - 📉 EARLY_DOWNTREND / STRONG_DOWNTREND / LATE_DOWNTREND
    Return dict dengan state, label, details (slope, distance_atr, hh_count, hl_count).
    """
    close = df["Close"].squeeze()
    high = df["High"].squeeze() if "High" in df.columns else close
    low = df["Low"].squeeze() if "Low" in df.columns else close

    # EMA slope (% per bar, last 10 bars)
    ema20_s = close.ewm(span=20, adjust=False).mean()
    if len(ema20_s) >= 10:
        slope_pct = ((_safe_float(ema20_s.iloc[-1]) - _safe_float(ema20_s.iloc[-10])) /
                     _safe_float(ema20_s.iloc[-10]) * 100 / 10)
    else:
        slope_pct = 0.0

    # Distance from EMA200 in ATR units
    dist_atr = (price - ema200) / atr_v if atr_v > 0 else 0

    # Market structure: count HH/HL (bullish) vs LH/LL (bearish) in last 30 bars
    # Use simple pivot detection: local max/min dengan window 3
    hh_count = 0
    hl_count = 0
    lh_count = 0
    ll_count = 0
    n = len(close)
    if n >= 30:
        seg_hi = high.iloc[-30:].values
        seg_lo = low.iloc[-30:].values
        pivots_hi = []
        pivots_lo = []
        for i in range(2, len(seg_hi) - 2):
            if (seg_hi[i] > seg_hi[i-1] and seg_hi[i] > seg_hi[i-2] and
                seg_hi[i] > seg_hi[i+1] and seg_hi[i] > seg_hi[i+2]):
                pivots_hi.append(float(seg_hi[i]))
            if (seg_lo[i] < seg_lo[i-1] and seg_lo[i] < seg_lo[i-2] and
                seg_lo[i] < seg_lo[i+1] and seg_lo[i] < seg_lo[i+2]):
                pivots_lo.append(float(seg_lo[i]))
        # Count HH / LH
        for i in range(1, len(pivots_hi)):
            if pivots_hi[i] > pivots_hi[i-1]:
                hh_count += 1
            else:
                lh_count += 1
        for i in range(1, len(pivots_lo)):
            if pivots_lo[i] > pivots_lo[i-1]:
                hl_count += 1
            else:
                ll_count += 1

    # Hitung berapa bar EMA200 dilewati ke atas (untuk deteksi "fresh trend")
    days_above_200 = 0
    if len(close) >= 60:
        ema200_s = close.ewm(span=200, adjust=False).mean()
        for i in range(1, min(60, len(close))):
            if _safe_float(close.iloc[-i]) > _safe_float(ema200_s.iloc[-i]):
                days_above_200 += 1
            else:
                break

    # EMA alignment checks
    ema_bull_stack = ema20 > ema50 > ema100
    ema_bear_stack = ema20 < ema50 < ema100
    above_200 = price > ema200
    below_200 = price < ema200

    # ── Classification ────────────────────────────────────────────────
    state = "RANGE"
    label = "↔️ RANGE / NO TREND"

    if adx_v < 18 and abs(slope_pct) < 0.15:
        state = "RANGE"
        label = "↔️ RANGE / NO TREND"
    elif ema_bull_stack and above_200 and slope_pct > 0 and adx_v >= 18:
        # Uptrend — classify stage
        if dist_atr > 6.0:
            state = "LATE_UPTREND"
            label = "⚠️ LATE UPTREND"
        elif days_above_200 <= 20 and dist_atr < 3.0:
            state = "EARLY_UPTREND"
            label = "📈 EARLY UPTREND"
        else:
            state = "STRONG_UPTREND"
            label = "💪 STRONG UPTREND"
    elif ema_bear_stack and below_200 and slope_pct < 0 and adx_v >= 18:
        # Downtrend
        abs_dist = abs(dist_atr)
        if abs_dist > 6.0:
            state = "LATE_DOWNTREND"
            label = "⚠️ LATE DOWNTREND"
        elif abs_dist < 3.0:
            state = "EARLY_DOWNTREND"
            label = "📉 EARLY DOWNTREND"
        else:
            state = "STRONG_DOWNTREND"
            label = "📉 STRONG DOWNTREND"
    elif above_200 and slope_pct > 0:
        # Mild bullish bias (but not strong enough)
        state = "WEAK_UPTREND"
        label = "🟡 WEAK UPTREND"
    elif below_200 and slope_pct < 0:
        state = "WEAK_DOWNTREND"
        label = "🟡 WEAK DOWNTREND"

    return {
        "state": state,
        "label": label,
        "slope_pct": round(slope_pct, 3),
        "dist_atr": round(dist_atr, 2),
        "hh_count": hh_count,
        "hl_count": hl_count,
        "lh_count": lh_count,
        "ll_count": ll_count,
        "days_above_200": days_above_200,
        "adx": adx_v,
    }


def _calc_trendiness_score(df, lookback=126):
    """
    Historical trendiness score 0-100 (per-emiten karakter).
    Kombinasi:
      - Kaufman Efficiency Ratio (net move / total path)
      - Avg trend episode duration (berapa bar konsisten satu arah EMA20 vs EMA50)
    Saham "trendy" (BBCA, TLKM) biasanya score > 60.
    Saham choppy/sideways score < 30.
    """
    if df is None or len(df) < 30:
        return {"score": 50, "label": "N/A",
                "efficiency": 0.0, "avg_trend_len": 0, "note": "data kurang"}

    close = df["Close"].squeeze()
    n = min(lookback, len(close))
    seg = close.iloc[-n:]
    if len(seg) < 20:
        return {"score": 50, "label": "N/A",
                "efficiency": 0.0, "avg_trend_len": 0, "note": "data kurang"}

    # Kaufman Efficiency Ratio
    net_move = abs(_safe_float(seg.iloc[-1]) - _safe_float(seg.iloc[0]))
    total_path = float(seg.diff().abs().sum())
    efficiency = net_move / total_path if total_path > 0 else 0

    # Avg trend length via EMA20 vs EMA50 crossover episodes
    ema20_s = seg.ewm(span=20, adjust=False).mean()
    ema50_s = seg.ewm(span=50, adjust=False).mean()
    bull_regime = (ema20_s > ema50_s).astype(int)
    transitions = int(bull_regime.diff().abs().sum())
    num_episodes = transitions + 1
    avg_trend_len = len(seg) / num_episodes if num_episodes > 0 else len(seg)

    # Score: weighted kombinasi
    # efficiency 0.35+ = highly trendy, 0.1 = choppy
    eff_score = min(100, efficiency * 250)   # 0.4 → 100
    # avg_trend_len 30+ bars = trendy, 10 bars = choppy
    dur_score = min(100, avg_trend_len * 3)  # 33 bars → 100
    score = round(eff_score * 0.6 + dur_score * 0.4)

    if score >= 60:
        label = "🟢 TRENDY"
        note = "cocok utk trend-following"
    elif score >= 35:
        label = "🟡 MIXED"
        note = "trend intermitten, reduce size"
    else:
        label = "🔴 CHOPPY"
        note = "sideways dominan, hindari TF"

    return {
        "score": score,
        "label": label,
        "efficiency": round(efficiency, 3),
        "avg_trend_len": int(avg_trend_len),
        "note": note,
    }


def _chandelier_trail(df, atr_v, trend_state, direction="bullish", lookback=22):
    """
    Chandelier Exit trailing stop — state-adaptive multiplier.
    Long:  trail = highest_high[N] - mult * ATR
    Short: trail = lowest_low[N]  + mult * ATR
    Multiplier:
      STRONG_UPTREND  → looser (3.5 / 3.0 / 2.5)
      EARLY_UPTREND   → medium (3.0 / 2.5 / 2.0)
      LATE_UPTREND    → tighter (2.0 / 1.5 / 1.2) — tightening to lock profit
      default         → (2.5 / 2.0 / 1.5)
    Return dict: konservatif, normal, agresif + multipliers used.
    """
    if df is None or "High" not in df.columns or "Low" not in df.columns:
        return None

    mults = {
        "STRONG_UPTREND":    (3.5, 3.0, 2.5),
        "EARLY_UPTREND":     (3.0, 2.5, 2.0),
        "LATE_UPTREND":      (2.0, 1.5, 1.2),
        "WEAK_UPTREND":      (2.5, 2.0, 1.5),
        "STRONG_DOWNTREND":  (3.5, 3.0, 2.5),
        "EARLY_DOWNTREND":   (3.0, 2.5, 2.0),
        "LATE_DOWNTREND":    (2.0, 1.5, 1.2),
        "WEAK_DOWNTREND":    (2.5, 2.0, 1.5),
        "RANGE":             (2.5, 2.0, 1.5),
    }
    mk, mn, ma = mults.get(trend_state, (2.5, 2.0, 1.5))

    if direction == "bullish":
        hh = float(df["High"].squeeze().iloc[-lookback:].max())
        return {
            "konservatif": round(hh - mk * atr_v, 0),
            "normal":      round(hh - mn * atr_v, 0),
            "agresif":     round(hh - ma * atr_v, 0),
            "anchor":      round(hh, 0),
            "mult_k": mk, "mult_n": mn, "mult_a": ma,
            "method": f"Chandelier {lookback}-bar HH",
        }
    else:
        ll = float(df["Low"].squeeze().iloc[-lookback:].min())
        return {
            "konservatif": round(ll + mk * atr_v, 0),
            "normal":      round(ll + mn * atr_v, 0),
            "agresif":     round(ll + ma * atr_v, 0),
            "anchor":      round(ll, 0),
            "mult_k": mk, "mult_n": mn, "mult_a": ma,
            "method": f"Chandelier {lookback}-bar LL",
        }


# ── SETUP-SPECIFIC SL/TP CALCULATOR ────────────────────────────────────────────

def _swing_sltp(setup_type, direction, entry, atr_v, support, resist,
                swing_lo=None, swing_hi=None, pattern_target=None):
    """
    Hitung SL/TP berdasarkan jenis setup (bukan generic).
    Return: dict dengan sl, tp1, tp2, rr, sl_reason, tp1_reason, tp2_reason.
    """
    result = {"sl": entry, "tp1": entry, "tp2": entry, "rr": 0.0,
              "sl_reason": "", "tp1_reason": "", "tp2_reason": ""}

    supports_below = sorted([s for s in support if s < entry], reverse=True)
    resists_above = sorted([r for r in resist if r > entry])

    if direction == "bullish":
        # ── Stop Loss ──────────────────────────────────────────────────────
        if setup_type in ("Pullback-Uptrend", "EMA50-Pullback"):
            # Below swing low OR 1.5 ATR, whichever tighter
            sl_swing = (swing_lo - 0.5 * atr_v) if swing_lo else entry - 1.5 * atr_v
            sl_atr = entry - 1.5 * atr_v
            result["sl"] = round(max(sl_swing, sl_atr), 0)
            result["sl_reason"] = f"Swing low - 0.5 ATR" if sl_swing >= sl_atr else f"Entry - 1.5 ATR"
        elif setup_type == "Breakout-Volume":
            # Below breakout level (use nearest support or 2% below entry)
            brk_level = supports_below[0] if supports_below else entry * 0.98
            result["sl"] = round(brk_level * 0.995, 0)
            result["sl_reason"] = f"Breakout support Rp {brk_level:,.0f}"
        elif setup_type == "Donchian-Break":
            # Turtle rule: SL = 10-day Donchian low (diteruskan via swing_lo)
            base = swing_lo if swing_lo else entry - 2 * atr_v
            result["sl"] = round(base - 0.3 * atr_v, 0)
            result["sl_reason"] = f"10-day Donchian low - 0.3 ATR (Turtle)"
        elif setup_type == "Reversal-Support":
            # Below support - 1 ATR (tight, we are catching the bottom)
            base = supports_below[0] if supports_below else entry - atr_v
            result["sl"] = round(base - atr_v, 0)
            result["sl_reason"] = f"Support - 1 ATR (invalidation)"
        elif setup_type == "Weakness-Recovery":
            # SL = di bawah swing low selama fase weakness − 0.3 ATR
            # swing_lo = lowest low selama 20-bar koreksi
            base = swing_lo if swing_lo else entry - 2 * atr_v
            result["sl"] = round(base - 0.3 * atr_v, 0)
            result["sl_reason"] = f"Weakness low - 0.3 ATR (Rp {base:,.0f})"
        elif setup_type == "Golden-Cross":
            # Below EMA50 (we need EMA50 passed via swing_lo or calc separately)
            base = swing_lo if swing_lo else entry - 2 * atr_v
            result["sl"] = round(base - 0.5 * atr_v, 0)
            result["sl_reason"] = f"Below EMA50 - 0.5 ATR"
        elif setup_type == "Ichimoku-Break":
            # Below cloud bottom (use swing_lo as proxy)
            base = swing_lo if swing_lo else entry - 2 * atr_v
            result["sl"] = round(base - 0.5 * atr_v, 0)
            result["sl_reason"] = f"Below Kumo cloud"
        elif setup_type in ("CupHandle", "Flag-Continuation"):
            # Below pattern low
            base = swing_lo if swing_lo else entry - 2 * atr_v
            result["sl"] = round(base - 0.3 * atr_v, 0)
            result["sl_reason"] = f"Below pattern low"
        elif setup_type == "EMA200-Bounce":
            # SL di bawah EMA200 (invalidation jika break down)
            base = swing_lo if swing_lo else entry - 2 * atr_v
            result["sl"] = round(base - 0.3 * atr_v, 0)
            result["sl_reason"] = "Below swing low EMA200 area - 0.3 ATR"
        elif setup_type == "Supertrend-Flip":
            # SL di bawah Supertrend line (swing_lo = st_line)
            base = swing_lo if swing_lo else entry - 1.5 * atr_v
            result["sl"] = round(base - 0.3 * atr_v, 0)
            result["sl_reason"] = "Below Supertrend line - 0.3 ATR"
        elif setup_type == "BB-Squeeze-Break":
            # SL di bawah swing low saat squeeze
            base = swing_lo if swing_lo else entry - 2 * atr_v
            result["sl"] = round(base - 0.3 * atr_v, 0)
            result["sl_reason"] = "Below squeeze swing low - 0.3 ATR"
        elif setup_type == "52W-High-Break":
            # SL di bawah breakout level (swing_lo = 20-day low)
            base = swing_lo if swing_lo else entry - 2 * atr_v
            result["sl"] = round(base - 0.3 * atr_v, 0)
            result["sl_reason"] = "Below pre-breakout swing low - 0.3 ATR"
        elif setup_type == "Inside-Bar-Break":
            # SL di bawah inside bar low (swing_lo = inside_lo)
            base = swing_lo if swing_lo else entry - 1.5 * atr_v
            result["sl"] = round(base - 0.2 * atr_v, 0)
            result["sl_reason"] = "Below inside bar low - 0.2 ATR"
        elif setup_type == "Accumulation-Zone":
            # SL di bawah zona akumulasi low
            base = swing_lo if swing_lo else entry - 2 * atr_v
            result["sl"] = round(base - 0.3 * atr_v, 0)
            result["sl_reason"] = "Below accumulation zone low - 0.3 ATR"
        elif setup_type == "VCP":
            # SL di bawah swing low kontraksi terakhir (10-bar low) - 0.2 ATR
            base = swing_lo if swing_lo else entry - 1.5 * atr_v
            result["sl"] = round(base - 0.2 * atr_v, 0)
            result["sl_reason"] = "Below VCP contraction low - 0.2 ATR"
        elif setup_type == "Flat-Base":
            # SL di bawah base low - 0.3 ATR (keluar base = invalidasi)
            base = swing_lo if swing_lo else entry - 2 * atr_v
            result["sl"] = round(base - 0.3 * atr_v, 0)
            result["sl_reason"] = "Below flat base low - 0.3 ATR"
        else:
            result["sl"] = round(entry - 1.5 * atr_v, 0)
            result["sl_reason"] = "Entry - 1.5 ATR"

        risk = entry - result["sl"]
        if risk <= 0:
            risk = atr_v  # fallback

        # ── Take Profits ──────────────────────────────────────────────────
        if setup_type == "Weakness-Recovery":
            # TP1 = pre-weakness high (mean reversion penuh — harga sebelum koreksi)
            # swing_hi di-pass sebagai high_20 dari detector
            tp1_target = swing_hi if swing_hi and swing_hi > entry else entry + risk * 1.5
            result["tp1"] = round(tp1_target, 0)
            result["tp1_reason"] = f"Pre-weakness high Rp {tp1_target:,.0f} (mean reversion)"
            # TP2 = 1.5× measured move (dari weakness_lo ke high_20, diproyeksikan)
            tp2_target = pattern_target if pattern_target and pattern_target > result["tp1"] \
                         else round(entry + risk * 3.0, 0)
            result["tp2"] = round(tp2_target, 0)
            result["tp2_reason"] = "1.5× measured move dari depth koreksi"
        else:
            # Generic TP untuk setup lain
            # TP1: 1R (first resistance OR 1x risk) — partial exit di sini
            tp1_r = entry + risk * 1.0
            if resists_above and (resists_above[0] - entry) <= risk * 2.5:
                tp1_candidate = resists_above[0] * 0.995
                result["tp1"] = round(max(tp1_candidate, tp1_r), 0)
                result["tp1_reason"] = f"Resistance Rp {resists_above[0]:,.0f} (≈1R)"
            else:
                result["tp1"] = round(tp1_r, 0)
                result["tp1_reason"] = "1R (Risk = Reward)"

            # TP2: 2R OR measured move from pattern / next resistance
            if pattern_target and pattern_target > result["tp1"]:
                result["tp2"] = round(pattern_target, 0)
                result["tp2_reason"] = "Pattern measured move"
            elif swing_hi and swing_hi > result["tp1"]:
                result["tp2"] = round(swing_hi * 0.995, 0)
                result["tp2_reason"] = f"Prior swing high Rp {swing_hi:,.0f}"
            elif len(resists_above) >= 2 and resists_above[1] > result["tp1"]:
                result["tp2"] = round(resists_above[1] * 0.995, 0)
                result["tp2_reason"] = f"R2 Rp {resists_above[1]:,.0f}"
            else:
                result["tp2"] = round(entry + risk * 2.5, 0)
                result["tp2_reason"] = "2.5R (ATR-based)"

        result["rr"] = round((result["tp1"] - entry) / risk, 2) if risk > 0 else 0

    else:  # bearish
        # ── Stop Loss (above pivot/resistance) ───────────────────────────
        if setup_type in ("Rejection-Downtrend", "Reversal-Resistance"):
            base = swing_hi if swing_hi else entry + 1.5 * atr_v
            result["sl"] = round(base + 0.5 * atr_v, 0)
            result["sl_reason"] = "Above swing high + 0.5 ATR"
        elif setup_type == "Breakdown-Volume":
            base = resists_above[0] if resists_above else entry * 1.02
            result["sl"] = round(base * 1.005, 0)
            result["sl_reason"] = f"Breakdown resistance Rp {base:,.0f}"
        else:
            result["sl"] = round(entry + 1.5 * atr_v, 0)
            result["sl_reason"] = "Entry + 1.5 ATR"

        risk = result["sl"] - entry
        if risk <= 0:
            risk = atr_v

        tp1_r = entry - risk * 1.0
        if supports_below and (entry - supports_below[0]) <= risk * 2.5:
            tp1_candidate = supports_below[0] * 1.005
            result["tp1"] = round(min(tp1_candidate, tp1_r), 0)
            result["tp1_reason"] = f"Support Rp {supports_below[0]:,.0f} (≈1R)"
        else:
            result["tp1"] = round(tp1_r, 0)
            result["tp1_reason"] = "1R"

        if pattern_target and pattern_target < result["tp1"]:
            result["tp2"] = round(pattern_target, 0)
            result["tp2_reason"] = "Pattern measured move"
        elif swing_lo and swing_lo < result["tp1"]:
            result["tp2"] = round(swing_lo * 1.005, 0)
            result["tp2_reason"] = f"Prior swing low Rp {swing_lo:,.0f}"
        elif len(supports_below) >= 2 and supports_below[1] < result["tp1"]:
            result["tp2"] = round(supports_below[1] * 1.005, 0)
            result["tp2_reason"] = f"S2 Rp {supports_below[1]:,.0f}"
        else:
            result["tp2"] = round(entry - risk * 2.5, 0)
            result["tp2_reason"] = "2.5R"

        result["rr"] = round((entry - result["tp1"]) / risk, 2) if risk > 0 else 0

    return result


# ── SETUP DETECTORS ────────────────────────────────────────────────────────────
# Each detector receives ctx dict and returns setup dict or None.
# Setup dict: {setup_type, direction, quality, entry, swing_lo, swing_hi,
#              checklist, holding_days, pattern_target (optional)}

def _setup_pullback_uptrend(ctx):
    """
    Pullback in Uptrend (Trend Continuation) — highest edge IDX setup.
    Weekly up + Daily EMA stack + price pulled back to EMA20/swing support.
    """
    price = ctx["price"]; ema20 = ctx["ema20"]; ema50 = ctx["ema50"]
    ema100 = ctx["ema100"]; ema200 = ctx["ema200"]; atr = ctx["atr"]
    rsi = ctx["rsi"]; vol_ratio = ctx["vol_ratio"]
    wk = ctx["mtf_data"].get("Weekly") if ctx.get("mtf_data") else None
    support = ctx["support"]

    checklist = []

    # 1. Weekly uptrend
    wk_up = False
    if wk and wk.get("price") and wk.get("ema20"):
        wk_up = wk["price"] > wk["ema20"] and wk.get("macd_hist", 0) >= 0
    checklist.append(("Weekly uptrend (price>EMA20 & MACD≥0)", wk_up, ""))

    # 2. Daily EMA stack bullish
    ema_stack = ema20 > ema50 > ema100 and price > ema20
    checklist.append(("Daily EMA stack bullish (20>50>100, price>EMA20)",
                      ema_stack, f"{ema20:,.0f} > {ema50:,.0f} > {ema100:,.0f}"))

    # 3. Price above EMA200 (long-term uptrend)
    above_200 = price > ema200
    checklist.append(("Di atas EMA200 (major uptrend)", above_200, ""))

    # 4. Pullback zone: price within 1.2 ATR above EMA20 OR near swing support
    near_ema20 = 0 <= (price - ema20) <= atr * 1.2
    nearest_sup = max([s for s in support if s < price], default=None)
    near_sup = nearest_sup is not None and (price - nearest_sup) <= atr * 1.5
    in_pullback = near_ema20 or near_sup
    detail_pb = "EMA20" if near_ema20 else (f"S={nearest_sup:,.0f}" if near_sup else "no")
    checklist.append(("Di zona pullback (EMA20/support ≤1.5 ATR)",
                      in_pullback, detail_pb))

    # 5. RSI cooled: 38-62 (tidak overbought, sudah dari puncak)
    rsi_ok = 38 <= rsi <= 62
    checklist.append((f"RSI cooled 38-62 (now {rsi})", rsi_ok, ""))

    # 6. Not overselling: recent volume didn't explode downside
    # volume today not showing panic (vol_ratio < 2.5)
    vol_healthy = vol_ratio <= 2.5
    checklist.append(("Volume sehat (tidak panic-dump)", vol_healthy,
                      f"{vol_ratio}x avg"))

    # 7. ADX trending
    adx_trend = ctx["adx"] >= 18
    checklist.append((f"ADX ≥18 trending (now {ctx['adx']})", adx_trend, ""))

    # 8. IHSG regime not bear
    regime_ok = "BEAR" not in ctx.get("regime", "").upper()
    checklist.append(("IHSG regime tidak bear", regime_ok, ctx.get("regime", "")))

    passed = sum(1 for _, ok, _ in checklist if ok)
    total = len(checklist)
    quality = int(passed / total * 100)

    # Minimum required: weekly up + EMA stack + in_pullback + above_200
    hard_ok = wk_up and ema_stack and in_pullback and above_200
    if not hard_ok:
        return None

    # Swing low from recent 20 bars
    df = ctx["df"]
    swing_lo = float(df["Low"].squeeze().iloc[-20:].min()) if "Low" in df.columns else price * 0.97
    swing_hi = float(df["High"].squeeze().iloc[-30:].max()) if "High" in df.columns else price * 1.05

    return {
        "setup_type": "Pullback-Uptrend",
        "setup_name": "Pullback in Uptrend",
        "direction": "bullish",
        "quality": quality,
        "entry": price,
        "entry_zone_lo": round(ema20, 0),
        "entry_zone_hi": round(min(price, ema20 + 0.5 * atr), 0),
        "swing_lo": swing_lo,
        "swing_hi": swing_hi,
        "checklist": checklist,
        "holding_days": (5, 15),
    }


def _setup_breakout_volume(ctx):
    """Breakout + Volume — range/squeeze break dengan konfirmasi volume."""
    price = ctx["price"]; atr = ctx["atr"]; vol_ratio = ctx["vol_ratio"]
    bb_width = ctx.get("bb_width", 0); bb_width_avg = ctx.get("bb_width_avg", 0)
    resist = ctx["resist"]; support = ctx["support"]
    df = ctx["df"]
    close = df["Close"].squeeze()

    checklist = []

    # 1. Was in squeeze/consolidation (BB width < avg*0.8 in last 5-10 bars, now expanding)
    was_squeeze = False
    if bb_width_avg > 0 and len(close) >= 10:
        # cek 5-10 bar lalu
        try:
            bb_u_series, bb_l_series, bb_m_series = calc_bb(close)
            past_width = ((bb_u_series - bb_l_series) / bb_m_series.replace(0, np.nan) * 100).iloc[-10:-3]
            was_squeeze = past_width.mean() < bb_width_avg * 0.85
        except Exception:
            was_squeeze = bb_width < bb_width_avg * 0.85
    checklist.append(("Sebelumnya konsolidasi/squeeze", was_squeeze,
                      f"BBw={bb_width:.1f}% vs avg {bb_width_avg:.1f}%"))

    # 2. Breakout ke atas resistance terdekat atau upper BB
    last_close = _safe_float(close.iloc[-1])
    prev_high_20 = float(df["High"].squeeze().iloc[-20:-1].max()) if "High" in df.columns else last_close
    breakout = last_close > prev_high_20 * 1.002  # 0.2% margin
    checklist.append((f"Close > high 20 bar (Rp {prev_high_20:,.0f})", breakout, ""))

    # 3. Volume surge ≥ 1.5x
    vol_surge = vol_ratio >= 1.5
    checklist.append((f"Volume surge ≥ 1.5x (now {vol_ratio}x)", vol_surge, ""))

    # 4. ADX rising and >18
    adx_ok = ctx["adx"] >= 18
    checklist.append((f"ADX ≥18 (now {ctx['adx']})", adx_ok, ""))

    # 5. Above EMA50 (not a random pop)
    above_ema50 = price > ctx["ema50"]
    checklist.append(("Di atas EMA50", above_ema50, ""))

    # 6. IHSG regime supportive
    regime_ok = "BEAR" not in ctx.get("regime", "").upper()
    checklist.append(("IHSG tidak bear", regime_ok, ""))

    # 7. Weekly not bearish
    wk = ctx.get("mtf_data", {}).get("Weekly")
    wk_ok = True
    if wk:
        wk_ok = not (wk.get("price", 0) < wk.get("ema20", 0) and wk.get("macd_hist", 0) < 0)
    checklist.append(("Weekly tidak bearish", wk_ok, ""))

    # 8. No major resistance within 2% above
    nearest_r_above = min([r for r in resist if r > price], default=None)
    no_block = nearest_r_above is None or (nearest_r_above - price) / price > 0.02
    checklist.append(("Tidak ada resistance ≤2% di atas",
                      no_block,
                      f"R={nearest_r_above:,.0f}" if nearest_r_above else "clear"))

    passed = sum(1 for _, ok, _ in checklist if ok)
    quality = int(passed / len(checklist) * 100)

    # Hard requirements — above_ema50 dibuang dari hard req supaya counter-trend
    # breakout (price breakout 20-day high tapi masih di bawah EMA50) tetap bisa fire.
    # EMA50 tetap ada di checklist sebagai quality hit.
    if not (breakout and vol_surge):
        return None

    swing_lo = prev_high_20  # breakout level = new support
    # Pattern target: measured move = range height projected
    range_low_20 = float(df["Low"].squeeze().iloc[-20:].min()) if "Low" in df.columns else price * 0.95
    range_height = prev_high_20 - range_low_20
    pattern_target = price + range_height if range_height > 0 else None

    return {
        "setup_type": "Breakout-Volume",
        "setup_name": "Breakout + Volume",
        "direction": "bullish",
        "quality": quality,
        "entry": price,
        "entry_zone_lo": round(prev_high_20, 0),
        "entry_zone_hi": round(min(price, prev_high_20 + 0.5 * atr), 0),
        "swing_lo": swing_lo,
        "swing_hi": None,
        "pattern_target": pattern_target,
        "checklist": checklist,
        "holding_days": (10, 30),
    }


def _setup_golden_cross_fresh(ctx):
    """EMA20 crosses above EMA50 in last 5 bars — trend initiation."""
    price = ctx["price"]; ema20 = ctx["ema20"]; ema50 = ctx["ema50"]
    atr = ctx["atr"]
    df = ctx["df"]; close = df["Close"].squeeze()

    if len(close) < 60:
        return None

    # Compute ema20/50 series last 10 bars
    ema20_s = close.ewm(span=20, adjust=False).mean()
    ema50_s = close.ewm(span=50, adjust=False).mean()
    # Check if crossed in last 5 bars
    fresh_cross = False
    cross_bar_idx = None
    for i in range(1, 6):
        if i + 1 > len(ema20_s):
            break
        curr = _safe_float(ema20_s.iloc[-i]) > _safe_float(ema50_s.iloc[-i])
        prev = _safe_float(ema20_s.iloc[-i - 1]) > _safe_float(ema50_s.iloc[-i - 1])
        if curr and not prev:
            fresh_cross = True
            cross_bar_idx = i
            break

    if not fresh_cross:
        return None

    checklist = []
    checklist.append((f"EMA20 cross di atas EMA50 ({cross_bar_idx} bar lalu)",
                      True, ""))
    checklist.append(("Price > EMA20 > EMA50", price > ema20 > ema50, ""))
    checklist.append(("MACD histogram positif",
                      ctx.get("macd_hist", 0) > 0, ""))
    checklist.append((f"ADX ≥18 trending ({ctx['adx']})",
                      ctx["adx"] >= 18, ""))
    checklist.append((f"Volume uptick ({ctx['vol_ratio']}x)",
                      ctx["vol_ratio"] >= 1.0, ""))
    checklist.append(("IHSG tidak bear",
                      "BEAR" not in ctx.get("regime", "").upper(), ""))
    wk = ctx.get("mtf_data", {}).get("Weekly")
    wk_ok = True
    if wk:
        wk_ok = not (wk.get("price", 0) < wk.get("ema20", 0))
    checklist.append(("Weekly tidak bearish", wk_ok, ""))
    checklist.append(("Di atas EMA200 (long-term uptrend)",
                      price > ctx["ema200"], ""))

    passed = sum(1 for _, ok, _ in checklist if ok)
    quality = int(passed / len(checklist) * 100)

    if not (price > ema20 > ema50):
        return None

    swing_lo = ema50  # SL below EMA50
    swing_hi = float(df["High"].squeeze().iloc[-50:].max()) if "High" in df.columns else price * 1.1

    return {
        "setup_type": "Golden-Cross",
        "setup_name": "Golden Cross Fresh",
        "direction": "bullish",
        "quality": quality,
        "entry": price,
        "entry_zone_lo": round(ema20, 0),
        "entry_zone_hi": round(min(price, ema20 + 0.5 * atr), 0),
        "swing_lo": swing_lo,
        "swing_hi": swing_hi,
        "checklist": checklist,
        "holding_days": (10, 25),
    }


def _setup_reversal_support(ctx):
    """Reversal from Support — bullish divergence + oversold + strong candle."""
    price = ctx["price"]; atr = ctx["atr"]; rsi = ctx["rsi"]
    support = ctx["support"]
    divergence = ctx.get("divergence", "")
    strong_bull = ctx.get("strong_bull_candle", False)
    mfi = ctx.get("mfi", 50); cmf = ctx.get("cmf", 0)
    df = ctx["df"]

    # Nearest support
    nearest_sup = max([s for s in support if s < price], default=None)
    if nearest_sup is None:
        return None

    at_support = (price - nearest_sup) <= atr * 1.0

    checklist = []
    checklist.append((f"Price di support (Rp {nearest_sup:,.0f})",
                      at_support,
                      f"Δ={((price-nearest_sup)/atr):.1f} ATR"))
    checklist.append((f"RSI oversold/low ({rsi})",
                      rsi < 38, ""))
    checklist.append(("Bullish RSI divergence",
                      bool(divergence and "BULLISH" in divergence), ""))
    checklist.append(("Strong bullish candle (Hammer/Engulfing)",
                      strong_bull, ""))
    checklist.append((f"MFI oversold ({mfi})",
                      mfi < 35, ""))
    checklist.append((f"CMF improving ({cmf:+.3f})",
                      cmf > -0.1, ""))
    # Weekly not downtrend (avoid catching falling knife)
    wk = ctx.get("mtf_data", {}).get("Weekly")
    wk_ok = True
    if wk:
        wk_ok = not (wk.get("price", 0) < wk.get("ema20", 0) and
                     wk.get("macd_hist", 0) < 0)
    checklist.append(("Weekly bukan strong downtrend", wk_ok, ""))
    checklist.append(("IHSG tidak bear",
                      "BEAR" not in ctx.get("regime", "").upper(), ""))

    passed = sum(1 for _, ok, _ in checklist if ok)
    quality = int(passed / len(checklist) * 100)

    # Hard requirement: at support + (oversold OR bullish divergence)
    hard_ok = at_support and (rsi < 38 or "BULLISH" in (divergence or ""))
    if not hard_ok:
        return None

    swing_lo = nearest_sup
    # Target: mid of recent range or EMA50
    ema50 = ctx["ema50"]
    swing_hi = max(ema50, float(df["High"].squeeze().iloc[-30:].max())) if "High" in df.columns else price * 1.08

    return {
        "setup_type": "Reversal-Support",
        "setup_name": "Reversal from Support",
        "direction": "bullish",
        "quality": quality,
        "entry": price,
        "entry_zone_lo": round(nearest_sup, 0),
        "entry_zone_hi": round(min(price * 1.005, nearest_sup + 1.0 * atr), 0),
        "swing_lo": swing_lo,
        "swing_hi": swing_hi,
        "checklist": checklist,
        "holding_days": (5, 15),
    }


def _setup_ichimoku_break(ctx):
    """Ichimoku Cloud Breakout — price breaks above Kumo + Tenkan>Kijun."""
    price = ctx["price"]
    atr = ctx["atr"]
    ichi = ctx.get("ichi") or {}
    df = ctx["df"]

    above_cloud = ichi.get("above_cloud") is True
    in_cloud = ichi.get("in_cloud") is True
    tk_bull = ichi.get("tk_bull", False)

    if not above_cloud:
        return None

    checklist = []
    checklist.append(("Price di atas Kumo cloud", above_cloud, ""))
    checklist.append(("Tenkan > Kijun (TK cross bullish)", tk_bull, ""))
    checklist.append(("MACD histogram positif",
                      ctx.get("macd_hist", 0) > 0, ""))
    checklist.append((f"ADX ≥20 ({ctx['adx']})",
                      ctx["adx"] >= 20, ""))
    checklist.append((f"Volume uptick ({ctx['vol_ratio']}x)",
                      ctx["vol_ratio"] >= 1.0, ""))
    checklist.append(("Price > EMA50",
                      price > ctx["ema50"], ""))
    wk = ctx.get("mtf_data", {}).get("Weekly")
    wk_ok = True
    if wk:
        wk_ok = wk.get("price", 0) >= wk.get("ema20", 0)
    checklist.append(("Weekly selaras (price ≥ EMA20)", wk_ok, ""))
    checklist.append(("IHSG tidak bear",
                      "BEAR" not in ctx.get("regime", "").upper(), ""))

    passed = sum(1 for _, ok, _ in checklist if ok)
    quality = int(passed / len(checklist) * 100)

    if not tk_bull:
        return None

    kijun = ichi.get("kijun", price * 0.97)
    swing_lo = kijun  # SL below Kijun
    swing_hi = float(df["High"].squeeze().iloc[-50:].max()) if "High" in df.columns else price * 1.1

    return {
        "setup_type": "Ichimoku-Break",
        "setup_name": "Ichimoku Cloud Breakout",
        "direction": "bullish",
        "quality": quality,
        "entry": price,
        "entry_zone_lo": round(kijun, 0),
        "entry_zone_hi": round(min(price, kijun + 0.5 * atr), 0),
        "swing_lo": swing_lo,
        "swing_hi": swing_hi,
        "checklist": checklist,
        "holding_days": (15, 30),
    }


def _setup_cup_handle(ctx):
    """Cup & Handle Breakout — leverage existing detect_cup_handle()."""
    df = ctx["df"]; close = df["Close"].squeeze()
    try:
        peaks, troughs = find_peaks_troughs(close, order=7)
        cup = detect_cup_handle(close, troughs, peaks)
    except Exception:
        cup = None
    if cup is None:
        return None

    price = ctx["price"]
    atr = ctx["atr"]
    rim = cup.get("rim", price)
    confirmed = cup.get("confirmed", False)

    checklist = []
    checklist.append((f"Cup & Handle terdeteksi (depth {cup['depth_pct']}%)",
                      True, ""))
    checklist.append(("Pattern confirmed (price ≥ rim)",
                      confirmed, f"rim Rp {rim:,.0f}"))
    checklist.append((f"Volume uptick ({ctx['vol_ratio']}x)",
                      ctx["vol_ratio"] >= 1.2, ""))
    checklist.append(("Price > EMA50",
                      price > ctx["ema50"], ""))
    checklist.append(("Handle ada (koreksi kecil)",
                      cup.get("has_handle", False), ""))
    checklist.append(("IHSG tidak bear",
                      "BEAR" not in ctx.get("regime", "").upper(), ""))
    wk = ctx.get("mtf_data", {}).get("Weekly")
    wk_ok = True
    if wk:
        wk_ok = wk.get("price", 0) >= wk.get("ema20", 0)
    checklist.append(("Weekly selaras", wk_ok, ""))
    checklist.append((f"ADX ≥18 ({ctx['adx']})",
                      ctx["adx"] >= 18, ""))

    passed = sum(1 for _, ok, _ in checklist if ok)
    quality = int(passed / len(checklist) * 100)

    if not confirmed:
        return None

    bottom = cup.get("bottom_val", price * 0.95)
    return {
        "setup_type": "CupHandle",
        "setup_name": "Cup & Handle Breakout",
        "direction": "bullish",
        "quality": quality,
        "entry": price,
        "entry_zone_lo": round(rim, 0),
        "entry_zone_hi": round(min(price, rim + 0.5 * atr), 0),
        "swing_lo": cup.get("handle_low") or bottom,
        "swing_hi": None,
        "pattern_target": cup.get("target"),
        "checklist": checklist,
        "holding_days": (15, 40),
    }


def _setup_flag_continuation(ctx):
    """Flag/Pennant Continuation — leverage existing detect_flag_pennant()."""
    df = ctx["df"]; close = df["Close"].squeeze()
    try:
        peaks, troughs = find_peaks_troughs(close, order=7)
        flag = detect_flag_pennant(close, peaks, troughs)
    except Exception:
        flag = None
    if flag is None or flag.get("type") != "bullish":
        return None

    price = ctx["price"]
    atr = ctx["atr"]

    checklist = []
    checklist.append((f"{flag['pattern']} terdeteksi (pole {flag['pole_pct']}%)",
                      True, ""))
    checklist.append(("Volume uptick (breakout confirm)",
                      ctx["vol_ratio"] >= 1.2, f"{ctx['vol_ratio']}x"))
    checklist.append(("Price > EMA20",
                      price > ctx["ema20"], ""))
    checklist.append(("MACD histogram positif",
                      ctx.get("macd_hist", 0) > 0, ""))
    checklist.append((f"ADX trending ({ctx['adx']})",
                      ctx["adx"] >= 18, ""))
    checklist.append(("IHSG tidak bear",
                      "BEAR" not in ctx.get("regime", "").upper(), ""))
    wk = ctx.get("mtf_data", {}).get("Weekly")
    wk_ok = True
    if wk:
        wk_ok = wk.get("price", 0) >= wk.get("ema20", 0)
    checklist.append(("Weekly selaras", wk_ok, ""))

    passed = sum(1 for _, ok, _ in checklist if ok)
    quality = int(passed / len(checklist) * 100)

    # Swing low = lowest trough in flag
    flag_troughs_val = flag.get("troughs_val", [])
    swing_lo = min(flag_troughs_val) if flag_troughs_val else price * 0.97

    return {
        "setup_type": "Flag-Continuation",
        "setup_name": flag["pattern"],
        "direction": "bullish",
        "quality": quality,
        "entry": price,
        "entry_zone_lo": round(price - 0.3 * atr, 0),
        "entry_zone_hi": round(price, 0),
        "swing_lo": swing_lo,
        "swing_hi": None,
        "pattern_target": flag.get("target"),
        "checklist": checklist,
        "holding_days": (5, 20),
    }


def _setup_weakness_recovery(ctx):
    """
    Weakness Recovery — Buy on Weakness dikonfirmasi Golden Cross.
    Saham koreksi ke zona support, penjual exhausted, lalu EMA20 cross EMA50
    ke atas (dalam 7 bar). Double confirmation: support hold + momentum turning.
    High-conviction setup, lebih kuat dari Golden Cross atau BoW sendiri-sendiri.
    """
    price    = ctx["price"]
    ema20    = ctx["ema20"]
    ema50    = ctx["ema50"]
    ema100   = ctx["ema100"]
    ema200   = ctx["ema200"]
    atr      = ctx["atr"]
    rsi      = ctx["rsi"]
    vol_ratio = ctx["vol_ratio"]
    df       = ctx["df"]
    close    = df["Close"].squeeze()
    support  = ctx["support"]

    if len(close) < 25:
        return None

    # ── 1. Weakness: harga turun ≥5% dari high 20-bar ──────────────────
    high_20  = float(df["High"].squeeze().iloc[-21:-1].max()) if "High" in df.columns else price
    depth_pct = (high_20 - price) / high_20 * 100 if high_20 > 0 else 0
    has_weakness = depth_pct >= 5.0

    # ── 2. Fresh Golden Cross dalam 7 bar terakhir ──────────────────────
    ema20_s = close.ewm(span=20, adjust=False).mean()
    ema50_s = close.ewm(span=50, adjust=False).mean()
    fresh_cross = False
    cross_bar = None
    for i in range(1, 8):
        if i + 1 > len(ema20_s):
            break
        curr = _safe_float(ema20_s.iloc[-i]) > _safe_float(ema50_s.iloc[-i])
        prev = _safe_float(ema20_s.iloc[-i-1]) > _safe_float(ema50_s.iloc[-i-1])
        if curr and not prev:
            fresh_cross = True
            cross_bar = i
            break

    # Hard requirements — tanpa keduanya, setup tidak valid
    if not (has_weakness and fresh_cross):
        return None

    # ── 3. Harga tidak collapsed: di atas EMA100 ───────────────────────
    above_ema100 = price > ema100

    # ── 4. Volume exhaustion selama fase turun ─────────────────────────
    # Cek 3 red candle terakhir sebelum cross — volume harus < avg 20-bar
    avg_vol_20 = _safe_float(df["Volume"].squeeze().iloc[-20:].mean()) if "Volume" in df.columns else 0
    recent_vols = df["Volume"].squeeze().iloc[-6:-1].tolist() if "Volume" in df.columns else []
    recent_closes = close.iloc[-6:-1].tolist()
    recent_opens  = df["Open"].squeeze().iloc[-6:-1].tolist() if "Open" in df.columns else recent_closes
    red_vols = [v for v, c, o in zip(recent_vols, recent_closes, recent_opens) if c < o]
    vol_exhaustion = (sum(red_vols) / len(red_vols) < avg_vol_20 * 0.9) if red_vols else False

    # ── 5. Swing low selama weakness — jadi SL reference ───────────────
    weakness_lo = float(df["Low"].squeeze().iloc[-21:-1].min()) if "Low" in df.columns else price * 0.95

    # ── Checklist ───────────────────────────────────────────────────────
    checklist = []
    checklist.append((
        f"Koreksi {depth_pct:.1f}% dari high 20-bar (≥5%)",
        has_weakness, f"high={high_20:,.0f} → now={price:,.0f}"
    ))
    checklist.append((
        f"Fresh Golden Cross EMA20×EMA50 ({cross_bar} bar lalu)",
        True, ""
    ))
    checklist.append((
        "Price > EMA20 > EMA50 (confirmed cross)",
        price > ema20 > ema50, ""
    ))
    checklist.append((
        "Di atas EMA100 (belum collapse)",
        above_ema100, f"EMA100={ema100:,.0f}"
    ))
    checklist.append((
        "Volume exhaustion pada fase turun",
        vol_exhaustion, "penjual menipis"
    ))
    checklist.append((
        f"RSI 35–58 (ada ruang naik, now {rsi})",
        35 <= rsi <= 58, ""
    ))
    checklist.append((
        f"CMF membaik ({ctx.get('cmf', 0):+.3f})",
        ctx.get("cmf", 0) > -0.1, ""
    ))
    checklist.append((
        "Di atas EMA200 (major uptrend)",
        price > ema200, ""
    ))
    wk = ctx.get("mtf_data", {}).get("Weekly")
    wk_ok = True
    if wk:
        wk_ok = not (wk.get("price", 0) < wk.get("ema20", 0) and
                     wk.get("macd_hist", 0) < 0)
    checklist.append(("Weekly tidak strong bearish", wk_ok, ""))
    checklist.append((
        f"Volume cross uptick ({vol_ratio}x)",
        vol_ratio >= 1.0, ""
    ))
    checklist.append((
        "IHSG tidak bear",
        "BEAR" not in ctx.get("regime", "").upper(), ""
    ))

    passed = sum(1 for _, ok, _ in checklist if ok)
    quality = int(passed / len(checklist) * 100)

    # Bonus: makin dalam koreksi + makin fresh cross = makin kuat sinyalnya
    if depth_pct >= 10:
        quality = min(100, quality + 5)
    if cross_bar <= 2:
        quality = min(100, quality + 5)

    # TP1 = high sebelum koreksi (mean reversion penuh)
    # TP2 = 1.5× measured move dari depth
    measured_move = high_20 - weakness_lo
    pattern_target = round(weakness_lo + measured_move * 1.5, 0)

    return {
        "setup_type":    "Weakness-Recovery",
        "setup_name":    "Weakness Recovery",
        "direction":     "bullish",
        "quality":       quality,
        "entry":         price,
        "entry_zone_lo": round(weakness_lo + atr * 0.3, 0),
        "entry_zone_hi": round(min(price, weakness_lo + atr * 0.3 + 0.5 * atr), 0),
        "swing_lo":      weakness_lo,
        "swing_hi":      high_20,
        "pattern_target": pattern_target,
        "checklist":     checklist,
        "holding_days":  (7, 25),
        "depth_pct":     round(depth_pct, 1),
    }


def _setup_donchian_breakout(ctx):
    """
    Donchian 20/55 Breakout — Turtle-style classic trend follower.
    Close > highest close dalam 20 (System 1) atau 55 (System 2) bar.
    Core trend-following setup: buy breakout, trail dengan Chandelier.
    """
    price = ctx["price"]; atr = ctx["atr"]
    df = ctx["df"]; close = df["Close"].squeeze()
    vol_ratio = ctx["vol_ratio"]
    trend_state = ctx.get("trend_profile", {}).get("state", "RANGE")

    if len(close) < 60:
        return None

    # Donchian channels
    donch_hi_20 = float(close.iloc[-21:-1].max())   # exclude today
    donch_lo_20 = float(close.iloc[-21:-1].min())
    donch_hi_55 = float(close.iloc[-56:-1].max()) if len(close) >= 56 else donch_hi_20
    donch_lo_55 = float(close.iloc[-56:-1].min()) if len(close) >= 56 else donch_lo_20

    # Is this a breakout today?
    last_close = _safe_float(close.iloc[-1])
    broke_20 = last_close > donch_hi_20
    broke_55 = last_close > donch_hi_55

    if not broke_20:
        return None

    # Channel width (% of price) — filter tight ranges yg sering false
    channel_width_pct = (donch_hi_20 - donch_lo_20) / donch_lo_20 * 100 if donch_lo_20 > 0 else 0

    checklist = []
    checklist.append((
        f"Close > 20-day Donchian high (Rp {donch_hi_20:,.0f})",
        broke_20, ""
    ))
    checklist.append((
        f"Close > 55-day Donchian high (Rp {donch_hi_55:,.0f})",
        broke_55, "System 2 breakout" if broke_55 else "only S1"
    ))
    # Channel must have reasonable width (avoid tight chop false breakouts)
    width_ok = channel_width_pct >= 3.0
    checklist.append((
        f"Channel width ≥3% ({channel_width_pct:.1f}%)",
        width_ok, "avoid tight false breakout"
    ))
    # Volume confirmation
    vol_ok = vol_ratio >= 1.2
    checklist.append((
        f"Volume ≥1.2x avg ({vol_ratio}x)",
        vol_ok, ""
    ))
    # Trend profile — informational, bukan hard blocker.
    # Donchian breakout SELAMA downtrend = classic Turtle reversal entry.
    # Hanya block STRONG_DOWNTREND murni (belum ada bukti reversal) & RANGE kacau.
    trend_ok = trend_state not in ("STRONG_DOWNTREND", "RANGE")
    trend_fresh = trend_state in (
        "LATE_DOWNTREND", "EARLY_UPTREND", "STRONG_UPTREND", "WEAK_UPTREND"
    )
    checklist.append((
        f"Trend profile supportive ({ctx.get('trend_profile', {}).get('label', 'N/A')})",
        trend_fresh, ""
    ))
    # ADX trending
    adx_ok = ctx["adx"] >= 20
    checklist.append((f"ADX ≥20 trending ({ctx['adx']})", adx_ok, ""))
    # Above EMA50
    above_ema50 = price > ctx["ema50"]
    checklist.append(("Di atas EMA50", above_ema50, ""))
    # IHSG not bear
    regime_ok = "BEAR" not in ctx.get("regime", "").upper()
    checklist.append(("IHSG tidak bear", regime_ok, ""))
    # Weekly not bearish
    wk = ctx.get("mtf_data", {}).get("Weekly")
    wk_ok = True
    if wk:
        wk_ok = not (wk.get("price", 0) < wk.get("ema20", 0) and
                     wk.get("macd_hist", 0) < 0)
    checklist.append(("Weekly tidak bearish", wk_ok, ""))

    passed = sum(1 for _, ok, _ in checklist if ok)
    quality = int(passed / len(checklist) * 100)

    # Bonus quality kalau System 2 (55-bar) breakout — lebih kuat
    if broke_55:
        quality = min(100, quality + 5)

    # Hard requirements
    if not (broke_20 and width_ok and vol_ok and trend_ok):
        return None

    # Swing low untuk SL = 10-day Donchian low (Turtle rule)
    donch_lo_10 = float(close.iloc[-11:-1].min()) if len(close) >= 11 else donch_lo_20
    swing_lo = donch_lo_10
    # Pattern target: channel width projected upward (measured move)
    pattern_target = price + (donch_hi_20 - donch_lo_20) * 0.8

    setup_name = "Donchian-55 Breakout (Turtle S2)" if broke_55 else "Donchian-20 Breakout (Turtle S1)"

    return {
        "setup_type": "Donchian-Break",
        "setup_name": setup_name,
        "direction": "bullish",
        "quality": quality,
        "entry": price,
        "entry_zone_lo": round(donch_hi_20, 0),
        "entry_zone_hi": round(min(price, donch_hi_20 + 0.5 * atr), 0),
        "swing_lo": swing_lo,
        "swing_hi": None,
        "pattern_target": pattern_target,
        "checklist": checklist,
        "holding_days": (15, 45),  # trend-following = longer holds
    }


# ── NEW TREND-FOLLOWING BULLISH SETUPS ────────────────────────────────────────

def _setup_ema200_bounce(ctx):
    """
    EMA200 Bounce — Harga koreksi ke area EMA200 lalu bouncing.
    Setup instituasional: EMA200 = level support jangka panjang yang kuat.
    """
    price = ctx["price"]; ema50 = ctx["ema50"]; ema200 = ctx["ema200"]
    atr = ctx["atr"]; rsi = ctx["rsi"]; vol_ratio = ctx["vol_ratio"]
    df = ctx["df"]; close = df["Close"].squeeze()

    checklist = []

    # 1. Pernah di atas EMA200 secara signifikan (bukan saham yang memang di bawah)
    above_200_recently = False
    if len(close) >= 60:
        above_200_recently = any(
            _safe_float(close.iloc[i]) > ema200 * 1.05
            for i in range(-60, -5)
        )
    checklist.append(("Pernah di atas EMA200+5% (60 bar)", above_200_recently, ""))

    # 2. Harga dekat EMA200 (dalam 2 ATR)
    near_ema200 = 0 <= (price - ema200) <= atr * 2.0
    checklist.append((f"Harga dekat EMA200 ±2ATR (EMA200={ema200:,.0f})",
                      near_ema200, f"gap={price - ema200:+.0f}"))

    # 3. Harga di atas EMA200 (tidak break down)
    above_ema200 = price >= ema200 * 0.99
    checklist.append(("Harga di atas EMA200 (±1%)", above_ema200, ""))

    # 4. EMA50 > EMA200 (golden cross terkonfirmasi)
    ema_ok = ema50 > ema200
    checklist.append(("EMA50 > EMA200 (GC area)", ema_ok, ""))

    # 5. RSI cooled (koreksi cukup dalam)
    rsi_ok = rsi <= 52
    checklist.append((f"RSI ≤52 (koreksi, now {rsi})", rsi_ok, ""))

    # 6. Volume konfirmasi bounce
    vol_ok = vol_ratio >= 1.0
    checklist.append((f"Volume ≥1x avg ({vol_ratio}x)", vol_ok, ""))

    # 7. Bullish reversal candle
    bull_candle = ctx.get("strong_bull_candle", False)
    checklist.append(("Bullish reversal candle (hammer/engulfing)", bull_candle, ""))

    # 8. IHSG tidak bear
    regime_ok = "BEAR" not in ctx.get("regime", "").upper()
    checklist.append(("IHSG tidak bear", regime_ok, ""))

    passed = sum(1 for _, ok, _ in checklist if ok)
    quality = int(passed / len(checklist) * 100)

    # Hard requirements
    if not (near_ema200 and above_ema200 and above_200_recently):
        return None

    swing_lo = float(df["Low"].squeeze().iloc[-20:].min()) if "Low" in df.columns else price * 0.97
    swing_hi = float(df["High"].squeeze().iloc[-60:].max()) if "High" in df.columns else price * 1.1

    return {
        "setup_type": "EMA200-Bounce",
        "setup_name": "EMA200 Bounce (Institutional Support)",
        "direction": "bullish",
        "quality": quality,
        "entry": price,
        "entry_zone_lo": round(ema200, 0),
        "entry_zone_hi": round(min(price, ema200 + 1.0 * atr), 0),
        "swing_lo": swing_lo,
        "swing_hi": swing_hi,
        "checklist": checklist,
        "holding_days": (7, 20),
    }


def _setup_supertrend_flip(ctx):
    """
    Supertrend Flip Bullish — Supertrend baru ganti dari bearish ke bullish (≤5 bar).
    Sinyal direction change yang jelas + konfirmasi volume.
    """
    price = ctx["price"]; atr = ctx["atr"]; vol_ratio = ctx["vol_ratio"]
    st_bull = ctx.get("st_bull", False); st_line = ctx.get("st_line", 0)

    if not st_bull:
        return None  # Supertrend harus sudah bullish

    # Deteksi flip: gunakan _st_series dari ctx (pre-computed, no lookahead)
    st_series = ctx.get("_st_series")
    flip_bar = None
    if st_series is not None and len(st_series) >= 3:
        for k in range(1, min(7, len(st_series))):
            try:
                curr = int(st_series.iloc[-k])
                prev = int(st_series.iloc[-k - 1])
                if curr == 1 and prev == -1:
                    flip_bar = k
                    break
            except Exception:
                break
    if flip_bar is None:
        return None  # Tidak ada flip baru

    checklist = []

    # 1. Flip fresh (≤5 bar lalu)
    flip_fresh = flip_bar <= 5
    checklist.append((f"Supertrend flip bullish ≤5 bar ({flip_bar} bar lalu)", flip_fresh, ""))

    # 2. Volume konfirmasi saat flip
    vol_ok = vol_ratio >= 1.3
    checklist.append((f"Volume ≥1.3x saat flip ({vol_ratio}x)", vol_ok, ""))

    # 3. Harga di atas Supertrend line
    above_st = price > st_line
    checklist.append((f"Harga > Supertrend line (Rp {st_line:,.0f})", above_st, ""))

    # 4. ADX mulai naik
    adx_ok = ctx["adx"] >= 15
    checklist.append((f"ADX ≥15 ({ctx['adx']})", adx_ok, ""))

    # 5. RSI tidak overbought
    rsi_ok = ctx["rsi"] <= 70
    checklist.append((f"RSI ≤70 ({ctx['rsi']})", rsi_ok, ""))

    # 6. Harga di atas EMA20
    above_ema20 = price > ctx["ema20"]
    checklist.append(("Harga di atas EMA20", above_ema20, ""))

    # 7. IHSG tidak bear
    regime_ok = "BEAR" not in ctx.get("regime", "").upper()
    checklist.append(("IHSG tidak bear", regime_ok, ""))

    passed = sum(1 for _, ok, _ in checklist if ok)
    quality = int(passed / len(checklist) * 100)

    if not (flip_fresh and vol_ok and above_st):
        return None

    df = ctx["df"]
    swing_lo = st_line  # SL di bawah supertrend line
    swing_hi = float(df["High"].squeeze().iloc[-30:].max()) if "High" in df.columns else price * 1.08

    return {
        "setup_type": "Supertrend-Flip",
        "setup_name": f"Supertrend Flip Bullish ({flip_bar}b ago)",
        "direction": "bullish",
        "quality": quality,
        "entry": price,
        "entry_zone_lo": round(st_line, 0),
        "entry_zone_hi": round(min(price, st_line + 0.5 * atr), 0),
        "swing_lo": swing_lo,
        "swing_hi": swing_hi,
        "checklist": checklist,
        "holding_days": (7, 25),
    }


def _setup_bb_squeeze_breakout(ctx):
    """
    BB Squeeze Breakout — BB menyempit (squeeze) lalu harga break ke atas upper BB.
    Sinyal 'ledakan' setelah konsolidasi. Trend filter: di atas EMA50.
    """
    price = ctx["price"]; atr = ctx["atr"]; vol_ratio = ctx["vol_ratio"]
    bb_upper = ctx.get("bb_upper", 0)
    bb_width = ctx.get("bb_width", 0); bb_width_avg = ctx.get("bb_width_avg", 0)
    ema50 = ctx["ema50"]

    checklist = []

    # 1. BB squeeze (width < 80% dari rata-rata 50-bar)
    squeeze_ok = bb_width_avg > 0 and bb_width < bb_width_avg * 0.8
    checklist.append((f"BB squeeze (width {bb_width:.1f} < avg×0.8={bb_width_avg*0.8:.1f})",
                      squeeze_ok, ""))

    # 2. Harga break di atas upper BB
    break_ok = price >= bb_upper * 0.995
    checklist.append((f"Harga ≥ upper BB (Rp {bb_upper:,.0f})", break_ok, ""))

    # 3. Trend filter: di atas EMA50
    above_ema50 = price > ema50
    checklist.append(("Di atas EMA50 (trend filter)", above_ema50, ""))

    # 4. Volume surge
    vol_ok = vol_ratio >= 1.5
    checklist.append((f"Volume surge ≥1.5x ({vol_ratio}x)", vol_ok, ""))

    # 5. ADX trending
    adx_ok = ctx["adx"] >= 18
    checklist.append((f"ADX ≥18 ({ctx['adx']})", adx_ok, ""))

    # 6. RSI tidak extreme overbought
    rsi_ok = ctx["rsi"] <= 78
    checklist.append((f"RSI ≤78 ({ctx['rsi']})", rsi_ok, ""))

    # 7. CMF positif
    cmf_ok = ctx.get("cmf", 0) > 0
    checklist.append((f"CMF positif ({ctx.get('cmf', 0):.3f})", cmf_ok, ""))

    # 8. IHSG tidak bear
    regime_ok = "BEAR" not in ctx.get("regime", "").upper()
    checklist.append(("IHSG tidak bear", regime_ok, ""))

    passed = sum(1 for _, ok, _ in checklist if ok)
    quality = int(passed / len(checklist) * 100)

    if not (squeeze_ok and break_ok and above_ema50 and vol_ok):
        return None

    df = ctx["df"]
    swing_lo = float(df["Low"].squeeze().iloc[-20:].min()) if "Low" in df.columns else price * 0.97
    swing_hi = float(df["High"].squeeze().iloc[-20:].max()) if "High" in df.columns else price * 1.08
    pattern_target = round(price + bb_width, 0)  # projected: width squeeze

    return {
        "setup_type": "BB-Squeeze-Break",
        "setup_name": "BB Squeeze Breakout",
        "direction": "bullish",
        "quality": quality,
        "entry": price,
        "entry_zone_lo": round(bb_upper, 0),
        "entry_zone_hi": round(min(price, bb_upper + 0.5 * atr), 0),
        "swing_lo": swing_lo,
        "swing_hi": swing_hi,
        "pattern_target": pattern_target,
        "checklist": checklist,
        "holding_days": (5, 15),
    }


def _setup_52week_high_breakout(ctx):
    """
    52-Week High Breakout — Harga break di atas high 252 bar terakhir.
    Momentum murni: tidak ada overhead resistance, price discovery zone.
    """
    price = ctx["price"]; atr = ctx["atr"]; vol_ratio = ctx["vol_ratio"]
    df = ctx["df"]; close = df["Close"].squeeze()

    if len(close) < 60:
        return None

    lookback = min(252, len(close) - 1)
    high_n = float(close.iloc[-lookback - 1:-1].max())  # exclude today

    checklist = []

    # 1. Break N-bar high
    broke_high = price >= high_n
    checklist.append((f"Break {lookback}-bar high (Rp {high_n:,.0f})", broke_high, ""))

    # 2. Volume surge (conviction)
    vol_ok = vol_ratio >= 1.5
    checklist.append((f"Volume surge ≥1.5x ({vol_ratio}x)", vol_ok, ""))

    # 3. ADX trending
    adx_ok = ctx["adx"] >= 20
    checklist.append((f"ADX ≥20 ({ctx['adx']})", adx_ok, ""))

    # 4. Di atas EMA50 & EMA200
    above_ema50 = price > ctx["ema50"]
    above_ema200 = price > ctx["ema200"]
    checklist.append(("Di atas EMA50", above_ema50, ""))
    checklist.append(("Di atas EMA200", above_ema200, ""))

    # 5. RSI momentum zone (tidak exhausted)
    rsi_ok = 45 <= ctx["rsi"] <= 82
    checklist.append((f"RSI 45-82 (momentum, now {ctx['rsi']})", rsi_ok, ""))

    # 6. CMF positif
    cmf_ok = ctx.get("cmf", 0) > 0
    checklist.append((f"CMF positif ({ctx.get('cmf', 0):.3f})", cmf_ok, ""))

    # 7. IHSG tidak bear
    regime_ok = "BEAR" not in ctx.get("regime", "").upper()
    checklist.append(("IHSG tidak bear", regime_ok, ""))

    passed = sum(1 for _, ok, _ in checklist if ok)
    quality = int(passed / len(checklist) * 100)

    if not (broke_high and vol_ok):
        return None

    swing_lo = float(df["Low"].squeeze().iloc[-20:].min()) if "Low" in df.columns else price * 0.96
    # Pattern target: measured move dari 20-bar range
    if "Low" in df.columns:
        range_20 = float(close.iloc[-21:-1].max()) - float(df["Low"].squeeze().iloc[-21:-1].min())
    else:
        range_20 = 2 * atr
    pattern_target = price + range_20 * 0.8

    return {
        "setup_type": "52W-High-Break",
        "setup_name": f"{lookback}-Bar High Breakout (Price Discovery)",
        "direction": "bullish",
        "quality": quality,
        "entry": price,
        "entry_zone_lo": round(high_n, 0),
        "entry_zone_hi": round(min(price, high_n + 0.5 * atr), 0),
        "swing_lo": swing_lo,
        "swing_hi": None,
        "pattern_target": pattern_target,
        "checklist": checklist,
        "holding_days": (10, 30),
    }


def _setup_inside_bar_breakout(ctx):
    """
    Inside Bar Breakout — Bar kemarin inside range bar sebelumnya (mother bar),
    lalu hari ini breakout di atas mother bar high. Trend filter: di atas EMA50.
    """
    price = ctx["price"]; atr = ctx["atr"]; vol_ratio = ctx["vol_ratio"]
    ema50 = ctx["ema50"]; df = ctx["df"]

    if len(df) < 5:
        return None

    try:
        high_s = df["High"].squeeze()
        low_s  = df["Low"].squeeze()
        # bar[-3] = mother bar, bar[-2] = inside bar, bar[-1] = today
        inside_hi = _safe_float(high_s.iloc[-2])
        inside_lo = _safe_float(low_s.iloc[-2])
        mother_hi = _safe_float(high_s.iloc[-3])
        mother_lo = _safe_float(low_s.iloc[-3])
    except Exception:
        return None

    is_inside  = inside_hi <= mother_hi and inside_lo >= mother_lo
    broke_out  = price >= mother_hi * 0.998   # breakout di atas mother bar high

    checklist = []

    # 1. Inside bar pattern valid
    checklist.append(("Inside bar (bar[-2] dalam range bar[-3])", is_inside, ""))

    # 2. Breakout di atas mother bar high hari ini
    checklist.append((f"Break mother bar high (Rp {mother_hi:,.0f})", broke_out, ""))

    # 3. Trend filter: di atas EMA50
    above_ema50 = price > ema50
    checklist.append(("Di atas EMA50 (trend filter)", above_ema50, ""))

    # 4. Volume pada breakout
    vol_ok = vol_ratio >= 1.3
    checklist.append((f"Volume ≥1.3x saat breakout ({vol_ratio}x)", vol_ok, ""))

    # 5. ADX
    adx_ok = ctx["adx"] >= 18
    checklist.append((f"ADX ≥18 ({ctx['adx']})", adx_ok, ""))

    # 6. RSI tidak overbought
    rsi_ok = ctx["rsi"] <= 72
    checklist.append((f"RSI ≤72 ({ctx['rsi']})", rsi_ok, ""))

    # 7. IHSG tidak bear
    regime_ok = "BEAR" not in ctx.get("regime", "").upper()
    checklist.append(("IHSG tidak bear", regime_ok, ""))

    passed = sum(1 for _, ok, _ in checklist if ok)
    quality = int(passed / len(checklist) * 100)

    if not (is_inside and broke_out and above_ema50):
        return None

    swing_lo    = inside_lo   # SL di bawah inside bar low
    mother_range = mother_hi - mother_lo
    pattern_target = price + mother_range   # measured move
    swing_hi = float(high_s.iloc[-30:].max()) if len(high_s) >= 30 else price * 1.08

    return {
        "setup_type": "Inside-Bar-Break",
        "setup_name": "Inside Bar Breakout",
        "direction": "bullish",
        "quality": quality,
        "entry": price,
        "entry_zone_lo": round(mother_hi, 0),
        "entry_zone_hi": round(min(price, mother_hi + 0.3 * atr), 0),
        "swing_lo": swing_lo,
        "swing_hi": swing_hi,
        "pattern_target": pattern_target,
        "checklist": checklist,
        "holding_days": (3, 10),
    }


def _setup_accumulation_zone(ctx):
    """
    Accumulation Zone — Sideways di atas EMA50 dengan OBV naik + CMF positif.
    Smart money masuk diam-diam sebelum breakout. Pre-breakout entry.
    """
    price = ctx["price"]; atr = ctx["atr"]; vol_ratio = ctx["vol_ratio"]
    ema50 = ctx["ema50"]; ema20 = ctx["ema20"]
    cmf = ctx.get("cmf", 0); mfi = ctx.get("mfi", 50)
    df = ctx["df"]

    checklist = []

    # 1. Trend filter: di atas EMA50
    above_ema50 = price > ema50
    checklist.append(("Di atas EMA50 (trend filter)", above_ema50, ""))

    # 2. Sideways: ADX rendah (konsolidasi)
    adx_low = ctx["adx"] <= 25
    checklist.append((f"ADX ≤25 (sideways, now {ctx['adx']})", adx_low, ""))

    # 3. CMF positif (akumulasi / inflow)
    cmf_ok = cmf > 0.05
    checklist.append((f"CMF > 0.05 (inflow, now {cmf:.3f})", cmf_ok, ""))

    # 4. MFI moderate (tidak overbought, tidak dumping)
    mfi_ok = 30 <= mfi <= 65
    checklist.append((f"MFI 30-65 ({mfi})", mfi_ok, ""))

    # 5. Harga dekat EMA20 (dalam zona)
    near_ema20 = abs(price - ema20) <= atr * 1.0
    checklist.append((f"Harga dekat EMA20 (±1ATR, EMA20={ema20:,.0f})", near_ema20, ""))

    # 6. RSI netral (bukan overbought)
    rsi_ok = ctx["rsi"] <= 60
    checklist.append((f"RSI ≤60 ({ctx['rsi']})", rsi_ok, ""))

    # 7. OBV naik (smart money masuk)
    try:
        obv = calc_obv(df)
        obv_up = _safe_float(obv.iloc[-1]) > _safe_float(obv.iloc[-10])
    except Exception:
        obv_up = False
    checklist.append(("OBV naik dalam 10 bar (akumulasi)", obv_up, ""))

    # 8. IHSG tidak bear
    regime_ok = "BEAR" not in ctx.get("regime", "").upper()
    checklist.append(("IHSG tidak bear", regime_ok, ""))

    passed = sum(1 for _, ok, _ in checklist if ok)
    quality = int(passed / len(checklist) * 100)

    if not (above_ema50 and adx_low and cmf_ok):
        return None

    swing_lo = float(df["Low"].squeeze().iloc[-20:].min()) if "Low" in df.columns else price * 0.97
    resist   = ctx.get("resist", [])
    resists_above = sorted([r for r in resist if r > price])
    pattern_target = resists_above[0] if resists_above else price + 2.5 * atr
    swing_hi = float(df["High"].squeeze().iloc[-30:].max()) if "High" in df.columns else price * 1.08

    return {
        "setup_type": "Accumulation-Zone",
        "setup_name": "Accumulation Zone (Pre-Breakout)",
        "direction": "bullish",
        "quality": quality,
        "entry": price,
        "entry_zone_lo": round(ema20 - 0.3 * atr, 0),
        "entry_zone_hi": round(min(price, ema20 + 0.5 * atr), 0),
        "swing_lo": swing_lo,
        "swing_hi": swing_hi,
        "pattern_target": pattern_target,
        "checklist": checklist,
        "holding_days": (7, 20),
    }


def _setup_vcp(ctx):
    """
    VCP (Volatility Contraction Pattern) — Mark Minervini.
    Serangkaian kontraksi harga yang makin mengecil (depth & range makin sempit)
    di atas EMA50, volume mengering, lalu breakout dari pivot tertinggi.
    """
    price = ctx["price"]; atr = ctx["atr"]; vol_ratio = ctx["vol_ratio"]
    ema50 = ctx["ema50"]; ema200 = ctx["ema200"]
    df = ctx["df"]

    if len(df) < 60:
        return None

    try:
        close = df["Close"].squeeze()
        high_s = df["High"].squeeze()
        low_s  = df["Low"].squeeze()
        vol_s  = df["Volume"].squeeze() if "Volume" in df.columns else None
    except Exception:
        return None

    # ── 1. Deteksi 3 kontraksi dalam 60 bar terakhir ────────────────────
    # Bagi 60 bar ke 3 window masing-masing 20 bar, hitung depth tiap window
    n = min(60, len(close))
    w = n // 3
    contractions = []
    for i in range(3):
        seg_hi = float(high_s.iloc[-(n - i*w): -(i*w) if i > 0 else None].max())
        seg_lo = float(low_s.iloc[-(n - i*w): -(i*w) if i > 0 else None].min())
        depth = (seg_hi - seg_lo) / seg_hi * 100 if seg_hi > 0 else 0
        contractions.append(depth)
    # Kontraksi makin mengecil: depth[0] > depth[1] > depth[2] (terbaru = terkecil)
    contracting = (contractions[0] > contractions[1] > contractions[2]
                   and contractions[2] < contractions[0] * 0.65)

    checklist = []
    checklist.append((
        f"3 kontraksi mengecil ({contractions[0]:.1f}% → {contractions[1]:.1f}% → {contractions[2]:.1f}%)",
        contracting, "depth tiap fase makin kecil"
    ))

    # ── 2. Pivot: breakout dari high 10-bar terakhir (tightest contraction) ──
    pivot = float(high_s.iloc[-11:-1].max())
    broke_pivot = price >= pivot * 0.998
    checklist.append((f"Breakout dari pivot {pivot:,.0f}", broke_pivot, ""))

    # ── 3. Volume mengering selama kontraksi ────────────────────────────
    vol_dry = False
    if vol_s is not None and len(vol_s) >= 40:
        vol_early = float(vol_s.iloc[-40:-20].mean())
        vol_late  = float(vol_s.iloc[-20:].mean())
        vol_dry   = vol_late < vol_early * 0.85 if vol_early > 0 else False
    checklist.append(("Volume mengering selama kontraksi (late < 85% early)", vol_dry, ""))

    # ── 4. Volume surge saat breakout ───────────────────────────────────
    vol_surge = vol_ratio >= 1.5
    checklist.append((f"Volume surge ≥1.5x saat breakout ({vol_ratio}x)", vol_surge, ""))

    # ── 5. Di atas EMA50 selama kontraksi ───────────────────────────────
    above_ema50 = price > ema50
    checklist.append(("Price > EMA50 (trend filter)", above_ema50, ""))

    # ── 6. Di atas EMA200 (uptrend mayor) ───────────────────────────────
    above_ema200 = price > ema200
    checklist.append(("Price > EMA200 (major uptrend)", above_ema200, ""))

    # ── 7. Kontraksi terkecil ≤ 10% (tight base) ────────────────────────
    tight_base = contractions[2] <= 10.0
    checklist.append((f"Base terakhir ketat ≤10% ({contractions[2]:.1f}%)", tight_base, ""))

    # ── 8. ADX mulai naik (momentum building) ───────────────────────────
    adx_ok = ctx["adx"] >= 18
    checklist.append((f"ADX ≥18 ({ctx['adx']})", adx_ok, ""))

    # ── 9. IHSG tidak bear ──────────────────────────────────────────────
    regime_ok = "BEAR" not in ctx.get("regime", "").upper()
    checklist.append(("IHSG tidak bear", regime_ok, ""))

    passed = sum(1 for _, ok, _ in checklist if ok)
    quality = int(passed / len(checklist) * 100)

    # Hard requirements
    if not (contracting and broke_pivot and vol_surge and above_ema50):
        return None

    # Bonus: makin tight base = makin kuat
    if tight_base:
        quality = min(100, quality + 5)
    if above_ema200:
        quality = min(100, quality + 5)

    swing_lo = float(low_s.iloc[-20:].min())
    # Measured move: projected dari depth kontraksi pertama
    pattern_target = round(price + (contractions[0] / 100) * price * 0.5, 0)
    swing_hi = float(high_s.iloc[-60:].max())

    return {
        "setup_type":    "VCP",
        "setup_name":    f"VCP Breakout ({contractions[2]:.1f}% base)",
        "direction":     "bullish",
        "quality":       quality,
        "entry":         price,
        "entry_zone_lo": round(pivot, 0),
        "entry_zone_hi": round(min(price, pivot + 0.3 * atr), 0),
        "swing_lo":      swing_lo,
        "swing_hi":      swing_hi,
        "pattern_target": pattern_target,
        "checklist":     checklist,
        "holding_days":  (10, 30),
    }


def _setup_flat_base(ctx):
    """
    Flat Base — O'Neil / CAN SLIM style.
    Konsolidasi ketat (<15% depth) selama ≥5 minggu (≥25 bar) dekat N-bar high,
    volume mengering, lalu breakout dari base high pada volume.
    """
    price = ctx["price"]; atr = ctx["atr"]; vol_ratio = ctx["vol_ratio"]
    ema50 = ctx["ema50"]; ema200 = ctx["ema200"]
    df = ctx["df"]

    if len(df) < 40:
        return None

    try:
        close = df["Close"].squeeze()
        high_s = df["High"].squeeze()
        low_s  = df["Low"].squeeze()
        vol_s  = df["Volume"].squeeze() if "Volume" in df.columns else None
    except Exception:
        return None

    # ── 1. Base window: 25–40 bar terakhir ──────────────────────────────
    base_n = min(40, len(close) - 1)
    base_hi = float(high_s.iloc[-base_n:-1].max())
    base_lo = float(low_s.iloc[-base_n:-1].min())
    base_depth = (base_hi - base_lo) / base_hi * 100 if base_hi > 0 else 100

    # Flat = depth < 15%
    is_flat = base_depth < 15.0
    checklist = []
    checklist.append((f"Base ketat < 15% (depth {base_depth:.1f}%)", is_flat,
                      f"hi={base_hi:,.0f} lo={base_lo:,.0f}"))

    # ── 2. Near prior high — base di dekat N-bar high ───────────────────
    high_prior = float(high_s.iloc[-120:-base_n].max()) if len(high_s) >= base_n + 10 else base_hi
    near_high = base_hi >= high_prior * 0.85
    checklist.append((f"Base dekat prior high (≥85%, prior={high_prior:,.0f})", near_high, ""))

    # ── 3. Breakout dari base high ───────────────────────────────────────
    broke_base = price >= base_hi * 0.998
    checklist.append((f"Breakout dari base high Rp {base_hi:,.0f}", broke_base, ""))

    # ── 4. Volume mengering selama base ─────────────────────────────────
    vol_dry = False
    if vol_s is not None and len(vol_s) >= base_n + 10:
        vol_pre  = float(vol_s.iloc[-(base_n + 10):-base_n].mean())
        vol_base = float(vol_s.iloc[-base_n:].mean())
        vol_dry  = vol_base < vol_pre * 0.80 if vol_pre > 0 else False
    checklist.append(("Volume mengering selama base (< 80% pre-base)", vol_dry, ""))

    # ── 5. Volume surge saat breakout ───────────────────────────────────
    vol_surge = vol_ratio >= 1.4
    checklist.append((f"Volume surge ≥1.4x saat breakout ({vol_ratio}x)", vol_surge, ""))

    # ── 6. Price > EMA50 ────────────────────────────────────────────────
    above_ema50 = price > ema50
    checklist.append(("Price > EMA50", above_ema50, ""))

    # ── 7. Price > EMA200 ───────────────────────────────────────────────
    above_ema200 = price > ema200
    checklist.append(("Price > EMA200 (major uptrend)", above_ema200, ""))

    # ── 8. ADX ──────────────────────────────────────────────────────────
    adx_ok = ctx["adx"] >= 18
    checklist.append((f"ADX ≥18 ({ctx['adx']})", adx_ok, ""))

    # ── 9. RSI tidak overbought ──────────────────────────────────────────
    rsi_ok = ctx["rsi"] <= 80
    checklist.append((f"RSI ≤80 ({ctx['rsi']})", rsi_ok, ""))

    # ── 10. IHSG tidak bear ─────────────────────────────────────────────
    regime_ok = "BEAR" not in ctx.get("regime", "").upper()
    checklist.append(("IHSG tidak bear", regime_ok, ""))

    passed = sum(1 for _, ok, _ in checklist if ok)
    quality = int(passed / len(checklist) * 100)

    if not (is_flat and broke_base and vol_surge and above_ema50):
        return None

    # Bonus: sangat ketat = high conviction
    if base_depth < 8.0:
        quality = min(100, quality + 8)
    if above_ema200:
        quality = min(100, quality + 5)

    swing_lo = base_lo
    # Pattern target: base depth diproyeksikan ke atas dari breakout
    pattern_target = round(base_hi + (base_hi - base_lo), 0)
    swing_hi = float(high_s.iloc[-120:].max()) if len(high_s) >= 120 else price * 1.1

    return {
        "setup_type":    "Flat-Base",
        "setup_name":    f"Flat Base Breakout ({base_depth:.1f}% / {base_n}b)",
        "direction":     "bullish",
        "quality":       quality,
        "entry":         price,
        "entry_zone_lo": round(base_hi, 0),
        "entry_zone_hi": round(min(price, base_hi + 0.4 * atr), 0),
        "swing_lo":      swing_lo,
        "swing_hi":      swing_hi,
        "pattern_target": pattern_target,
        "checklist":     checklist,
        "holding_days":  (15, 40),
    }


# ── BEARISH SETUPS ─────────────────────────────────────────────────────────────

def _setup_rejection_downtrend(ctx):
    """Rejection at Resistance in Downtrend (bearish pullback)."""
    price = ctx["price"]; ema20 = ctx["ema20"]; ema50 = ctx["ema50"]
    ema200 = ctx["ema200"]; atr = ctx["atr"]; rsi = ctx["rsi"]
    resist = ctx["resist"]
    wk = ctx["mtf_data"].get("Weekly") if ctx.get("mtf_data") else None

    checklist = []

    wk_down = False
    if wk and wk.get("price") and wk.get("ema20"):
        wk_down = wk["price"] < wk["ema20"] and wk.get("macd_hist", 0) <= 0
    checklist.append(("Weekly downtrend (price<EMA20 & MACD≤0)", wk_down, ""))

    ema_stack = ema20 < ema50 and price < ema20
    checklist.append(("Daily EMA stack bearish (EMA20<EMA50, price<EMA20)",
                      ema_stack, ""))

    below_200 = price < ema200
    checklist.append(("Di bawah EMA200", below_200, ""))

    nearest_r = min([r for r in resist if r > price], default=None)
    near_ema20 = 0 <= (ema20 - price) <= atr * 1.2
    near_r = nearest_r is not None and (nearest_r - price) <= atr * 1.5
    in_pullback = near_ema20 or near_r
    checklist.append(("Di zona bounce (EMA20/resistance)", in_pullback,
                      "EMA20" if near_ema20 else (f"R={nearest_r:,.0f}" if near_r else "no")))

    rsi_ok = 38 <= rsi <= 62
    checklist.append((f"RSI recovered 38-62 (now {rsi})", rsi_ok, ""))

    adx_trend = ctx["adx"] >= 18
    checklist.append((f"ADX ≥18 ({ctx['adx']})", adx_trend, ""))

    regime_ok = "BULL" not in ctx.get("regime", "").upper()
    checklist.append(("IHSG tidak bull", regime_ok, ""))

    strong_bear = ctx.get("strong_bear_candle", False)
    checklist.append(("Strong bear candle (Engulfing/Shooting Star)",
                      strong_bear, ""))

    passed = sum(1 for _, ok, _ in checklist if ok)
    quality = int(passed / len(checklist) * 100)

    hard_ok = wk_down and ema_stack and in_pullback and below_200
    if not hard_ok:
        return None

    df = ctx["df"]
    swing_hi = float(df["High"].squeeze().iloc[-20:].max()) if "High" in df.columns else price * 1.03
    swing_lo = float(df["Low"].squeeze().iloc[-30:].min()) if "Low" in df.columns else price * 0.95

    return {
        "setup_type": "Rejection-Downtrend",
        "setup_name": "Rejection in Downtrend",
        "direction": "bearish",
        "quality": quality,
        "entry": price,
        "entry_zone_lo": round(price, 0),
        "entry_zone_hi": round(ema20, 0),
        "swing_lo": swing_lo,
        "swing_hi": swing_hi,
        "checklist": checklist,
        "holding_days": (5, 15),
    }


def _setup_breakdown_volume(ctx):
    """Breakdown from Support with Volume."""
    price = ctx["price"]; atr = ctx["atr"]; vol_ratio = ctx["vol_ratio"]
    support = ctx["support"]; resist = ctx["resist"]
    df = ctx["df"]; close = df["Close"].squeeze()

    checklist = []

    last_close = _safe_float(close.iloc[-1])
    prev_low_20 = float(df["Low"].squeeze().iloc[-20:-1].min()) if "Low" in df.columns else last_close
    breakdown = last_close < prev_low_20 * 0.998
    checklist.append((f"Close < low 20 bar (Rp {prev_low_20:,.0f})", breakdown, ""))

    vol_surge = vol_ratio >= 1.5
    checklist.append((f"Volume surge ≥ 1.5x ({vol_ratio}x)", vol_surge, ""))

    adx_ok = ctx["adx"] >= 18
    checklist.append((f"ADX ≥18 ({ctx['adx']})", adx_ok, ""))

    below_ema50 = price < ctx["ema50"]
    checklist.append(("Di bawah EMA50", below_ema50, ""))

    below_ema200 = price < ctx["ema200"]
    checklist.append(("Di bawah EMA200", below_ema200, ""))

    regime_ok = "BULL" not in ctx.get("regime", "").upper()
    checklist.append(("IHSG tidak bull", regime_ok, ""))

    wk = ctx.get("mtf_data", {}).get("Weekly")
    wk_ok = True
    if wk:
        wk_ok = not (wk.get("price", 0) > wk.get("ema20", 0) and
                     wk.get("macd_hist", 0) > 0)
    checklist.append(("Weekly tidak bullish", wk_ok, ""))

    nearest_s_below = max([s for s in support if s < price], default=None)
    no_floor = nearest_s_below is None or (price - nearest_s_below) / price > 0.02
    checklist.append(("Tidak ada support ≤2% di bawah", no_floor, ""))

    passed = sum(1 for _, ok, _ in checklist if ok)
    quality = int(passed / len(checklist) * 100)

    if not (breakdown and vol_surge and below_ema50):
        return None

    swing_hi = prev_low_20  # breakdown level = new resistance
    range_high_20 = float(df["High"].squeeze().iloc[-20:].max()) if "High" in df.columns else price * 1.05
    range_height = range_high_20 - prev_low_20
    pattern_target = price - range_height if range_height > 0 else None

    return {
        "setup_type": "Breakdown-Volume",
        "setup_name": "Breakdown + Volume",
        "direction": "bearish",
        "quality": quality,
        "entry": price,
        "entry_zone_lo": round(price, 0),
        "entry_zone_hi": round(prev_low_20, 0),
        "swing_lo": None,
        "swing_hi": swing_hi,
        "pattern_target": pattern_target,
        "checklist": checklist,
        "holding_days": (10, 30),
    }


def _setup_reversal_resistance(ctx):
    """Reversal from Resistance — bearish divergence + overbought + rejection."""
    price = ctx["price"]; atr = ctx["atr"]; rsi = ctx["rsi"]
    resist = ctx["resist"]
    divergence = ctx.get("divergence", "")
    strong_bear = ctx.get("strong_bear_candle", False)
    mfi = ctx.get("mfi", 50); cmf = ctx.get("cmf", 0)
    df = ctx["df"]

    nearest_r = min([r for r in resist if r > price], default=None)
    if nearest_r is None:
        return None

    at_resist = (nearest_r - price) <= atr * 1.0

    checklist = []
    checklist.append((f"Price di resistance (Rp {nearest_r:,.0f})",
                      at_resist,
                      f"Δ={((nearest_r-price)/atr):.1f} ATR"))
    checklist.append((f"RSI overbought ({rsi})", rsi > 62, ""))
    checklist.append(("Bearish RSI divergence",
                      bool(divergence and "BEARISH" in divergence), ""))
    checklist.append(("Strong bear candle (Engulfing/Shooting Star)",
                      strong_bear, ""))
    checklist.append((f"MFI overbought ({mfi})", mfi > 65, ""))
    checklist.append((f"CMF weakening ({cmf:+.3f})", cmf < 0.1, ""))
    wk = ctx.get("mtf_data", {}).get("Weekly")
    wk_ok = True
    if wk:
        wk_ok = not (wk.get("price", 0) > wk.get("ema20", 0) and
                     wk.get("macd_hist", 0) > 0)
    checklist.append(("Weekly bukan strong uptrend", wk_ok, ""))
    checklist.append(("IHSG tidak bull",
                      "BULL" not in ctx.get("regime", "").upper(), ""))

    passed = sum(1 for _, ok, _ in checklist if ok)
    quality = int(passed / len(checklist) * 100)

    hard_ok = at_resist and (rsi > 62 or "BEARISH" in (divergence or ""))
    if not hard_ok:
        return None

    swing_hi = nearest_r
    ema50 = ctx["ema50"]
    swing_lo = min(ema50, float(df["Low"].squeeze().iloc[-30:].min())) if "Low" in df.columns else price * 0.92

    return {
        "setup_type": "Reversal-Resistance",
        "setup_name": "Reversal from Resistance",
        "direction": "bearish",
        "quality": quality,
        "entry": price,
        "entry_zone_lo": round(price * 0.995, 0),
        "entry_zone_hi": round(nearest_r, 0),
        "swing_lo": swing_lo,
        "swing_hi": swing_hi,
        "checklist": checklist,
        "holding_days": (5, 15),
    }


# ── MAIN DISPATCHER ────────────────────────────────────────────────────────────

def detect_swing_setup(ctx):
    """
    Main swing setup dispatcher — trend-following only (reversal disabled).
    Runs all detectors, picks highest quality, applies per-emiten adaptive adjustments
    berbasis trendiness score & avg trend length.
    Returns best setup dict or None if no setup ≥ SWING_MIN_QUALITY.
    """
    # Trend-following focus, LONG-ONLY.
    # IDX tidak punya short selling retail → bearish setups DISABLED.
    # Reversal setups juga disabled (trend-follow murni).
    # Donchian breakout (Turtle) sebagai inti trend-follow.
    bullish_detectors = [
        _setup_donchian_breakout,
        _setup_weakness_recovery,      # P1: BoW + Golden Cross — high conviction
        _setup_vcp,                    # Minervini VCP — tightest contraction breakout
        _setup_flat_base,              # O'Neil flat base — ketat, dekat prior high
        _setup_52week_high_breakout,   # momentum price discovery
        _setup_ema200_bounce,          # institutional support
        _setup_supertrend_flip,        # direction change
        _setup_pullback_uptrend,
        _setup_breakout_volume,
        _setup_bb_squeeze_breakout,    # explosive post-squeeze
        _setup_inside_bar_breakout,    # precision entry
        _setup_golden_cross_fresh,
        _setup_ichimoku_break,
        _setup_accumulation_zone,      # pre-breakout smart money
        _setup_cup_handle,
        _setup_flag_continuation,
    ]

    candidates = []
    for fn in bullish_detectors:
        try:
            setup = fn(ctx)
            if not setup:
                continue
            # ── Adaptive per-emiten adjustments ────────────────────────────
            trendiness = ctx.get("trendiness") or {}
            t_score = trendiness.get("score", 50)
            t_label = trendiness.get("label", "MIXED")
            avg_trend_len = trendiness.get("avg_trend_len")

            # Quality boost/penalty berbasis trendiness
            if t_score >= 70:
                setup["quality"] = min(100, setup["quality"] + 5)
                setup.setdefault("checklist", []).append(
                    (f"Trendy stock (score {t_score}) — boost +5", True, "")
                )
            elif t_score < 30:
                setup["quality"] = max(0, setup["quality"] - 10)
                setup.setdefault("checklist", []).append(
                    (f"Choppy stock (score {t_score}) — penalty -10", False, "")
                )

            # Skip trend-following setups kalau sangat choppy.
            # Weakness-Recovery & Pullback-Uptrend tetap jalan (reversal bisa terjadi di choppy).
            if t_label == "CHOPPY" and setup["setup_type"] in (
                "Donchian-Break", "Breakout-Volume", "Golden-Cross",
                "Flag-Continuation", "Ichimoku-Break",
                "52W-High-Break", "BB-Squeeze-Break",
                "Inside-Bar-Break", "Supertrend-Flip",
                "VCP", "Flat-Base",
            ):
                continue

            # Override holding_days pakai avg trend episode length (6m historical)
            if avg_trend_len and isinstance(avg_trend_len, (int, float)) and avg_trend_len >= 5:
                hold_lo = max(3, int(avg_trend_len * 0.4))
                hold_hi = int(avg_trend_len * 1.2)
                if hold_hi > hold_lo:
                    setup["holding_days"] = (hold_lo, hold_hi)

            # Counter-trend setups: turunkan threshold ke 50 (dari 60).
            # Banyak checklist item (IHSG bear, weekly bearish, EMA200) akan
            # gagal secara wajar saat downtrend → quality tertekan ke 50-58.
            # User ingin setup tetap muncul selama setup itu valid secara teknis.
            _trend_state = ctx.get("trend_profile", {}).get("state", "")
            _is_counter = "DOWNTREND" in _trend_state
            _min_q = SWING_MIN_QUALITY - 10 if _is_counter else SWING_MIN_QUALITY

            if setup.get("quality", 0) >= _min_q:
                if _is_counter:
                    setup["counter_trend"] = True  # flag untuk embed
                candidates.append(setup)
        except Exception as _e:
            # Setup detector boleh fail silently
            continue

    if not candidates:
        return None

    # Pick highest quality; tie-break: prefer Donchian/Weakness-Recovery/trend-continuation
    priority = {
        "Donchian-Break":      0,
        "Weakness-Recovery":   1,
        "VCP":                 2,   # Minervini — tightest, highest conviction
        "Flat-Base":           3,   # O'Neil — tight base near high
        "52W-High-Break":      4,
        "EMA200-Bounce":       5,
        "Supertrend-Flip":     6,
        "Pullback-Uptrend":    7,
        "Breakout-Volume":     8,
        "BB-Squeeze-Break":    9,
        "Inside-Bar-Break":    10,
        "Golden-Cross":        11,
        "Ichimoku-Break":      12,
        "Accumulation-Zone":   13,
        "CupHandle":           14,
        "Flag-Continuation":   15,
    }
    candidates.sort(key=lambda s: (-s["quality"],
                                    priority.get(s["setup_type"], 99)))
    return candidates[0]


def build_swing_signal(ctx, setup, support, resist):
    """
    Build final swing signal dict dari setup + context.
    Menghitung SL/TP/RR + position sizing + signal label.
    """
    if setup is None:
        return None

    entry = setup["entry"]
    atr_v = ctx["atr"]
    sltp = _swing_sltp(
        setup_type=setup["setup_type"],
        direction=setup["direction"],
        entry=entry,
        atr_v=atr_v,
        support=support,
        resist=resist,
        swing_lo=setup.get("swing_lo"),
        swing_hi=setup.get("swing_hi"),
        pattern_target=setup.get("pattern_target"),
    )

    # Position sizing
    size = _calc_position_size(
        capital=SWING_DEFAULT_CAPITAL,
        risk_pct=SWING_DEFAULT_RISK_PCT,
        entry=entry,
        sl=sltp["sl"],
    )

    # Signal label berdasarkan quality + direction
    q = setup["quality"]
    if setup["direction"] == "bullish":
        if q >= SWING_STRONG_QUALITY:
            label = "🟢 STRONG BUY"
        else:
            label = "🟩 BUY"
    else:
        if q >= SWING_STRONG_QUALITY:
            label = "🔴 STRONG SELL"
        else:
            label = "🟥 SELL"

    return {
        "setup": setup,
        "sltp": sltp,
        "size": size,
        "label": label,
    }


def generate_signal(code):
    df=get_df(code,"1y","1d")
    if df is None or len(df)<60: return None
    close=df["Close"].squeeze(); vol=df["Volume"].squeeze(); price=_safe_float(close.iloc[-1])
    prev_close=_safe_float(close.iloc[-2]) if len(close)>1 else price
    price_chg=round(price-prev_close,2)
    price_chg_pct=round(price_chg/prev_close*100,2) if prev_close else 0
    last_date=df.index[-1].strftime("%d %b %Y") if hasattr(df.index[-1],'strftime') else ""
    # Supplement harga terbaru dari get_price() — yf.download kadang return NaN hari terakhir
    _gp = get_price(code)
    if _gp and _gp["price"] and not np.isnan(_gp["price"]):
        _gp_price = _gp["price"]
        # Jika price dari df NaN/0 atau berbeda dari get_price → data df tertinggal
        _price_stale = np.isnan(price) or price == 0 or abs(_gp_price - price) > 1
        if _price_stale:
            price = _gp_price
            prev_close = _gp.get("prev", prev_close)
            price_chg = round(_gp.get("change", price_chg), 2)
            price_chg_pct = round(_gp.get("pct", price_chg_pct), 2)
            last_date = datetime.now(WIB).strftime("%d %b %Y")
    rsi_s=calc_rsi(close); rsi_v=round(_safe_float(rsi_s.iloc[-1]),2)
    macd_l,macd_sg,macd_h=calc_macd(close)
    macd_v=round(_safe_float(macd_l.iloc[-1]),2); macd_sig=round(_safe_float(macd_sg.iloc[-1]),2)
    macd_hist=round(_safe_float(macd_h.iloc[-1]),2)
    bb_u,bb_l,bb_m=calc_bb(close)
    bb_pos=round((price-_safe_float(bb_l.iloc[-1]))/(_safe_float(bb_u.iloc[-1])-_safe_float(bb_l.iloc[-1]))*100
                 if (_safe_float(bb_u.iloc[-1])-_safe_float(bb_l.iloc[-1]))>0 else 50,1)
    bb_upper=round(_safe_float(bb_u.iloc[-1]),0); bb_lower=round(_safe_float(bb_l.iloc[-1]),0)
    stoch_k,stoch_d=calc_stoch(df); sk=round(_safe_float(stoch_k.iloc[-1]),2); sd=round(_safe_float(stoch_d.iloc[-1]),2)
    adx_s,atr_s,pdi_s,ndi_s=calc_adx(df)
    adx_v=round(_safe_float(adx_s.iloc[-1]),2); pdi_v=round(_safe_float(pdi_s.iloc[-1]),2)
    ndi_v=round(_safe_float(ndi_s.iloc[-1]),2); atr_v=round(_safe_float(atr_s.iloc[-1]),2)
    ema20=round(_safe_float(close.ewm(span=20,adjust=False).mean().iloc[-1]),2)
    ema50=round(_safe_float(close.ewm(span=50,adjust=False).mean().iloc[-1]),2)
    ema100=round(_safe_float(close.ewm(span=100,adjust=False).mean().iloc[-1]),2)
    ema200=round(_safe_float(close.ewm(span=200,adjust=False).mean().iloc[-1]),2)
    obv=calc_obv(df); obv_trend="naik" if _safe_float(obv.iloc[-1])>_safe_float(obv.iloc[-5]) else "turun"
    obv_confirm=_safe_float(obv.iloc[-1])>_safe_float(obv.ewm(span=20,adjust=False).mean().iloc[-1])
    mfi_v=round(_safe_float(calc_mfi(df).iloc[-1]),2); cmf_v=round(_safe_float(calc_cmf(df).iloc[-1]),4)
    st_trend,st_sup,st_res=calc_supertrend(df); st_bull=int(st_trend.iloc[-1])==1
    st_line=round(_safe_float(st_sup.iloc[-1]) if st_bull else _safe_float(st_res.iloc[-1]),0)
    psar_s,psar_bull=calc_psar(df); psar_v=round(_safe_float(psar_s.iloc[-1]),0)
    divergence=detect_rsi_divergence(close,rsi_s)
    candles=detect_candle_pattern(df)
    vol_avg=_safe_float(vol.iloc[-20:].mean()); vol_now=_safe_float(vol.iloc[-1])
    vol_ratio=round(vol_now/vol_avg if vol_avg else 1,2)

    # ── Estimasi Arus Dana (Accumulation/Distribution proxy) ─────────────
    _hi = df["High"].squeeze(); _lo = df["Low"].squeeze()
    _hl_range = (_hi - _lo).replace(0, np.nan)
    _clv = ((close - _lo) - (_hi - close)) / _hl_range   # Close Location Value [-1,+1]
    _clv = _clv.fillna(0)
    _money_flow = _clv * vol * close                      # daily money flow (Rp)
    mf_1d = round(_safe_float(_money_flow.iloc[-1]), 0)
    mf_5d = round(float(_money_flow.iloc[-5:].sum()), 0) if len(_money_flow) >= 5 else mf_1d
    mf_20d = round(float(_money_flow.iloc[-20:].sum()), 0) if len(_money_flow) >= 20 else mf_5d
    # Streak: berapa hari berturut-turut net inflow / outflow
    _mf_streak = 0
    if mf_1d > 0:
        for _si in range(1, min(21, len(_money_flow) + 1)):
            if _safe_float(_money_flow.iloc[-_si]) > 0: _mf_streak += 1
            else: break
    elif mf_1d < 0:
        for _si in range(1, min(21, len(_money_flow) + 1)):
            if _safe_float(_money_flow.iloc[-_si]) < 0: _mf_streak -= 1
            else: break

    resist,support=find_sr_levels(df)
    nr=min([r for r in resist if r>price],default=None)
    ns=max([s for s in support if s<price],default=None)
    # ── Indikator baru v1.5 ───────────────────────────────────────────────
    srsi_k, srsi_d = calc_stoch_rsi(close)
    ichi = calc_ichimoku(df)
    pivot = calc_pivot_points(df)

    # ── v1.6: Volatility Regime (ATR percentile + BB width) ──────────────
    atr_pctile = round(float(atr_s.rank(pct=True).iloc[-1]) * 100, 1) if len(atr_s) > 20 else 50.0
    bb_width = round((_safe_float(bb_u.iloc[-1]) - _safe_float(bb_l.iloc[-1])) /
                     _safe_float(bb_m.iloc[-1]) * 100, 2) if _safe_float(bb_m.iloc[-1]) > 0 else 0
    bb_width_avg = 0
    if len(close) >= 50:
        _bbu20 = bb_u.iloc[-50:]
        _bbl20 = bb_l.iloc[-50:]
        _bbm20 = bb_m.iloc[-50:]
        _bw_series = ((_bbu20 - _bbl20) / _bbm20.replace(0, np.nan) * 100).dropna()
        bb_width_avg = round(float(_bw_series.mean()), 2) if len(_bw_series) > 0 else bb_width
    vol_regime = ("SQUEEZE" if bb_width < bb_width_avg * 0.7 else
                  "EKSPANSI TINGGI" if bb_width > bb_width_avg * 1.5 else "NORMAL")

    # ── v1.6: Liquidity Filter ───────────────────────────────────────────
    avg_vol_20 = round(_safe_float(vol.iloc[-20:].mean()), 0)
    avg_turnover = round(avg_vol_20 * price, 0) if avg_vol_20 > 0 else 0
    liquidity_ok = avg_vol_20 >= 500_000  # minimum 500K lembar per hari
    liquidity_grade = ("🟢 Tinggi" if avg_turnover >= 10_000_000_000 else
                       "🟡 Sedang" if avg_turnover >= 1_000_000_000 else
                       "🔴 Rendah")

    # ── v1.8: Quality Filter ────────────────────────────────────────────
    # Split into HARD (block signal → SKIP with specific label) vs
    # SOFT (keep signal, only append warning). Hanya isu benar-benar fatal
    # yang di-block; likuiditas rendah & volatilitas tinggi cukup jadi warning.
    quality_ok = True            # False hanya kalau ada HARD reason
    quality_hard_label = None    # label spesifik utk SKIP (⛔ SKIP (X))
    quality_hard_reasons = []    # alasan detail (HARD)
    quality_soft_reasons = []    # alasan detail (SOFT warning)

    # HARD: gorengan (<Rp 50) — etis, jangan kasih signal sama sekali
    if price < 50:
        quality_ok = False
        quality_hard_label = quality_hard_label or "⛔ SKIP (Gorengan)"
        quality_hard_reasons.append("Harga di bawah Rp 50 — kategori gorengan, skip")
    # HARD: data historis terlalu pendek, indikator unreliable
    if len(df) < 100:
        quality_ok = False
        quality_hard_label = quality_hard_label or "⛔ SKIP (Data Kurang)"
        quality_hard_reasons.append(f"Data historis kurang ({len(df)} bar < 100)")
    # SOFT: likuiditas rendah (turnover < 1M) — signal tetap tampil + warning
    if avg_turnover < 1_000_000_000:
        quality_soft_reasons.append(
            f"Likuiditas rendah (turnover Rp {avg_turnover/1e6:,.0f} jt/hari < 1 M) — "
            f"risiko slippage, kurangi size"
        )
    # SOFT: volatilitas tinggi / ekstrem — signal TETAP tampil (user cari saham volatile)
    # Tiered: 7–10% → tinggi, >10% → ekstrem. Keduanya hanya warning.
    if price > 0 and atr_v / price > 0.10:
        quality_soft_reasons.append(
            f"Volatilitas ekstrem (ATR/price {atr_v/price*100:.1f}% > 10%) — "
            f"wide SL wajib, size ≤0.5%, monitor ketat"
        )
    elif price > 0 and atr_v / price > 0.07:
        quality_soft_reasons.append(
            f"Volatilitas tinggi (ATR/price {atr_v/price*100:.1f}%) — "
            f"perlebar SL, perkecil size"
        )

    # Legacy field utk backward-compat: gabungan hard + soft
    quality_reasons = quality_hard_reasons + quality_soft_reasons

    # ── v1.6: Confirmation Candle ────────────────────────────────────────
    candle_confirm = False
    candle_confirm_label = ""
    if len(df) >= 3:
        c_last = _safe_float(close.iloc[-1])
        o_last = _safe_float(df["Open"].squeeze().iloc[-1]) if "Open" in df.columns else c_last
        c_prev = _safe_float(close.iloc[-2])
        o_prev = _safe_float(df["Open"].squeeze().iloc[-2]) if "Open" in df.columns else c_prev
        # Bullish confirmation: candle terakhir bullish + tutup di atas open candle sebelumnya
        if c_last > o_last and c_last > o_prev:
            candle_confirm = True
            candle_confirm_label = "✅ Konfirmasi bullish"
        # Bearish confirmation for SELL
        elif c_last < o_last and c_last < o_prev:
            candle_confirm = True
            candle_confirm_label = "✅ Konfirmasi bearish"
        else:
            candle_confirm_label = "⏳ Belum ada konfirmasi candle"
    # Extra: cek pola candle reversal sebagai konfirmasi kuat
    strong_bull_candle = any(p in " ".join(candles) for p in ["Hammer", "Bullish Engulfing", "Morning Star"])
    strong_bear_candle = any(p in " ".join(candles) for p in ["Shooting Star", "Bearish Engulfing", "Evening Star"])

    # ── v1.6: MTF Quick Check (untuk integrasi scoring) ──────────────────
    mtf_penalty = 0.0
    mtf_data = {}
    for _tf_label, _tf_period, _tf_interval in [("Weekly", "1y", "1wk"), ("4H", "60d", "60m")]:
        _tf_df = get_df(code, _tf_period, _tf_interval)
        if _tf_df is not None and len(_tf_df) >= 30:
            _tf_close = _tf_df["Close"].squeeze()
            _tf_rsi = _safe_float(calc_rsi(_tf_close).iloc[-1])
            _, _, _tf_mh = calc_macd(_tf_close)
            _tf_macd_pos = _safe_float(_tf_mh.iloc[-1]) > 0
            _tf_ema20 = _safe_float(_tf_close.ewm(span=20, adjust=False).mean().iloc[-1])
            _tf_price = _safe_float(_tf_close.iloc[-1])
            _tf_bull = sum([_tf_rsi > 50, _tf_macd_pos, _tf_price > _tf_ema20])
            mtf_data[_tf_label] = {"bull": _tf_bull, "rsi": round(_tf_rsi, 1), "macd_pos": _tf_macd_pos,
                                   "price": _tf_price, "ema20": _tf_ema20, "macd_hist": _safe_float(_tf_mh.iloc[-1])}
    # Hitung penalty/bonus MTF
    mtf_bulls = sum(d["bull"] for d in mtf_data.values())
    mtf_max = len(mtf_data) * 3  # max 3 per TF
    if mtf_max > 0:
        mtf_ratio = mtf_bulls / mtf_max
        if mtf_ratio >= 0.8:
            mtf_penalty = 0.06   # bonus: semua TF selaras bullish
        elif mtf_ratio >= 0.5:
            mtf_penalty = 0.0    # netral
        elif mtf_ratio >= 0.3:
            mtf_penalty = -0.04  # penalti ringan
        else:
            mtf_penalty = -0.08  # penalti berat: higher TF berlawanan

    # ── Scoring ───────────────────────────────────────────────────────────
    _regime_str = _get_cached_regime()
    weights = get_adaptive_weights(_regime_str)
    scores={}
    scores["rsi"] = _rsi_score_adaptive(rsi_v, _regime_str)
    if macd_hist>0 and macd_v>macd_sig: scores["macd"]=1.0
    elif macd_hist>0: scores["macd"]=0.5
    elif macd_hist<0 and macd_v<macd_sig: scores["macd"]=-1.0
    elif macd_hist<0: scores["macd"]=-0.5
    else: scores["macd"]=0
    if bb_pos<20: scores["bb"]=1.0
    elif bb_pos<35: scores["bb"]=0.5
    elif bb_pos>80: scores["bb"]=-1.0
    elif bb_pos>65: scores["bb"]=-0.5
    else: scores["bb"]=0
    ema_bull=sum([price>ema20,price>ema50,price>ema100,price>ema200])
    if ema_bull==4: scores["ema"]=1.0
    elif ema_bull==3: scores["ema"]=0.5
    elif ema_bull==1: scores["ema"]=-0.5
    elif ema_bull==0: scores["ema"]=-1.0
    else: scores["ema"]=0
    if vol_ratio>1.5 and obv_confirm: scores["volume"]=1.0
    elif vol_ratio>1.2 or obv_confirm: scores["volume"]=0.5
    elif vol_ratio<0.7 and not obv_confirm: scores["volume"]=-0.5
    else: scores["volume"]=0
    if mfi_v<20: scores["mfi"]=1.0
    elif mfi_v<40: scores["mfi"]=0.5
    elif mfi_v>80: scores["mfi"]=-1.0
    elif mfi_v>60: scores["mfi"]=-0.5
    else: scores["mfi"]=0
    if cmf_v>0.1: scores["cmf"]=1.0
    elif cmf_v>0: scores["cmf"]=0.3
    elif cmf_v<-0.1: scores["cmf"]=-1.0
    elif cmf_v<0: scores["cmf"]=-0.3
    else: scores["cmf"]=0
    scores["supertrend"]=1.0 if st_bull else -1.0
    scores["psar"]=1.0 if psar_bull else -0.5
    if sk<20: scores["stoch"]=1.0
    elif sk>80: scores["stoch"]=-1.0
    else: scores["stoch"]=0
    # ADX filter — kurangi score saat sideways
    scores["adx_filter"] = 0.3 if adx_v > 25 else 0.0 if adx_v > 18 else -0.3
    # StochRSI
    if srsi_k < 20 and srsi_k > srsi_d: scores["srsi"] = 0.8
    elif srsi_k < 20: scores["srsi"] = 0.4
    elif srsi_k > 80 and srsi_k < srsi_d: scores["srsi"] = -0.8
    elif srsi_k > 80: scores["srsi"] = -0.4
    else: scores["srsi"] = 0.0
    # Ichimoku
    if ichi.get("above_cloud") is True and ichi.get("tk_bull"): scores["ichi"] = 1.0
    elif ichi.get("above_cloud") is True: scores["ichi"] = 0.5
    elif ichi.get("in_cloud"): scores["ichi"] = 0.0
    else: scores["ichi"] = -1.0

    total=sum(scores[k]*weights[k] for k in weights)
    if divergence and "BULLISH" in divergence: total+=0.05
    if divergence and "BEARISH" in divergence: total-=0.05
    # v1.6: MTF integration — bonus/penalti berdasarkan higher timeframe alignment
    total += mtf_penalty
    # v1.6: Confirmation candle bonus
    if total > 0 and (candle_confirm or strong_bull_candle): total += 0.03
    elif total < 0 and (candle_confirm or strong_bear_candle): total -= 0.03

    pct_score=round((total+1)/2*100,1)
    above_ema200=price>ema200

    # ── Signal Label ─────────────────────────────────────────────────────
    if total>=0.35: sig="🟢 STRONG BUY"
    elif total>=0.15: sig="🟩 BUY"
    elif total<=-0.35: sig="🔴 STRONG SELL"
    elif total<=-0.15: sig="🟥 SELL"
    else: sig="🟡 NETRAL"  # belum ada edge — tunggu setup, jangan entry dulu

    # ── COUNTER-TREND WARNINGS — tidak lagi hard veto ────────────────────
    # v2.2: sinyal tetap ditampilkan meskipun lawan higher TF / regime IHSG.
    # User preference: BUY signal tetap muncul kalau setup engine match,
    # walaupun market/stock masih downtrend. Counter-trend hanya jadi warning.
    veto_reasons = []   # tetap dipakai nama variabelnya utk minimize churn, tapi
                        # ISI-nya adalah warning (tidak lagi block sig ke SKIP).
    original_sig = sig
    # a) Cek Weekly MTF
    _wk = mtf_data.get("Weekly")
    if _wk:
        if "BUY" in sig and _wk["price"] < _wk["ema20"] and _wk["macd_hist"] < 0:
            veto_reasons.append("⚠️ Counter-trend: Weekly price < EMA20 & MACD histogram negatif")
        elif "SELL" in sig and _wk["price"] > _wk["ema20"] and _wk["macd_hist"] > 0:
            veto_reasons.append("⚠️ Counter-trend: Weekly price > EMA20 & MACD histogram positif")
    # b) Cek Regime IHSG
    _regime_data = _get_cached_regime_data()
    if _regime_data:
        _regime_upper = _regime_data["regime"].upper()
        if "BUY" in sig and "BEAR" in _regime_upper:
            veto_reasons.append("⚠️ Counter-trend: IHSG dalam Bear Market")
        if "BUY" in sig and not _regime_data.get("above200") and _regime_data.get("trending") and _regime_data.get("ndi", 0) > _regime_data.get("pdi", 0):
            if not any("IHSG" in v for v in veto_reasons):
                veto_reasons.append("⚠️ Counter-trend: IHSG downtrend terkonfirmasi (below EMA200, ADX trending, -DI > +DI)")
        if "SELL" in sig and "BULL" in _regime_upper:
            veto_reasons.append("⚠️ Counter-trend: IHSG dalam Bull Market")
    # NOTE: TIDAK override sig ke SKIP lagi. Warnings tetap tampil di field
    # Peringatan. Kalau setup engine match, trader bisa lihat "BUY dengan
    # caveat counter-trend" dan decide sendiri (size lebih kecil dll).

    if not quality_ok:
        # Pakai label spesifik dari quality filter (Gorengan / Data Kurang /
        # Volatilitas Ekstrem). Fallback ke legacy label kalau tidak ter-set.
        sig = quality_hard_label or "⛔ SKIP (Data Lemah)"

    # ── Smart SL/TP — S/R-aware (calc_smart_sltp) ──────────────────────
    _sltp = calc_smart_sltp(price, atr_v, support, resist)
    sl = _sltp["sl"]; tp1 = _sltp["tp1"]; tp2 = _sltp["tp2"]
    rr = _sltp["rr"]; sl_method = _sltp["sl_method"]
    tp3 = round(nr, 0) if nr and nr > tp1 else None
    # ── v2.1: Chandelier Exit — state-adaptive trailing stops ──────────────
    try:
        _tp_early = _classify_trend_profile(
            df, atr_v, adx_v, ema20, ema50, ema100, ema200, price
        )
    except Exception:
        _tp_early = {"state": "UNKNOWN"}
    try:
        _chand = _chandelier_trail(df, atr_v, _tp_early.get("state", "UNKNOWN"),
                                   direction="bullish")
        trail_sl_konservatif = _chand["konservatif"]
        trail_sl_normal      = _chand["normal"]
        trail_sl_agresif     = _chand["agresif"]
    except Exception:
        # fallback ke legacy ATR-based
        trail_sl_konservatif = round(price - 2.0*atr_v, 0)
        trail_sl_normal      = round(price - 1.5*atr_v, 0)
        trail_sl_agresif     = round(price - 1.0*atr_v, 0)
    golden20_50=ema20>ema50

    # ── v1.6: RISK METER (0–100, semakin tinggi = semakin berisiko) ──────
    risk_score = 0
    risk_factors = []
    # 1. Volatilitas tinggi
    if atr_pctile > 85:
        risk_score += 20; risk_factors.append(f"Volatilitas sangat tinggi (ATR P{atr_pctile:.0f})")
    elif atr_pctile > 70:
        risk_score += 10; risk_factors.append(f"Volatilitas tinggi (ATR P{atr_pctile:.0f})")
    elif atr_pctile < 15:
        risk_score += 5; risk_factors.append(f"Volatilitas terlalu rendah (ATR P{atr_pctile:.0f})")
    # 2. Likuiditas rendah
    if avg_turnover < 1_000_000_000:
        risk_score += 20; risk_factors.append(f"Likuiditas rendah (turnover Rp {avg_turnover/1e9:.1f}M)")
    elif avg_turnover < 5_000_000_000:
        risk_score += 8; risk_factors.append(f"Likuiditas sedang (turnover Rp {avg_turnover/1e9:.1f}M)")
    # 3. MTF berlawanan
    if mtf_penalty <= -0.08:
        risk_score += 18; risk_factors.append("MTF weekly+4H berlawanan arah")
    elif mtf_penalty <= -0.04:
        risk_score += 10; risk_factors.append("MTF sebagian berlawanan")
    # 4. Tidak ada konfirmasi candle
    if "BUY" in sig and not candle_confirm and not strong_bull_candle:
        risk_score += 10; risk_factors.append("Belum ada konfirmasi candle bullish")
    elif "SELL" in sig and not candle_confirm and not strong_bear_candle:
        risk_score += 10; risk_factors.append("Belum ada konfirmasi candle bearish")
    # 5. Dekat resistance (untuk BUY) / dekat support (untuk SELL)
    if "BUY" in sig and nr and (nr - price) / price < 0.02:
        risk_score += 12; risk_factors.append(f"Sangat dekat resistance Rp {nr:,.0f}")
    elif "BUY" in sig and nr and (nr - price) / price < 0.04:
        risk_score += 6; risk_factors.append(f"Dekat resistance Rp {nr:,.0f}")
    if "SELL" in sig and ns and (price - ns) / price < 0.02:
        risk_score += 12; risk_factors.append(f"Sangat dekat support Rp {ns:,.0f}")
    # 6. ADX sideways
    if adx_v < 15:
        risk_score += 12; risk_factors.append(f"ADX {adx_v} — sangat sideways")
    elif adx_v < 20:
        risk_score += 6; risk_factors.append(f"ADX {adx_v} — sideways")
    # 7. Confluence rendah
    _tmp_conf = calc_confluence({
        "rsi":rsi_v,"macd_hist":macd_hist,"price":price,"ema200":ema200,"ema50":ema50,
        "st_bull":st_bull,"psar_bull":psar_bull,"cmf":round(cmf_v,3),
        "obv_confirm":obv_confirm,"adx":adx_v,
    }, ichi, srsi_k, srsi_d)
    if _tmp_conf < 4:
        risk_score += 10; risk_factors.append(f"Confluence rendah ({_tmp_conf}/12)")
    elif _tmp_conf < 6:
        risk_score += 4
    # 8. BB squeeze (potensi breakout eksplosif = risiko)
    if vol_regime == "SQUEEZE":
        risk_score += 5; risk_factors.append("BB squeeze — potensi breakout besar")
    elif vol_regime == "EKSPANSI TINGGI":
        risk_score += 8; risk_factors.append("BB ekspansi tinggi — volatilitas meningkat")
    # 9. R:R buruk
    if rr < 1.0 and rr > 0:
        risk_score += 10; risk_factors.append(f"R:R buruk (1:{rr})")
    elif rr < 1.5 and rr > 0:
        risk_score += 4

    risk_score = min(100, max(0, risk_score))
    risk_level = ("🟢 RENDAH" if risk_score <= 25 else
                  "🟡 SEDANG" if risk_score <= 45 else
                  "🟠 TINGGI" if risk_score <= 65 else
                  "🔴 SANGAT TINGGI")

    # ── Confluence Score ─────────────────────────────────────────────────
    _tmp = {
        "rsi":rsi_v,"macd_hist":macd_hist,"price":price,"ema200":ema200,"ema50":ema50,
        "st_bull":st_bull,"psar_bull":psar_bull,"cmf":round(cmf_v,3),
        "obv_confirm":obv_confirm,"adx":adx_v,
    }
    confluence_breakdown = calc_confluence_breakdown(_tmp, ichi, srsi_k, srsi_d)
    confluence = sum(p for _, p in confluence_breakdown)

    # ── Warning flags ────────────────────────────────────────────────────
    warnings = list(quality_reasons) + list(veto_reasons)
    if "BUY" in sig:
        if price < ema200:
            warnings.append("Di bawah EMA200 — downtrend, sinyal BUY kurang valid")
        if adx_v < 18:
            warnings.append(f"ADX {adx_v} — sideways/tanpa trend, rawan whipsaw")
        if not st_bull:
            warnings.append("Supertrend bearish — konfirmasi trend belum ada")
        if vol_ratio < 0.8:
            warnings.append(f"Volume lemah ({vol_ratio}x avg) — minat beli rendah")
        if nr and (nr - price) / price < 0.015:
            warnings.append(f"Dekat resistance Rp {nr:,.0f} — hati-hati rejection")
        if cmf_v < -0.05:
            warnings.append(f"CMF {cmf_v:+.3f} — uang keluar (distribusi)")
        if not candle_confirm and not strong_bull_candle:
            warnings.append("Belum ada konfirmasi candle bullish — tunggu candle berikutnya")
        if not liquidity_ok:
            warnings.append(f"Likuiditas rendah (avg vol {avg_vol_20:,.0f}) — risiko slippage")
        if mtf_penalty < 0:
            warnings.append("Higher timeframe (weekly/4H) belum konfirmasi arah BUY")
    elif "SELL" in sig:
        if price > ema200:
            warnings.append("Di atas EMA200 — uptrend, sinyal SELL bisa prematur")
        if adx_v < 18:
            warnings.append(f"ADX {adx_v} — sideways, sinyal kurang valid")
        if ns and (price - ns) / price < 0.015:
            warnings.append(f"Dekat support Rp {ns:,.0f} — bisa bounce")
        if not candle_confirm and not strong_bear_candle:
            warnings.append("Belum ada konfirmasi candle bearish")
        if not liquidity_ok:
            warnings.append(f"Likuiditas rendah (avg vol {avg_vol_20:,.0f}) — risiko slippage")
        if mtf_penalty < 0:
            warnings.append("Higher timeframe (weekly/4H) belum konfirmasi arah SELL")

    # ── Best Entry & Reason ────────────────────────────────────────────
    # Gunakan arah raw score (total) agar NETRAL yang condong bullish/bearish
    # tetap dapat best entry, konsisten dengan logika fullchart.
    # Prioritas: swing S/R (price-action real) > EMA20 > Supertrend > BB Lower.
    # Swing level dapat jangkauan lebih longgar karena kualitasnya lebih tinggi.
    best_entry = price
    best_entry_hi = price
    best_entry_reason = "Harga saat ini"
    _be_max_dist       = max(3.0 * atr_v, price * 0.06)  # jangkauan standar
    _be_max_dist_swing = max(5.0 * atr_v, price * 0.08)  # longgar utk swing S/R
    # Ambang konfluensi: level lain yang berdekatan dengan pemenang dalam 1.5%
    _confluence_band = price * 0.015

    def _pick_best(cands):
        """Pilih kandidat prioritas tertinggi; deteksi konfluensi dgn level lain."""
        if not cands:
            return None, None
        # cands: list of (priority, level, label_base)
        cands.sort(key=lambda x: x[0])  # priority kecil = lebih tinggi
        top_pri, top_level, top_label = cands[0]
        # Cari level lain (prioritas berbeda) yg berdekatan → konfluensi
        confluence_labels = []
        for pri, lvl, lbl in cands[1:]:
            if abs(lvl - top_level) <= _confluence_band:
                confluence_labels.append(lbl)
        if confluence_labels:
            extras = " + ".join(confluence_labels)
            return top_level, f"{top_label} (konfluensi: {extras})"
        return top_level, top_label

    if total >= 0:  # condong bullish (termasuk NETRAL yg condong positif)
        candidates = []
        # Priority 1: swing support (price-action real, jarak longgar)
        if ns and 0 < (price - ns) <= _be_max_dist_swing:
            candidates.append((1, ns, f"Pullback ke support Rp {ns:,.0f}"))
        # Priority 2: EMA20 (dynamic support, trend-following)
        if ema20 < price and 0 < (price - ema20) <= _be_max_dist:
            candidates.append((2, round(ema20, 0), f"Pullback ke EMA20 Rp {ema20:,.0f}"))
        # Priority 3: Supertrend line (trailing dynamic)
        if st_bull and st_line < price and 0 < (price - st_line) <= _be_max_dist:
            candidates.append((3, round(st_line, 0), f"Pantul dari Supertrend Rp {st_line:,.0f}"))
        # Priority 4: BB Lower (mean-reversion, last resort)
        if bb_lower < price and 0 < (price - bb_lower) <= _be_max_dist:
            candidates.append((4, round(bb_lower, 0), f"Sentuh BB lower Rp {bb_lower:,.0f}"))
        lvl, lbl = _pick_best(candidates)
        if lvl is not None:
            best_entry, best_entry_reason = lvl, lbl
        else:
            best_entry_reason = "Entry di harga saat ini (belum ada pullback level)"
    else:  # condong bearish
        candidates = []
        # Priority 1: swing resistance (price-action real, jarak longgar)
        if nr and 0 < (nr - price) <= _be_max_dist_swing:
            candidates.append((1, nr, f"Tunggu bounce ke resistance Rp {nr:,.0f}"))
        # Priority 2: EMA20 (dynamic resistance)
        if ema20 > price and 0 < (ema20 - price) <= _be_max_dist:
            candidates.append((2, round(ema20, 0), f"Tunggu retest EMA20 Rp {ema20:,.0f}"))
        # Priority 3: BB Upper (mean-reversion, last resort)
        if bb_upper > price and 0 < (bb_upper - price) <= _be_max_dist:
            candidates.append((3, round(bb_upper, 0), f"Retest BB upper Rp {bb_upper:,.0f}"))
        lvl, lbl = _pick_best(candidates)
        if lvl is not None:
            best_entry, best_entry_reason = lvl, lbl
        else:
            best_entry_reason = "Entry di harga saat ini (tidak ada bounce level)"

    # ── v2.0: Swing Setup Engine ───────────────────────────────────────
    # Build context dict dari semua indikator yg sudah di-compute, lalu run
    # setup detectors. Kalau ditemukan setup berkualitas, override sinyal utama
    # dengan output setup-specific (entry/SL/TP/label).
    # ── v2.1: Trend Profile + Trendiness (per-emiten adaptive) ────────────
    # _tp_early sudah dihitung untuk Chandelier Exit; reuse di sini.
    _trend_profile = _tp_early if isinstance(_tp_early, dict) else {"state": "UNKNOWN", "label": "Unknown"}
    try:
        _trendiness = _calc_trendiness_score(df, lookback=126)
    except Exception:
        _trendiness = {"score": 50, "label": "MIXED", "avg_trend_len": None}

    _swing_ctx = {
        "code": code, "df": df, "price": price, "atr": atr_v,
        "ema20": ema20, "ema50": ema50, "ema100": ema100, "ema200": ema200,
        "rsi": rsi_v, "macd_hist": macd_hist, "adx": adx_v,
        "vol_ratio": vol_ratio, "avg_vol_20": avg_vol_20,
        "support": support, "resist": resist,
        "bb_upper": bb_upper, "bb_lower": bb_lower,
        "bb_width": bb_width, "bb_width_avg": bb_width_avg,
        "st_bull": st_bull, "st_line": st_line,
        "psar_bull": psar_bull,
        "mfi": mfi_v, "cmf": cmf_v,
        "divergence": divergence, "candles": candles,
        "strong_bull_candle": strong_bull_candle,
        "strong_bear_candle": strong_bear_candle,
        "mtf_data": mtf_data,
        "regime": _regime_str,
        "ichi": ichi,
        "mf_5d": mf_5d, "mf_20d": mf_20d,
        # v2.1: trend-following adaptive context
        "trend_profile": _trend_profile,
        "trendiness": _trendiness,
        "_st_series": st_trend,   # pre-computed, untuk _setup_supertrend_flip
    }
    swing_setup = None
    swing_build = None
    # v2.2: Setup engine jalan selama data quality OK (hard quality filter).
    # Counter-trend warnings (veto_reasons) TIDAK lagi memblokir setup engine —
    # user ingin BUY signal tetap muncul kalau setup match, meski masih downtrend.
    if quality_ok:
        try:
            swing_setup = detect_swing_setup(_swing_ctx)
            if swing_setup:
                swing_build = build_swing_signal(_swing_ctx, swing_setup,
                                                 support, resist)
        except Exception:
            swing_setup = None
            swing_build = None

    # Override sinyal utama kalau setup terdeteksi
    if swing_build:
        _sb = swing_build
        sig = _sb["label"]
        sl = _sb["sltp"]["sl"]
        tp1 = _sb["sltp"]["tp1"]
        tp2 = _sb["sltp"]["tp2"]
        rr = _sb["sltp"]["rr"]
        sl_method = _sb["sltp"]["sl_reason"]
        # Entry = midpoint zona kalau bullish, atau current price
        _sp = _sb["setup"]
        best_entry = _sp.get("entry_zone_lo", _sp.get("entry", price))
        best_entry_hi = _sp.get("entry_zone_hi", best_entry)
        best_entry_reason = f"{_sp['setup_name']} (Q={_sp['quality']})"

    # ── v2.0: IDX-specific context (selalu compute, untuk info tambahan) ───
    _ara_arb = _detect_ara_arb(df)
    _rs = _calc_relative_strength(code)
    _gap_info = _detect_recent_gap(df, days=20, threshold=0.03)
    # Foreign flow label dari mf data yg sudah ada
    if mf_5d > 0 and mf_20d > 0:
        _ff_label = "🟢 Akumulasi"
    elif mf_5d < 0 and mf_20d < 0:
        _ff_label = "🔴 Distribusi"
    elif mf_5d > 0 and mf_20d < 0:
        _ff_label = "🔄 Reversal Inflow"
    elif mf_5d < 0 and mf_20d > 0:
        _ff_label = "🔄 Reversal Outflow"
    else:
        _ff_label = "⚪ Netral"

    # Warning tambahan dari IDX context
    if _ara_arb.get("note"):
        warnings.append(_ara_arb["note"])
    if _gap_info["has_gap"]:
        _recent_gap = _gap_info["gaps"][-1]
        if _recent_gap["bars_ago"] <= 5:
            warnings.append(
                f"Gap {_recent_gap['direction']} {_recent_gap['pct']}% "
                f"({_recent_gap['bars_ago']} bar lalu) — perhatikan fill"
            )

    return {
        "code":code.upper(),"price":price,"prev_close":prev_close,"price_chg":price_chg,
        "price_chg_pct":price_chg_pct,"last_date":last_date,
        "signal":sig,"score":pct_score,"raw_score":round(total,3),
        "rsi":rsi_v,"macd":macd_v,"macd_hist":macd_hist,"macd_sig":macd_sig,
        "bb_pos":bb_pos,"bb_upper":bb_upper,"bb_lower":bb_lower,
        "ema20":ema20,"ema50":ema50,"ema100":ema100,"ema200":ema200,
        "ema_bull":ema_bull,"golden20_50":golden20_50,"above_ema200":above_ema200,
        "stoch_k":sk,"stoch_d":sd,"adx":adx_v,"pdi":pdi_v,"ndi":ndi_v,
        "mfi":mfi_v,"cmf":round(cmf_v,3),"st_bull":st_bull,"st_line":st_line,
        "psar":psar_v,"psar_bull":psar_bull,"obv_trend":obv_trend,"obv_confirm":obv_confirm,
        "vol_ratio":vol_ratio,"atr":atr_v,"tp1":tp1,"tp2":tp2,"tp3":tp3,"sl":sl,"rr":rr,
        "sl_method":sl_method,
        "trail_konservatif":trail_sl_konservatif,"trail_normal":trail_sl_normal,
        "trail_agresif":trail_sl_agresif,
        "srsi_k":srsi_k,"srsi_d":srsi_d,"ichi":ichi,"confluence":confluence,
        "confluence_breakdown":confluence_breakdown,
        "divergence":divergence,"candles":candles,"resist":resist[:3],"support":support[:3],
        "warnings":warnings,
        "best_entry":best_entry,"best_entry_hi":best_entry_hi,"best_entry_reason":best_entry_reason,
        # v1.6 risk data
        "risk_score":risk_score,"risk_level":risk_level,"risk_factors":risk_factors,
        "atr_pctile":atr_pctile,"bb_width":bb_width,"vol_regime":vol_regime,
        "liquidity_grade":liquidity_grade,"avg_turnover":avg_turnover,"avg_vol_20":avg_vol_20,
        "liquidity_ok":liquidity_ok,
        "candle_confirm":candle_confirm,"candle_confirm_label":candle_confirm_label,
        "strong_bull_candle":strong_bull_candle,"strong_bear_candle":strong_bear_candle,
        "mtf_penalty":mtf_penalty,"mtf_data":mtf_data,
        # v2.2: vetoed → False selalu (counter-trend tidak lagi block sinyal).
        # veto_reasons tetap dipakai field journal untuk back-compat, tapi isinya
        # sekarang adalah counter-trend warnings.
        "vetoed":False,"original_sig":original_sig,"veto_reasons":veto_reasons,
        "counter_trend_warnings":veto_reasons,
        "quality_ok":quality_ok,"quality_reasons":quality_reasons,
        "quality_hard_label":quality_hard_label,
        "quality_hard_reasons":quality_hard_reasons,
        "quality_soft_reasons":quality_soft_reasons,
        # Estimasi arus dana
        "mf_1d":mf_1d,"mf_5d":mf_5d,"mf_20d":mf_20d,"mf_streak":_mf_streak,
        # Pivot Points
        "pivot":pivot,
        # v2.0: Swing Setup Engine output
        "swing_setup": swing_setup,  # dict atau None
        "swing_build": swing_build,  # dict (label, sltp, size) atau None
        # v2.0: IDX-specific context
        "foreign_flow_label": _ff_label,
        "relative_strength": _rs,
        "ara_arb": _ara_arb,
        "recent_gap": _gap_info,
        # v2.1: Trend-following per-emiten
        "trend_profile": _trend_profile,
        "trendiness": _trendiness,
    }

def mtf_signal(code):
    results={}
    for label,period,interval in [("Daily","6mo","1d"),("Weekly","1y","1wk"),("4H","60d","60m")]:
        df=get_df(code,period,interval)
        if df is None or len(df)<30: results[label]=None; continue
        close=df["Close"].squeeze()
        rsi_v=_safe_float(calc_rsi(close).iloc[-1]); _,_,mh=calc_macd(close); mh_v=_safe_float(mh.iloc[-1])
        ema20=_safe_float(close.ewm(span=20,adjust=False).mean().iloc[-1])
        ema50=_safe_float(close.ewm(span=50,adjust=False).mean().iloc[-1]); price=_safe_float(close.iloc[-1])
        bull=(rsi_v>50)+(mh_v>0)+(price>ema20)+(price>ema50)
        results[label]={"rsi":round(rsi_v,1),"macd_pos":mh_v>0,"above_ema":price>ema20,"bull_count":bull,"price":price}
    return results

def analyze_sr(code):
    df=get_df(code,"1y")
    if df is None or len(df)<30: return None
    close=df["Close"].squeeze(); high=df["High"].squeeze(); low=df["Low"].squeeze()
    volume=df["Volume"].squeeze(); price=_safe_float(close.iloc[-1])
    resist,support=find_sr_levels(df)
    nr=min([r for r in resist if r>price],default=None)
    ns=max([s for s in support if s<price],default=None)
    dr=round((nr-price)/price*100,2) if nr else None
    ds=round((price-ns)/price*100,2) if ns else None
    h52=round(_safe_float(high.iloc[-252:].max()) if len(df)>=252 else _safe_float(high.max()),0)
    l52=round(_safe_float(low.iloc[-252:].min()) if len(df)>=252 else _safe_float(low.min()),0)
    vol_ratio=round(_safe_float(volume.iloc[-1])/_safe_float(volume.iloc[-20:].mean()),2)
    price_pct=round((price-_safe_float(low.min()))/(_safe_float(high.max())-_safe_float(low.min()))*100,1)
    if nr and dr and dr<=2: zona="⚠️ Mendekati Resistance"
    elif ns and ds and ds<=2: zona="⚠️ Mendekati Support"
    elif price>=h52*0.98: zona="🏆 Area 52-Week High"
    elif price<=l52*1.02: zona="📉 Area 52-Week Low"
    else: zona="📊 Di Tengah Range"
    return {"code":code.upper(),"price":price,"resist":resist[:4],"support":support[:4],
            "nr":nr,"ns":ns,"dr":dr,"ds":ds,"h52":h52,"l52":l52,
            "vol_ratio":vol_ratio,"price_pct":price_pct,"zona":zona}

# ═══════════════════════════════════════════════════════════════════════════════
# CHART GENERATOR (mplfinance dark theme)
# ═══════════════════════════════════════════════════════════════════════════════
def generate_chart(code, period="3mo", interval=None):
    if interval is None:
        interval = "1wk" if period in ("3y","5y") else "1d"
    df = get_df(code, period=period, interval=interval)
    if df is None or len(df)<20: return None
    close = df["Close"].squeeze()
    ema20  = close.ewm(span=20,  adjust=False).mean()
    ema50  = close.ewm(span=50,  adjust=False).mean()
    ema100 = close.ewm(span=100, adjust=False).mean()
    ema200 = close.ewm(span=200, adjust=False).mean()
    rsi    = calc_rsi(close)
    macd_l,macd_sg,macd_h = calc_macd(close)
    bb_u,bb_l,bb_m = calc_bb(close)
    st_trend,st_sup,st_res = calc_supertrend(df)
    st_line = pd.Series(np.where(st_trend==1, st_sup, st_res), index=df.index)
    st_colors = ['#00e676' if v==1 else '#ff1744' for v in st_trend]

    # Bollinger Band sebagai fill
    apds = [
        mpf.make_addplot(ema20,  color='#4fc3f7', width=1.0, label='EMA20'),
        mpf.make_addplot(ema50,  color='#ffb300', width=1.0, label='EMA50'),
        mpf.make_addplot(ema100, color='#ce93d8', width=1.0, label='EMA100'),
        mpf.make_addplot(ema200, color='#ef9a9a', width=1.5, label='EMA200'),
        mpf.make_addplot(bb_u,   color='#546e7a', width=0.7, linestyle='--', label='BB Upper'),
        mpf.make_addplot(bb_l,   color='#546e7a', width=0.7, linestyle='--', label='BB Lower'),
        mpf.make_addplot(st_line,color='#00bcd4', width=1.0, linestyle=':', label='Supertrend'),
        # RSI Panel
        mpf.make_addplot(rsi, panel=2, color='#80cbc4', width=1.2,
                         ylim=(0,100), ylabel='RSI'),
        mpf.make_addplot(pd.Series(70, index=df.index), panel=2, color='#ef5350',
                         linestyle='--', width=0.7, alpha=0.6),
        mpf.make_addplot(pd.Series(30, index=df.index), panel=2, color='#66bb6a',
                         linestyle='--', width=0.7, alpha=0.6),
        # MACD Panel
        mpf.make_addplot(macd_l,  panel=3, color='#4fc3f7', width=1.0, ylabel='MACD'),
        mpf.make_addplot(macd_sg, panel=3, color='#ffb300', width=1.0),
        mpf.make_addplot(macd_h,  panel=3, type='bar',
                         color=['#00e676' if v>=0 else '#ef5350' for v in macd_h],),
    ]

    style = mpf.make_mpf_style(
        base_mpf_style='nightclouds',
        facecolor='#1c1b19', gridcolor='#2d2c2a',
        figcolor='#171614',  edgecolor='#393836',
        rc={'font.size':8, 'axes.labelcolor':'#cdccca',
            'xtick.color':'#797876','ytick.color':'#797876',
            'figure.titlesize':11, 'figure.titleweight':'bold'}
    )

    buf = io.BytesIO()
    period_label = {"1mo":"1 Bulan","3mo":"3 Bulan","6mo":"6 Bulan","1y":"1 Tahun","ytd":"YTD","3y":"3 Tahun","5y":"5 Tahun"}.get(period,period)
    fig, axes = mpf.plot(
        df, type='candle', style=style, addplot=apds,
        volume=True, panel_ratios=(4,1.2,1.2,1.2),
        title=f'\n  {code.upper()}  —  {period_label}  |  SignalBot IDX v2.0.6',
        figsize=(13, 9), returnfig=True,
        volume_panel=1, tight_layout=False,
    )
    # Legend manual di panel utama
    legend_items = [
        mpatches.Patch(color='#4fc3f7', label='EMA20'),
        mpatches.Patch(color='#ffb300', label='EMA50'),
        mpatches.Patch(color='#ce93d8', label='EMA100'),
        mpatches.Patch(color='#ef9a9a', label='EMA200'),
        mpatches.Patch(color='#546e7a', label='BB'),
        mpatches.Patch(color='#00bcd4', label='Supertrend'),
    ]
    axes[0].legend(handles=legend_items, loc='upper left', fontsize=7,
                   facecolor='#1c1b19', edgecolor='#393836',
                   labelcolor='#cdccca', framealpha=0.85)
    fig.savefig(buf, format='png', dpi=130, bbox_inches='tight', facecolor='#171614')
    plt.close(fig)
    buf.seek(0)
    return buf

# ═══════════════════════════════════════════════════════════════════════════════
# BUTTONS VIEW
# ═══════════════════════════════════════════════════════════════════════════════
class SignalView(ui.View):
    def __init__(self, code: str):
        super().__init__(timeout=300)
        self.code = code

    @ui.button(label="📈 Chart", style=discord.ButtonStyle.primary)
    async def chart_btn(self, interaction: discord.Interaction, button: ui.Button):
        await interaction.response.defer(thinking=True)
        buf, _, _ = await asyncio.to_thread(generate_full_chart, self.code, "6mo")
        if buf is None:
            await interaction.followup.send(f"❌ Chart **{self.code}** tidak tersedia", ephemeral=True); return
        file = discord.File(buf, filename=f"{self.code}_fullchart.png")
        await interaction.followup.send(file=file)

    @ui.button(label="📐 S&R", style=discord.ButtonStyle.secondary)
    async def sr_btn(self, interaction: discord.Interaction, button: ui.Button):
        await interaction.response.defer(thinking=True)
        r = await asyncio.to_thread(analyze_sr, self.code)
        if r is None:
            await interaction.followup.send(f"❌ Data S/R **{self.code}** tidak tersedia", ephemeral=True); return
        await interaction.followup.send(embed=sr_embed(r))

    @ui.button(label="🕐 MTF", style=discord.ButtonStyle.secondary)
    async def mtf_btn(self, interaction: discord.Interaction, button: ui.Button):
        await interaction.response.defer(thinking=True)
        r = await asyncio.to_thread(mtf_signal, self.code)
        now = datetime.now(WIB).strftime("%d %b %Y %H:%M WIB")
        e = discord.Embed(title=f"🕐 Multi-Timeframe — {self.code}", color=0x4f98a3, timestamp=datetime.now())
        icons = {"Daily":"📅","Weekly":"📆","4H":"⏰"}; bulls=0
        for tf,d in r.items():
            if d is None: e.add_field(name=f"{icons[tf]} {tf}", value="❌ Data tidak tersedia", inline=True); continue
            b=d['bull_count']; bulls+=b
            trend="🟢 BULLISH" if b>=3 else "🔴 BEARISH" if b<=1 else "🟡 NETRAL"
            e.add_field(name=f"{icons[tf]} {tf}",
                value=f"{trend} ({b}/4)\nRSI: **{d['rsi']}** | MACD: {'📈' if d['macd_pos'] else '📉'}\nEMA20: {'✅' if d['above_ema'] else '❌'}",
                inline=True)
        overall=("🟢 KUAT BULLISH" if bulls>=9 else "🟩 BULLISH" if bulls>=6 else
                 "🔴 KUAT BEARISH" if bulls<=3 else "🟥 BEARISH" if bulls<=5 else "🟡 MIXED")
        e.add_field(name="📊 Konsensus MTF", value=f"**{overall}** (total bull: {bulls}/12)", inline=False)
        e.set_footer(text=f"SignalBot IDX v2.0.6 • {now} • ⚠️ Edukatif")
        await interaction.followup.send(embed=e)

    @ui.button(label="🔎 Detail", style=discord.ButtonStyle.secondary)
    async def detail_btn(self, interaction: discord.Interaction, button: ui.Button):
        """Tampilkan breakdown indikator lengkap (verbose embed lama)."""
        await interaction.response.defer(thinking=True)
        r = await asyncio.to_thread(generate_signal, self.code)
        if r is None:
            await interaction.followup.send(f"❌ Data **{self.code}** tidak tersedia", ephemeral=True); return
        await interaction.followup.send(embed=signal_detail_embed(r))

    @ui.button(label="🔄 Scan Sektor", style=discord.ButtonStyle.success)
    async def scan_sector_btn(self, interaction: discord.Interaction, button: ui.Button):
        await interaction.response.defer(thinking=True)
        sektor = next((k for k,v in SEKTOR_MAP.items() if self.code in v), None)
        if sektor is None:
            await interaction.followup.send(f"❌ **{self.code}** tidak ditemukan di sektor manapun", ephemeral=True); return
        codes = SEKTOR_MAP[sektor]
        results=[]
        for c in codes:
            r = await asyncio.to_thread(generate_signal, c)
            if r: results.append(r)
        results.sort(key=lambda x:x["score"], reverse=True)
        now=datetime.now(WIB).strftime("%d %b %Y %H:%M WIB")
        e=discord.Embed(title=f"🔍 Sektor {sektor.title()} ({len(codes)} saham)",
            description=now, color=0x4f98a3, timestamp=datetime.now())
        for r in results:
            e.add_field(name=f"{r['signal']} {r['code']}",
                value=f"Rp {r['price']:,.0f} | Skor **{r['score']}%**\nTP1: {r['tp1']:,.0f} | SL: {r['sl']:,.0f}",
                inline=True)
        await interaction.followup.send(embed=e)

class FAView(ui.View):
    def __init__(self, code: str):
        super().__init__(timeout=300)
        self.code = code

    @ui.button(label="📈 Chart", style=discord.ButtonStyle.primary)
    async def chart_btn(self, interaction: discord.Interaction, button: ui.Button):
        await interaction.response.defer(thinking=True)
        buf = await asyncio.to_thread(generate_chart, self.code, "3mo")
        if buf is None:
            await interaction.followup.send(f"❌ Chart **{self.code}** tidak tersedia", ephemeral=True); return
        await interaction.followup.send(
            content=f"📊 **{self.code}** — Candlestick 3 Bulan",
            file=discord.File(buf, filename=f"{self.code}_chart.png"))

    @ui.button(label="📊 Signal TA", style=discord.ButtonStyle.secondary)
    async def signal_btn(self, interaction: discord.Interaction, button: ui.Button):
        await interaction.response.defer(thinking=True)
        r = await asyncio.to_thread(generate_signal, self.code)
        if r is None:
            await interaction.followup.send(f"❌ Data signal **{self.code}** tidak tersedia", ephemeral=True); return
        await interaction.followup.send(embed=signal_embed(r), view=SignalView(self.code))
        await log_signal_to_journal(r, interaction.client)

    @ui.button(label="📰 News", style=discord.ButtonStyle.secondary)
    async def news_btn(self, interaction: discord.Interaction, button: ui.Button):
        await interaction.response.defer(thinking=True)
        news = await asyncio.to_thread(get_emiten_news, self.code, 5)
        e = discord.Embed(title=f"📋 News — {self.code}", color=0x4f98a3, timestamp=datetime.now())
        e.add_field(name="", value=fmt_news(news), inline=False)
        e.set_footer(text=f"SignalBot IDX v2.0.6 • {datetime.now(WIB).strftime('%d %b %Y %H:%M WIB')}")
        await interaction.followup.send(embed=e)

    @ui.button(label="🔬 FA Sektor", style=discord.ButtonStyle.success)
    async def fa_sector_btn(self, interaction: discord.Interaction, button: ui.Button):
        await interaction.response.defer(thinking=True)
        sektor = next((k for k, v in SEKTOR_MAP.items() if self.code in v), None)
        if sektor is None:
            await interaction.followup.send(f"❌ **{self.code}** tidak ada di sektor manapun", ephemeral=True); return
        codes = SEKTOR_MAP[sektor]
        results = []
        for c in codes:
            r = await asyncio.to_thread(get_fundamental, c)
            if r:
                fa = analyze_fundamental(r)
                results.append((r, fa))
        results.sort(key=lambda x: x[1]["score"], reverse=True)
        e = discord.Embed(
            title=f"🔬 FA Sektor {sektor.title()} — {len(codes)} saham",
            description=datetime.now(WIB).strftime("%d %b %Y %H:%M WIB"),
            color=0x4f98a3, timestamp=datetime.now())
        for r, fa in results:
            e.add_field(
                name=f"{fa['verdict'].split(' ')[0]} {r['code']} — {fa['score']}pt",
                value=f"P/E: {_x(r.get('pe'))} | P/B: {_x(r.get('pb'))}\nROE: {_pct(r.get('roe'))} | Margin: {_pct(r.get('net_margin'))}",
                inline=True)
        e.set_footer(text="⚠️ Bukan rekomendasi investasi")
        await interaction.followup.send(embed=e)


# ═══════════════════════════════════════════════════════════════════════════════
# STRATEGY LAB — Backtest berbagai strategi TA
# ═══════════════════════════════════════════════════════════════════════════════

LAB_STRATEGIES = {
    "ema_cross": {
        "name": "EMA Crossover (20/50)",
        "desc": "Buy saat EMA20 cross di atas EMA50, sell saat cross di bawah",
        "emoji": "📈",
    },
    "rsi_reversal": {
        "name": "RSI Mean Reversion",
        "desc": "Buy saat RSI < 30 (oversold), exit saat RSI > 65 atau hit SL",
        "emoji": "🔄",
    },
    "macd_momentum": {
        "name": "MACD Momentum",
        "desc": "Buy saat MACD histogram cross positif + signal line, exit saat negatif",
        "emoji": "📊",
    },
    "bb_bounce": {
        "name": "Bollinger Band Bounce",
        "desc": "Buy saat harga sentuh lower BB + RSI < 40, exit upper BB atau SL",
        "emoji": "🎯",
    },
    "supertrend_follow": {
        "name": "Supertrend Trend Follow",
        "desc": "Buy saat Supertrend flip bullish, exit saat flip bearish",
        "emoji": "🚀",
    },
    "stochrsi_oversold": {
        "name": "StochRSI Oversold Bounce",
        "desc": "Buy saat StochRSI K < 20 & cross di atas D, exit K > 80",
        "emoji": "⚡",
    },
    "live_signal": {
        "name": "Live Signal (Simplified)",
        "desc": "Replica scoring bot: EMA, RSI, MACD, BB, Supertrend, ADX — threshold ≥+2",
        "emoji": "🤖",
    },
    "pullback_uptrend": {
        "name": "Pullback in Uptrend",
        "desc": "EMA stack bullish (20>50>100) + RSI 38-62 + harga pullback ke EMA20 — highest edge IDX",
        "emoji": "🔵",
    },
    "donchian_break": {
        "name": "Donchian Breakout (Turtle)",
        "desc": "Close > 20-day Donchian high + volume ≥1.2x, exit saat close < 10-day Donchian low",
        "emoji": "🐢",
    },
    "breakout_volume": {
        "name": "Breakout + Volume",
        "desc": "Close > 20-bar high setelah BB squeeze + volume surge ≥1.5x",
        "emoji": "💥",
    },
    "weakness_recovery": {
        "name": "Weakness Recovery",
        "desc": "Koreksi ≥5% dari 20-bar high + fresh golden cross EMA20×EMA50 dalam 7 bar",
        "emoji": "♻️",
    },
}

# ── IDX Transaction Costs ────────────────────────────────────────────────────
IDX_FEE_BUY   = 0.0015   # 0.15% broker fee beli
IDX_FEE_SELL   = 0.0025   # 0.25% broker fee jual
IDX_SLIPPAGE   = 0.0015   # 0.15% slippage estimate


DEFAULT_LABMATRIX_STOCKS = ["BBCA", "TLKM", "ASII", "ANTM", "UNVR",
                            "GOTO", "ADRO", "ICBP"]

_RATING_ORDER = ["F", "D", "C", "B", "A", "A+"]


def _apply_costs(entry_price, exit_price):
    """Hitung net exit price setelah biaya transaksi IDX.
    Returns (net_entry, net_exit, total_cost_pct).
    """
    net_entry = entry_price * (1 + IDX_FEE_BUY + IDX_SLIPPAGE)
    net_exit  = exit_price  * (1 - IDX_FEE_SELL - IDX_SLIPPAGE)
    cost_pct  = round(((net_entry - entry_price) / entry_price +
                       (exit_price - net_exit) / exit_price) * 100, 3)
    return net_entry, net_exit, cost_pct


def _cap_rating(r, cap):
    """Cap rating agar tidak melebihi batas."""
    r_idx = _RATING_ORDER.index(r) if r in _RATING_ORDER else 0
    cap_idx = _RATING_ORDER.index(cap) if cap in _RATING_ORDER else 5
    return _RATING_ORDER[min(r_idx, cap_idx)]


def _compute_risk_metrics_and_rating(results, wr, exp, total_return, max_dd):
    """Hitung risk-adjusted metrics dan honest rating.
    Return dict of extra stats fields.
    """
    # ── Calmar ratio ─────────────────────────────────────────────────
    calmar = round(total_return / abs(max_dd), 2) if max_dd != 0 else 0

    # ── Sharpe-like (per-trade, simplified) ──────────────────────────
    all_gains = [r["gain"] for r in results]
    if len(all_gains) >= 2:
        mean_gain = statistics.mean(all_gains)
        stdev_gain = statistics.stdev(all_gains)
        sharpe_simple = round(mean_gain / stdev_gain, 2) if stdev_gain > 0 else 0
    else:
        sharpe_simple = 0

    # ── Sortino-like (downside deviation only) ───────────────────────
    downside_gains = [g for g in all_gains if g < 0]
    if len(downside_gains) >= 2:
        downside_dev = statistics.stdev(downside_gains)
        sortino_simple = round(statistics.mean(all_gains) / downside_dev, 2) if downside_dev > 0 else 0
    else:
        sortino_simple = 0

    # ── Sample quality ───────────────────────────────────────────────
    n = len(results)
    if n >= 30:   sample_quality = "OK"
    elif n >= 20: sample_quality = "BORDERLINE"
    elif n >= 10: sample_quality = "WEAK"
    else:         sample_quality = "UNRELIABLE"

    # ── Survivability ────────────────────────────────────────────────
    dd_abs = abs(max_dd)
    if dd_abs > 35:   survivability = "POOR"
    elif dd_abs > 25: survivability = "RISKY"
    elif dd_abs > 15: survivability = "ACCEPTABLE"
    else:             survivability = "GOOD"

    # ── Honest rating ────────────────────────────────────────────────
    # Hard caps
    if sample_quality == "UNRELIABLE":    max_allowed = "C"
    elif sample_quality == "WEAK":        max_allowed = "B"
    elif sample_quality == "BORDERLINE":  max_allowed = "A"
    else:                                 max_allowed = "A+"

    if survivability == "POOR":   dd_cap = "C"
    elif survivability == "RISKY": dd_cap = "B"
    else:                          dd_cap = "A+"

    # Base rating dari Calmar (risk-adjusted)
    if calmar >= 3 and wr >= 55 and exp > 0.5:   base_rating = "A+"
    elif calmar >= 2 and wr >= 50 and exp > 0.3:  base_rating = "A"
    elif calmar >= 1.5 and wr >= 45 and exp > 0:  base_rating = "B"
    elif calmar >= 1 and exp > 0:                  base_rating = "C"
    elif total_return > 0:                         base_rating = "D"
    else:                                          base_rating = "F"

    rating = _cap_rating(_cap_rating(base_rating, max_allowed), dd_cap)

    rating_reasons = []
    if base_rating != rating:
        if max_allowed != "A+" and _RATING_ORDER.index(max_allowed) < _RATING_ORDER.index(base_rating):
            rating_reasons.append(f"sample {n} trades ({sample_quality})")
        if dd_cap != "A+" and _RATING_ORDER.index(dd_cap) < _RATING_ORDER.index(base_rating):
            rating_reasons.append(f"max DD {max_dd}% ({survivability})")

    return {
        "calmar": calmar, "sharpe_simple": sharpe_simple, "sortino_simple": sortino_simple,
        "sample_quality": sample_quality, "survivability": survivability,
        "rating": rating, "base_rating": base_rating, "rating_reasons": rating_reasons,
    }


def _run_lab_backtest_v1_legacy(code, period, strategy):
    """LEGACY v1 — tanpa biaya transaksi, entry di close[i]. Disimpan untuk perbandingan."""
    df = get_df(code, period, "1d")
    if df is None or len(df) < 60:
        return None, None, None

    close = df["Close"].squeeze()
    high  = df["High"].squeeze()
    low   = df["Low"].squeeze()
    vol   = df["Volume"].squeeze()

    rsi_s = calc_rsi(close)
    macd_l, macd_sg, macd_h = calc_macd(close)
    bb_u, bb_l, bb_m = calc_bb(close)
    ema20_s  = close.ewm(span=20,  adjust=False).mean()
    ema50_s  = close.ewm(span=50,  adjust=False).mean()
    ema200_s = close.ewm(span=200, adjust=False).mean()
    atr_s    = calc_atr(df)
    st_s, _, _ = calc_supertrend(df)
    srsi_k_s, srsi_d_s = calc_stoch_rsi_series(close)
    vol_avg_s = vol.rolling(20).mean()

    results   = []
    equity    = [100.0]
    position  = None
    hold_days = 0
    MAX_HOLD  = {"3mo": 10, "6mo": 15, "1y": 22, "2y": 30, "3y": 44}.get(period, 22)

    warmup = min(200, len(df) - 20)
    if warmup < 30:
        return None, None, None

    for i in range(warmup, len(df)):
        p   = _safe_float(close.iloc[i])
        dt  = str(df.index[i])[:10]
        h_v = _safe_float(high.iloc[i])
        l_v = _safe_float(low.iloc[i])
        atr_v = _safe_float(atr_s.iloc[i])

        if atr_v != atr_v or atr_v <= 0:
            continue

        if position is not None:
            hold_days += 1
            if l_v <= position["sl"]:
                gain = round((position["sl"] - position["entry"]) / position["entry"] * 100, 2)
                results.append({"outcome": "loss", "gain": gain, "entry": position["entry"],
                                "exit": position["sl"], "date_in": position["date"],
                                "date_out": dt, "hold": hold_days, "exit_reason": "hit SL"})
                equity.append(equity[-1] * (1 + gain / 100))
                position = None; hold_days = 0; continue
            elif h_v >= position["tp"]:
                gain = round((position["tp"] - position["entry"]) / position["entry"] * 100, 2)
                results.append({"outcome": "win", "gain": gain, "entry": position["entry"],
                                "exit": position["tp"], "date_in": position["date"],
                                "date_out": dt, "hold": hold_days, "exit_reason": "hit TP"})
                equity.append(equity[-1] * (1 + gain / 100))
                position = None; hold_days = 0; continue
            elif hold_days >= MAX_HOLD:
                gain = round((p - position["entry"]) / position["entry"] * 100, 2)
                results.append({"outcome": "win" if gain > 0 else "loss", "gain": gain,
                                "entry": position["entry"], "exit": p,
                                "date_in": position["date"], "date_out": dt,
                                "hold": hold_days, "exit_reason": "max hold"})
                equity.append(equity[-1] * (1 + gain / 100))
                position = None; hold_days = 0; continue

            exit_signal = False
            if strategy == "ema_cross":
                if _safe_float(ema20_s.iloc[i]) < _safe_float(ema50_s.iloc[i]):
                    exit_signal = True
            elif strategy == "rsi_reversal":
                if _safe_float(rsi_s.iloc[i]) > 65:
                    exit_signal = True
            elif strategy == "macd_momentum":
                if _safe_float(macd_h.iloc[i]) < 0:
                    exit_signal = True
            elif strategy == "bb_bounce":
                if p >= _safe_float(bb_u.iloc[i]):
                    exit_signal = True
            elif strategy == "supertrend_follow":
                if int(st_s.iloc[i]) != 1:
                    exit_signal = True
            elif strategy == "stochrsi_oversold":
                if _safe_float(srsi_k_s.iloc[i]) > 80:
                    exit_signal = True

            if exit_signal:
                gain = round((p - position["entry"]) / position["entry"] * 100, 2)
                results.append({"outcome": "win" if gain > 0 else "loss", "gain": gain,
                                "entry": position["entry"], "exit": p,
                                "date_in": position["date"], "date_out": dt,
                                "hold": hold_days, "exit_reason": "signal exit"})
                equity.append(equity[-1] * (1 + gain / 100))
                position = None; hold_days = 0
            continue

        entry_signal = False
        if strategy == "ema_cross":
            ema20_now  = _safe_float(ema20_s.iloc[i])
            ema50_now  = _safe_float(ema50_s.iloc[i])
            ema20_prev = _safe_float(ema20_s.iloc[i - 1])
            ema50_prev = _safe_float(ema50_s.iloc[i - 1])
            if ema20_now != ema20_now or ema50_now != ema50_now:
                continue
            if ema20_prev <= ema50_prev and ema20_now > ema50_now:
                vol_now = _safe_float(vol.iloc[i])
                vol_a = _safe_float(vol_avg_s.iloc[i]) if not pd.isna(vol_avg_s.iloc[i]) else vol_now
                if vol_a > 0 and vol_now / vol_a >= 0.8:
                    entry_signal = True
        elif strategy == "rsi_reversal":
            rsi_v = _safe_float(rsi_s.iloc[i])
            rsi_prev = _safe_float(rsi_s.iloc[i - 1])
            if rsi_v != rsi_v:
                continue
            if rsi_prev < 30 and rsi_v >= 30 and rsi_v < 40:
                entry_signal = True
            elif rsi_v < 28:
                entry_signal = True
        elif strategy == "macd_momentum":
            mh_now  = _safe_float(macd_h.iloc[i])
            mh_prev = _safe_float(macd_h.iloc[i - 1])
            macd_v  = _safe_float(macd_l.iloc[i])
            msig_v  = _safe_float(macd_sg.iloc[i])
            if mh_now != mh_now:
                continue
            if mh_prev <= 0 and mh_now > 0 and macd_v > msig_v:
                entry_signal = True
        elif strategy == "bb_bounce":
            bbl_v = _safe_float(bb_l.iloc[i])
            rsi_v = _safe_float(rsi_s.iloc[i])
            if bbl_v != bbl_v or rsi_v != rsi_v:
                continue
            if p <= bbl_v * 1.005 and rsi_v < 40:
                entry_signal = True
        elif strategy == "supertrend_follow":
            st_now  = int(st_s.iloc[i])
            st_prev = int(st_s.iloc[i - 1]) if i > 0 else 0
            if st_prev != 1 and st_now == 1:
                entry_signal = True
        elif strategy == "stochrsi_oversold":
            srsi_k = _safe_float(srsi_k_s.iloc[i])
            srsi_d = _safe_float(srsi_d_s.iloc[i])
            srsi_k_prev = _safe_float(srsi_k_s.iloc[i - 1])
            srsi_d_prev = _safe_float(srsi_d_s.iloc[i - 1])
            if srsi_k != srsi_k:
                continue
            if srsi_k < 25 and srsi_k_prev <= srsi_d_prev and srsi_k > srsi_d:
                entry_signal = True

        if entry_signal:
            sl_mult = 1.5
            tp_mult = 2.5 if strategy in ("ema_cross", "supertrend_follow") else 2.0
            sl = round(p - sl_mult * atr_v, 0)
            tp = round(p + tp_mult * atr_v, 0)
            position = {"entry": p, "sl": sl, "tp": tp, "date": dt}
            hold_days = 0

    if position is not None:
        p  = _safe_float(close.iloc[-1])
        dt = str(df.index[-1])[:10]
        gain = round((p - position["entry"]) / position["entry"] * 100, 2)
        results.append({"outcome": "win" if gain > 0 else "loss", "gain": gain,
                        "entry": position["entry"], "exit": p,
                        "date_in": position["date"], "date_out": dt + " (open)",
                        "hold": hold_days, "exit_reason": "still open"})
        equity.append(equity[-1] * (1 + gain / 100))

    if not results:
        return None, None, None

    wins   = [r for r in results if r["outcome"] == "win"]
    losses = [r for r in results if r["outcome"] == "loss"]
    wr     = round(len(wins) / len(results) * 100, 1)
    avg_g  = round(sum(r["gain"] for r in wins) / len(wins), 2) if wins else 0
    avg_l  = round(sum(r["gain"] for r in losses) / len(losses), 2) if losses else 0
    exp    = round((wr / 100 * avg_g) + ((1 - wr / 100) * avg_l), 2)
    pf     = round(abs(avg_g * len(wins)) / abs(avg_l * len(losses)), 2) if losses and avg_l != 0 else 999
    avg_hold = round(sum(r["hold"] for r in results) / len(results), 1)
    eq_final = 100.0
    for r in results:
        eq_final *= (1 + r["gain"] / 100)
    total_return = round(eq_final - 100, 2)
    pk = 100.0; max_dd = 0; cur = 100.0
    for r in results:
        cur *= (1 + r["gain"] / 100)
        if cur > pk: pk = cur
        dd = (cur - pk) / pk * 100
        if dd < max_dd: max_dd = dd
    max_dd = round(max_dd, 2)
    max_win_streak = max_loss_streak = cur_streak = 0; last_out = None
    for r in results:
        if r["outcome"] == last_out:
            cur_streak += 1
        else:
            cur_streak = 1; last_out = r["outcome"]
        if last_out == "win": max_win_streak = max(max_win_streak, cur_streak)
        else: max_loss_streak = max(max_loss_streak, cur_streak)
    if wr >= 60 and exp > 0.5 and pf >= 1.5: rating = "A+"
    elif wr >= 55 and exp > 0 and pf >= 1.2: rating = "A"
    elif wr >= 50 and exp > 0: rating = "B"
    elif wr >= 45: rating = "C"
    else: rating = "D"

    stats = {
        "total": len(results), "wins": len(wins), "losses": len(losses),
        "wr": wr, "avg_g": avg_g, "avg_l": avg_l, "exp": exp, "pf": pf,
        "avg_hold": avg_hold, "total_return": total_return, "max_dd": max_dd,
        "max_win_streak": max_win_streak, "max_loss_streak": max_loss_streak,
        "rating": rating, "equity": equity,
    }
    return results, None, stats  # No chart for legacy


def _run_lab_backtest(code, period, strategy):
    """Jalankan backtest v2 — realistic: next-bar entry, gap handling, biaya IDX.
    Return (results, chart_buf, stats).
    """
    df = get_df(code, period, "1d")
    if df is None or len(df) < 60:
        return None, None, None

    close  = df["Close"].squeeze()
    high   = df["High"].squeeze()
    low    = df["Low"].squeeze()
    opn    = df["Open"].squeeze()
    vol    = df["Volume"].squeeze()

    # ── Pre-compute indikator ────────────────────────────────────────
    rsi_s = calc_rsi(close)
    macd_l, macd_sg, macd_h = calc_macd(close)
    bb_u, bb_l, bb_m = calc_bb(close)
    ema20_s  = close.ewm(span=20,  adjust=False).mean()
    ema50_s  = close.ewm(span=50,  adjust=False).mean()
    ema100_s = close.ewm(span=100, adjust=False).mean()
    ema200_s = close.ewm(span=200, adjust=False).mean()
    atr_s    = calc_atr(df)
    st_s, _, _ = calc_supertrend(df)
    srsi_k_s, srsi_d_s = calc_stoch_rsi_series(close)
    vol_avg_s = vol.rolling(20).mean()
    adx_s, _, _, _ = calc_adx(df)
    # ── Series untuk swing setups ────────────────────────────────────
    donch_hi20_s  = close.shift(1).rolling(20).max()   # 20-day high exclude today (no lookahead)
    donch_lo10_s  = close.shift(1).rolling(10).min()   # 10-day low exclude today (Turtle exit)
    high20_s      = df["High"].shift(1).rolling(20).max() if "High" in df.columns else donch_hi20_s
    bb_width_s    = ((bb_u - bb_l) / bb_m.replace(0, np.nan) * 100)
    bb_width_avg_s = bb_width_s.rolling(50).mean()

    results       = []
    equity        = [100.0]
    equity_gross  = [100.0]   # tanpa biaya, untuk perbandingan
    position      = None
    pending_entry = None      # sinyal hari ini, entry besok di open
    hold_days     = 0
    total_costs   = 0.0       # akumulasi biaya %
    MAX_HOLD  = {"3mo": 10, "6mo": 15, "1y": 22, "2y": 30, "3y": 44}.get(period, 22)

    warmup = min(200, len(df) - 20)
    if warmup < 30:
        return None, None, None

    for i in range(warmup, len(df)):
        p     = _safe_float(close.iloc[i])
        o_v   = _safe_float(opn.iloc[i])
        dt    = str(df.index[i])[:10]
        h_v   = _safe_float(high.iloc[i])
        l_v   = _safe_float(low.iloc[i])
        atr_v = _safe_float(atr_s.iloc[i])

        if atr_v != atr_v or atr_v <= 0:
            continue

        # ── Pending entry: masuk di open hari ini ────────────────────
        if pending_entry is not None and position is None:
            entry_price = o_v  # next-bar entry di open
            sl_mult = pending_entry["sl_mult"]
            tp_mult = pending_entry["tp_mult"]
            atr_at_signal = pending_entry["atr"]
            sl = round(entry_price - sl_mult * atr_at_signal, 0)
            tp = round(entry_price + tp_mult * atr_at_signal, 0)
            if sl >= entry_price or tp <= entry_price:
                pending_entry = None
                continue
            position = {"entry": entry_price, "sl": sl, "tp": tp,
                        "date": dt, "raw_entry": entry_price}
            hold_days = 0
            pending_entry = None

        # ── Exit logic ───────────────────────────────────────────────
        if position is not None:
            hold_days += 1
            exit_price = None
            exit_reason = None

            # Gap handling: open melewati SL/TP → fill di open
            if o_v <= position["sl"]:
                exit_price = o_v  # gap down lewat SL
                exit_reason = "gap SL"
            elif o_v >= position["tp"]:
                exit_price = o_v  # gap up lewat TP
                exit_reason = "gap TP"
            elif l_v <= position["sl"]:
                exit_price = position["sl"]
                exit_reason = "hit SL"
            elif h_v >= position["tp"]:
                exit_price = position["tp"]
                exit_reason = "hit TP"
            elif hold_days >= MAX_HOLD:
                exit_price = p
                exit_reason = "max hold"
            else:
                # Strategy-specific exit
                exit_signal = False
                if strategy == "ema_cross":
                    if _safe_float(ema20_s.iloc[i]) < _safe_float(ema50_s.iloc[i]):
                        exit_signal = True
                elif strategy == "rsi_reversal":
                    if _safe_float(rsi_s.iloc[i]) > 65:
                        exit_signal = True
                elif strategy == "macd_momentum":
                    if _safe_float(macd_h.iloc[i]) < 0:
                        exit_signal = True
                elif strategy == "bb_bounce":
                    if p >= _safe_float(bb_u.iloc[i]):
                        exit_signal = True
                elif strategy == "supertrend_follow":
                    if int(st_s.iloc[i]) != 1:
                        exit_signal = True
                elif strategy == "stochrsi_oversold":
                    if _safe_float(srsi_k_s.iloc[i]) > 80:
                        exit_signal = True
                elif strategy == "live_signal":
                    # Exit saat skor berubah negatif (≤ -1)
                    _ls_score = _lab_live_score(i, close, rsi_s, macd_h, bb_l, bb_u,
                                                ema20_s, ema50_s, ema200_s, st_s, adx_s)
                    if _ls_score <= -1:
                        exit_signal = True
                elif strategy == "pullback_uptrend":
                    # Exit saat harga tutup di bawah EMA20 (trend entry-level support rusak)
                    if p < _safe_float(ema20_s.iloc[i]):
                        exit_signal = True
                elif strategy == "donchian_break":
                    # Turtle exit: close < 10-day Donchian low
                    _dlo10 = _safe_float(donch_lo10_s.iloc[i])
                    if _dlo10 == _dlo10 and p < _dlo10:
                        exit_signal = True
                elif strategy == "breakout_volume":
                    # Exit saat Supertrend flip bearish
                    if int(st_s.iloc[i]) != 1:
                        exit_signal = True
                elif strategy == "weakness_recovery":
                    # Exit saat EMA20 turun kembali di bawah EMA50 (reversal gagal)
                    if _safe_float(ema20_s.iloc[i]) < _safe_float(ema50_s.iloc[i]):
                        exit_signal = True
                if exit_signal:
                    exit_price = p
                    exit_reason = "signal exit"

            if exit_price is not None:
                # Hitung gross & net gain
                gross_gain = round((exit_price - position["entry"]) / position["entry"] * 100, 2)
                _, net_exit, cost_pct = _apply_costs(position["entry"], exit_price)
                net_gain = round((net_exit - position["entry"] * (1 + IDX_FEE_BUY + IDX_SLIPPAGE))
                                 / (position["entry"] * (1 + IDX_FEE_BUY + IDX_SLIPPAGE)) * 100, 2)
                total_costs += cost_pct
                outcome = "win" if net_gain > 0 else "loss"

                results.append({
                    "outcome": outcome, "gain": net_gain, "gross_gain": gross_gain,
                    "cost": cost_pct, "entry": position["entry"], "exit": exit_price,
                    "date_in": position["date"], "date_out": dt,
                    "hold": hold_days, "exit_reason": exit_reason,
                })
                equity.append(equity[-1] * (1 + net_gain / 100))
                equity_gross.append(equity_gross[-1] * (1 + gross_gain / 100))
                position = None; hold_days = 0
                continue

            continue  # masih hold, skip entry logic

        # ── Entry logic per strategi (sinyal hari ini → entry besok) ──
        entry_signal = False

        if strategy == "ema_cross":
            ema20_now  = _safe_float(ema20_s.iloc[i])
            ema50_now  = _safe_float(ema50_s.iloc[i])
            ema20_prev = _safe_float(ema20_s.iloc[i - 1])
            ema50_prev = _safe_float(ema50_s.iloc[i - 1])
            if ema20_now != ema20_now or ema50_now != ema50_now:
                continue
            if ema20_prev <= ema50_prev and ema20_now > ema50_now:
                vol_now = _safe_float(vol.iloc[i])
                vol_a = _safe_float(vol_avg_s.iloc[i]) if not pd.isna(vol_avg_s.iloc[i]) else vol_now
                if vol_a > 0 and vol_now / vol_a >= 0.8:
                    entry_signal = True

        elif strategy == "rsi_reversal":
            rsi_v = _safe_float(rsi_s.iloc[i])
            rsi_prev = _safe_float(rsi_s.iloc[i - 1])
            if rsi_v != rsi_v:
                continue
            if rsi_prev < 30 and rsi_v >= 30 and rsi_v < 40:
                entry_signal = True
            elif rsi_v < 28:
                entry_signal = True

        elif strategy == "macd_momentum":
            mh_now  = _safe_float(macd_h.iloc[i])
            mh_prev = _safe_float(macd_h.iloc[i - 1])
            macd_v  = _safe_float(macd_l.iloc[i])
            msig_v  = _safe_float(macd_sg.iloc[i])
            if mh_now != mh_now:
                continue
            if mh_prev <= 0 and mh_now > 0 and macd_v > msig_v:
                entry_signal = True

        elif strategy == "bb_bounce":
            bbl_v = _safe_float(bb_l.iloc[i])
            rsi_v = _safe_float(rsi_s.iloc[i])
            if bbl_v != bbl_v or rsi_v != rsi_v:
                continue
            if p <= bbl_v * 1.005 and rsi_v < 40:
                entry_signal = True

        elif strategy == "supertrend_follow":
            st_now  = int(st_s.iloc[i])
            st_prev = int(st_s.iloc[i - 1]) if i > 0 else 0
            if st_prev != 1 and st_now == 1:
                entry_signal = True

        elif strategy == "stochrsi_oversold":
            srsi_k = _safe_float(srsi_k_s.iloc[i])
            srsi_d = _safe_float(srsi_d_s.iloc[i])
            srsi_k_prev = _safe_float(srsi_k_s.iloc[i - 1])
            srsi_d_prev = _safe_float(srsi_d_s.iloc[i - 1])
            if srsi_k != srsi_k:
                continue
            if srsi_k < 25 and srsi_k_prev <= srsi_d_prev and srsi_k > srsi_d:
                entry_signal = True

        elif strategy == "live_signal":
            _ls_score = _lab_live_score(i, close, rsi_s, macd_h, bb_l, bb_u,
                                        ema20_s, ema50_s, ema200_s, st_s, adx_s)
            if _ls_score >= 2:
                entry_signal = True

        elif strategy == "pullback_uptrend":
            # EMA stack bullish + price pullback ke EMA20 + RSI cooled
            _e20  = _safe_float(ema20_s.iloc[i])
            _e50  = _safe_float(ema50_s.iloc[i])
            _e100 = _safe_float(ema100_s.iloc[i])
            _e200 = _safe_float(ema200_s.iloc[i])
            _rsi  = _safe_float(rsi_s.iloc[i])
            _atv  = _safe_float(atr_s.iloc[i])
            if _e20 != _e20 or _e50 != _e50 or _rsi != _rsi:
                continue
            _ema_stack = _e20 > _e50 > _e100 and p > _e20
            _above200  = p > _e200
            _near_ema20 = 0 <= (p - _e20) <= _atv * 1.2
            _vol_ok = (_safe_float(vol.iloc[i]) /
                       (_safe_float(vol_avg_s.iloc[i]) or 1)) <= 2.5
            if _ema_stack and _above200 and _near_ema20 and 38 <= _rsi <= 62 and _vol_ok:
                entry_signal = True

        elif strategy == "donchian_break":
            # Close > 20-day Donchian high + volume ≥1.2x + channel width ≥3%
            _dhi20 = _safe_float(donch_hi20_s.iloc[i])
            if _dhi20 != _dhi20 or _dhi20 <= 0:
                continue
            _dlo20 = _safe_float(close.shift(1).rolling(20).min().iloc[i])
            _ch_width = (_dhi20 - _dlo20) / _dlo20 * 100 if _dlo20 > 0 else 0
            _vol_a = _safe_float(vol_avg_s.iloc[i])
            _vol_r = _safe_float(vol.iloc[i]) / (_vol_a if _vol_a > 0 else 1)
            if p > _dhi20 and _vol_r >= 1.2 and _ch_width >= 3.0:
                entry_signal = True

        elif strategy == "breakout_volume":
            # Close > 20-bar high setelah squeeze + volume ≥1.5x
            _hi20 = _safe_float(high20_s.iloc[i])
            _bw   = _safe_float(bb_width_s.iloc[i])
            _bwa  = _safe_float(bb_width_avg_s.iloc[i])
            _vol_a = _safe_float(vol_avg_s.iloc[i])
            _vol_r = _safe_float(vol.iloc[i]) / (_vol_a if _vol_a > 0 else 1)
            if _hi20 != _hi20 or _bwa != _bwa:
                continue
            # Cek squeeze di 5-10 bar lalu
            _was_squeeze = False
            if i >= 10 and _bwa > 0:
                _past_bw = _safe_float(bb_width_s.iloc[i - 5:i - 1].mean())
                _was_squeeze = _past_bw < _bwa * 0.85
            if p > _hi20 and _vol_r >= 1.5 and _was_squeeze:
                entry_signal = True

        elif strategy == "weakness_recovery":
            # Koreksi ≥5% dari 20-bar high + EMA20 baru saja golden cross EMA50 (≤7 bar)
            _hi20 = _safe_float(high20_s.iloc[i]) if "High" in df.columns else p
            _e20  = _safe_float(ema20_s.iloc[i])
            _e50  = _safe_float(ema50_s.iloc[i])
            if _hi20 != _hi20 or _e20 != _e20 or _e50 != _e50:
                continue
            _depth = (_hi20 - p) / _hi20 * 100 if _hi20 > 0 else 0
            _has_weakness = _depth >= 5.0
            # Cek fresh golden cross dalam 7 bar terakhir
            _fresh_cross = False
            for _k in range(1, min(8, i)):
                _c = _safe_float(ema20_s.iloc[i - _k]) > _safe_float(ema50_s.iloc[i - _k])
                _pr = _safe_float(ema20_s.iloc[i - _k - 1]) > _safe_float(ema50_s.iloc[i - _k - 1])
                if _c and not _pr:
                    _fresh_cross = True
                    break
            if _has_weakness and _fresh_cross and p > _e20 > _e50:
                entry_signal = True

        if entry_signal and i + 1 < len(df):
            sl_mult = 1.5
            tp_mult = {
                "ema_cross":          2.5,
                "supertrend_follow":  2.5,
                "live_signal":        2.5,
                "donchian_break":     3.0,   # trend following = TP lebih jauh
                "breakout_volume":    2.5,
                "pullback_uptrend":   2.0,
                "weakness_recovery":  2.0,
            }.get(strategy, 2.0)
            pending_entry = {"sl_mult": sl_mult, "tp_mult": tp_mult, "atr": atr_v, "signal_date": dt}

    # ── Close posisi terakhir ────────────────────────────────────────
    if position is not None:
        p  = _safe_float(close.iloc[-1])
        dt = str(df.index[-1])[:10]
        gross_gain = round((p - position["entry"]) / position["entry"] * 100, 2)
        _, net_exit, cost_pct = _apply_costs(position["entry"], p)
        net_gain = round((net_exit - position["entry"] * (1 + IDX_FEE_BUY + IDX_SLIPPAGE))
                         / (position["entry"] * (1 + IDX_FEE_BUY + IDX_SLIPPAGE)) * 100, 2)
        total_costs += cost_pct
        results.append({
            "outcome": "win" if net_gain > 0 else "loss", "gain": net_gain,
            "gross_gain": gross_gain, "cost": cost_pct,
            "entry": position["entry"], "exit": p,
            "date_in": position["date"], "date_out": dt + " (open)",
            "hold": hold_days, "exit_reason": "still open",
        })
        equity.append(equity[-1] * (1 + net_gain / 100))
        equity_gross.append(equity_gross[-1] * (1 + gross_gain / 100))

    if not results:
        return None, None, None

    # ── Statistik ────────────────────────────────────────────────────
    wins   = [r for r in results if r["outcome"] == "win"]
    losses = [r for r in results if r["outcome"] == "loss"]
    wr     = round(len(wins) / len(results) * 100, 1)
    avg_g  = round(sum(r["gain"] for r in wins) / len(wins), 2) if wins else 0
    avg_l  = round(sum(r["gain"] for r in losses) / len(losses), 2) if losses else 0
    exp    = round((wr / 100 * avg_g) + ((1 - wr / 100) * avg_l), 2)
    pf     = round(abs(avg_g * len(wins)) / abs(avg_l * len(losses)), 2) if losses and avg_l != 0 else 999
    avg_hold = round(sum(r["hold"] for r in results) / len(results), 1)

    # Gross return (tanpa biaya)
    eq_gross_final = 100.0
    for r in results:
        eq_gross_final *= (1 + r["gross_gain"] / 100)
    gross_return = round(eq_gross_final - 100, 2)

    # Net return (dengan biaya)
    eq_final = 100.0
    for r in results:
        eq_final *= (1 + r["gain"] / 100)
    total_return = round(eq_final - 100, 2)

    cost_impact = round(gross_return - total_return, 2)

    # Trades per month
    if len(df) >= 2:
        first_date = df.index[warmup]
        last_date  = df.index[-1]
        months = max((last_date - first_date).days / 30.44, 1)
        trades_per_month = round(len(results) / months, 1)
    else:
        trades_per_month = 0

    pk = 100.0; max_dd = 0; cur = 100.0
    for r in results:
        cur *= (1 + r["gain"] / 100)
        if cur > pk: pk = cur
        dd = (cur - pk) / pk * 100
        if dd < max_dd: max_dd = dd
    max_dd = round(max_dd, 2)

    max_win_streak = max_loss_streak = cur_streak = 0; last_out = None
    for r in results:
        if r["outcome"] == last_out:
            cur_streak += 1
        else:
            cur_streak = 1; last_out = r["outcome"]
        if last_out == "win": max_win_streak = max(max_win_streak, cur_streak)
        else: max_loss_streak = max(max_loss_streak, cur_streak)

    # ── Risk-adjusted metrics & honest rating ──────────────────────
    _risk = _compute_risk_metrics_and_rating(results, wr, exp, total_return, max_dd)

    stats = {
        "total": len(results), "wins": len(wins), "losses": len(losses),
        "wr": wr, "avg_g": avg_g, "avg_l": avg_l, "exp": exp, "pf": pf,
        "avg_hold": avg_hold, "total_return": total_return, "max_dd": max_dd,
        "max_win_streak": max_win_streak, "max_loss_streak": max_loss_streak,
        "equity": equity,
        # v2 additions
        "gross_return": gross_return, "cost_impact": cost_impact,
        "total_costs": round(total_costs, 2), "trades_per_month": trades_per_month,
        "equity_gross": equity_gross,
        # risk-adjusted
        **_risk,
    }

    # ── Generate chart ───────────────────────────────────────────────
    fig, axes = plt.subplots(3, 1, figsize=(14, 8),
                             gridspec_kw={"height_ratios": [3, 1, 1]}, sharex=False)
    strat_name = LAB_STRATEGIES[strategy]["name"]
    fig.suptitle(f"Strategy Lab v2 — {code.upper()} ({period}) — {strat_name}\n"
                 f"Incl. biaya IDX: buy {IDX_FEE_BUY*100:.2f}% + sell {IDX_FEE_SELL*100:.2f}% + slippage {IDX_SLIPPAGE*100:.2f}%",
                 fontsize=12, fontweight="bold")

    # Panel 1: Equity curve (gross vs net)
    ax1 = axes[0]
    eq_x = list(range(len(equity)))
    ax1.fill_between(eq_x, 100, equity, where=[e >= 100 for e in equity],
                     alpha=0.15, color="#00c853")
    ax1.fill_between(eq_x, 100, equity, where=[e < 100 for e in equity],
                     alpha=0.15, color="#f44336")
    ax1.plot(eq_x, equity, color="#1976d2", linewidth=1.5, label=f"Net ({total_return:+.1f}%)")
    # Gross equity overlay
    eq_gx = list(range(len(equity_gross)))
    ax1.plot(eq_gx, equity_gross, color="#888888", linewidth=1, linestyle="--",
             alpha=0.6, label=f"Gross ({gross_return:+.1f}%)")
    ax1.axhline(100, color="gray", linestyle="--", alpha=0.5, linewidth=0.8)
    ax1.set_ylabel("Equity (%)", fontsize=10)
    ax1.set_title(f"Modal 100% → Net {equity[-1]:.1f}% (biaya total ~{cost_impact:+.1f}%)",
                  fontsize=11)
    ax1.legend(loc="upper left", fontsize=8)
    ax1.grid(True, alpha=0.3)
    for j, r in enumerate(results):
        c = "#00c853" if r["outcome"] == "win" else "#f44336"
        ax1.plot(j + 1, equity[j + 1], marker="^", color=c, markersize=6, alpha=0.7)

    # Panel 2: Per-trade gain/loss (net)
    ax2 = axes[1]
    gains = [r["gain"] for r in results]
    ax2.bar(range(len(gains)), gains,
            color=["#00c853" if g > 0 else "#f44336" for g in gains], width=0.8)
    ax2.axhline(0, color="gray", linewidth=0.8)
    ax2.set_ylabel("Net Gain %", fontsize=9)
    ax2.set_title("Per-Trade Return (setelah biaya)", fontsize=10)
    ax2.grid(True, alpha=0.3)

    # Panel 3: Drawdown
    ax3 = axes[2]
    pk_c = equity[0]; dds = []
    for ev in equity:
        if ev > pk_c: pk_c = ev
        dds.append((ev - pk_c) / pk_c * 100)
    ax3.fill_between(range(len(dds)), 0, dds, color="#f44336", alpha=0.3)
    ax3.plot(range(len(dds)), dds, color="#f44336", linewidth=1)
    ax3.set_ylabel("Drawdown %", fontsize=9)
    ax3.set_xlabel("Trade #", fontsize=9)
    ax3.grid(True, alpha=0.3)

    plt.tight_layout()
    buf = io.BytesIO()
    fig.savefig(buf, format="png", dpi=130, bbox_inches="tight")
    plt.close(fig)
    buf.seek(0)
    return results, buf, stats


def _lab_live_score(i, close, rsi_s, macd_h, bb_l, bb_u, ema20_s, ema50_s, ema200_s, st_s, adx_s):
    """Simplified replica of generate_signal scoring untuk backtest.
    Return: integer score (≥+2 = BUY, ≤-2 = SELL).
    """
    score = 0
    p = _safe_float(close.iloc[i])

    # EMA trend
    e20 = _safe_float(ema20_s.iloc[i])
    e50 = _safe_float(ema50_s.iloc[i])
    e200 = _safe_float(ema200_s.iloc[i])
    if p > e20 > e50: score += 1
    elif p < e20 < e50: score -= 1
    if p > e200: score += 1
    elif p < e200: score -= 1

    # RSI
    rsi_v = _safe_float(rsi_s.iloc[i])
    if rsi_v == rsi_v:
        if rsi_v < 30: score += 1
        elif rsi_v > 70: score -= 1

    # MACD histogram
    mh = _safe_float(macd_h.iloc[i])
    if mh == mh:
        if i > 0:
            mh_prev = _safe_float(macd_h.iloc[i - 1])
            if mh_prev == mh_prev:
                if mh_prev <= 0 and mh > 0: score += 1
                elif mh_prev >= 0 and mh < 0: score -= 1

    # Bollinger Band
    bbl = _safe_float(bb_l.iloc[i])
    bbu = _safe_float(bb_u.iloc[i])
    if bbl == bbl and bbu == bbu:
        if p <= bbl * 1.005: score += 1
        elif p >= bbu * 0.995: score -= 1

    # Supertrend
    try:
        st_v = int(st_s.iloc[i])
        if st_v == 1: score += 1
        else: score -= 1
    except (ValueError, TypeError):
        pass

    # ADX (trend strength bonus)
    adx_v = _safe_float(adx_s.iloc[i])
    if adx_v == adx_v and adx_v > 25:
        if score > 0: score += 1
        elif score < 0: score -= 1

    return score


def _lab_compare_chart(code, period, all_stats):
    """Generate perbandingan equity curve semua strategi yang sudah ditest."""
    fig, axes = plt.subplots(2, 1, figsize=(14, 7),
                             gridspec_kw={"height_ratios": [3, 2]}, sharex=False)
    fig.suptitle(f"Strategy Lab — Perbandingan {code.upper()} ({period})",
                 fontsize=13, fontweight="bold")

    colors = ["#1976d2", "#00c853", "#ff9800", "#e040fb", "#00bcd4", "#f44336",
              "#7c4dff", "#ffeb3b"]

    # Panel 1: Equity overlay
    ax1 = axes[0]
    for idx, (strat_key, st) in enumerate(all_stats.items()):
        eq = st["equity"]
        c = colors[idx % len(colors)]
        label = LAB_STRATEGIES[strat_key]["name"]
        ax1.plot(range(len(eq)), eq, color=c, linewidth=1.5,
                 label=f"{label} ({eq[-1]:.1f}%)")
    ax1.axhline(100, color="gray", linestyle="--", alpha=0.5, linewidth=0.8)
    ax1.set_ylabel("Equity (%)", fontsize=10)
    ax1.set_title("Equity Curve Overlay", fontsize=11)
    ax1.legend(loc="upper left", fontsize=7, ncol=2)
    ax1.grid(True, alpha=0.3)

    # Panel 2: Bar chart comparison
    ax2 = axes[1]
    strat_names = [LAB_STRATEGIES[k]["name"][:15] for k in all_stats]
    returns = [all_stats[k]["total_return"] for k in all_stats]
    bar_c = ["#00c853" if r > 0 else "#f44336" for r in returns]
    bars = ax2.bar(range(len(strat_names)), returns, color=bar_c, width=0.6)
    ax2.set_xticks(range(len(strat_names)))
    ax2.set_xticklabels(strat_names, rotation=30, ha="right", fontsize=8)
    ax2.set_ylabel("Total Return %", fontsize=9)
    ax2.set_title("Perbandingan Return", fontsize=10)
    ax2.axhline(0, color="gray", linewidth=0.8)
    ax2.grid(True, alpha=0.3, axis="y")
    for bar, val in zip(bars, returns):
        ax2.text(bar.get_x() + bar.get_width() / 2, bar.get_height(),
                 f"{val:+.1f}%", ha="center", va="bottom" if val >= 0 else "top",
                 fontsize=8, fontweight="bold")

    plt.tight_layout()
    buf = io.BytesIO()
    fig.savefig(buf, format="png", dpi=130, bbox_inches="tight")
    plt.close(fig)
    buf.seek(0)
    return buf


class LabView(ui.View):
    def __init__(self, code: str, period: str):
        super().__init__(timeout=600)
        self.code = code
        self.period = period
        self.tested = {}  # {strategy_key: stats}

        opts = [discord.SelectOption(
            label=s["name"], value=k, description=s["desc"][:100], emoji=s["emoji"]
        ) for k, s in LAB_STRATEGIES.items()]
        self.select = ui.Select(placeholder="Pilih strategi untuk backtest...",
                                options=opts, min_values=1, max_values=1)
        self.select.callback = self.on_select
        self.add_item(self.select)

    @ui.button(label="📊 Bandingkan Semua", style=discord.ButtonStyle.success, row=2)
    async def compare_btn(self, interaction: discord.Interaction, button: ui.Button):
        if len(self.tested) < 2:
            await interaction.response.send_message(
                "⚠️ Pilih minimal **2 strategi** dulu untuk dibandingkan!", ephemeral=True)
            return
        await interaction.response.defer(thinking=True)
        buf = await asyncio.to_thread(_lab_compare_chart, self.code, self.period, self.tested)
        now_str = datetime.now(WIB).strftime("%d %b %Y %H:%M WIB")

        e = discord.Embed(
            title=f"🔬 Strategy Lab — Perbandingan {self.code} ({self.period})",
            description=f"**{len(self.tested)} strategi** diuji | Klik strategi lain untuk menambah",
            color=0x7c4dff, timestamp=datetime.now())

        # Ranking table — format 1 baris compact supaya tidak melebihi 1024 char
        ranked = sorted(self.tested.items(), key=lambda x: x[1]["total_return"], reverse=True)
        table_lines = []
        medals = ["🥇", "🥈", "🥉"]
        for idx, (k, st) in enumerate(ranked):
            medal = medals[idx] if idx < 3 else f"`#{idx+1}`"
            sname = LAB_STRATEGIES[k]["name"][:20]  # cap nama agar tidak terlalu panjang
            table_lines.append(
                f"{medal} **{sname}** — {st['total_return']:+.1f}% | "
                f"WR {st['wr']}% | DD {st['max_dd']}% | **{st['rating']}**")
        e.add_field(name="🏆 Ranking", value=_trunc("\n".join(table_lines)), inline=False)

        # Best strategy recommendation
        best_k, best_st = ranked[0]
        best_name = LAB_STRATEGIES[best_k]["name"]
        e.add_field(name="💡 Rekomendasi",
                    value=f"**{best_name}** memberikan return terbaik {best_st['total_return']:+.2f}% "
                          f"dengan win rate {best_st['wr']}% dan max drawdown {best_st['max_dd']}%.\n"
                          f"⚠️ Past performance ≠ future results.",
                    inline=False)
        e.set_footer(text=f"SignalBot IDX v2.0.6 • Strategy Lab • {now_str}")

        await interaction.followup.send(
            embed=e, file=discord.File(buf, f"lab_compare_{self.code}.png"))

    @ui.button(label="🔄 Test Semua (6 Strategi)", style=discord.ButtonStyle.primary, row=2)
    async def test_all_btn(self, interaction: discord.Interaction, button: ui.Button):
        await interaction.response.defer(thinking=True)
        for strat_key in LAB_STRATEGIES:
            if strat_key not in self.tested:
                _, _, stats = await asyncio.to_thread(
                    _run_lab_backtest, self.code, self.period, strat_key)
                if stats:
                    self.tested[strat_key] = stats

        if len(self.tested) < 2:
            await interaction.followup.send(
                f"⚠️ Tidak cukup data untuk backtest **{self.code}** dalam {self.period}.")
            return

        buf = await asyncio.to_thread(_lab_compare_chart, self.code, self.period, self.tested)
        now_str = datetime.now(WIB).strftime("%d %b %Y %H:%M WIB")

        e = discord.Embed(
            title=f"🔬 Strategy Lab — {self.code} ({self.period}) — Semua Strategi",
            description=f"**{len(self.tested)}/{len(LAB_STRATEGIES)} strategi** berhasil ditest",
            color=0x7c4dff, timestamp=datetime.now())

        ranked = sorted(self.tested.items(), key=lambda x: x[1]["total_return"], reverse=True)
        medals = ["🥇", "🥈", "🥉"]
        # Tampilkan semua sebagai satu field tabel compact
        rank_lines = []
        for idx, (k, st) in enumerate(ranked):
            medal = medals[idx] if idx < 3 else f"`#{idx+1}`"
            sname = LAB_STRATEGIES[k]["name"][:20]
            rank_lines.append(
                f"{medal} **{sname}** — {st['total_return']:+.1f}% | "
                f"WR {st['wr']}% | DD {st['max_dd']}% | **{st['rating']}**")
        e.add_field(name="🏆 Ranking Semua Strategi",
                    value=_trunc("\n".join(rank_lines)), inline=False)

        best_k, best_st = ranked[0]
        e.add_field(name="💡 Strategi Terbaik",
                    value=f"**{LAB_STRATEGIES[best_k]['name']}** — "
                          f"return {best_st['total_return']:+.2f}%, WR {best_st['wr']}%, "
                          f"PF {best_st['pf']}x\n⚠️ Past performance ≠ future results.",
                    inline=False)
        e.set_footer(text=f"SignalBot IDX v2.0.6 • Strategy Lab • {now_str}")

        await interaction.followup.send(
            embed=e, file=discord.File(buf, f"lab_all_{self.code}.png"))

    async def on_select(self, interaction: discord.Interaction):
        strat_key = self.select.values[0]
        strat = LAB_STRATEGIES[strat_key]
        await interaction.response.defer(thinking=True)

        results, chart_buf, stats = await asyncio.to_thread(
            _run_lab_backtest, self.code, self.period, strat_key)

        if not results:
            await interaction.followup.send(
                f"⚠️ Tidak cukup sinyal **{strat['name']}** untuk {self.code} dalam {self.period}.")
            return

        self.tested[strat_key] = stats
        now_str = datetime.now(WIB).strftime("%d %b %Y %H:%M WIB")

        exit_reasons = {}
        for r in results:
            reason = r.get("exit_reason", "unknown")
            exit_reasons[reason] = exit_reasons.get(reason, 0) + 1
        reason_text = " | ".join([f"{k}: {v}" for k, v in exit_reasons.items()])

        color = 0x00c853 if stats["wr"] >= 55 else 0xffc107 if stats["wr"] >= 45 else 0xf44336

        e = discord.Embed(
            title=f"🔬 Lab: {strat['emoji']} {strat['name']} — {self.code} ({self.period})",
            description=f"{strat['desc']}\n{stats['total']} sinyal | SL 1.5x ATR | Incl. biaya IDX ~0.55%/trade",
            color=color, timestamp=datetime.now())

        e.add_field(name="📈 Statistik", value=(
            f"Total trade: **{stats['total']}**\n"
            f"Win: **{stats['wins']}** | Loss: **{stats['losses']}**\n"
            f"Win Rate: **{stats['wr']}%**\n"
            f"Profit Factor: **{stats['pf']}x**\n"
            f"Avg Hold: **{stats['avg_hold']} hari**"), inline=True)

        _rr_str = f"1:{round(abs(stats['avg_g']/stats['avg_l']),2)}" if stats['avg_l'] else "N/A"
        _cost_line = ""
        if "gross_return" in stats:
            _cost_line = (f"Gross Return: **{stats['gross_return']:+.2f}%**\n"
                         f"Biaya IDX: **{stats['cost_impact']:+.2f}%** ({stats['trades_per_month']:.1f} trades/bln)\n")
        e.add_field(name="💰 Return & Risk", value=(
            f"{_cost_line}"
            f"Net Return: **{stats['total_return']:+.2f}%**\n"
            f"Avg Gain: **+{stats['avg_g']}%** | Avg Loss: **{stats['avg_l']}%**\n"
            f"Expected: **{stats['exp']:+.2f}%/trade**\n"
            f"Max Drawdown: **{stats['max_dd']}%**\n"
            f"R:R: **{_rr_str}**"),
            inline=True)

        # Risk-adjusted metrics
        _calmar = stats.get("calmar", 0)
        _sharpe = stats.get("sharpe_simple", 0)
        _sortino = stats.get("sortino_simple", 0)
        _sq = stats.get("sample_quality", "?")
        _sv = stats.get("survivability", "?")
        _sq_icon = "🟢" if _sq == "OK" else "🟡" if _sq in ("BORDERLINE", "WEAK") else "🔴"
        _sv_icon = "🟢" if _sv == "GOOD" else "🟡" if _sv == "ACCEPTABLE" else "🟠" if _sv == "RISKY" else "🔴"

        e.add_field(name="⚖️ Risk-Adjusted", value=(
            f"Calmar: **{_calmar:.2f}** {'🔥' if _calmar >= 2 else ''}\n"
            f"Sharpe: **{_sharpe:.2f}** | Sortino: **{_sortino:.2f}**\n"
            f"Max DD: **{stats['max_dd']}%** {_sv_icon} {_sv}\n"
            f"Sample: **{stats['total']}** trades {_sq_icon} {_sq}"),
            inline=False)

        e.add_field(name="🔥 Streak & Exit", value=(
            f"Win Streak: **{stats['max_win_streak']}** | "
            f"Loss Streak: **{stats['max_loss_streak']}**\n"
            f"Exit: {reason_text}"), inline=False)

        # 5 trade terakhir
        sample = results[-5:]
        trade_lines = [
            f"`{r['date_in']}` {r['entry']:,.0f}→{r['exit']:,.0f} "
            f"({r['hold']}d) {'✅' if r['outcome']=='win' else '❌'} {r['gain']:+.1f}% "
            f"[{r.get('exit_reason','')}]"
            for r in sample]
        e.add_field(name="📋 5 Trade Terakhir",
                    value=_trunc("\n".join(trade_lines)), inline=False)

        # Rating with cap reasons
        _base = stats.get("base_rating", stats["rating"])
        _reasons = stats.get("rating_reasons", [])
        _rating_text = f"**{stats['rating']}**"
        if _base != stats["rating"]:
            _rating_text += f" (base: {_base})"
        if _reasons:
            _rating_text += f"\n⚠️ Capped: {'; '.join(_reasons)}"
        e.add_field(name="⭐ Rating", value=_rating_text, inline=True)
        e.add_field(name="🧪 Tested",
                    value=f"**{len(self.tested)}/{len(LAB_STRATEGIES)}** strategi",
                    inline=True)

        e.set_footer(text=f"SignalBot IDX v2.0.6 • Strategy Lab v2 • {now_str}")

        if chart_buf:
            await interaction.followup.send(
                embed=e, file=discord.File(chart_buf, f"lab_{strat_key}_{self.code}.png"))
        else:
            await interaction.followup.send(embed=e)


# ═══════════════════════════════════════════════════════════════════════════════
# EMBED HELPERS
# ═══════════════════════════════════════════════════════════════════════════════
def _trunc(text: str, n: int = 1024) -> str:
    """Truncate embed field value agar tidak melebihi batas Discord (1024 char)."""
    if len(text) <= n:
        return text
    return text[:n - 3] + "…"

# ═══════════════════════════════════════════════════════════════════════════════
# EMBED BUILDERS
# ═══════════════════════════════════════════════════════════════════════════════
def score_bar(score):
    filled = int(score/10)
    icons = {range(0,30):"🟥", range(30,50):"🟨", range(50,70):"🟩", range(70,101):"🟩"}
    icon = next((v for k,v in icons.items() if int(score) in k), "⬜")
    return f"{icon*filled}{'⬜'*(10-filled)} {score:.0f}%"

def score_label(score):
    """Label kualitas Skor TA — beri user baseline untuk interpretasi."""
    if score >= 75: return "Sangat Kuat"
    if score >= 60: return "Kuat"
    if score >= 50: return "Sedang"
    if score >= 40: return "Lemah"
    return "Sangat Lemah"

def confluence_bar(c, total=12):
    filled = c; empty = total - c
    icon = "🟢" if c >= 8 else "🟡" if c >= 5 else "🔴"
    return f"{icon*filled}{'⬜'*empty} {c}/{total}"

def risk_bar(risk_score):
    """Render risk meter bar 0-100."""
    filled = int(risk_score / 10)
    if risk_score <= 25: icon = "🟩"
    elif risk_score <= 45: icon = "🟨"
    elif risk_score <= 65: icon = "🟧"
    else: icon = "🟥"
    return f"{icon * filled}{'⬜' * (10 - filled)} {risk_score}/100"

def _fmt_rupiah_short(val):
    """Format Rupiah singkat: jt / M / T."""
    sign = "+" if val > 0 else ""
    av = abs(val)
    if av >= 1e12:   return f"{sign}{val/1e12:.1f}T"
    if av >= 1e9:    return f"{sign}{val/1e9:.1f}M"
    if av >= 1e6:    return f"{sign}{val/1e6:.1f}jt"
    return f"{sign}{val:,.0f}"

def signal_embed(r):
    """Concise decision-ready swing signal embed (v2.0.6)."""
    s = r["signal"]
    c = (0x00e676 if "STRONG BUY" in s else 0x43aa2a if "BUY" in s
         else 0xff1744 if "STRONG SELL" in s else 0xd163a7 if "SELL" in s else 0xe8af34)
    now = datetime.now(WIB).strftime("%d %b %Y %H:%M WIB")

    setup = r.get("swing_setup")
    sb = r.get("swing_build")
    _chg = r.get("price_chg", 0)
    _chg_pct = r.get("price_chg_pct", 0)
    _chg_icon = "🟢 +" if _chg > 0 else "🔴 " if _chg < 0 else "⚪ "

    # ── Title + Description ──────────────────────────────────────────────
    if setup:
        _ct = setup.get("counter_trend") or bool(r.get("counter_trend_warnings"))
        _ct_badge = "  ⚠️ COUNTER-TREND" if _ct else ""
        e = discord.Embed(
            title=f"📊 SWING SETUP — {r['code']}{_ct_badge}",
            description=(
                f"**Harga:** Rp {r['price']:,.0f} ({_chg_icon}{_chg:,.0f} / {_chg_pct:+.2f}%)\n"
                f"**Setup:** {setup['setup_name']}  |  **Quality:** {setup['quality']}/100\n"
                f"**Bias:** {s}  |  **Horizon:** {setup['holding_days'][0]}–{setup['holding_days'][1]} hari"
                + (f"\n_⚠️ Setup melawan tren mayor — kurangi size, SL ketat_" if _ct else "")),
            color=c, timestamp=datetime.now())

        # ── Entry / SL / TP ──────────────────────────────────────────────
        sltp = sb["sltp"]
        size = sb["size"]
        direction_bull = setup["direction"] == "bullish"
        entry_lo = setup.get("entry_zone_lo", r["price"])
        entry_hi = setup.get("entry_zone_hi", r["price"])
        if entry_lo != entry_hi:
            entry_str = f"Rp {entry_lo:,.0f} _(limit ideal)_  |  maks Rp {entry_hi:,.0f}"
        else:
            entry_str = f"Rp {entry_lo:,.0f}"

        sl_pct = abs(r["price"] - sltp["sl"]) / r["price"] * 100
        tp1_pct = abs(sltp["tp1"] - r["price"]) / r["price"] * 100
        tp2_pct = abs(sltp["tp2"] - r["price"]) / r["price"] * 100

        if direction_bull:
            e.add_field(name="💰 Entry & Risk Plan", value=(
                f"🎯 **Entry Ideal:** {entry_str}\n"
                f"🛡️ **Stop Loss:** Rp {sltp['sl']:,.0f} (-{sl_pct:.1f}%) _{sltp['sl_reason']}_\n"
                f"🎯 **TP1:** Rp {sltp['tp1']:,.0f} (+{tp1_pct:.1f}%) _{sltp['tp1_reason']}_ → exit 50%\n"
                f"🎯 **TP2:** Rp {sltp['tp2']:,.0f} (+{tp2_pct:.1f}%) _{sltp['tp2_reason']}_ → trail sisa\n"
                f"📐 **R:R = 1 : {sltp['rr']}**"),
                inline=False)
        else:
            e.add_field(name="💰 Entry & Risk Plan", value=(
                f"⚠️ **Bounce Zone:** {entry_str}\n"
                f"🛡️ **Stop Loss:** Rp {sltp['sl']:,.0f} (+{sl_pct:.1f}%) _{sltp['sl_reason']}_\n"
                f"🎯 **TP1:** Rp {sltp['tp1']:,.0f} (-{tp1_pct:.1f}%) _{sltp['tp1_reason']}_\n"
                f"🎯 **TP2:** Rp {sltp['tp2']:,.0f} (-{tp2_pct:.1f}%) _{sltp['tp2_reason']}_\n"
                f"📐 **R:R = 1 : {sltp['rr']}**"),
                inline=False)

        # ── Setup Checklist ──────────────────────────────────────────────
        check = setup.get("checklist", [])
        if check:
            passed = sum(1 for _, ok, _ in check if ok)
            cl_lines = []
            for label, ok, detail in check:
                icon = "✅" if ok else "⚠️"
                line = f"{icon} {label}"
                if detail:
                    line += f" _({detail})_"
                cl_lines.append(line)
            e.add_field(
                name=f"📋 Setup Checklist ({passed}/{len(check)})",
                value="\n".join(cl_lines), inline=False)

        # ── Trend Profile (per-emiten trend-following diagnostics) ──────
        _tp = r.get("trend_profile") or {}
        _ti = r.get("trendiness") or {}
        if _tp.get("state") and _tp["state"] != "UNKNOWN":
            _state = _tp.get("state", "")
            _state_label = _tp.get("label", _state.replace("_", " ").title())
            _slope_pct = _tp.get("slope_pct")
            _dist_atr = _tp.get("dist_ema200_atr")
            _hh_count = _tp.get("hh_count")
            _hl_count = _tp.get("hl_count")
            _days_200 = _tp.get("days_above_200")

            # State icon
            _state_icon = ("🟢" if "UPTREND" in _state else
                           "🔴" if "DOWNTREND" in _state else "🟡")

            tp_lines = [f"{_state_icon} **State:** {_state_label}"]

            _diag_parts = []
            if _slope_pct is not None:
                _diag_parts.append(f"EMA50 slope {_slope_pct:+.1f}%")
            if _dist_atr is not None:
                _diag_parts.append(f"dist EMA200 {_dist_atr:+.1f} ATR")
            if _hh_count is not None and _hl_count is not None:
                _diag_parts.append(f"HH/HL {_hh_count}/{_hl_count}")
            if _days_200:
                _diag_parts.append(f"{_days_200}d > EMA200")
            if _diag_parts:
                tp_lines.append("• " + " • ".join(_diag_parts))

            # Trendiness score bar
            _t_score = _ti.get("score", 50)
            _t_label = _ti.get("label", "MIXED")
            _t_icon = ("✅" if _t_label == "TRENDY" else
                       "⚠️" if _t_label == "MIXED" else "❌")
            _avg_len = _ti.get("avg_trend_len")
            _t_line = f"{_t_icon} **Trendiness:** {_t_score}/100 ({_t_label})"
            if _avg_len:
                _t_line += f" • avg episode {_avg_len:.0f}d"
            tp_lines.append(_t_line)

            e.add_field(name="📈 Trend Profile",
                        value="\n".join(tp_lines), inline=False)

        # ── IDX Context ──────────────────────────────────────────────────
        idx_lines = []
        _ff = r.get("foreign_flow_label", "N/A")
        idx_lines.append(f"• Arus Dana 5D: {_ff}")
        _rs = r.get("relative_strength") or {}
        if _rs.get("sector"):
            idx_lines.append(
                f"• Sektor: {_rs['sector'].title()} "
                f"(RS vs sektor {_rs['rs_diff']:+.1f}%, {_rs['label']})")
        _ara = r.get("ara_arb") or {}
        if _ara.get("note"):
            idx_lines.append(f"• {_ara['note']}")
        else:
            idx_lines.append("• ARA/ARB: aman")
        idx_lines.append(
            f"• Likuiditas: {r.get('liquidity_grade', 'N/A')} "
            f"(Rp {r.get('avg_turnover', 0)/1e9:.1f}M/hari)")
        e.add_field(name="📊 Context IDX", value="\n".join(idx_lines), inline=False)

        # ── Position Sizing ──────────────────────────────────────────────
        if size.get("valid") or size.get("shares", 0) > 0:
            cap_label = f"Rp {SWING_DEFAULT_CAPITAL/1e6:.0f} jt"
            e.add_field(name="💼 Sizing (risiko 1%)", value=(
                f"• Size: **{size['lots']} lot** ({size['shares']:,} lembar) "
                f"= Rp {size['size_value']/1e6:.1f} jt ({size['size_pct']:.1f}% capital)\n"
                f"• Worst-case loss: Rp {size['risk_amount']/1e3:,.0f} rb "
                f"per {cap_label} capital\n"
                f"• Earliest exit: **T+2** dari entry"),
                inline=False)

    else:
        # No setup found — fallback ke simple info embed
        conf = r.get("confluence", 0)
        conf_label = ("✅ Tinggi" if conf >= 8 else "⚠️ Sedang" if conf >= 5 else "❌ Rendah")
        rs = r.get("risk_score", 50)
        rl = r.get("risk_level", "🟡 SEDANG")
        e = discord.Embed(
            title=f"📊 Signal — {r['code']}",
            description=(
                f"**Harga:** Rp {r['price']:,.0f} ({_chg_icon}{_chg:,.0f} / {_chg_pct:+.2f}%)\n"
                f"**Sinyal:** {s}  (skor {r['score']:.0f}%)\n"
                f"**Confluence:** {confluence_bar(conf)}  {conf_label}\n"
                f"**Risk:** {risk_bar(rs)}  {rl}\n"
                f"_Tidak ada swing setup yang terdeteksi saat ini._"),
            color=c, timestamp=datetime.now())

        # Best entry / Watch Level — context-aware
        _sig_upper = s.upper()
        if "BUY" in _sig_upper:
            _be_name = "🎯 Best Entry"
            be = r.get("best_entry", r["price"])
            be_reason = r.get("best_entry_reason", "")
            sl_pct = abs(r["price"] - r["sl"]) / r["price"] * 100 if r.get("sl") else 0
            e.add_field(name=_be_name, value=(
                f"**Rp {be:,.0f}** _{be_reason}_\n"
                f"SL: Rp {r['sl']:,.0f} (-{sl_pct:.1f}%) | "
                f"TP1: Rp {r['tp1']:,.0f} | TP2: Rp {r['tp2']:,.0f} | "
                f"R:R 1:{r['rr']}"),
                inline=False)
        else:
            # HOLD / SKIP / SELL — tampilkan level support / EMA20 sebagai watch level
            # Prioritas: support terdekat di bawah harga, lalu EMA20
            _supports = r.get("support", [])
            _price = r["price"]
            _ema20 = r.get("ema20", 0)
            _ns = max([s for s in _supports if s < _price], default=None)
            if _ns:
                _watch_level = _ns
                _watch_reason = f"Support terdekat — tunggu bounce/close di atas sini"
            elif _ema20 and _ema20 < _price:
                _watch_level = round(_ema20, 0)
                _watch_reason = "EMA20 — area pullback untuk potensi entry"
            else:
                _watch_level = round(_ema20, 0) if _ema20 else _price
                _watch_reason = "EMA20"
            e.add_field(name="👀 Watch Level", value=(
                f"**Rp {_watch_level:,.0f}** _{_watch_reason}_\n"
                f"_Belum ada setup — pantau breakout atau pullback ke level ini_"),
                inline=False)

        # Trend profile ringkas (penting kalau setup tidak ketemu)
        _tp = r.get("trend_profile") or {}
        _ti = r.get("trendiness") or {}
        if _tp.get("state") and _tp["state"] != "UNKNOWN":
            _state_label = _tp.get("label", _tp["state"].replace("_", " ").title())
            _state_icon = ("🟢" if "UPTREND" in _tp["state"] else
                           "🔴" if "DOWNTREND" in _tp["state"] else "🟡")
            _t_score = _ti.get("score", 50)
            _t_label = _ti.get("label", "MIXED")
            _t_icon = ("✅" if _t_label == "TRENDY" else
                       "⚠️" if _t_label == "MIXED" else "❌")
            e.add_field(name="📈 Trend Profile", value=(
                f"{_state_icon} {_state_label}  |  "
                f"{_t_icon} Trendiness {_t_score}/100 ({_t_label})"),
                inline=False)

        # IDX context ringkas
        _ff = r.get("foreign_flow_label", "N/A")
        _rs = r.get("relative_strength") or {}
        _rs_str = f"{_rs['sector'].title()} {_rs['label']}" if _rs.get("sector") else "N/A"
        e.add_field(name="📊 IDX Context", value=(
            f"Arus Dana: {_ff} | Sektor: {_rs_str} | "
            f"Likuiditas: {r.get('liquidity_grade', 'N/A')}"),
            inline=False)

    # ── Warnings (selalu tampilkan) ──────────────────────────────────────
    if r.get("warnings"):
        e.add_field(name="⚠️ Peringatan",
                    value="\n".join([f"• {w}" for w in r["warnings"][:6]]),
                    inline=False)

    e.set_footer(text=(
        f"SignalBot IDX v2.0.6 • {now} • "
        f"Klik 🔎 Detail utk breakdown lengkap • "
        f"⚠️ Edukatif, bukan saran investasi"))
    return e


def signal_detail_embed(r):
    """Verbose indicator breakdown embed (old signal_embed, now under Detail button)."""
    s=r["signal"]
    c=(0x00e676 if "STRONG BUY" in s else 0x43aa2a if "BUY" in s
       else 0xff1744 if "STRONG SELL" in s else 0xd163a7 if "SELL" in s else 0xe8af34)
    now=datetime.now(WIB).strftime("%d %b %Y %H:%M WIB")

    conf  = r.get("confluence", 0)
    conf_label = ("✅ Tinggi" if conf >= 8 else "⚠️ Sedang" if conf >= 5 else "❌ Rendah")
    adx_warn = "\n⚠️ **ADX < 20 — Pasar Sideways, sinyal rawan false!**" if r["adx"] < 20 else ""

    # v1.6: Risk level in title color override
    rs = r.get("risk_score", 50)
    rl = r.get("risk_level", "🟡 SEDANG")

    _chg = r.get("price_chg", 0)
    _chg_pct = r.get("price_chg_pct", 0)
    _chg_icon = "🟢 +" if _chg > 0 else "🔴 " if _chg < 0 else "⚪ "
    _ld = r.get("last_date", "")
    _harga_line = (f"**Harga Close:** Rp {r['price']:,.0f} "
                   f"({_chg_icon}{_chg:,.0f} / {_chg_pct:+.2f}%)"
                   f"{f' — {_ld}' if _ld else ''}")

    e=discord.Embed(
        title=f"📊 Full Analysis — {r['code']}",
        description=(
            f"{_harga_line}\n"
            f"**Sinyal:** {s}\n"
            f"**Skor TA:** {score_bar(r['score'])}  _({score_label(r['score'])})_\n"
            f"**Confluence:** {confluence_bar(conf)}  {conf_label}\n"
            f"**Risk Meter:** {risk_bar(rs)}  {rl}"
            f"{adx_warn}"),
        color=c, timestamp=datetime.now())

    # Best Entry / Watch Level / Bounce Level — context-aware
    be    = r.get("best_entry", r["price"])
    be_hi = r.get("best_entry_hi", be)
    be_reason = r.get("best_entry_reason", "")
    be_diff = round((be - r["price"]) / r["price"] * 100, 1)
    be_diff_str = f" ({be_diff:+.1f}%)" if be != r["price"] else ""
    if be != be_hi:
        be_str = f"**Rp {be:,.0f}** _(limit ideal)_{be_diff_str}  |  maks **Rp {be_hi:,.0f}**"
    else:
        be_str = f"**Rp {be:,.0f}**{be_diff_str}"
    _sig_upper = s.upper()
    if "BUY" in _sig_upper:
        _be_name = "🎯 Entry Ideal"
        _be_value = f"{be_str}\n_{be_reason}_"
    elif "SELL" in _sig_upper:
        _be_name = "⚠️ Bounce Level (Hindari Entry Long)"
        _be_value = (f"**Rp {be:,.0f}**{be_diff_str}\n"
                     f"_Tunggu bounce ke level ini sebelum exit posisi long — "
                     f"bukan sinyal entry baru._\n_{be_reason}_")
    else:  # NETRAL / SKIP — belum actionable, hanya watch level
        _be_name = "👀 Watch Level"
        _be_value = (f"{be_str}\n"
                     f"_Belum ada sinyal entry — pantau jika harga sentuh level ini "
                     f"untuk konfirmasi ulang._\n_{be_reason}_")
    e.add_field(name=_be_name, value=_be_value, inline=False)

    def ea(p,e_): return "▲" if p>e_ else "▼"
    e.add_field(name="📐 EMA Swing Stack", value=(
        f"EMA20 **{r['ema20']:,.0f}** {ea(r['price'],r['ema20'])}  "
        f"EMA50 **{r['ema50']:,.0f}** {ea(r['price'],r['ema50'])}\n"
        f"EMA100 **{r['ema100']:,.0f}** {ea(r['price'],r['ema100'])}  "
        f"EMA200 **{r['ema200']:,.0f}** {ea(r['price'],r['ema200'])}\n"
        f"{'🟢 EMA20>50 (Golden)' if r['golden20_50'] else '🔴 EMA20<50 (Death)'} | "
        f"{r['ema_bull']}/4 EMA bullish | "
        f"{'✅ Di atas EMA200' if r['above_ema200'] else '⚠️ Di bawah EMA200'}"),
        inline=False)

    _rsi_v = r['rsi']
    _rsi_lbl = ("⚠️ Overbought" if _rsi_v > 70
                else "✅ Oversold" if _rsi_v < 30
                else "Netral")
    e.add_field(name="⚡ Momentum", value=(
        f"• RSI(14): **{_rsi_v}** ({_rsi_lbl})\n"
        f"• StochRSI K/D: **{r['srsi_k']}/{r['srsi_d']}** "
        f"{'🟢' if r['srsi_k']<20 else '🔴' if r['srsi_k']>80 else ''}\n"
        f"• MACD: **{r['macd']:+.2f}** | Hist: **{r['macd_hist']:+.2f}** "
        f"{'📈' if r['macd_hist']>0 else '📉'}\n"
        f"• MFI: **{r['mfi']}** | CMF: **{r['cmf']:+.3f}**"), inline=True)

    # +DI vs -DI: arah dominan berdasarkan mana yang lebih besar
    _pdi = r['pdi']; _ndi = r['ndi']
    _di_arrow = "🟢 bull dominan" if _pdi > _ndi else "🔴 bear dominan" if _ndi > _pdi else "⚪ seimbang"
    # ATR percentile → kategori volatilitas (hindari ambiguitas "P75 = 75%")
    _atrp = r.get('atr_pctile', 50)
    _atr_cat = ("🔥 Tinggi" if _atrp >= 70
                else "📊 Normal" if _atrp >= 30
                else "💤 Rendah")
    # BB pos → interpretasi posisi relatif terhadap band
    _bbp = r['bb_pos']
    _bb_lbl = ("⚠️ dekat upper band" if _bbp >= 80
               else "✅ dekat lower band" if _bbp <= 20
               else "di tengah band")
    e.add_field(name="📉 Volatilitas & Trend", value=(
        f"• ADX: **{r['adx']}** {'🟢 Kuat' if r['adx']>25 else '🟡 Sedang' if r['adx']>18 else '🔴 Lemah'}\n"
        f"• +DI (bull): **{_pdi:.1f}** | -DI (bear): **{_ndi:.1f}**  → {_di_arrow}\n"
        f"• ATR(14): **{r['atr']:,.0f}** — volatilitas {_atr_cat} (P{_atrp:.0f})\n"
        f"• BB pos: **{_bbp}%** ({_bb_lbl}) | Width: {r.get('bb_width', 0):.1f}% ({r.get('vol_regime', 'N/A')})"),
        inline=True)

    ichi = r.get("ichi") or {}
    ichi_status = ("☁️ Di atas Cloud 🟢" if ichi.get("above_cloud") else
                   "☁️ Di dalam Cloud 🟡" if ichi.get("in_cloud") else
                   "☁️ Di bawah Cloud 🔴" if ichi.get("above_cloud") is False else "N/A")
    e.add_field(name="🔮 Supertrend / PSAR / Ichimoku", value=(
        f"• Supertrend: {'🟢 BULL' if r['st_bull'] else '🔴 BEAR'} ({r['st_line']:,.0f})\n"
        f"• PSAR: {'🟢 Bull' if r['psar_bull'] else '🔴 Bear'} ({r['psar']:,.0f})\n"
        f"• Ichimoku: {ichi_status}\n"
        f"  Tenkan: **{ichi.get('tenkan','N/A'):,}** | Kijun: **{ichi.get('kijun','N/A'):,}**"),
        inline=False)

    # Pivot Points
    _pvt = r.get("pivot") or {}
    _dp = _pvt.get("daily") or {}
    _wp = _pvt.get("weekly")
    _pzone = _pvt.get("zone", "N/A")
    if _dp:
        _pvt_lines = [
            f"**Posisi harga saat ini:** {_pzone}",
            f"**Daily:**  R3 {_dp['r3']:,.0f} | R2 {_dp['r2']:,.0f} | R1 {_dp['r1']:,.0f} | **PP {_dp['pp']:,.0f}** | S1 {_dp['s1']:,.0f} | S2 {_dp['s2']:,.0f} | S3 {_dp['s3']:,.0f}",
        ]
        if _wp:
            _pvt_lines.append(
                f"**Weekly:** R2 {_wp['r2']:,.0f} | R1 {_wp['r1']:,.0f} | **PP {_wp['pp']:,.0f}** | S1 {_wp['s1']:,.0f} | S2 {_wp['s2']:,.0f}"
            )
        e.add_field(name="📍 Pivot Points", value="\n".join(_pvt_lines), inline=False)

    vl="🔥 Tinggi!" if r['vol_ratio']>1.5 else "📉 Rendah" if r['vol_ratio']<0.7 else "📊 Normal"
    e.add_field(name="📊 Volume & Likuiditas", value=(
        f"• Volume: {vl} ({r['vol_ratio']}x rata-20)\n"
        f"• OBV trend: **{r['obv_trend']}** {'✅' if r['obv_confirm'] else '⚠️'}\n"
        f"• Likuiditas: {r.get('liquidity_grade', 'N/A')} "
        f"(avg Rp {r.get('avg_turnover', 0)/1e9:.1f}M/hari)"),
        inline=True)

    # Estimasi Arus Dana (Net Foreign/Institutional proxy)
    _mf1 = r.get("mf_1d", 0); _mf5 = r.get("mf_5d", 0); _mf20 = r.get("mf_20d", 0)
    _mfs = r.get("mf_streak", 0)
    _ic1 = "🟢" if _mf1 > 0 else "🔴" if _mf1 < 0 else "⚪"
    _ic5 = "🟢" if _mf5 > 0 else "🔴" if _mf5 < 0 else "⚪"
    _ic20 = "🟢" if _mf20 > 0 else "🔴" if _mf20 < 0 else "⚪"
    _streak_lbl = (f"**{abs(_mfs)} hari** net {'inflow 📈' if _mfs > 0 else 'outflow 📉'}"
                   if _mfs != 0 else "Netral")
    # Status akumulasi/distribusi
    if _mf5 > 0 and _mf20 > 0:
        _flow_status = "✅ **Akumulasi** (smart money masuk)"
    elif _mf5 < 0 and _mf20 < 0:
        _flow_status = "⚠️ **Distribusi** (smart money keluar)"
    elif _mf5 > 0 and _mf20 < 0:
        _flow_status = "🔄 **Reversal Inflow** (mulai masuk)"
    elif _mf5 < 0 and _mf20 > 0:
        _flow_status = "🔄 **Reversal Outflow** (mulai keluar)"
    else:
        _flow_status = "⚪ Netral"
    e.add_field(name="💰 Estimasi Arus Dana", value=(
        f"• Hari ini: {_ic1} Rp {_fmt_rupiah_short(_mf1)}\n"
        f"• 5 Hari: {_ic5} Rp {_fmt_rupiah_short(_mf5)}\n"
        f"• 20 Hari: {_ic20} Rp {_fmt_rupiah_short(_mf20)}\n"
        f"• Streak: {_streak_lbl}\n"
        f"• {_flow_status}\n"
        f"_Estimasi Akumulasi/Distribusi dari volume × perubahan harga._\n"
        f"_Positif = uang masuk, Negatif = uang keluar._"),
        inline=True)

    sl_m = r.get("sl_method", "ATR")
    tp3_line = f"• TP3 (Resist): **Rp {r['tp3']:,.0f}**\n" if r.get('tp3') else ''
    e.add_field(name="🎯 Target & Smart SL", value=(
        f"• TP1: **Rp {r['tp1']:,.0f}** (+{round((r['tp1']-r['price'])/r['price']*100,1)}%)\n"
        f"• TP2: **Rp {r['tp2']:,.0f}** (+{round((r['tp2']-r['price'])/r['price']*100,1)}%)\n"
        f"{tp3_line}"
        f"• Stop Loss: **Rp {r['sl']:,.0f}** (-{round((r['price']-r['sl'])/r['price']*100,1)}%) "
        f"[{sl_m}]\n"
        f"• Risk:Reward = **1 : {r['rr']}**"), inline=True)

    e.add_field(name="🛡 Trailing Stop (ATR-based)", value=(
        f"• Konservatif (2×ATR): **Rp {r['trail_konservatif']:,.0f}**\n"
        f"• Normal (1.5×ATR):    **Rp {r['trail_normal']:,.0f}**\n"
        f"• Agresif (1×ATR):     **Rp {r['trail_agresif']:,.0f}**\n"
        f"_Geser ke atas mengikuti harga untuk lock profit_"), inline=False)

    # v1.6: MTF Quick Summary
    mtf_data = r.get("mtf_data", {})
    if mtf_data:
        mtf_lines = []
        for tf, d in mtf_data.items():
            tf_icon = "🟢" if d["bull"] >= 2 else "🔴" if d["bull"] == 0 else "🟡"
            mtf_lines.append(f"{tf_icon} {tf}: {d['bull']}/3 bull | RSI {d['rsi']} | MACD {'📈' if d['macd_pos'] else '📉'}")
        mtf_bonus = r.get("mtf_penalty", 0)
        mtf_status = "✅ Selaras" if mtf_bonus > 0 else "⚠️ Berlawanan" if mtf_bonus < 0 else "🟡 Netral"
        mtf_lines.append(f"**MTF Alignment: {mtf_status}** (adj: {mtf_bonus:+.2f})")
        e.add_field(name="🕐 MTF Quick Check", value="\n".join(mtf_lines), inline=False)

    # v1.6: Confirmation candle
    candle_lines = []
    if r.get('candle_confirm_label'):
        candle_lines.append(f"• {r['candle_confirm_label']}")
    if r.get('candles'):
        candle_lines.extend([f"• {cp}" for cp in r['candles'][:3]])
    if candle_lines:
        e.add_field(name="🕯 Konfirmasi Candle", value="\n".join(candle_lines), inline=False)

    if r['divergence']:
        e.add_field(name="⚡ RSI Divergence", value=r['divergence'], inline=False)

    # v1.6: Risk Factors detail
    risk_factors = r.get("risk_factors", [])
    if risk_factors:
        e.add_field(name=f"🚨 Faktor Risiko ({rs}/100 — {rl})",
            value="\n".join([f"• {rf}" for rf in risk_factors[:6]]),
            inline=False)

    if r.get('warnings'):
        e.add_field(name="⚠️ Peringatan",
            value="\n".join([f"• {w}" for w in r['warnings']]),
            inline=False)

    # Confluence checklist — supaya skor X/12 transparan, user tahu apa yg dicek
    _cb = r.get("confluence_breakdown") or []
    if _cb:
        _cb_lines = [f"{'✅' if passed else '❌'} {label}" for label, passed in _cb]
        e.add_field(name=f"📋 Confluence Checklist ({conf}/12)",
            value="\n".join(_cb_lines), inline=False)

    e.set_footer(text=f"SignalBot IDX v2.0.6 • {now} • {random.choice(TIPS)}")
    return e

def sr_embed(r):
    now=datetime.now(WIB).strftime("%d %b %Y %H:%M WIB")
    e=discord.Embed(title=f"📐 Support & Resistance — {r['code']}",
        description=f"**Harga:** Rp {r['price']:,.0f}\n**Zona:** {r['zona']}\n**Posisi:** {r['price_pct']}% dari titik terendah",
        color=0x4f98a3, timestamp=datetime.now())
    if r['resist']:
        e.add_field(name="🔴 Resistance",
            value="\n".join([f"🔴 Rp {rv:,.0f}  _(+{round((rv-r['price'])/r['price']*100,2)}%)_"
                             +(" ← **TERDEKAT**" if rv==r['nr'] else "") for rv in r['resist']]),
            inline=False)
    if r['support']:
        e.add_field(name="🟢 Support",
            value="\n".join([f"🟢 Rp {sv:,.0f}  _(-{round((r['price']-sv)/r['price']*100,2)}%)_"
                             +(" ← **TERDEKAT**" if sv==r['ns'] else "") for sv in r['support']]),
            inline=False)
    rng=r['h52']-r['l52']; rp=round((r['price']-r['l52'])/rng*100,1) if rng else 0
    bf=int(rp/10); bar="█"*bf+"░"*(10-bf)
    e.add_field(name="📅 52-Week Range",
        value=f"Low: **Rp {r['l52']:,.0f}** [{bar}] High: **Rp {r['h52']:,.0f}**\nPosisi: **{rp}%** dari 52W Low",
        inline=False)
    e.set_footer(text=f"SignalBot IDX v2.0.6 • {now} • ⚠️ Edukatif")
    return e

# ═══════════════════════════════════════════════════════════════════════════════
# ANALISIS FUNDAMENTAL
# ═══════════════════════════════════════════════════════════════════════════════
def get_fundamental(code):
    """Ambil data fundamental via yfinance .info"""
    sym = f"{code.upper()}.JK"
    try:
        info = yf.Ticker(sym).info
        if not info:
            return None

        def safe(key):
            v = info.get(key)
            return None if v in (None, "N/A", float("inf"), float("-inf"), 0.0) else v

        price = safe("currentPrice") or safe("regularMarketPrice") or safe("previousClose")
        if price is None:
            return None

        eps  = safe("trailingEps")
        bvps = safe("bookValue")
        graham = None
        if eps and bvps and eps > 0 and bvps > 0:
            graham = (22.5 * eps * bvps) ** 0.5

        mcap = safe("marketCap")
        return {
            "code":         code.upper(),
            "name":         info.get("shortName", code.upper()),
            "sector":       info.get("sector",   "N/A"),
            "industry":     info.get("industry", "N/A"),
            "price":        price,
            "market_cap":   mcap,
            # Valuation
            "pe":           safe("trailingPE"),
            "forward_pe":   safe("forwardPE"),
            "pb":           safe("priceToBook"),
            "ps":           safe("priceToSalesTrailing12Months"),
            "ev_ebitda":    safe("enterpriseToEbitda"),
            "peg":          safe("pegRatio"),
            # Profitability
            "roe":          safe("returnOnEquity"),
            "roa":          safe("returnOnAssets"),
            "net_margin":   safe("profitMargins"),
            "gross_margin": safe("grossMargins"),
            "ebitda_margin":safe("ebitdaMargins"),
            # Financial Health
            "de_ratio":     safe("debtToEquity"),
            "current_ratio":safe("currentRatio"),
            "quick_ratio":  safe("quickRatio"),
            "total_debt":   safe("totalDebt"),
            # Growth
            "rev_growth":   safe("revenueGrowth"),
            "eps_growth":   safe("earningsGrowth"),
            # Dividend
            "div_yield":    safe("dividendYield"),
            "payout_ratio": safe("payoutRatio"),
            # Per-share
            "eps":          eps,
            "forward_eps":  safe("forwardEps"),
            "bvps":         bvps,
            # Graham
            "graham":       graham,
            # 52-week
            "high52":       safe("fiftyTwoWeekHigh"),
            "low52":        safe("fiftyTwoWeekLow"),
        }
    except Exception as e:
        print(f"[FA] {code}: {e}")
        return None

def analyze_fundamental(r):
    """
    Scoring 0-100 untuk penilaian fundamental saham.
    Kategori: Valuation (30), Profitability (25), Health (25), Growth (20).
    """
    score = 0
    details = {}

    # ── Valuation (30 pts) ────────────────────────────────────────────────
    v = 0
    pe = r.get("pe"); pb = r.get("pb"); peg = r.get("peg")
    graham = r.get("graham"); price = r.get("price")

    if pe  is not None:
        v += 10 if pe < 10 else 8 if pe < 15 else 6 if pe < 20 else 3 if pe < 25 else 0
    if pb  is not None:
        v += 10 if pb < 1 else 8 if pb < 1.5 else 5 if pb < 2.5 else 2 if pb < 4 else 0
    if peg is not None:
        v += 5 if peg < 0.5 else 4 if peg < 1 else 2 if peg < 1.5 else 0

    graham_margin = None
    if graham and price and price > 0:
        graham_margin = (graham - price) / graham * 100
        v += 5 if graham_margin > 30 else 3 if graham_margin > 0 else 1 if graham_margin > -20 else 0

    details["valuation"] = min(v, 30); score += details["valuation"]

    # ── Profitability (25 pts) ────────────────────────────────────────────
    p = 0
    roe = r.get("roe"); roa = r.get("roa"); nm = r.get("net_margin")

    if roe is not None:
        p += 10 if roe > 0.20 else 8 if roe > 0.15 else 5 if roe > 0.10 else 2 if roe > 0.05 else 0
    if roa is not None:
        p += 7  if roa > 0.10 else 5 if roa > 0.07 else 3 if roa > 0.04 else 1 if roa > 0 else 0
    if nm  is not None:
        p += 8  if nm  > 0.20 else 6 if nm  > 0.10 else 3 if nm  > 0.05 else 1 if nm  > 0 else 0

    details["profitability"] = min(p, 25); score += details["profitability"]

    # ── Financial Health (25 pts) ─────────────────────────────────────────
    h = 0
    de = r.get("de_ratio"); cr = r.get("current_ratio"); qr = r.get("quick_ratio")

    if de is not None:
        h += 10 if de < 30 else 8 if de < 60 else 5 if de < 100 else 2 if de < 150 else 0
    if cr is not None:
        h += 8  if cr > 2   else 6 if cr > 1.5  else 3 if cr > 1   else 0
    if qr is not None:
        h += 7  if qr > 1.5 else 5 if qr > 1    else 2 if qr > 0.7 else 0

    details["health"] = min(h, 25); score += details["health"]

    # ── Growth (20 pts) ───────────────────────────────────────────────────
    g = 0
    rg = r.get("rev_growth"); eg = r.get("eps_growth")

    if rg is not None:
        g += 10 if rg > 0.20 else 8 if rg > 0.10 else 5 if rg > 0.05 else 2 if rg > 0 else 0
    if eg is not None:
        g += 10 if eg > 0.20 else 8 if eg > 0.10 else 5 if eg > 0.05 else 2 if eg > 0 else 0

    details["growth"] = min(g, 20); score += details["growth"]

    # ── Verdict ───────────────────────────────────────────────────────────
    verdict = (
        "🟢 **UNDERVALUED** — Sangat menarik secara fundamental"  if score >= 70 else
        "🟩 **CUKUP MURAH** — Di bawah nilai wajar"              if score >= 55 else
        "🟡 **FAIR VALUE** — Harga wajar"                        if score >= 40 else
        "🟠 **AGAK MAHAL** — Di atas nilai wajar"                if score >= 25 else
        "🔴 **OVERVALUED** — Terlalu mahal secara fundamental"
    )

    return {"score": score, "verdict": verdict, "details": details, "graham_margin": graham_margin}

def _pct(v):   return f"{v*100:.1f}%" if v is not None else "N/A"
def _x(v):     return f"{v:.2f}x"     if v is not None else "N/A"
def _rp(v):    return f"Rp {v:,.0f}"  if v is not None else "N/A"
def _rp_b(v):  return f"Rp {v/1e9:,.1f}M" if v is not None else "N/A"  # miliar

def fundamental_embed(r, fa):
    now = datetime.now(WIB).strftime("%d %b %Y %H:%M WIB")
    mcap_str = _rp_b(r["market_cap"]) if r.get("market_cap") else "N/A"
    color = (0x00c853 if fa["score"] >= 70 else 0x8bc34a if fa["score"] >= 55 else
             0xffc107 if fa["score"] >= 40 else 0xff9800 if fa["score"] >= 25 else 0xf44336)

    e = discord.Embed(
        title=f"🔬 Analisis Fundamental — {r['code']}",
        description=(
            f"**{r['name']}**\n"
            f"📌 Sektor: {r['sector']} | Industri: {r['industry']}\n"
            f"💰 Harga: **{_rp(r['price'])}** | Market Cap: **{mcap_str}**"
        ),
        color=color, timestamp=datetime.now())

    # Valuation
    e.add_field(name="📊 Valuasi",
        value=(
            f"• P/E (TTM):      **{_x(r.get('pe'))}**\n"
            f"• Forward P/E:    **{_x(r.get('forward_pe'))}**\n"
            f"• P/B:            **{_x(r.get('pb'))}**\n"
            f"• P/S:            **{_x(r.get('ps'))}**\n"
            f"• EV/EBITDA:      **{_x(r.get('ev_ebitda'))}**\n"
            f"• PEG Ratio:      **{_x(r.get('peg'))}**"
        ), inline=True)

    # Graham Number
    gn = r.get("graham")
    gm = fa.get("graham_margin")
    if gn:
        gn_status = ("🟢 Di bawah Graham Number (MoS {:.1f}%)".format(gm) if gm and gm > 0
                     else "🔴 Di atas Graham Number ({:.1f}% overpriced)".format(abs(gm)) if gm
                     else "⚪ N/A")
        e.add_field(name="🏆 Graham Number",
            value=(
                f"• EPS:            **{_rp(r.get('eps'))}**\n"
                f"• Book Value/shr: **{_rp(r.get('bvps'))}**\n"
                f"• Graham Number:  **{_rp(gn)}**\n"
                f"• Harga saat ini: **{_rp(r['price'])}**\n"
                f"• Status: {gn_status}"
            ), inline=True)
    else:
        e.add_field(name="🏆 Graham Number",
            value="⚪ Data EPS/Book Value tidak tersedia", inline=True)

    # Profitability
    e.add_field(name="📈 Profitabilitas",
        value=(
            f"• ROE:            **{_pct(r.get('roe'))}**\n"
            f"• ROA:            **{_pct(r.get('roa'))}**\n"
            f"• Net Margin:     **{_pct(r.get('net_margin'))}**\n"
            f"• Gross Margin:   **{_pct(r.get('gross_margin'))}**\n"
            f"• EBITDA Margin:  **{_pct(r.get('ebitda_margin'))}**"
        ), inline=True)

    # Financial Health
    de = r.get("de_ratio")
    de_str = f"{de:.1f}" if de is not None else "N/A"
    e.add_field(name="🏦 Kesehatan Keuangan",
        value=(
            f"• Debt/Equity:    **{de_str}**\n"
            f"• Current Ratio:  **{_x(r.get('current_ratio'))}**\n"
            f"• Quick Ratio:    **{_x(r.get('quick_ratio'))}**\n"
            f"• Total Utang:    **{_rp_b(r.get('total_debt'))}**"
        ), inline=True)

    # Growth
    e.add_field(name="🚀 Pertumbuhan (YoY)",
        value=(
            f"• Revenue Growth: **{_pct(r.get('rev_growth'))}**\n"
            f"• EPS Growth:     **{_pct(r.get('eps_growth'))}**\n"
            f"• EPS (TTM):      **{_rp(r.get('eps'))}**\n"
            f"• Forward EPS:    **{_rp(r.get('forward_eps'))}**"
        ), inline=True)

    # Dividend
    dy = r.get("div_yield"); pr = r.get("payout_ratio")
    e.add_field(name="💰 Dividen",
        value=(
            f"• Dividend Yield: **{_pct(dy) if dy else 'Tidak ada dividen'}**\n"
            f"• Payout Ratio:   **{_pct(pr) if pr else 'N/A'}**"
        ), inline=True)

    # 52-Week
    h52 = r.get("high52"); l52 = r.get("low52"); p = r.get("price")
    if h52 and l52 and p:
        rng = h52 - l52
        pos = round((p - l52) / rng * 100, 1) if rng else 0
        bf  = int(pos / 10); bar = "█" * bf + "░" * (10 - bf)
        e.add_field(name="📉 52-Week Range",
            value=f"Low: **{_rp(l52)}** [{bar}] High: **{_rp(h52)}**\nPosisi: **{pos}%** dari 52W Low",
            inline=False)

    # Score & Verdict
    d = fa["details"]
    e.add_field(name="🎯 Skor Fundamental",
        value=(
            f"{score_bar(fa['score'])}\n\n"
            f"📊 Valuasi:    {d['valuation']}/30\n"
            f"📈 Profit:     {d['profitability']}/25\n"
            f"🏦 Kesehatan:  {d['health']}/25\n"
            f"🚀 Growth:     {d['growth']}/20"
        ), inline=True)
    e.add_field(name="📝 Kesimpulan",
        value=fa["verdict"], inline=True)

    e.set_footer(text=f"SignalBot IDX v2.0.6 • {now} • ⚠️ Bukan rekomendasi investasi. DYOR!")
    return e

async def build_weekly_brief():
    """Scan seluruh watchlist untuk fundamental undervalued — Senin pagi."""
    now = datetime.now(WIB)
    date_str = now.strftime("%A, %d %B %Y")
    results = []
    for code in WATCHLIST_FLAT:
        r = await asyncio.to_thread(get_fundamental, code)
        if r:
            fa = analyze_fundamental(r)
            results.append((r, fa))
    results.sort(key=lambda x: x[1]["score"], reverse=True)

    e = discord.Embed(
        title=f"📅 WEEKLY FUNDAMENTAL BRIEF — {date_str}",
        description="Ringkasan saham paling menarik secara fundamental dari watchlist minggu ini",
        color=0x4f98a3, timestamp=datetime.now())

    undervalued = [(r, fa) for r, fa in results if fa["score"] >= 55][:8]
    overvalued  = [(r, fa) for r, fa in results if fa["score"] < 40][:5]

    if undervalued:
        lines = []
        for r, fa in undervalued:
            gm = fa.get("graham_margin")
            gm_str = f" | MoS {gm:.0f}%" if gm and gm > 0 else ""
            lines.append(
                f"`{r['code']}` — {fa['verdict'].split(' ')[0]} **{fa['score']}pts** | "
                f"P/E {_x(r.get('pe'))} | P/B {_x(r.get('pb'))} | ROE {_pct(r.get('roe'))}{gm_str}"
            )
        e.add_field(name=f"🟢 Undervalued / Cukup Murah ({len(undervalued)})",
            value="\n".join(lines), inline=False)

    if overvalued:
        lines = [
            f"`{r['code']}` — {fa['verdict'].split(' ')[0]} **{fa['score']}pts** | P/E {_x(r.get('pe'))} | P/B {_x(r.get('pb'))}"
            for r, fa in overvalued
        ]
        e.add_field(name=f"🔴 Overvalued / Mahal ({len(overvalued)})",
            value="\n".join(lines), inline=False)

    e.add_field(name="💡 Tips",
        value="Gunakan `!fa [KODE]` untuk analisa fundamental lengkap\n`!fascan` untuk scan lengkap dengan filter",
        inline=False)
    e.set_footer(text=f"SignalBot IDX v2.0.6 • {now.strftime('%H:%M WIB')} • ⚠️ Bukan rekomendasi investasi")
    return e

# ═══════════════════════════════════════════════════════════════════════════════
# MARKET BRIEF
# ═══════════════════════════════════════════════════════════════════════════════
async def build_morning_brief():
    now = datetime.now(WIB)
    date_str = now.strftime("%A, %d %B %Y")
    macro = await asyncio.to_thread(get_macro)

    def mfmt(k, prefix="", suffix="", decimals=2):
        d=macro.get(k)
        if d is None: return "N/A"
        a="▲" if d['change']>=0 else "▼"
        cl=0x00e676 if d['change']>=0 else 0xff1744
        return f"{prefix}{d['price']:,.{decimals}f}{suffix}  {a} {abs(d['pct']):.2f}%"

    e=discord.Embed(
        title=f"🌅 MARKET BRIEF PAGI — {date_str}",
        description="Ringkasan pasar sebelum sesi pembukaan BEI",
        color=0x4f98a3, timestamp=datetime.now())

    # IHSG
    ih=macro.get("IHSG")
    if ih:
        a="▲" if ih['change']>=0 else "▼"; sent="🟢 Bullish" if ih['change']>=0 else "🔴 Bearish"
        e.add_field(name="🇮🇩 IHSG",
            value=f"**{ih['price']:,.2f}**  {a} {abs(ih['change']):,.2f} ({ih['pct']:+.2f}%)\nSentimen: {sent}",
            inline=False)

    # EIDO overnight — early warning sentimen asing sebelum sesi buka
    _reg_data = await asyncio.to_thread(_get_cached_regime_data)
    _eido = (_reg_data or {}).get("eido")
    if _eido:
        _p1 = _eido.get("pct_1d") or 0.0
        _icon = "🟢" if _p1 > 0 else "🔴" if _p1 < 0 else "⚪"
        _hint_lines = [
            f"**${_eido['price']:.2f}**  {_icon} **{_p1:+.2f}%** overnight",
            f"_Close NYSE {_eido['last_date_nyt']} ≈ {_eido['wib_close_date']} 04:00 WIB_",
        ]
        _flags = (_reg_data or {}).get("eido_flags") or []
        for _f in _flags:
            _hint_lines.append(_f)
        if not _flags:
            _hint_lines.append("_Pergerakan masih dalam range normal — tidak ada flag overnight._")
        e.add_field(name="🌎 Sentimen Asing (EIDO — leading indicator)",
            value="\n".join(_hint_lines), inline=False)

    # Makro Global
    e.add_field(name="💱 Data Makro",
        value=(f"• USD/IDR: **{mfmt('USDIDR','Rp ','/USD',0)}**\n"
               f"• Brent Oil: **{mfmt('OIL','$','/bbl')}**\n"
               f"• Gold: **{mfmt('GOLD','$','/oz',1)}**"),
        inline=True)

    # Top Pick (scan cepat 10 saham LQ45)
    QUICK_SCAN = ["BBCA","BBRI","TLKM","ASII","ARCI","BREN","UNTR","BMRI","EMAS","GOTO"]
    picks=[]
    for code in QUICK_SCAN:
        r=await asyncio.to_thread(generate_signal, code)
        if r and "BUY" in r["signal"]: picks.append(r)
    picks.sort(key=lambda x:x["score"],reverse=True)
    if picks:
        e.add_field(name="🎯 Top Pick Pagi Ini",
            value="\n".join([f"{i+1}. `{r['code']}` — {r['signal']} (Skor {r['score']}%)"
                             for i,r in enumerate(picks[:5])]),
            inline=True)

    # Jadwal & Tips
    e.add_field(name="📅 Jadwal Market",
        value="• 09:00 WIB — Sesi 1 Dibuka\n• 12:00–13:30 WIB — Istirahat\n• 13:30 WIB — Sesi 2 Dibuka\n• 15:50 WIB — Pre-closing\n• 16:00 WIB — Penutupan",
        inline=False)
    # News Pasar Global + Indonesia
    global_news, id_news = await asyncio.gather(
        asyncio.to_thread(get_global_news, 5),
        asyncio.to_thread(get_indonesia_news, 5),
    )
    e.add_field(name="🌐 News Pasar Global", value=fmt_news(global_news), inline=False)
    e.add_field(name="🇮🇩 News Pasar Modal Indonesia", value=fmt_news(id_news), inline=False)

    e.add_field(name="",
        value=f"⚡ Gunakan `!signal [KODE]` untuk analisa lengkap\n🔍 `!scan` untuk scan seluruh watchlist\n📰 `!news [KODE]` untuk berita emiten",
        inline=False)
    e.set_footer(text=f"SignalBot IDX v2.0.6 • {now.strftime('%H:%M WIB')} • ⚠️ Bukan rekomendasi investasi")
    return e

async def build_midday_brief():
    now=datetime.now(WIB); date_str=now.strftime("%A, %d %B %Y")
    ih=await asyncio.to_thread(get_price,"^JKSE")
    e=discord.Embed(title=f"🌤 RINGKASAN SESI PAGI — {date_str}",
        description="Update tengah hari — persiapan sesi 2",
        color=0xe8af34, timestamp=datetime.now())
    if ih:
        a="▲" if ih['change']>=0 else "▼"
        e.add_field(name="🇮🇩 IHSG Terkini",
            value=f"**{ih['price']:,.2f}**  {a} {abs(ih['change']):,.2f} ({ih['pct']:+.2f}%)", inline=False)
    e.add_field(name="💡 Strategi Sesi 2",
        value=("• Perhatikan saham dengan volume tiba-tiba naik\n"
               "• Waspadai reversal di saham yang sudah naik >5% sejak pagi\n"
               "• Gunakan `!scan` untuk cek sinyal terbaru"), inline=False)
    e.set_footer(text=f"SignalBot IDX v2.0.6 • {now.strftime('%H:%M WIB')}")
    return e

async def build_closing_brief():
    now=datetime.now(WIB); date_str=now.strftime("%A, %d %B %Y")
    ih=await asyncio.to_thread(get_price,"^JKSE"); macro=await asyncio.to_thread(get_macro)
    CLOSE_SCAN=["BBCA","BBRI","TLKM","ASII","ARCI","BREN","UNTR","EMAS","AADI","PTBA"]
    results=[]
    for code in CLOSE_SCAN:
        r=await asyncio.to_thread(generate_signal, code)
        if r: results.append(r)
    buys=sorted([r for r in results if "BUY" in r["signal"]],key=lambda x:x["score"],reverse=True)
    e=discord.Embed(title=f"🌆 CLOSING BRIEF — {date_str}",
        description="Ringkasan akhir perdagangan hari ini",
        color=0x4f98a3, timestamp=datetime.now())
    if ih:
        a="▲" if ih['change']>=0 else "▼"
        e.add_field(name="🇮🇩 IHSG Penutupan",
            value=f"**{ih['price']:,.2f}**  {a} {abs(ih['change']):,.2f} ({ih['pct']:+.2f}%)", inline=False)
    if buys:
        e.add_field(name="🎯 Watchlist Besok",
            value="\n".join([f"{i+1}. `{r['code']}` — {r['signal']} | Skor {r['score']}% | SL Rp {r['sl']:,.0f}"
                             for i,r in enumerate(buys[:5])]),
            inline=False)
    g=macro.get("GOLD"); usd=macro.get("USDIDR")
    macro_txt=[]
    if g: macro_txt.append(f"🥇 Gold: **${g['price']:,.1f}** ({g['pct']:+.2f}%)")
    if usd: macro_txt.append(f"💵 USD/IDR: **{usd['price']:,.0f}** ({usd['pct']:+.2f}%)")
    if macro_txt: e.add_field(name="🌏 Update Makro",value="\n".join(macro_txt),inline=False)

    # News Pasar Global + Indonesia
    global_news, id_news = await asyncio.gather(
        asyncio.to_thread(get_global_news, 5),
        asyncio.to_thread(get_indonesia_news, 5),
    )
    e.add_field(name="🌐 News Pasar Global", value=fmt_news(global_news), inline=False)
    e.add_field(name="🇮🇩 News Pasar Modal Indonesia", value=fmt_news(id_news), inline=False)

    # News Per Emiten (top BUY picks)
    top_codes = [r["code"] for r in buys[:3]]
    for code in top_codes:
        emiten_news = await asyncio.to_thread(get_emiten_news, code, 3)
        if emiten_news:
            e.add_field(name=f"📋 News {code}", value=fmt_news(emiten_news), inline=False)

    e.add_field(name="💡 Reminder",
        value="Pasar besok buka 09:00 WIB\nGunakan `!signal [KODE]` sebelum entry\n⚠️ Selalu pasang Stop Loss!",
        inline=False)
    e.set_footer(text=f"SignalBot IDX v2.0.6 • {now.strftime('%H:%M WIB')} • ⚠️ Bukan rekomendasi investasi")
    return e

# ═══════════════════════════════════════════════════════════════════════════════
# COMMANDS
# ═══════════════════════════════════════════════════════════════════════════════
@bot.event
async def on_ready():
    print(f"✅ SignalBot IDX v2.0.6 Online: {bot.user}")
    _journal_init_db()
    _cache_load()  # restore cache dari restart sebelumnya
    auto_signal_loop.start()
    market_brief_loop.start()
    edu_loop.start()
    breakout_alert_loop.start()
    reentry_alert_loop.start()
    journal_eval_loop.start()
    status_rotation.start()
    print(f"📋 Watchlist: {len(WATCHLIST_FLAT)} saham")
    print("🕐 Auto Brief: 08:45 / 12:15 / 16:15 WIB (Senin-Jumat)")
    print("📚 Edu Loop: 07:30 tip harian | Senin 08:00 weekly lesson | 13:00 quiz siang")
    print("🔔 Breakout Alert: setiap 15 menit jam 09:00–16:00 WIB (Senin-Jumat)")
    print(f"📝 Signal Journal: aktif" + (f" → channel {JOURNAL_CHANNEL_ID}" if JOURNAL_CHANNEL_ID else " (SQLite only)"))

@tasks.loop(seconds=30)
async def status_rotation():
    statuses = [
        f"📈 {len(WATCHLIST_FLAT)} saham BEI | !help",
        "🔍 !signal [KODE] — Full TA",
        "📊 !chart [KODE] — Candlestick Chart",
        "🕐 !mtf [KODE] — Multi-Timeframe",
        "📐 !sr [KODE] — Support & Resistance",
        "🔄 !scan — Scan 60 Saham",
    ]
    await bot.change_presence(activity=discord.Activity(
        type=discord.ActivityType.watching, name=random.choice(statuses)))

# ── Help Embed Builders ───────────────────────────────────────────────────────

def _help_home() -> discord.Embed:
    e = discord.Embed(
        title="🤖 SignalBot IDX v2.0.6",
        description=(
            f"```\n"
            f"  Bursa Efek Indonesia — Full Edition\n"
            f"  {len(WATCHLIST_FLAT)} Saham · 10 Sektor · IDX30 / LQ45\n"
            f"```\n"
            "Pilih kategori di bawah untuk melihat daftar command.\n"
        ),
        color=0x4f98a3)
    e.add_field(
        name="📋 Kategori Command",
        value=(
            "📟 **Teknikal** — signal, chart, swing, scan, pattern\n"
            "🔬 **Fundamental** — FA scoring, compare, scan undervalue\n"
            "🛡 **Risk & Lab** — sizing, backtest, strategy lab, correlasi\n"
            "📚 **Edukasi** — 30 topik, kamus istilah, weekly lesson\n"
            "📰 **News & Brief** — market brief, news emiten, IHSG\n"
            "📦 **Lainnya** — volume, dividen, replay, journal, ping"
        ),
        inline=False)
    e.add_field(
        name="⏰ Jadwal Otomatis (WIB)",
        value=(
            "`07:30` Tip Pagi harian\n"
            "`08:00` Weekly Lesson (Senin)\n"
            "`08:30` Weekly Brief (Senin)\n"
            "`08:45` Morning Brief\n"
            "`09:15 & 15:45` Auto Signal Scan\n"
            "`09:00–16:00` Swing Alert tiap 15 menit\n"
            "`12:15` Midday Brief · `16:15` Closing Brief"
        ),
        inline=True)
    e.add_field(
        name="🆕 v2.0.6 Highlights",
        value=(
            "🎯 Swing Setup Engine 16 named setups\n"
            "🔔 Alert = identik `!signal` (quality ≥ 60)\n"
            "📚 30 topik edu: corporate action + strategi\n"
            "🔬 Strategy Lab: 11 strategi, walk-forward\n"
            "📰 News: Reuters + CNBC ID + Bisnis + Kontan"
        ),
        inline=True)
    e.set_footer(text="⚠️ Bukan rekomendasi investasi · DYOR · SignalBot IDX v2.0.6")
    return e

def _help_teknikal() -> discord.Embed:
    e = discord.Embed(
        title="📟 Analisis Teknikal",
        color=0x00bcd4)
    e.add_field(name="Sinyal & Screener", value=(
        "`!signal [KODE]` — Full TA · 16 swing setup · SL/TP · Ichimoku\n"
        "`!scan` / `!scan [sektor]` — Scan BUY terkuat dari watchlist\n"
        "`!swing [KODE/sektor/idx30/lq45]` — Swing screener 1–4 minggu\n"
        "`!breakout [KODE/sektor]` — Deteksi breakout resistance/support"
    ), inline=False)
    e.add_field(name="Chart & Pattern", value=(
        "`!chart [KODE] [period]` — Candlestick + indikator (PNG)\n"
        "`!fullchart [KODE] [period]` — Chart teknikal + pattern gabungan\n"
        "`!pattern [KODE] [period]` — Double Top/Bottom, Triangle, Flag\n"
        "`!sr [KODE]` — Support & Resistance levels\n"
        "`!mtf [KODE]` — Multi-Timeframe Daily / Weekly / 4H"
    ), inline=False)
    e.add_field(name="📅 Period yang valid",
        value="`1mo`  `3mo` *(default)*  `6mo`  `1y`  `ytd`  `3y`  `5y`",
        inline=False)
    e.add_field(name="🏭 Sektor untuk !scan / !swing",
        value="`perbankan` `energi` `industri` `telko` `consumer` `emas` `ebt` `properti` `keuangan` `logistik`",
        inline=False)
    e.set_footer(text="← Kembali: !help · SignalBot IDX v2.0.6")
    return e

def _help_fundamental() -> discord.Embed:
    e = discord.Embed(
        title="🔬 Analisis Fundamental",
        color=0x66bb6a)
    e.add_field(name="Analisis Per Saham", value=(
        "`!fa [KODE]` — Scoring 0–100: Valuasi + Profitabilitas + Kesehatan + Growth\n"
        "`!compare [K1] [K2]` — Perbandingan fundamental 2 saham side-by-side\n"
        "`!dividend [KODE]` — Yield, history dividen, simulasi, cum-date"
    ), inline=False)
    e.add_field(name="Scan & Digest", value=(
        "`!fascan` — Scan undervalue seluruh watchlist (skor FA tinggi)\n"
        "`!fascan under` — Filter hanya yang undervalued (Graham MoS > 0)\n"
        "`!fascan [sektor]` — Filter per sektor\n"
        "`!weeklybrief` — Weekly digest fundamental + top pick Senin"
    ), inline=False)
    e.add_field(name="📊 Komponen FA Scoring", value=(
        "• **Valuasi** (P/E, P/B, PEG) · **Profitabilitas** (ROE, Net Margin, ROA)\n"
        "• **Kesehatan** (D/E, Current Ratio) · **Growth** (EPS & Revenue CAGR)\n"
        "• **Graham Number** — Margin of Safety otomatis"
    ), inline=False)
    e.set_footer(text="← Kembali: !help · SignalBot IDX v2.0.6")
    return e

def _help_risk() -> discord.Embed:
    e = discord.Embed(
        title="🛡 Risk Management & Backtest",
        color=0xef5350)
    e.add_field(name="Risk Management", value=(
        "`!regime` — Kondisi pasar IHSG: Bull / Bear / Sideways\n"
        "`!sizing [KODE] [modal] [risk%]` — Kalkulasi lot & risiko optimal\n"
        "`!trail [KODE] [entry]` — Trailing stop ATR-based\n"
        "`!correlasi` / `!correlasi [sektor]` — Matriks korelasi antar saham"
    ), inline=False)
    e.add_field(name="Backtest & Strategy Lab", value=(
        "`!backtest [KODE] [period]` — Backtest confluence + equity curve\n"
        "`!btswing [KODE] [period]` — Backtest swing + S/R aware exit\n"
        "`!lab [KODE] [period]` — Strategy Lab: bandingkan 11 strategi TA\n"
        "`!labmatrix [strategy] [period]` — Test 1 strategi di 8 saham sekaligus\n"
        "`!wfbt [KODE] [period]` — Walk-Forward Backtest multi-window\n"
        "`!replay [KODE] [period]` — Validasi akurasi signal historis"
    ), inline=False)
    e.add_field(name="📊 Period Backtest",
        value="`3mo`  `6mo`  `1y` *(default)*  `2y`  `3y`",
        inline=False)
    e.add_field(name="📝 Signal Journal", value=(
        "`!stats [all|7d|30d|90d|regime]` — Win rate & performance statistik\n"
        "`!journal [KODE]` — History sinyal per saham"
    ), inline=False)
    e.set_footer(text="← Kembali: !help · SignalBot IDX v2.0.6")
    return e

def _help_edukasi() -> discord.Embed:
    e = discord.Embed(
        title="📚 Edukasi Pasar Saham",
        color=0x7c4dff)
    e.add_field(name="Command Edukasi", value=(
        "`!edu` — Daftar semua 30 topik\n"
        "`!edu [topik]` — Materi lengkap per topik\n"
        "`!kamus [istilah]` — Definisi istilah keuangan (30+ istilah)"
    ), inline=False)
    e.add_field(name="📖 Topik Tersedia", value=(
        "**Teknikal:** `rsi` `macd` `ema` `bollinger` `support_resistance` `candlestick` `volume`\n"
        "**Fundamental:** `pe` `pb` `roe` `graham` `lapkeu` `dividen`\n"
        "**Makro:** `inflasi` `suku_bunga` `fed` `nilai_tukar` `komoditas`\n"
        "**Emiten:** `moat` `manajemen`\n"
        "**Corporate Action:** `corporate_action` `rights_issue` `waran` `stock_split` `buyback` `ipo`\n"
        "**Strategi:** `trend_following` `swing_setup` `breakout_trading` `pullback_entry` `risk_management` `position_sizing` `vcp`"
    ), inline=False)
    e.add_field(name="⏰ Jadwal Otomatis", value=(
        "`07:30` — Tip Pagi harian (channel edu)\n"
        "`08:00 Senin` — Weekly Lesson: topik berputar tiap minggu"
    ), inline=False)
    e.set_footer(text="← Kembali: !help · SignalBot IDX v2.0.6")
    return e

def _help_news() -> discord.Embed:
    e = discord.Embed(
        title="📰 News & Market Brief",
        color=0xffa726)
    e.add_field(name="News", value=(
        "`!news` — News global + Indonesia terbaru\n"
        "`!news global` — Reuters, Investing.com\n"
        "`!news id` — CNBC Indonesia, Bisnis.com, Kontan\n"
        "`!news [KODE]` — News spesifik per emiten"
    ), inline=False)
    e.add_field(name="Market Brief", value=(
        "`!brief` — Market Brief manual (IHSG + top pick)\n"
        "`!ihsg` — Data IHSG terkini + chart\n"
        "`!watchlist` — Daftar semua saham per sektor\n"
        "`!ping` — Cek latensi & status bot"
    ), inline=False)
    e.add_field(name="⏰ Brief Otomatis (WIB)", value=(
        "`08:30 Senin` — Weekly Fundamental Brief\n"
        "`08:45` — Morning Brief: IHSG, makro, top pick\n"
        "`12:15` — Midday Brief: update tengah hari\n"
        "`16:15` — Closing Brief: rangkuman penutupan"
    ), inline=False)
    e.set_footer(text="← Kembali: !help · SignalBot IDX v2.0.6")
    return e

def _help_lainnya() -> discord.Embed:
    e = discord.Embed(
        title="📦 Volume, Dividen & Lainnya",
        color=0x26a69a)
    e.add_field(name="Volume & Dividen", value=(
        "`!volume` — Scan volume spike seluruh watchlist\n"
        "`!volume [sektor/idx30/lq45]` — Filter per grup\n"
        "`!volume [KODE]` — Detail volume + money flow (OBV/CMF/MFI)\n"
        "`!dividend [KODE]` — Yield, history, cum-date, simulasi investasi"
    ), inline=False)
    e.add_field(name="Signal Journal", value=(
        "`!stats` / `!stats [7d|30d|90d|regime]` — Statistik win rate\n"
        "`!journal [KODE]` — History sinyal per saham"
    ), inline=False)
    e.add_field(name="Utilitas", value=(
        "`!watchlist` — Daftar 70+ saham per sektor\n"
        "`!ihsg` — Data IHSG + chart 6 bulan\n"
        "`!ping` — Cek latensi & uptime bot\n"
        "`!price [KODE]` — Harga cepat tanpa analisis"
    ), inline=False)
    e.set_footer(text="← Kembali: !help · SignalBot IDX v2.0.6")
    return e

# ── HelpView ──────────────────────────────────────────────────────────────────

class HelpView(ui.View):
    def __init__(self):
        super().__init__(timeout=120)

    @ui.button(label="📟 Teknikal", style=discord.ButtonStyle.primary, row=0)
    async def btn_teknikal(self, interaction: discord.Interaction, button: ui.Button):
        await interaction.response.edit_message(embed=_help_teknikal(), view=self)

    @ui.button(label="🔬 Fundamental", style=discord.ButtonStyle.success, row=0)
    async def btn_fundamental(self, interaction: discord.Interaction, button: ui.Button):
        await interaction.response.edit_message(embed=_help_fundamental(), view=self)

    @ui.button(label="🛡 Risk & Lab", style=discord.ButtonStyle.danger, row=0)
    async def btn_risk(self, interaction: discord.Interaction, button: ui.Button):
        await interaction.response.edit_message(embed=_help_risk(), view=self)

    @ui.button(label="📚 Edukasi", style=discord.ButtonStyle.secondary, row=1)
    async def btn_edukasi(self, interaction: discord.Interaction, button: ui.Button):
        await interaction.response.edit_message(embed=_help_edukasi(), view=self)

    @ui.button(label="📰 News & Brief", style=discord.ButtonStyle.secondary, row=1)
    async def btn_news(self, interaction: discord.Interaction, button: ui.Button):
        await interaction.response.edit_message(embed=_help_news(), view=self)

    @ui.button(label="📦 Lainnya", style=discord.ButtonStyle.secondary, row=1)
    async def btn_lainnya(self, interaction: discord.Interaction, button: ui.Button):
        await interaction.response.edit_message(embed=_help_lainnya(), view=self)

    @ui.button(label="🏠 Home", style=discord.ButtonStyle.primary, row=1)
    async def btn_home(self, interaction: discord.Interaction, button: ui.Button):
        await interaction.response.edit_message(embed=_help_home(), view=self)

@bot.command(name="help")
async def help_cmd(ctx):
    await ctx.send(embed=_help_home(), view=HelpView())

@bot.command(name="signal")
async def signal_cmd(ctx, code: str = "BBCA"):
    async with ctx.typing():
        r = await asyncio.to_thread(generate_signal, code)
    if r is None:
        await ctx.send(f"❌ Data **{code.upper()}** tidak tersedia")
        return
    await ctx.message.add_reaction("✅")
    await ctx.send(embed=signal_embed(r), view=SignalView(code.upper()))
    await log_signal_to_journal(r, bot)
    # Simpan swing setup ke memory untuk re-entry alert
    if r.get("swing_setup"):
        try:
            setup_memory_save(r)
        except Exception:
            pass

@bot.command(name="chart")
async def chart_cmd(ctx, code: str = "BBCA", period: str = "3mo"):
    valid_periods = ["1mo","3mo","6mo","1y","ytd","3y","5y"]
    if period not in valid_periods:
        await ctx.send(f"⚠️ Period tidak valid. Pilih: `{'` `'.join(valid_periods)}`"); return
    await ctx.message.add_reaction("⏳")
    async with ctx.typing():
        buf = await asyncio.to_thread(generate_chart, code, period)
    await ctx.message.remove_reaction("⏳", bot.user)
    if buf is None:
        await ctx.send(f"❌ Chart **{code.upper()}** tidak tersedia")
        await ctx.message.add_reaction("❌"); return
    file = discord.File(buf, filename=f"{code.upper()}_chart.png")
    await ctx.message.add_reaction("✅")
    await ctx.send(
        content=f"📊 **{code.upper()}** — {period} | EMA 20/50/100/200 + BB + Supertrend + Volume + RSI + MACD",
        file=file)

@bot.command(name="sr")
async def sr_cmd(ctx, code: str = "BBCA"):
    async with ctx.typing():
        r = await asyncio.to_thread(analyze_sr, code)
    if r is None:
        await ctx.send(f"❌ Data S/R **{code.upper()}** tidak tersedia"); return
    await ctx.message.add_reaction("✅")
    await ctx.send(embed=sr_embed(r))

@bot.command(name="mtf")
async def mtf_cmd(ctx, code: str = "BBCA"):
    async with ctx.typing():
        r = await asyncio.to_thread(mtf_signal, code)
    now=datetime.now(WIB).strftime("%d %b %Y %H:%M WIB")
    e=discord.Embed(title=f"🕐 Multi-Timeframe — {code.upper()}", color=0x4f98a3, timestamp=datetime.now())
    icons={"Daily":"📅","Weekly":"📆","4H":"⏰"}; bulls=0
    for tf,d in r.items():
        if d is None: e.add_field(name=f"{icons[tf]} {tf}", value="❌ N/A", inline=True); continue
        b=d['bull_count']; bulls+=b
        trend="🟢 BULLISH" if b>=3 else "🔴 BEARISH" if b<=1 else "🟡 NETRAL"
        e.add_field(name=f"{icons[tf]} {tf}",
            value=f"{trend} ({b}/4)\nRSI: **{d['rsi']}** | MACD: {'📈' if d['macd_pos'] else '📉'}\nEMA20: {'✅' if d['above_ema'] else '❌'}",
            inline=True)
    overall=("🟢 KUAT BULLISH" if bulls>=9 else "🟩 BULLISH" if bulls>=6 else
             "🔴 KUAT BEARISH" if bulls<=3 else "🟥 BEARISH" if bulls<=5 else "🟡 MIXED")
    e.add_field(name="📊 Konsensus MTF", value=f"**{overall}** (total bull: {bulls}/12)", inline=False)
    e.set_footer(text=f"SignalBot IDX v2.0.6 • {now} • ⚠️ Edukatif")
    await ctx.message.add_reaction("✅")
    await ctx.send(embed=e)

@bot.command(name="price")
async def price_cmd(ctx, code: str = "BBCA"):
    async with ctx.typing():
        r = await asyncio.to_thread(get_price, code)
    if r is None:
        await ctx.send(f"❌ Gagal mengambil harga **{code.upper()}**"); return
    c=0x43aa2a if r['change']>=0 else 0xd163a7; a="▲" if r['change']>=0 else "▼"
    e=discord.Embed(title=f"💰 Harga — {r['code']}", color=c, timestamp=datetime.now())
    e.add_field(name="Harga", value=f"**Rp {r['price']:,.0f}**", inline=True)
    e.add_field(name="Perubahan", value=f"**{a} Rp {abs(r['change']):,.0f} ({r['pct']:+.2f}%)**", inline=True)
    e.add_field(name="Volume", value=f"{r['volume']:,}", inline=True)
    e.set_footer(text=f"SignalBot IDX v2.0.6 • {datetime.now(WIB).strftime('%d %b %Y %H:%M WIB')}")
    await ctx.message.add_reaction("✅")
    await ctx.send(embed=e)

@bot.command(name="ihsg")
async def ihsg_cmd(ctx):
    async with ctx.typing():
        r = await asyncio.to_thread(get_price, "^JKSE")
    if r is None:
        await ctx.send("❌ Gagal mengambil data IHSG"); return
    c=0x43aa2a if r['change']>=0 else 0xd163a7; a="▲" if r['change']>=0 else "▼"
    e=discord.Embed(title="🇮🇩 Indeks Harga Saham Gabungan (IHSG)", color=c, timestamp=datetime.now())
    e.add_field(name="Level", value=f"**{r['price']:,.2f}**", inline=True)
    e.add_field(name="Perubahan", value=f"**{a} {abs(r['change']):,.2f} ({r['pct']:+.2f}%)**", inline=True)
    e.add_field(name="Sentimen", value="🟢 **Bullish**" if r['change']>=0 else "🔴 **Bearish**", inline=True)
    e.set_footer(text=f"SignalBot IDX v2.0.6 • {datetime.now(WIB).strftime('%d %b %Y %H:%M WIB')}")
    await ctx.message.add_reaction("✅")
    await ctx.send(embed=e)

@bot.command(name="scan")
async def scan_cmd(ctx, sektor: str = None):
    # Filter mode: !scan hot / !scan bullish / !scan volume → scan SELURUH IDX
    _hot_aliases = {"hot", "bullish", "volume", "pick", "top"}
    hot_mode = sektor and sektor.lower() in _hot_aliases
    if hot_mode:
        sektor = None

    target=SEKTOR_MAP.get(sektor.lower(),WATCHLIST_FLAT) if sektor else WATCHLIST_FLAT
    label=sektor.upper() if sektor and sektor.lower() in SEKTOR_MAP else f"Semua ({len(WATCHLIST_FLAT)})"

    if hot_mode:
        total_stocks = len(ALL_IDX_STOCKS)
        m = await ctx.send(f"⏳ **Swing Scan seluruh IDX** ({total_stocks} saham)...\n"
                           f"Tahap 1: Batch pre-filter swing (~10 detik)\n"
                           f"Tahap 2: Full analysis pada yang lolos filter")

        # Tahap 1: Batch pre-filter swing (cepat, ~5-10 detik)
        prefilter = await asyncio.to_thread(idx_prefilter_bullish_volume, ALL_IDX_STOCKS, "3mo", 1.3)
        pre_codes = [h["code"] for h in prefilter]
        # Buat lookup pre-filter data
        _pf_map = {h["code"]: h for h in prefilter}

        await m.edit(content=(
            f"⏳ **Swing Scan seluruh IDX** ({total_stocks} saham)\n"
            f"✅ Tahap 1: {len(pre_codes)} saham lolos pre-filter dari {total_stocks}\n"
            f"⏳ Tahap 2: Full analysis {len(pre_codes)} saham... (~{len(pre_codes)*3}s)"))

        # Tahap 2: Full signal hanya pada yang lolos pre-filter
        results = []
        for code in pre_codes:
            r = await asyncio.to_thread(generate_signal, code)
            if r:
                results.append(r)

        # Filter final: hanya yang ada swing setup terdeteksi
        hot_picks = [r for r in results if r.get("swing_build") is not None]
        hot_picks.sort(
            key=lambda x: (
                x["swing_setup"].get("quality", 0),
                x.get("vol_ratio", 0)
            ), reverse=True)

        # Watch: lolos pre-filter, punya setup tapi belum BUY, atau belum ada setup
        _watch = [r for r in results if r.get("swing_build") is None]
        _watch.sort(key=lambda x: x.get("score", 0), reverse=True)

        now = datetime.now(WIB).strftime("%d %b %Y %H:%M WIB")
        e = discord.Embed(
            title="🔥 Swing Scan — Seluruh IDX",
            description=(f"{now}\n"
                         f"📊 **{total_stocks}** saham di-scan → "
                         f"**{len(pre_codes)}** lolos pre-filter → "
                         f"**{len(hot_picks)}** ada swing setup\n\n"
                         f"_Hanya saham dengan setup engine aktif (VCP, Donchian, Flat-Base, dll.)_"),
            color=0xff6d00, timestamp=datetime.now())

        if hot_picks:
            lines = []
            for r in hot_picks[:15]:
                _sb   = r["swing_build"]
                _sp   = r["swing_setup"]
                _q    = _sp.get("quality", 0)
                _sname = _sp.get("setup_type", "")
                _elo  = _sp.get("entry_zone_lo", r["price"])
                _ehi  = _sp.get("entry_zone_hi", _elo)
                _mf5  = r.get("mf_5d", 0)
                _flow = "📈" if _mf5 > 0 else "📉" if _mf5 < 0 else "➖"
                if _elo != _ehi:
                    _entry_str = f"{_elo:,.0f}–{_ehi:,.0f}"
                else:
                    _entry_str = f"{_elo:,.0f}"
                lines.append(
                    f"`{r['code']}` Rp {r['price']:,.0f} | "
                    f"**{_sname}** Q={_q}% | "
                    f"Entry {_entry_str} | "
                    f"Vol **{r['vol_ratio']}x** {_flow}"
                )
            e.add_field(name=f"🟢 Swing Setup Aktif ({len(hot_picks)})",
                value="\n".join(lines), inline=False)
        else:
            e.add_field(name="❌ Tidak ada setup",
                value="Tidak ada swing setup yang terdeteksi saat ini. Coba lagi besok.",
                inline=False)

        # Watch: lolos pre-filter tapi belum ada setup
        if _watch:
            e.add_field(
                name=f"👀 Pantau — Belum Ada Setup ({len(_watch)})",
                value=", ".join([
                    f"`{r['code']}` (RSI {r['rsi']}, {r['vol_ratio']}x)"
                    for r in _watch[:12]]),
                inline=False)

        e.set_footer(text=f"!scan hot | !signal [KODE] untuk detail • {random.choice(TIPS)}")
        await m.delete()
        await ctx.send(embed=e)
        return

    # Normal scan mode (non-hot)
    m=await ctx.send(f"⏳ Scanning **{label}**... (~{len(target)*3}s)")
    results=[]
    for code in target:
        r=await asyncio.to_thread(generate_signal, code)
        if r: results.append(r)
    buys=sorted([r for r in results if "BUY" in r["signal"]],key=lambda x:x["score"],reverse=True)
    sells=[r for r in results if "SELL" in r["signal"]]
    watch=[r for r in results if "BUY" not in r["signal"] and "SELL" not in r["signal"]]
    now=datetime.now(WIB).strftime("%d %b %Y %H:%M WIB")
    e=discord.Embed(title=f"🔍 Scan Result — {label}",
        description=f"{now} | {len(results)} dianalisa", color=0x4f98a3, timestamp=datetime.now())
    if buys:
        e.add_field(name=f"🟢 BUY ({len(buys)})",
            value="\n".join([f"`{r['code']}` Rp {r['price']:,.0f} | {score_bar(r['score'])} | {r['signal']}"
                             for r in buys[:10]]), inline=False)
    if sells:
        e.add_field(name=f"🔴 SELL ({len(sells)})",
            value="\n".join([f"`{r['code']}` Rp {r['price']:,.0f} | Skor {r['score']}% | {r['signal']}"
                             for r in sells[:5]]), inline=False)
    if watch:
        e.add_field(name=f"🟡 NETRAL / SKIP ({len(watch)})",
            value=", ".join([f"`{r['code']}`" for r in watch[:12]]), inline=False)
    e.set_footer(text=f"⚠️ Bukan rekomendasi investasi • {random.choice(TIPS)}")
    await m.delete()
    await ctx.send(embed=e)

@bot.command(name="brief")
async def brief_cmd(ctx):
    async with ctx.typing():
        e = await build_morning_brief()
    await ctx.message.add_reaction("✅")
    await ctx.send(embed=e)

@bot.command(name="news")
async def news_cmd(ctx, code: str = None):
    """
    !news         → semua (global + Indonesia)
    !news global  → hanya berita global
    !news id      → hanya berita Indonesia
    !news [KODE]  → berita per emiten (yfinance + RSS keyword)
    """
    async with ctx.typing():
        now_str = datetime.now(WIB).strftime("%d %b %Y %H:%M WIB")
        e = discord.Embed(color=0x4f98a3, timestamp=datetime.now())
        e.set_footer(text=f"SignalBot IDX v2.0.6 • {now_str}")

        if code is None:
            # Semua: global + Indonesia paralel
            global_news, id_news = await asyncio.gather(
                asyncio.to_thread(get_global_news, 7),
                asyncio.to_thread(get_indonesia_news, 7),
            )
            e.title = "📰 News Pasar — Global & Indonesia"
            e.description = "Berita terkini dari sumber global dan lokal"
            e.add_field(name="🌐 Global", value=fmt_news(global_news), inline=False)
            e.add_field(name="🇮🇩 Indonesia", value=fmt_news(id_news), inline=False)
        elif code.lower() == "global":
            news = await asyncio.to_thread(get_global_news, 7)
            e.title = "🌐 News Pasar Global"
            e.description = "Reuters · Investing.com · Yahoo Finance"
            e.add_field(name="", value=fmt_news(news), inline=False)
        elif code.lower() in ("id", "indonesia"):
            news = await asyncio.to_thread(get_indonesia_news, 7)
            e.title = "🇮🇩 News Pasar Modal Indonesia"
            e.description = "CNBC Indonesia · Bisnis.com · Kontan"
            e.add_field(name="", value=fmt_news(news), inline=False)
        else:
            news = await asyncio.to_thread(get_emiten_news, code.upper(), 5)
            e.title = f"📋 News — {code.upper()}"
            e.description = f"Yahoo Finance + RSS Indonesia (keyword: **{code.upper()}**)"
            e.add_field(name="", value=fmt_news(news), inline=False)

    await ctx.message.add_reaction("✅")
    await ctx.send(embed=e)

@bot.command(name="watchlist")
async def wl_cmd(ctx):
    e=discord.Embed(title=f"📋 Watchlist — {len(WATCHLIST_FLAT)} Saham",
        description="LQ45 + IDX30 + IDX80 (Feb–Apr 2026)", color=0x4f98a3)
    for sek,codes in WATCHLIST.items():
        e.add_field(name=sek, value=" ".join([f"`{c}`" for c in codes]), inline=False)
    e.set_footer(text="!scan [sektor] | !signal [KODE] | !mtf [KODE] | !chart [KODE]")
    await ctx.send(embed=e)

@bot.command(name="fa")
async def fa_cmd(ctx, code: str = "BBCA"):
    m = await ctx.send(f"⏳ Menganalisa fundamental **{code.upper()}**...")
    async with ctx.typing():
        r = await asyncio.to_thread(get_fundamental, code)
    await m.delete()
    if r is None:
        await ctx.send(f"❌ Data fundamental **{code.upper()}** tidak tersedia"); return
    fa = analyze_fundamental(r)
    await ctx.message.add_reaction("✅")
    await ctx.send(embed=fundamental_embed(r, fa), view=FAView(code.upper()))

@bot.command(name="compare")
async def compare_cmd(ctx, code1: str = "BBCA", code2: str = "BBRI"):
    c1, c2 = code1.upper(), code2.upper()
    m = await ctx.send(f"⏳ Membandingkan **{c1}** vs **{c2}**...")
    async with ctx.typing():
        r1, r2 = await asyncio.gather(
            asyncio.to_thread(get_fundamental, c1),
            asyncio.to_thread(get_fundamental, c2),
        )
    await m.delete()
    if r1 is None or r2 is None:
        missing = c1 if r1 is None else c2
        await ctx.send(f"❌ Data fundamental **{missing}** tidak tersedia"); return

    fa1, fa2 = analyze_fundamental(r1), analyze_fundamental(r2)
    now_str = datetime.now(WIB).strftime("%d %b %Y %H:%M WIB")

    def winner(v1, v2, lower_better=False):
        if v1 is None and v2 is None: return "⚪", "⚪"
        if v1 is None: return "⚪", "✅"
        if v2 is None: return "✅", "⚪"
        if lower_better:
            return ("✅", "❌") if v1 < v2 else ("❌", "✅") if v2 < v1 else ("✅", "✅")
        return ("✅", "❌") if v1 > v2 else ("❌", "✅") if v2 > v1 else ("✅", "✅")

    color = 0x4f98a3
    e = discord.Embed(
        title=f"⚔️ Perbandingan Fundamental — {c1} vs {c2}",
        description=(
            f"**{c1}**: {r1['name']} | Skor **{fa1['score']}pt** {fa1['verdict'].split(' ')[0]}\n"
            f"**{c2}**: {r2['name']} | Skor **{fa2['score']}pt** {fa2['verdict'].split(' ')[0]}"
        ),
        color=color, timestamp=datetime.now())

    # ── Valuasi ──────────────────────────────────────────────────────────
    def row(label, k, lower_better=True, fmt=_x):
        w1, w2 = winner(r1.get(k), r2.get(k), lower_better=lower_better)
        return f"`{label:<12}` {w1} **{fmt(r1.get(k))}** vs {w2} **{fmt(r2.get(k))}**"

    e.add_field(name="📊 Valuasi",
        value="\n".join([
            row("P/E",       "pe"),
            row("Forward P/E","forward_pe"),
            row("P/B",       "pb"),
            row("P/S",       "ps"),
            row("EV/EBITDA", "ev_ebitda"),
            row("PEG",       "peg"),
        ]), inline=False)

    # Graham Number
    gn1, gn2 = r1.get("graham"), r2.get("graham")
    gm1, gm2 = fa1.get("graham_margin"), fa2.get("graham_margin")
    w1, w2 = winner(gm1, gm2, lower_better=False)
    e.add_field(name="🏆 Graham Number",
        value=(
            f"`Graham #   ` **{_rp(gn1)}** vs **{_rp(gn2)}**\n"
            f"`Margin of Safety` {w1} **{f'{gm1:.1f}%' if gm1 else 'N/A'}** vs {w2} **{f'{gm2:.1f}%' if gm2 else 'N/A'}**"
        ), inline=False)

    # Profitabilitas
    e.add_field(name="📈 Profitabilitas",
        value="\n".join([
            row("ROE",          "roe",          lower_better=False, fmt=_pct),
            row("ROA",          "roa",          lower_better=False, fmt=_pct),
            row("Net Margin",   "net_margin",   lower_better=False, fmt=_pct),
            row("Gross Margin", "gross_margin", lower_better=False, fmt=_pct),
        ]), inline=False)

    # Kesehatan Keuangan
    e.add_field(name="🏦 Kesehatan Keuangan",
        value="\n".join([
            row("D/E Ratio",    "de_ratio",     lower_better=True,  fmt=lambda v: f"{v:.1f}" if v else "N/A"),
            row("Current Ratio","current_ratio",lower_better=False, fmt=_x),
            row("Quick Ratio",  "quick_ratio",  lower_better=False, fmt=_x),
        ]), inline=False)

    # Pertumbuhan
    e.add_field(name="🚀 Pertumbuhan (YoY)",
        value="\n".join([
            row("Rev Growth",  "rev_growth", lower_better=False, fmt=_pct),
            row("EPS Growth",  "eps_growth", lower_better=False, fmt=_pct),
        ]), inline=False)

    # Dividen
    e.add_field(name="💰 Dividen",
        value="\n".join([
            row("Div Yield",   "div_yield",    lower_better=False, fmt=_pct),
            row("Payout Ratio","payout_ratio", lower_better=True,  fmt=_pct),
        ]), inline=False)

    # Skor akhir
    w1, w2 = winner(fa1["score"], fa2["score"], lower_better=False)
    e.add_field(name="🎯 Skor Akhir",
        value=(
            f"{w1} **{c1}**: {score_bar(fa1['score'])} — {fa1['verdict']}\n"
            f"{w2} **{c2}**: {score_bar(fa2['score'])} — {fa2['verdict']}"
        ), inline=False)

    e.set_footer(text=f"SignalBot IDX v2.0.6 • {now_str} • ⚠️ Bukan rekomendasi investasi")
    await ctx.message.add_reaction("✅")
    await ctx.send(embed=e)

@bot.command(name="fascan")
async def fascan_cmd(ctx, filter_str: str = "all"):
    """
    !fascan            → semua (default)
    !fascan under      → hanya undervalued (skor ≥ 55)
    !fascan over       → hanya overvalued (skor < 40)
    !fascan [sektor]   → filter per sektor
    """
    target_codes = WATCHLIST_FLAT
    label = f"Semua ({len(WATCHLIST_FLAT)} saham)"
    if filter_str.lower() in SEKTOR_MAP:
        target_codes = SEKTOR_MAP[filter_str.lower()]
        label = f"Sektor {filter_str.upper()} ({len(target_codes)} saham)"

    m = await ctx.send(f"⏳ Scanning fundamental **{label}**... (~{len(target_codes)*2}s)")
    results = []
    for code in target_codes:
        r = await asyncio.to_thread(get_fundamental, code)
        if r:
            fa = analyze_fundamental(r)
            results.append((r, fa))
    results.sort(key=lambda x: x[1]["score"], reverse=True)

    # Filter tampilan
    fl = filter_str.lower()
    if fl == "under":
        show = [(r, fa) for r, fa in results if fa["score"] >= 55]
        title_tag = "🟢 Undervalued"
    elif fl == "over":
        show = [(r, fa) for r, fa in results if fa["score"] < 40]
        title_tag = "🔴 Overvalued"
    else:
        show = results
        title_tag = "📊 Semua"

    now_str = datetime.now(WIB).strftime("%d %b %Y %H:%M WIB")
    e = discord.Embed(
        title=f"🔬 FA Scan — {title_tag} | {label}",
        description=f"{now_str} | {len(results)} saham dianalisa",
        color=0x4f98a3, timestamp=datetime.now())

    # Undervalued
    under = [(r, fa) for r, fa in show if fa["score"] >= 55][:8]
    if under:
        lines = []
        for r, fa in under:
            gm = fa.get("graham_margin")
            gm_str = f" MoS:{gm:.0f}%" if gm and gm > 0 else ""
            lines.append(
                f"`{r['code']}` **{fa['score']}pt** | "
                f"P/E:{_x(r.get('pe'))} P/B:{_x(r.get('pb'))} "
                f"ROE:{_pct(r.get('roe'))}{gm_str}"
            )
        e.add_field(name=f"🟢 Undervalued / Cukup Murah ({len(under)})",
            value="\n".join(lines), inline=False)

    # Fair Value
    fair = [(r, fa) for r, fa in show if 40 <= fa["score"] < 55][:5]
    if fair:
        lines = [
            f"`{r['code']}` **{fa['score']}pt** | P/E:{_x(r.get('pe'))} P/B:{_x(r.get('pb'))}"
            for r, fa in fair
        ]
        e.add_field(name=f"🟡 Fair Value ({len(fair)})", value="\n".join(lines), inline=False)

    # Overvalued
    over = [(r, fa) for r, fa in show if fa["score"] < 40][:5]
    if over:
        lines = [
            f"`{r['code']}` **{fa['score']}pt** | P/E:{_x(r.get('pe'))} P/B:{_x(r.get('pb'))}"
            for r, fa in over
        ]
        e.add_field(name=f"🔴 Overvalued ({len(over)})", value="\n".join(lines), inline=False)

    e.add_field(name="",
        value="Gunakan `!fa [KODE]` untuk detail lengkap per saham", inline=False)
    e.set_footer(text=f"SignalBot IDX v2.0.6 • ⚠️ Bukan rekomendasi investasi")
    await m.delete()
    await ctx.message.add_reaction("✅")
    await ctx.send(embed=e)

@bot.command(name="weeklybrief")
async def weeklybrief_cmd(ctx):
    m = await ctx.send("⏳ Menyiapkan Weekly Fundamental Brief...")
    async with ctx.typing():
        e = await build_weekly_brief()
    await m.delete()
    await ctx.message.add_reaction("✅")
    await ctx.send(embed=e)

def edu_topic_embed(key: str):
    t = EDU_TOPICS[key]
    e = discord.Embed(
        title=f"{t['emoji']} {t['judul']}",
        description=f"**Kategori:** {t['kategori']}\n\n{t['deskripsi']}",
        color=t["color"], timestamp=datetime.now())
    poin_str = "\n".join([f"• {p}" for p in t["poin"]])
    e.add_field(name="📌 Poin Utama", value=poin_str, inline=False)
    if t.get("contoh"):
        e.add_field(name="📘 Contoh", value=t["contoh"], inline=False)
    if t.get("terkait"):
        e.add_field(name="🔗 Topik Terkait",
            value=" ".join([f"`!edu {k}`" for k in t["terkait"]]), inline=False)
    e.set_footer(text="SignalBot IDX — Edukasi Saham | !kamus [istilah] | !edu [topik]")
    return e

def daily_tip_embed(weekday: int):
    tips = DAILY_TIPS.get(weekday, DAILY_TIPS[4])
    week_num = datetime.now(WIB).isocalendar()[1]
    title, body = tips[week_num % len(tips)]
    date_str = datetime.now(WIB).strftime("%A, %d %B %Y")
    colors = {0: 0xef5350, 1: 0x66bb6a, 2: 0x4f98a3, 3: 0x7c4dff, 4: 0xffa726}
    e = discord.Embed(
        title=f"☀️ Tip Pagi — {date_str}",
        description=f"**{title}**\n\n{body}",
        color=colors.get(weekday, 0x4f98a3), timestamp=datetime.now())
    e.add_field(name="", value=(
        "📚 Pelajari lebih lanjut: `!edu [topik]`\n"
        "📖 Cari istilah: `!kamus [istilah]`\n"
        "📚 Belajar lebih: `!edu [topik]`"), inline=False)
    e.set_footer(text=f"SignalBot IDX — Edukasi Saham | {datetime.now(WIB).strftime('%H:%M WIB')}")
    return e

async def build_weekly_lesson():
    """Lesson mingguan — topik berputar setiap minggu."""
    keys = list(EDU_TOPICS.keys())
    week_num = datetime.now(WIB).isocalendar()[1]
    key = keys[week_num % len(keys)]
    date_str = datetime.now(WIB).strftime("%A, %d %B %Y")
    t = EDU_TOPICS[key]
    e = discord.Embed(
        title=f"📅 Weekly Lesson — {date_str}",
        description=f"Topik minggu ini: **{t['emoji']} {t['judul']}** ({t['kategori']})\n\n{t['deskripsi']}",
        color=t["color"], timestamp=datetime.now())
    poin_str = "\n".join([f"• {p}" for p in t["poin"]])
    e.add_field(name="📌 Poin Utama", value=poin_str, inline=False)
    if t.get("contoh"):
        e.add_field(name="📘 Contoh Nyata", value=t["contoh"], inline=False)
    e.add_field(name="🧠 Self-Test",
        value=f"Ketik `!edu {key}` untuk baca ulang kapanpun, atau `!edu` untuk lihat semua topik.", inline=False)
    e.set_footer(text="SignalBot IDX — Edukasi Saham | Lesson berputar tiap minggu")
    return e

# ── Edu Commands ──────────────────────────────────────────────────────────────
@bot.command(name="edu")
async def edu_cmd(ctx, *, topik: str = None):
    if topik is None:
        keys = list(EDU_TOPICS.keys())
        cats = {}
        for k in keys:
            cat = EDU_TOPICS[k]["kategori"]
            cats.setdefault(cat, []).append(k)
        e = discord.Embed(
            title="📚 Daftar Topik Edukasi",
            description="Gunakan `!edu [topik]` untuk belajar. Contoh: `!edu rsi`",
            color=0x4f98a3)
        for cat, ks in cats.items():
            e.add_field(name=cat,
                value=" ".join([f"`{k}`" for k in ks]), inline=False)
        e.add_field(name="🔍 Alias yang tersedia",
            value="`bb`, `sr`, `per`, `pbv`, `bi rate`, `kurs`, dll → ketik `!edu [alias]`", inline=False)
        e.set_footer(text="!kamus [istilah] | !edu [topik] | !weeklybrief")
        await ctx.send(embed=e)
        return

    key = topik.lower().strip()
    key = EDU_ALIASES.get(key, key)
    if key not in EDU_TOPICS:
        # Fuzzy: cari topik yang mengandung kata kunci
        matches = [k for k in EDU_TOPICS if key in k or key in EDU_TOPICS[k]["judul"].lower()]
        if matches:
            key = matches[0]
        else:
            await ctx.send(f"❌ Topik `{topik}` tidak ditemukan. Ketik `!edu` untuk daftar lengkap."); return

    await ctx.message.add_reaction("✅")
    await ctx.send(embed=edu_topic_embed(key))

@bot.command(name="kamus")
async def kamus_cmd(ctx, *, istilah: str = None):
    if istilah is None:
        half = len(KAMUS) // 2
        items = list(KAMUS.items())
        e = discord.Embed(title="📖 Kamus Istilah Saham & Ekonomi",
            description="Ketik `!kamus [istilah]` untuk definisi lengkap", color=0x4f98a3)
        e.add_field(name="Tersedia",
            value=" ".join([f"`{k}`" for k in KAMUS.keys()]), inline=False)
        await ctx.send(embed=e)
        return

    key = istilah.lower().strip().replace(" ", "_").replace("/", "_")
    key = EDU_ALIASES.get(istilah.lower().strip(), key)
    if key not in KAMUS:
        matches = [k for k in KAMUS if key in k]
        if matches:
            key = matches[0]
        else:
            await ctx.send(f"❌ Istilah `{istilah}` tidak ada di kamus. Ketik `!kamus` untuk daftar."); return

    e = discord.Embed(
        title=f"📖 {key.upper()}",
        description=KAMUS[key],
        color=0x4f98a3, timestamp=datetime.now())
    e.set_footer(text="SignalBot IDX — Kamus Istilah | !edu [topik] untuk penjelasan lengkap")
    await ctx.message.add_reaction("✅")
    await ctx.send(embed=e)

@bot.command(name="regime")
async def regime_cmd(ctx):
    """Deteksi kondisi pasar IHSG saat ini + chart 6 bulan."""
    async with ctx.typing():
        reg, chart_buf = await asyncio.gather(
            asyncio.to_thread(get_market_regime),
            asyncio.to_thread(generate_chart, "IHSG", "6mo"),
        )
    if reg is None:
        await ctx.send("❌ Gagal mengambil data IHSG untuk analisa regime"); return
    now_str = datetime.now(WIB).strftime("%d %b %Y %H:%M WIB")
    e = discord.Embed(
        title=f"🌐 Market Regime — IHSG",
        description=f"**{reg['regime']}**\n\n{reg['desc']}",
        color=reg["color"], timestamp=datetime.now())
    above200_str = "✅ Di atas" if reg["above200"] else "❌ Di bawah"
    above50_str  = "✅ Di atas" if reg["above50"]  else "❌ Di bawah"
    e.add_field(name="📊 Data IHSG", value=(
        f"• Level: **{reg['ihsg']:,.2f}**\n"
        f"• EMA 200: **{reg['ema200']:,.2f}** — {above200_str}\n"
        f"• EMA 50:  **{reg['ema50']:,.2f}** — {above50_str}"), inline=True)
    e.add_field(name="📉 Trend Strength", value=(
        f"• ADX: **{reg['adx']}** {'🟢 Trending' if reg['trending'] else '🟡 Sideways'}\n"
        f"• +DI: **{reg['pdi']:.1f}** | -DI: **{reg['ndi']:.1f}**\n"
        f"• Dominan: {'📈 Bullish' if reg['pdi']>reg['ndi'] else '📉 Bearish'}"), inline=True)

    # EIDO — leading indicator sentimen asing (NYSE close ~04:00 WIB)
    eido = reg.get("eido")
    if eido:
        _p1 = eido.get("pct_1d")
        _p5 = eido.get("pct_5d")
        _p1_icon = "🟢" if (_p1 or 0) > 0 else "🔴" if (_p1 or 0) < 0 else "⚪"
        _p5_icon = "🟢" if (_p5 or 0) > 0 else "🔴" if (_p5 or 0) < 0 else "⚪"
        _p5_str = f"{_p5:+.2f}%" if _p5 is not None else "N/A"
        _ema200_flag = "✅ Di atas" if eido['above_ema200'] else "⚠️ Di bawah"
        _ema50_flag  = "✅ Di atas" if eido['above_ema50']  else "⚠️ Di bawah"
        e.add_field(name="🌎 Sentimen Asing — EIDO (MSCI Indonesia)", value=(
            f"• Harga: **${eido['price']:.2f}**\n"
            f"• Overnight (1D): {_p1_icon} **{_p1:+.2f}%**\n"
            f"• 5-hari: {_p5_icon} **{_p5_str}**\n"
            f"• Trend: {eido['trend_label']}\n"
            f"• EMA50: {_ema50_flag} | EMA200: {_ema200_flag}\n"
            f"_Close NYSE **{eido['last_date_nyt']}** ≈ **{eido['wib_close_date']} 04:00 WIB** "
            f"(EIDO di-tag dengan tanggal NYT, tapi close-nya jatuh di dini hari WIB hari berikutnya — jadi ini data terbaru, bukan kadaluarsa)._"),
            inline=False)
        # Flags (overnight significant / divergence)
        _flags = reg.get("eido_flags") or []
        if _flags:
            e.add_field(name="🚨 Flag EIDO ↔ IHSG",
                value="\n".join([f"• {f}" for f in _flags]), inline=False)
    else:
        e.add_field(name="🌎 Sentimen Asing — EIDO",
            value="_Data EIDO tidak tersedia (weekend/holiday/network)._", inline=False)

    strategy = {
        "🟢 BULL MARKET":               "BUY on dip ke EMA 20/50. Trailing stop ikuti EMA.",
        "🔴 BEAR MARKET":               "Hindari BUY. Tunggu konfirmasi reversal. Prioritaskan cash.",
        "🟠 KOREKSI DALAM UPTREND":     "Kurangi posisi. Beli kembali jika mantul dari EMA 200.",
        "🟡 SIDEWAYS / KONSOLIDASI":    "Range trading. Beli di support, jual di resistance. SL ketat.",
        "🟡 MIXED":                      "Kurangi ukuran posisi 50%. Tunggu breakout arah.",
    }
    e.add_field(name="💡 Strategi yang Disarankan",
        value=strategy.get(reg["regime"], "Tunggu konfirmasi lebih lanjut."), inline=False)
    e.set_footer(text=f"SignalBot IDX v2.0.6 • {now_str} • ⚠️ Bukan rekomendasi investasi")

    # Attach IHSG chart (candlestick 6bln + EMA20/50/100/200 + BB + Supertrend + RSI + MACD)
    await ctx.message.add_reaction("✅")
    if chart_buf is not None:
        file = discord.File(chart_buf, filename="ihsg_chart.png")
        e.set_image(url="attachment://ihsg_chart.png")
        await ctx.send(embed=e, file=file)
    else:
        await ctx.send(embed=e)

@bot.command(name="sizing")
async def sizing_cmd(ctx, code: str = "BBCA", account: str = "10000000", risk_pct: str = "2"):
    """
    !sizing [KODE] [modal] [risk%]
    Hitung ukuran posisi optimal berdasarkan % risiko akun.
    Contoh: !sizing BBCA 10000000 2
    """
    try:
        modal = float(account.replace(",","").replace(".",""))
        rpct  = float(risk_pct) / 100
    except:
        await ctx.send("⚠️ Format: `!sizing [KODE] [modal] [risk%]`\nContoh: `!sizing BBCA 10000000 2`"); return

    async with ctx.typing():
        r = await asyncio.to_thread(generate_signal, code)
    if r is None:
        await ctx.send(f"❌ Data **{code.upper()}** tidak tersedia"); return

    price = r["price"]; atr = r["atr"]
    # Tiga skenario SL
    scenarios = [
        ("Konservatif", price - 2.0*atr),
        ("Normal",      price - 1.5*atr),
        ("Agresif",     price - 1.0*atr),
    ]
    risk_per_trade = modal * rpct
    now_str = datetime.now(WIB).strftime("%d %b %Y %H:%M WIB")
    e = discord.Embed(
        title=f"📐 Position Sizing — {code.upper()}",
        description=(
            f"**Modal:** Rp {modal:,.0f}\n"
            f"**Risiko per trade:** {risk_pct}% = **Rp {risk_per_trade:,.0f}**\n"
            f"**Harga:** Rp {price:,.0f} | ATR: Rp {atr:,.0f}"),
        color=0x4f98a3, timestamp=datetime.now())
    for label, sl in scenarios:
        sl = round(sl, 0)
        risk_per_lot = price - sl
        if risk_per_lot <= 0: continue
        lot     = int(risk_per_trade / risk_per_lot)
        nominal = lot * price
        pct_sl  = round((price - sl) / price * 100, 1)
        tp1     = round(price + 2 * atr, 0)
        profit_if_tp1 = lot * (tp1 - price)
        e.add_field(
            name=f"{'🟢' if label=='Konservatif' else '🟡' if label=='Normal' else '🔴'} {label} (SL={sl:,.0f})",
            value=(
                f"• Stop Loss: **Rp {sl:,.0f}** (-{pct_sl}%)\n"
                f"• Lot (lembar): **{lot:,}** | Nominal: **Rp {nominal:,.0f}**\n"
                f"• Maks rugi: **Rp {lot*risk_per_lot:,.0f}** = {risk_pct}% modal\n"
                f"• Potensi profit TP1: **Rp {profit_if_tp1:,.0f}** (R:R 1:2)"),
            inline=False)
    e.add_field(name="⚠️ Catatan",
        value="Jangan pernah risiko > 2% per trade. Konsisten = kunci survival jangka panjang.",
        inline=False)
    e.set_footer(text=f"SignalBot IDX v2.0.6 • {now_str} • ⚠️ Bukan rekomendasi investasi")
    await ctx.message.add_reaction("✅")
    await ctx.send(embed=e)

@bot.command(name="trail")
async def trail_cmd(ctx, code: str = "BBCA", entry: str = None):
    """
    !trail [KODE] [harga_entry]
    Hitung trailing stop berdasarkan ATR dari harga entry.
    Contoh: !trail BBCA 9500
    """
    async with ctx.typing():
        r = await asyncio.to_thread(generate_signal, code)
    if r is None:
        await ctx.send(f"❌ Data **{code.upper()}** tidak tersedia"); return

    try:
        entry_price = float(entry.replace(",","")) if entry else r["price"]
    except:
        entry_price = r["price"]

    price = r["price"]; atr = r["atr"]
    profit_pct = round((price - entry_price) / entry_price * 100, 2) if entry_price else 0
    now_str = datetime.now(WIB).strftime("%d %b %Y %H:%M WIB")
    e = discord.Embed(
        title=f"🛡 Trailing Stop — {code.upper()}",
        description=(
            f"**Entry:** Rp {entry_price:,.0f}\n"
            f"**Harga saat ini:** Rp {price:,.0f} "
            f"({'🟢 +' if profit_pct>=0 else '🔴 '}{profit_pct}%)\n"
            f"**ATR(14):** Rp {atr:,.0f}"),
        color=0x4f98a3, timestamp=datetime.now())
    levels = [
        ("🟢 Konservatif (2×ATR)",  price - 2.0*atr, "Untuk swing trader, ruang nafas lebih lebar"),
        ("🟡 Normal (1.5×ATR)",     price - 1.5*atr, "Standar untuk sebagian besar setup"),
        ("🔴 Agresif (1×ATR)",      price - 1.0*atr, "Untuk scalper atau lock profit lebih cepat"),
    ]
    for label, sl, tip in levels:
        sl = round(sl, 0)
        locked = round(price - entry_price - (price - sl), 0) if entry else None
        locked_str = f"\n• Profit terkunci: **Rp {locked:,.0f}**" if locked and locked > 0 else ""
        e.add_field(name=label, value=(
            f"• Trailing SL: **Rp {sl:,.0f}** (-{round((price-sl)/price*100,1)}% dari harga kini)\n"
            f"• Jarak dari entry: **{round((sl-entry_price)/entry_price*100,2)}%**"
            f"{locked_str}\n• _{tip}_"), inline=False)
    e.add_field(name="💡 Cara Pakai",
        value="Geser SL ke atas setiap harga naik 1×ATR. Jangan pernah turunkan SL.",
        inline=False)
    e.set_footer(text=f"SignalBot IDX v2.0.6 • {now_str} • ⚠️ Bukan rekomendasi investasi")
    await ctx.message.add_reaction("✅")
    await ctx.send(embed=e)

@bot.command(name="correlasi")
async def correlasi_cmd(ctx, sektor: str = None):
    """
    !correlasi           → korelasi antar sektor utama
    !correlasi [sektor]  → korelasi saham dalam sektor
    """
    target = SEKTOR_MAP.get(sektor.lower(), None) if sektor else None
    if target is None:
        # Korelasi antar wakil sektor
        target = ["BBCA","ADRO","ASII","TLKM","ICBP","ANTM","BREN","BSDE"]
        label  = "Wakil Sektor Utama"
    else:
        label = sektor.upper()

    m = await ctx.send(f"⏳ Menghitung korelasi **{label}**...")
    async with ctx.typing():
        def _calc():
            prices = {}
            for code in target:
                df = get_df(code, "6mo", "1d")
                if df is not None:
                    prices[code] = df["Close"].squeeze().pct_change().dropna()
            if len(prices) < 2: return None
            return pd.DataFrame(prices).corr()
        corr = await asyncio.to_thread(_calc)

    await m.delete()
    if corr is None:
        await ctx.send("❌ Data tidak cukup untuk menghitung korelasi"); return

    now_str = datetime.now(WIB).strftime("%d %b %Y %H:%M WIB")
    e = discord.Embed(
        title=f"🔗 Matriks Korelasi — {label}",
        description="Korelasi harga (6 bulan). **> 0.7** = sangat berkorelasi (risiko ganda jika dipegang bersamaan).",
        color=0x4f98a3, timestamp=datetime.now())
    codes = list(corr.columns)
    for c1 in codes:
        pairs = []
        for c2 in codes:
            if c1 == c2: continue
            v = corr.loc[c1, c2]
            icon = "🔴" if v > 0.7 else "🟡" if v > 0.4 else "🟢"
            pairs.append(f"`{c2}` {icon} **{v:.2f}**")
        e.add_field(name=f"📌 {c1}", value="  ".join(pairs), inline=False)
    e.add_field(name="📖 Legenda",
        value="🔴 > 0.7 Berkorelasi tinggi  🟡 0.4–0.7 Sedang  🟢 < 0.4 Rendah / Diversifikasi baik",
        inline=False)
    e.set_footer(text=f"SignalBot IDX v2.0.6 • {now_str}")
    await ctx.message.add_reaction("✅")
    await ctx.send(embed=e)

# ── Backtest API wrapper (dipanggil dari dashboard) ──────────────────────────
def run_backtest_json(code: str, period: str = "2y") -> dict | None:
    """
    Jalankan backtest Setup Engine dan return dict (JSON-safe).
    Sama persis dengan logika !backtest, tanpa chart matplotlib.
    """
    if period not in ("1y", "2y", "3y"):
        return None

    df_full = get_df(code, period, "1d")
    if df_full is None or len(df_full) < 100:
        return None

    close = df_full["Close"].squeeze()
    high  = df_full["High"].squeeze()
    low   = df_full["Low"].squeeze()
    vol   = df_full["Volume"].squeeze()

    rsi_s             = calc_rsi(close)
    macd_l, macd_sg, macd_h = calc_macd(close)
    ema20_s           = close.ewm(span=20,  adjust=False).mean()
    ema50_s           = close.ewm(span=50,  adjust=False).mean()
    ema100_s          = close.ewm(span=100, adjust=False).mean()
    ema200_s          = close.ewm(span=200, adjust=False).mean()
    atr_full          = calc_atr(df_full)
    adx_full, _, _, _ = calc_adx(df_full)
    st_full, st_sup_full, st_res_full = calc_supertrend(df_full)
    psar_full, _      = calc_psar(df_full)
    bb_u, bb_l, bb_m  = calc_bb(close)
    _bb_w_pct_s       = ((bb_u - bb_l) / bb_m.replace(0, np.nan) * 100).fillna(0)
    bb_w_avg_s        = _bb_w_pct_s.rolling(50, min_periods=10).mean()
    mfi_full          = calc_mfi(df_full)
    cmf_full          = calc_cmf(df_full)
    vol_avg_s         = vol.rolling(20).mean()

    results      = []
    equity       = [100.0]
    setup_stats  = {}
    position     = None
    hold_days    = 0
    MAX_HOLD     = {"1y": 22, "2y": 30, "3y": 44}.get(period, 30)

    warmup = min(200, len(df_full) - 30)
    if warmup < 60:
        return None

    for i in range(warmup, len(df_full)):
        px  = _safe_float(close.iloc[i])
        h_v = _safe_float(high.iloc[i])
        l_v = _safe_float(low.iloc[i])
        dt  = str(df_full.index[i])[:10]
        if px <= 0:
            continue

        if position is not None:
            hold_days += 1
            s = position
            outcome = None; exit_price = None; exit_reason = None
            ph = s["phase"]
            if l_v <= s["sl"]:
                if ph == 1:
                    exit_price = s["sl"]; exit_reason = "hit SL"; outcome = "loss"
                elif ph == 2:
                    exit_price = s["entry"]; exit_reason = "breakeven exit"; outcome = "win"
                else:
                    exit_price = s["tp1"]; exit_reason = "lock TP1"; outcome = "win"
            elif ph == 1 and h_v >= s["tp1"]:
                s["phase"] = 2; s["sl"] = s["entry"]
            elif ph == 2 and h_v >= s["tp2"]:
                s["phase"] = 3; s["sl"] = s["tp1"]
            elif hold_days >= MAX_HOLD:
                exit_price = px; exit_reason = "max hold"
                outcome = "win" if px >= s["entry"] else "loss"

            if outcome is not None:
                gain = round((exit_price - s["entry"]) / s["entry"] * 100, 2)
                results.append({
                    "outcome": outcome, "gain": gain,
                    "entry": s["entry"], "exit": exit_price,
                    "date_in": s["date"], "date_out": dt,
                    "hold": hold_days, "exit_reason": exit_reason,
                    "setup": s["setup"],
                })
                equity.append(equity[-1] * (1 + gain / 100))
                st_key = s["setup"]
                if st_key not in setup_stats:
                    setup_stats[st_key] = {"wins":0,"losses":0,"gain_sum":0.0,"loss_sum":0.0}
                if outcome == "win":
                    setup_stats[st_key]["wins"] += 1
                    setup_stats[st_key]["gain_sum"] += gain
                else:
                    setup_stats[st_key]["losses"] += 1
                    setup_stats[st_key]["loss_sum"] += gain
                position = None; hold_days = 0
            continue

        atr_v  = _safe_float(atr_full.iloc[i])
        adx_v  = _safe_float(adx_full.iloc[i])
        ema20  = _safe_float(ema20_s.iloc[i])
        ema50  = _safe_float(ema50_s.iloc[i])
        ema100 = _safe_float(ema100_s.iloc[i])
        ema200 = _safe_float(ema200_s.iloc[i])
        rsi_v  = _safe_float(rsi_s.iloc[i])
        mhi_v  = _safe_float(macd_h.iloc[i])
        st_b   = int(st_full.iloc[i]) == 1
        st_line_v = round(_safe_float(st_sup_full.iloc[i]) if st_b
                          else _safe_float(st_res_full.iloc[i]), 0)
        psar_b = _safe_float(psar_full.iloc[i]) < px
        bbu_v  = _safe_float(bb_u.iloc[i])
        bbl_v  = _safe_float(bb_l.iloc[i])
        mfi_v  = _safe_float(mfi_full.iloc[i])
        cmf_v  = _safe_float(cmf_full.iloc[i])
        vol_now = _safe_float(vol.iloc[i])
        vol_avg = _safe_float(vol_avg_s.iloc[i]) \
                  if not pd.isna(vol_avg_s.iloc[i]) else vol_now
        if atr_v <= 0 or any(v != v for v in [atr_v, adx_v, ema200, rsi_v]):
            continue
        vol_ratio = vol_now / vol_avg if vol_avg > 0 else 1.0
        bbm_v    = _safe_float(bb_m.iloc[i])
        bb_w     = round((bbu_v - bbl_v) / bbm_v * 100, 2) if bbm_v > 0 else 0
        bb_w_avg = _safe_float(bb_w_avg_s.iloc[i]) if not pd.isna(bb_w_avg_s.iloc[i]) else bb_w

        if px < 50 or vol_avg < 500_000:
            continue

        df_slice = df_full.iloc[:i + 1]
        try:
            resist_l, support_l = find_sr_levels(df_slice)
        except Exception:
            resist_l, support_l = [], []
        try:
            ichi = calc_ichimoku(df_slice)
        except Exception:
            ichi = {}
        try:
            _rsi_sl = calc_rsi(df_slice["Close"].squeeze())
            divergence = detect_rsi_divergence(df_slice["Close"].squeeze(), _rsi_sl)
        except Exception:
            divergence = ""
        try:
            candles_l = detect_candle_pattern(df_slice)
        except Exception:
            candles_l = []
        candles_str = " ".join(candles_l) if candles_l else ""
        strong_bull_candle = any(pn in candles_str
            for pn in ["Hammer", "Bullish Engulfing", "Morning Star"])
        strong_bear_candle = any(pn in candles_str
            for pn in ["Shooting Star", "Bearish Engulfing", "Evening Star"])
        try:
            _tp = _classify_trend_profile(
                df_slice, atr_v, adx_v, ema20, ema50, ema100, ema200, px)
        except Exception:
            _tp = {"state": "UNKNOWN"}
        try:
            _trend = _calc_trendiness_score(
                df_slice, lookback=min(126, len(df_slice) - 1))
        except Exception:
            _trend = {"score": 50, "label": "MIXED", "avg_trend_len": None}

        _swing_ctx = {
            "code": code, "df": df_slice, "price": px, "atr": atr_v,
            "ema20": ema20, "ema50": ema50, "ema100": ema100, "ema200": ema200,
            "rsi": rsi_v, "macd_hist": mhi_v, "adx": adx_v,
            "vol_ratio": vol_ratio, "avg_vol_20": vol_avg,
            "support": support_l, "resist": resist_l,
            "bb_upper": bbu_v, "bb_lower": bbl_v,
            "bb_width": bb_w, "bb_width_avg": bb_w_avg,
            "st_bull": st_b, "st_line": st_line_v,
            "psar_bull": psar_b,
            "mfi": mfi_v, "cmf": cmf_v,
            "divergence": divergence, "candles": candles_l,
            "strong_bull_candle": strong_bull_candle,
            "strong_bear_candle": strong_bear_candle,
            "mtf_data": {}, "regime": "UNKNOWN",
            "ichi": ichi, "mf_5d": 0, "mf_20d": 0,
            "trend_profile": _tp, "trendiness": _trend,
            "_st_series": st_full.iloc[:i + 1],
        }

        try:
            setup = detect_swing_setup(_swing_ctx)
        except Exception:
            setup = None
        if not setup:
            continue

        entry      = setup.get("best_entry") or setup.get("entry_zone_lo") or px
        sl         = setup.get("sl") or round(px - 1.5 * atr_v, 0)
        tp1        = setup.get("tp1") or round(px + 1.5 * atr_v, 0)
        tp2        = setup.get("tp2") or round(px + 3.0 * atr_v, 0)
        setup_name = setup.get("setup_type", "Unknown")
        if sl >= entry or tp1 <= entry:
            continue
        position = {
            "entry": entry, "sl": sl, "tp1": tp1, "tp2": tp2,
            "date": dt, "setup": setup_name, "phase": 1,
        }
        hold_days = 0

    # Tutup posisi terakhir jika masih open
    if position is not None:
        px = _safe_float(close.iloc[-1])
        dt = str(df_full.index[-1])[:10]
        gain = round((px - position["entry"]) / position["entry"] * 100, 2)
        outcome = "win" if gain > 0 else "loss"
        results.append({
            "outcome": outcome, "gain": gain,
            "entry": position["entry"], "exit": px,
            "date_in": position["date"], "date_out": dt + " (open)",
            "hold": hold_days, "exit_reason": "still open",
            "setup": position["setup"],
        })
        equity.append(equity[-1] * (1 + gain / 100))
        st_key = position["setup"]
        if st_key not in setup_stats:
            setup_stats[st_key] = {"wins":0,"losses":0,"gain_sum":0.0,"loss_sum":0.0}
        if outcome == "win":
            setup_stats[st_key]["wins"] += 1; setup_stats[st_key]["gain_sum"] += gain
        else:
            setup_stats[st_key]["losses"] += 1; setup_stats[st_key]["loss_sum"] += gain

    if not results:
        return None

    # ── Statistik ────────────────────────────────────────────────
    wins   = [r for r in results if r["outcome"] == "win"]
    losses = [r for r in results if r["outcome"] == "loss"]
    wr     = round(len(wins) / len(results) * 100, 1) if results else 0.0
    avg_g  = round(sum(r["gain"] for r in wins) / len(wins), 2) if wins else 0.0
    avg_l  = round(sum(r["gain"] for r in losses) / len(losses), 2) if losses else 0.0
    exp    = round((wr / 100 * avg_g) + ((1 - wr / 100) * avg_l), 2)
    pf     = round(abs(avg_g * len(wins)) / abs(avg_l * len(losses)), 2) \
             if losses and avg_l != 0 else 999.0
    avg_hold = round(sum(r["hold"] for r in results) / len(results), 1)

    eq_final = 100.0
    for r in results:
        eq_final *= (1 + r["gain"] / 100)
    total_return = round(eq_final - 100, 2)

    peak_eq = 100.0; max_dd = 0.0; cur_eq = 100.0
    for r in results:
        cur_eq *= (1 + r["gain"] / 100)
        if cur_eq > peak_eq: peak_eq = cur_eq
        dd = (cur_eq - peak_eq) / peak_eq * 100
        if dd < max_dd: max_dd = dd
    max_dd = round(max_dd, 2)

    max_win_streak = max_loss_streak = cur_streak = 0; last_out = None
    for r in results:
        if r["outcome"] == last_out:
            cur_streak += 1
        else:
            cur_streak = 1; last_out = r["outcome"]
        if last_out == "win": max_win_streak = max(max_win_streak, cur_streak)
        else: max_loss_streak = max(max_loss_streak, cur_streak)

    # Per-setup breakdown
    setup_breakdown = []
    for sname, ss in sorted(setup_stats.items(),
                             key=lambda x: -(x[1]["wins"] + x[1]["losses"])):
        total_s = ss["wins"] + ss["losses"]
        wr_s = round(ss["wins"] / total_s * 100) if total_s else 0
        ag_s = round(ss["gain_sum"] / ss["wins"], 1) if ss["wins"] else 0.0
        al_s = round(ss["loss_sum"] / ss["losses"], 1) if ss["losses"] else 0.0
        setup_breakdown.append({
            "name": sname, "total": total_s, "wins": ss["wins"],
            "losses": ss["losses"], "wr": wr_s,
            "avg_gain": ag_s, "avg_loss": al_s,
        })

    return {
        "code": code.upper(),
        "period": period,
        "total_trades": len(results),
        "wins": len(wins),
        "losses": len(losses),
        "win_rate": wr,
        "profit_factor": pf,
        "avg_gain": avg_g,
        "avg_loss": avg_l,
        "expectancy": exp,
        "total_return": total_return,
        "max_drawdown": max_dd,
        "avg_hold": avg_hold,
        "max_hold": MAX_HOLD,
        "max_win_streak": max_win_streak,
        "max_loss_streak": max_loss_streak,
        "equity": [round(e, 2) for e in equity],
        "trades": results,
        "setup_breakdown": setup_breakdown,
    }


@bot.command(name="backtest")
async def backtest_cmd(ctx, code: str = "BBCA", period: str = "2y"):
    """
    !backtest [KODE] [period]
    Historical simulation Setup Engine — replay detect_swing_setup() bar-by-bar.
    Logika entry/exit SAMA PERSIS dengan !signal. Trailing stop 3-fase.
    Period: 1y, 2y (default), 3y
    """
    if period not in ["1y","2y","3y"]:
        await ctx.send("Period valid: `1y` `2y` `3y`"); return
    m = await ctx.send(f"⏳ Backtest Setup Engine **{code.upper()}** ({period}) — ini mungkin 15–30 detik...")
    async with ctx.typing():
        def _run_backtest():
            df_full = get_df(code, period, "1d")
            if df_full is None or len(df_full) < 100:
                return None, None, {}

            close = df_full["Close"].squeeze()
            high  = df_full["High"].squeeze()
            low   = df_full["Low"].squeeze()
            vol   = df_full["Volume"].squeeze()

            # ── Pre-compute series (O(n)) untuk scalar lookups cepat ──
            rsi_s             = calc_rsi(close)
            macd_l, macd_sg, macd_h = calc_macd(close)
            ema20_s           = close.ewm(span=20,  adjust=False).mean()
            ema50_s           = close.ewm(span=50,  adjust=False).mean()
            ema100_s          = close.ewm(span=100, adjust=False).mean()
            ema200_s          = close.ewm(span=200, adjust=False).mean()
            atr_full          = calc_atr(df_full)
            adx_full, _, _, _ = calc_adx(df_full)
            st_full, st_sup_full, st_res_full = calc_supertrend(df_full)
            psar_full, _      = calc_psar(df_full)
            bb_u, bb_l, bb_m  = calc_bb(close)
            _bb_w_pct_s       = ((bb_u - bb_l) / bb_m.replace(0, np.nan) * 100).fillna(0)
            bb_w_avg_s        = _bb_w_pct_s.rolling(50, min_periods=10).mean()
            mfi_full          = calc_mfi(df_full)
            cmf_full          = calc_cmf(df_full)
            vol_avg_s         = vol.rolling(20).mean()

            SETUP_COLORS = {
                "Donchian-Break":    "#ff9800",
                "Weakness-Recovery": "#e91e63",
                "Pullback-Uptrend":  "#4caf50",
                "Breakout-Volume":   "#2196f3",
                "Golden-Cross":      "#9c27b0",
                "Ichimoku-Break":    "#00bcd4",
                "Cup-Handle":        "#ff5722",
                "Flag-Continuation": "#8bc34a",
            }

            results      = []
            equity       = [100.0]
            exit_markers = []   # (equity_index, setup_name, outcome)
            setup_stats  = {}   # setup_name → {wins, losses, gain_sum, loss_sum}
            position     = None
            hold_days    = 0
            MAX_HOLD     = {"1y": 22, "2y": 30, "3y": 44}.get(period, 30)

            warmup = min(200, len(df_full) - 30)
            if warmup < 60:
                return None, None, {}

            for i in range(warmup, len(df_full)):
                px  = _safe_float(close.iloc[i])
                h_v = _safe_float(high.iloc[i])
                l_v = _safe_float(low.iloc[i])
                dt  = str(df_full.index[i])[:10]
                if px <= 0:
                    continue

                # ── Exit check ───────────────────────────────────────
                if position is not None:
                    hold_days += 1
                    s = position
                    outcome = None; exit_price = None; exit_reason = None

                    # ── 3-phase trailing stop ─────────────────────────
                    # Phase 1: entry → TP1  |  SL = original SL
                    # Phase 2: TP1 hit      |  SL geser ke entry (breakeven)
                    # Phase 3: TP2 hit      |  SL geser ke TP1 (lock profit)
                    ph = s["phase"]
                    if l_v <= s["sl"]:
                        if ph == 1:
                            exit_price = s["sl"]; exit_reason = "hit SL"; outcome = "loss"
                        elif ph == 2:
                            exit_price = s["entry"]; exit_reason = "breakeven exit"; outcome = "win"
                        else:  # phase 3 — SL is at TP1
                            exit_price = s["tp1"]; exit_reason = "lock TP1"; outcome = "win"
                    elif ph == 1 and h_v >= s["tp1"]:
                        s["phase"] = 2
                        s["sl"] = s["entry"]   # SL geser ke entry
                    elif ph == 2 and h_v >= s["tp2"]:
                        s["phase"] = 3
                        s["sl"] = s["tp1"]     # SL geser ke TP1
                    elif hold_days >= MAX_HOLD:
                        exit_price = px; exit_reason = "max hold"
                        # Phase 3: SL sudah di TP1, harga pasti ≥ TP1
                        outcome = "win" if px >= s["entry"] else "loss"

                    if outcome is not None:
                        gain = round((exit_price - s["entry"]) / s["entry"] * 100, 2)
                        results.append({
                            "outcome": outcome, "gain": gain,
                            "entry": s["entry"], "exit": exit_price,
                            "date_in": s["date"], "date_out": dt,
                            "hold": hold_days, "exit_reason": exit_reason,
                            "setup": s["setup"],
                        })
                        equity.append(equity[-1] * (1 + gain / 100))
                        exit_markers.append((len(equity) - 1, s["setup"], outcome))
                        st_key = s["setup"]
                        if st_key not in setup_stats:
                            setup_stats[st_key] = {"wins":0,"losses":0,"gain_sum":0.0,"loss_sum":0.0}
                        if outcome == "win":
                            setup_stats[st_key]["wins"] += 1
                            setup_stats[st_key]["gain_sum"] += gain
                        elif outcome == "loss":
                            setup_stats[st_key]["losses"] += 1
                            setup_stats[st_key]["loss_sum"] += gain
                        position = None; hold_days = 0
                    continue  # skip entry scan bar ini

                # ── Per-bar indicator values ──────────────────────────
                atr_v  = _safe_float(atr_full.iloc[i])
                adx_v  = _safe_float(adx_full.iloc[i])
                ema20  = _safe_float(ema20_s.iloc[i])
                ema50  = _safe_float(ema50_s.iloc[i])
                ema100 = _safe_float(ema100_s.iloc[i])
                ema200 = _safe_float(ema200_s.iloc[i])
                rsi_v  = _safe_float(rsi_s.iloc[i])
                mhi_v  = _safe_float(macd_h.iloc[i])
                st_b   = int(st_full.iloc[i]) == 1
                st_line_v = round(_safe_float(st_sup_full.iloc[i]) if st_b
                                  else _safe_float(st_res_full.iloc[i]), 0)
                psar_b = _safe_float(psar_full.iloc[i]) < px
                bbu_v  = _safe_float(bb_u.iloc[i])
                bbl_v  = _safe_float(bb_l.iloc[i])
                mfi_v  = _safe_float(mfi_full.iloc[i])
                cmf_v  = _safe_float(cmf_full.iloc[i])
                vol_now = _safe_float(vol.iloc[i])
                vol_avg = _safe_float(vol_avg_s.iloc[i]) \
                          if not pd.isna(vol_avg_s.iloc[i]) else vol_now
                if atr_v <= 0 or any(v != v for v in [atr_v, adx_v, ema200, rsi_v]):
                    continue
                vol_ratio = vol_now / vol_avg if vol_avg > 0 else 1.0
                bbm_v    = _safe_float(bb_m.iloc[i])
                bb_w     = round((bbu_v - bbl_v) / bbm_v * 100, 2) if bbm_v > 0 else 0
                bb_w_avg = _safe_float(bb_w_avg_s.iloc[i]) if not pd.isna(bb_w_avg_s.iloc[i]) else bb_w

                # Hard quality filter: gorengan + likuiditas (sama dengan !signal)
                if px < 50:
                    continue
                if vol_avg < 500_000:
                    continue

                # ── Bangun _swing_ctx — df sliced (no lookahead) ──────
                df_slice = df_full.iloc[:i + 1]
                try:
                    resist_l, support_l = find_sr_levels(df_slice)
                except Exception:
                    resist_l, support_l = [], []
                try:
                    ichi = calc_ichimoku(df_slice)
                except Exception:
                    ichi = {}
                try:
                    _rsi_sl = calc_rsi(df_slice["Close"].squeeze())
                    divergence = detect_rsi_divergence(
                        df_slice["Close"].squeeze(), _rsi_sl)
                except Exception:
                    divergence = ""
                try:
                    candles_l = detect_candle_pattern(df_slice)
                except Exception:
                    candles_l = []
                candles_str = " ".join(candles_l) if candles_l else ""
                strong_bull_candle = any(pn in candles_str
                    for pn in ["Hammer", "Bullish Engulfing", "Morning Star"])
                strong_bear_candle = any(pn in candles_str
                    for pn in ["Shooting Star", "Bearish Engulfing", "Evening Star"])
                try:
                    _tp = _classify_trend_profile(
                        df_slice, atr_v, adx_v, ema20, ema50, ema100, ema200, px)
                except Exception:
                    _tp = {"state": "UNKNOWN"}
                try:
                    _trend = _calc_trendiness_score(
                        df_slice, lookback=min(126, len(df_slice) - 1))
                except Exception:
                    _trend = {"score": 50, "label": "MIXED", "avg_trend_len": None}

                _swing_ctx = {
                    "code": code, "df": df_slice, "price": px, "atr": atr_v,
                    "ema20": ema20, "ema50": ema50, "ema100": ema100, "ema200": ema200,
                    "rsi": rsi_v, "macd_hist": mhi_v, "adx": adx_v,
                    "vol_ratio": vol_ratio, "avg_vol_20": vol_avg,
                    "support": support_l, "resist": resist_l,
                    "bb_upper": bbu_v, "bb_lower": bbl_v,
                    "bb_width": bb_w, "bb_width_avg": bb_w_avg,
                    "st_bull": st_b, "st_line": st_line_v,
                    "psar_bull": psar_b,
                    "mfi": mfi_v, "cmf": cmf_v,
                    "divergence": divergence, "candles": candles_l,
                    "strong_bull_candle": strong_bull_candle,
                    "strong_bear_candle": strong_bear_candle,
                    "mtf_data": {}, "regime": "UNKNOWN",
                    "ichi": ichi, "mf_5d": 0, "mf_20d": 0,
                    "trend_profile": _tp, "trendiness": _trend,
                    "_st_series": st_full.iloc[:i + 1],  # pre-computed slice
                }

                try:
                    setup = detect_swing_setup(_swing_ctx)
                except Exception:
                    setup = None
                if not setup:
                    continue

                # ── Entry ─────────────────────────────────────────────
                entry      = setup.get("best_entry") or setup.get("entry_zone_lo") or px
                sl         = setup.get("sl") or round(px - 1.5 * atr_v, 0)
                tp1        = setup.get("tp1") or round(px + 1.5 * atr_v, 0)
                tp2        = setup.get("tp2") or round(px + 3.0 * atr_v, 0)
                setup_name = setup.get("setup_type", "Unknown")
                if sl >= entry or tp1 <= entry:
                    continue  # level tidak valid
                position = {
                    "entry": entry, "sl": sl, "tp1": tp1, "tp2": tp2,
                    "date": dt, "setup": setup_name, "phase": 1,
                }
                hold_days = 0

            # ── Tutup posisi terakhir jika masih open ─────────────────
            if position is not None:
                px = _safe_float(close.iloc[-1])
                dt = str(df_full.index[-1])[:10]
                gain = round((px - position["entry"]) / position["entry"] * 100, 2)
                outcome = "win" if gain > 0 else "loss"
                results.append({
                    "outcome": outcome, "gain": gain,
                    "entry": position["entry"], "exit": px,
                    "date_in": position["date"], "date_out": dt + " (open)",
                    "hold": hold_days, "exit_reason": "still open",
                    "setup": position["setup"],
                })
                equity.append(equity[-1] * (1 + gain / 100))
                st_key = position["setup"]
                if st_key not in setup_stats:
                    setup_stats[st_key] = {"wins":0,"losses":0,"gain_sum":0.0,"loss_sum":0.0}
                if outcome == "win":
                    setup_stats[st_key]["wins"] += 1; setup_stats[st_key]["gain_sum"] += gain
                else:
                    setup_stats[st_key]["losses"] += 1; setup_stats[st_key]["loss_sum"] += gain

            if not results:
                return None, None, {}

            # ── Chart (dark theme) ────────────────────────────────────
            plt.style.use("dark_background")
            fig, axes = plt.subplots(2, 1, figsize=(14, 7),
                                     gridspec_kw={"height_ratios": [2, 1]})
            fig.patch.set_facecolor("#1a1a2e")
            fig.suptitle(f"Backtest Setup Engine — {code.upper()} ({period})",
                         fontsize=13, fontweight="bold", color="white")

            ax1 = axes[0]
            ax1.set_facecolor("#16213e")
            eq_x = list(range(len(equity)))
            ax1.fill_between(eq_x, 100, equity,
                             where=[e >= 100 for e in equity], alpha=0.2, color="#00c853")
            ax1.fill_between(eq_x, 100, equity,
                             where=[e < 100 for e in equity], alpha=0.2, color="#f44336")
            ax1.plot(eq_x, equity, color="#64b5f6", linewidth=1.8)
            ax1.axhline(100, color="#607d8b", linestyle="--", alpha=0.6, linewidth=0.8)
            ax1.set_ylabel("Equity (%)", color="white", fontsize=10)
            ax1.set_title(f"Modal 100% → {equity[-1]:.1f}% | {len(results)} trades",
                          color="white", fontsize=11)
            ax1.tick_params(colors="white"); ax1.grid(True, alpha=0.15)
            for eq_idx, sname, out in exit_markers:
                mk = "^" if out == "win" else "v"
                mc = "#00c853" if out == "win" else "#f44336"
                if eq_idx < len(equity):
                    ax1.plot(eq_idx, equity[eq_idx], marker=mk, color=mc,
                             markersize=7, alpha=0.8, zorder=5)

            ax2 = axes[1]
            ax2.set_facecolor("#16213e")
            gains = [r["gain"] for r in results]
            bar_colors = [SETUP_COLORS.get(r["setup"], "#888888") for r in results]
            ax2.bar(range(len(gains)), gains, color=bar_colors, width=0.8, alpha=0.85)
            ax2.axhline(0, color="#607d8b", linewidth=0.8)
            ax2.set_ylabel("Gain %", color="white", fontsize=9)
            ax2.set_xlabel("Trade #", color="white", fontsize=9)
            ax2.set_title("Per-Trade Return (warna = jenis setup)", color="white", fontsize=10)
            ax2.tick_params(colors="white"); ax2.grid(True, alpha=0.15)
            from matplotlib.patches import Patch
            legend_elements = [Patch(facecolor=v, label=k)
                               for k, v in SETUP_COLORS.items()
                               if any(r["setup"] == k for r in results)]
            if legend_elements:
                ax2.legend(handles=legend_elements, loc="upper right", fontsize=7,
                           facecolor="#1a1a2e", edgecolor="#607d8b", labelcolor="white")

            plt.tight_layout()
            buf = io.BytesIO()
            fig.savefig(buf, format="png", dpi=130, bbox_inches="tight",
                        facecolor=fig.get_facecolor())
            plt.close(fig)
            plt.style.use("default")
            buf.seek(0)
            return results, buf, setup_stats

        results, chart_buf, setup_stats = await asyncio.to_thread(_run_backtest)
    await m.delete()
    if not results:
        await ctx.send(f"Tidak cukup sinyal ditemukan untuk **{code.upper()}** dalam {period}"); return

    # ── Statistik ────────────────────────────────────────────────────────
    MAX_HOLD_DISP = {"1y": 22, "2y": 30, "3y": 44}.get(period, 30)
    wins   = [r for r in results if r["outcome"] == "win"]
    losses = [r for r in results if r["outcome"] == "loss"]
    # WR: breakeven = win (tidak rugi)
    wr     = round(len(wins) / len(results) * 100, 1) if results else 0.0
    avg_g  = round(sum(r["gain"] for r in wins) / len(wins), 2) if wins else 0.0
    avg_l  = round(sum(r["gain"] for r in losses) / len(losses), 2) if losses else 0.0
    exp    = round((wr / 100 * avg_g) + ((1 - wr / 100) * avg_l), 2)
    pf     = round(abs(avg_g * len(wins)) / abs(avg_l * len(losses)), 2) \
             if losses and avg_l != 0 else 999.0
    avg_hold = round(sum(r["hold"] for r in results) / len(results), 1)

    eq_final = 100.0
    for r in results:
        eq_final *= (1 + r["gain"] / 100)
    total_return = round(eq_final - 100, 2)

    peak_eq = 100.0; max_dd = 0.0; cur_eq = 100.0
    for r in results:
        cur_eq *= (1 + r["gain"] / 100)
        if cur_eq > peak_eq: peak_eq = cur_eq
        dd = (cur_eq - peak_eq) / peak_eq * 100
        if dd < max_dd: max_dd = dd
    max_dd = round(max_dd, 2)

    max_win_streak = max_loss_streak = cur_streak = 0; last_out = None
    for r in results:
        if r["outcome"] == last_out:
            cur_streak += 1
        else:
            cur_streak = 1; last_out = r["outcome"]
        if last_out == "win": max_win_streak = max(max_win_streak, cur_streak)
        else: max_loss_streak = max(max_loss_streak, cur_streak)

    color_embed = 0x00c853 if wr >= 55 else 0xffc107 if wr >= 45 else 0xf44336
    now_str = datetime.now(WIB).strftime("%d %b %Y %H:%M WIB")

    e = discord.Embed(
        title=f"Backtest Setup Engine — {code.upper()} ({period})",
        description=(
            f"Historical simulation | Logika SAMA PERSIS dengan `!signal` | "
            f"**{len(results)} trades** | Max hold **{MAX_HOLD_DISP}d**"
        ),
        color=color_embed, timestamp=datetime.now())

    e.add_field(name="Statistik Utama", value=(
        f"Total Trades: **{len(results)}** (Win: {len(wins)} | Loss: {len(losses)})\n"
        f"Win Rate: **{wr}%** {'✅' if wr>=55 else '⚠️' if wr>=45 else '❌'}\n"
        f"Profit Factor: **{pf}x**\n"
        f"Avg Hold: **{avg_hold}d**"), inline=True)

    e.add_field(name="Return & Risk", value=(
        f"Total Return: **{total_return:+.2f}%** {'✅' if total_return>0 else '❌'}\n"
        f"Avg Gain: **+{avg_g}%** | Avg Loss: **{avg_l}%**\n"
        f"Expected Value: **{exp:+.2f}%/trade**\n"
        f"Max Drawdown: **{max_dd}%**\n"
        f"R:R Aktual: **1:{round(abs(avg_g/avg_l),2) if avg_l else 'N/A'}**"), inline=True)

    e.add_field(name="Streak", value=(
        f"Win Streak Max: **{max_win_streak}**\n"
        f"Loss Streak Max: **{max_loss_streak}**"), inline=True)

    # Per-setup breakdown
    if setup_stats:
        lines = []
        for sname, ss in sorted(setup_stats.items(),
                                 key=lambda x: -(x[1]["wins"] + x[1]["losses"])):
            total_s = ss["wins"] + ss["losses"]
            wr_s    = round(ss["wins"] / total_s * 100) if total_s else 0
            ag_s    = round(ss["gain_sum"] / ss["wins"], 1) if ss["wins"] else 0.0
            al_s    = round(ss["loss_sum"] / ss["losses"], 1) if ss["losses"] else 0.0
            lines.append(f"**{sname}** ({total_s}×) — WR {wr_s}% | +{ag_s}% / {al_s}%")
        e.add_field(name="Per-Setup Breakdown",
                    value="\n".join(lines) or "—", inline=False)

    # 5 trade terakhir
    sample = results[-5:]
    e.add_field(name="5 Trade Terakhir",
        value="\n".join([
            f"`{r['date_in']}` **{r['setup']}** {r['entry']:,.0f}→{r['exit']:,.0f} "
            f"({r['hold']}h) {'✅ +' if r['outcome']=='win' else '❌ '}{r['gain']}% "
            f"[{r.get('exit_reason','')}]"
            for r in sample]), inline=False)

    if wr >= 60 and exp > 0.5 and pf >= 1.5:
        rating = "⭐⭐⭐ A+ (Sangat Bagus)"
    elif wr >= 55 and exp > 0 and pf >= 1.2:
        rating = "⭐⭐ A (Bagus)"
    elif wr >= 50 and exp > 0:
        rating = "⭐ B (Cukup)"
    elif wr >= 45:
        rating = "C (Kurang)"
    else:
        rating = "D (Buruk)"
    e.add_field(name="Rating Strategi", value=f"**{rating}**", inline=False)
    e.add_field(name="Disclaimer",
        value="Historical simulation menggunakan `detect_swing_setup()` yang sama persis dengan "
              "`!signal`. Trailing stop 3-fase. Past performance ≠ future results.",
        inline=False)
    e.set_footer(text=f"SignalBot IDX | Setup Engine v2.0.6 | {now_str}")

    await ctx.message.add_reaction("\u2705")
    if chart_buf:
        await ctx.send(embed=e, file=discord.File(chart_buf, f"backtest_{code.upper()}.png"))
    else:
        await ctx.send(embed=e)

@bot.command(name="btswing")
async def btswing_cmd(ctx, code: str = "BBCA", period: str = "1y"):
    """
    !btswing [KODE] [period]
    Backtest strategi SWING — entry saat swing score >= 5, exit S/R aware.
    Period: 3mo, 6mo, 1y (default), 2y, 3y
    """
    if period not in ["3mo","6mo","1y","2y","3y"]:
        await ctx.send("Period valid: `3mo` `6mo` `1y` `2y` `3y`"); return
    m = await ctx.send(f"Backtesting swing **{code.upper()}** ({period})...")
    async with ctx.typing():
        def _run():
            df = get_df(code, period, "1d")
            if df is None or len(df) < 60: return None, None
            close  = df["Close"].squeeze()
            high   = df["High"].squeeze()
            low    = df["Low"].squeeze()
            vol    = df["Volume"].squeeze()

            # ── Pre-compute indikator ────────────────────────────────
            rsi_s      = calc_rsi(close)
            macd_l, macd_sg, macd_h = calc_macd(close)
            ema20_s    = close.ewm(span=20,  adjust=False).mean()
            ema50_s    = close.ewm(span=50,  adjust=False).mean()
            ema200_s   = close.ewm(span=200, adjust=False).mean()
            atr_s      = calc_atr(df)
            st_s,_,_   = calc_supertrend(df)
            adx_s,_,_,_= calc_adx(df)
            obv_s      = calc_obv(df)
            obv_ema_s  = obv_s.ewm(span=20, adjust=False).mean()
            cmf_s      = calc_cmf(df)
            vol_avg_s  = vol.rolling(20).mean()
            bb_u, bb_l, bb_m = calc_bb(close)

            resist_all, support_all = find_sr_levels(df)

            results   = []
            equity    = [100.0]
            dates     = []
            position  = None
            hold_days = 0
            MAX_HOLD  = {"3mo":15, "6mo":22, "1y":30, "2y":44, "3y":44}.get(period, 30)

            warmup = min(200, len(df) - 20)
            if warmup < 30: return None, None

            for i in range(warmup, len(df)):
                p  = _safe_float(close.iloc[i])
                dt = str(df.index[i])[:10]

                # ── Exit logic ───────────────────────────────────────
                if position is not None:
                    hold_days += 1
                    h_val = _safe_float(high.iloc[i])
                    l_val = _safe_float(low.iloc[i])

                    if l_val <= position["sl"]:
                        gain = round((position["sl"] - position["entry"]) / position["entry"] * 100, 2)
                        results.append({"outcome":"loss","gain":gain,"entry":position["entry"],
                                       "exit":position["sl"],"date_in":position["date"],"date_out":dt,
                                       "hold":hold_days,"exit_reason":"hit SL"})
                        equity.append(equity[-1] * (1 + gain/100))
                        dates.append(dt)
                        position = None; hold_days = 0; continue
                    elif h_val >= position["tp"]:
                        gain = round((position["tp"] - position["entry"]) / position["entry"] * 100, 2)
                        results.append({"outcome":"win","gain":gain,"entry":position["entry"],
                                       "exit":position["tp"],"date_in":position["date"],"date_out":dt,
                                       "hold":hold_days,"exit_reason":"hit TP"})
                        equity.append(equity[-1] * (1 + gain/100))
                        dates.append(dt)
                        position = None; hold_days = 0; continue
                    elif hold_days >= MAX_HOLD:
                        gain = round((p - position["entry"]) / position["entry"] * 100, 2)
                        results.append({"outcome":"win" if gain>0 else "loss","gain":gain,
                                       "entry":position["entry"],"exit":p,
                                       "date_in":position["date"],"date_out":dt,
                                       "hold":hold_days,"exit_reason":"max hold"})
                        equity.append(equity[-1] * (1 + gain/100))
                        dates.append(dt)
                        position = None; hold_days = 0; continue
                    continue

                # ── Swing scoring per bar ────────────────────────────
                rsi_v  = _safe_float(rsi_s.iloc[i])
                mh_v   = _safe_float(macd_h.iloc[i])
                mh_prev= _safe_float(macd_h.iloc[i-1]) if i > 0 else 0
                macd_v = _safe_float(macd_l.iloc[i])
                msig_v = _safe_float(macd_sg.iloc[i])
                ema20  = _safe_float(ema20_s.iloc[i])
                ema50  = _safe_float(ema50_s.iloc[i])
                ema200 = _safe_float(ema200_s.iloc[i])
                atr_v  = _safe_float(atr_s.iloc[i])
                adx_v  = _safe_float(adx_s.iloc[i])
                st_b   = int(st_s.iloc[i]) == 1
                obv_ok = _safe_float(obv_s.iloc[i]) > _safe_float(obv_ema_s.iloc[i])
                cmf_v  = _safe_float(cmf_s.iloc[i])
                vol_now= _safe_float(vol.iloc[i])
                vol_a  = _safe_float(vol_avg_s.iloc[i]) if not pd.isna(vol_avg_s.iloc[i]) else vol_now
                vol_ratio = vol_now / vol_a if vol_a > 0 else 1
                bbu_v  = _safe_float(bb_u.iloc[i])
                bbl_v  = _safe_float(bb_l.iloc[i])
                bbm_v  = _safe_float(bb_m.iloc[i])

                if any(v != v for v in [rsi_v, mh_v, ema200, atr_v]): continue
                if atr_v <= 0: continue

                golden_cross = mh_prev <= 0 and mh_v > 0

                # ── Swing score (0-10) — sama dengan analyze_swing ───
                score = 0
                # RSI zona swing (35-65)
                if not (35 <= rsi_v <= 65): continue
                score += 1
                # MACD
                if golden_cross: score += 2
                elif mh_v > 0 and macd_v > msig_v: score += 1.5
                elif mh_v > 0: score += 1
                else: continue  # MACD bearish, skip
                # Di atas EMA20
                if p > ema20: score += 1
                else: continue
                # EMA50 bonus
                if p > ema50: score += 0.5
                # EMA200 bonus
                if p > ema200: score += 0.5
                # Volume
                if vol_ratio >= 1.5: score += 1.5
                elif vol_ratio >= 1.0: score += 0.5
                else: score -= 0.5
                # Supertrend
                if st_b: score += 1
                else: continue
                # ADX
                if adx_v >= 25: score += 0.5
                # OBV
                if obv_ok: score += 0.5
                # CMF
                if cmf_v > 0.05: score += 0.5
                # Support proximity
                ns = max([s for s in support_all if s < p], default=None)
                if ns and (p - ns) / p < 0.03: score += 0.5
                # BB squeeze
                bb_width = (bbu_v - bbl_v) / bbm_v * 100 if bbm_v > 0 else 99
                if bb_width < 10: score += 0.5

                if score < 5: continue  # Min score swing

                # ── Entry ────────────────────────────────────────────
                sl = ns if ns and (p - ns) / p < 0.05 else round(p - 1.5 * atr_v, 0)
                sl = round(sl, 0)
                nr = min([r for r in resist_all if r > p], default=None)
                tp1 = round(p + 2.0 * atr_v, 0)
                tp = nr if nr and nr > tp1 else tp1
                position = {"entry":p,"sl":sl,"tp":round(tp,0),"date":dt,"score":round(score,1)}
                hold_days = 0

            # Close open position
            if position is not None:
                p = _safe_float(close.iloc[-1])
                dt = str(df.index[-1])[:10]
                gain = round((p - position["entry"]) / position["entry"] * 100, 2)
                results.append({"outcome":"win" if gain>0 else "loss","gain":gain,
                               "entry":position["entry"],"exit":p,
                               "date_in":position["date"],"date_out":dt+" (open)",
                               "hold":hold_days,"exit_reason":"still open"})
                equity.append(equity[-1] * (1 + gain/100))
                dates.append(dt)

            if not results: return None, None

            # ── Chart ────────────────────────────────────────────────
            fig, axes = plt.subplots(3, 1, figsize=(14, 8), gridspec_kw={"height_ratios":[3,1,1]},
                                     sharex=False)
            fig.suptitle(f"Backtest Swing {code.upper()} ({period})", fontsize=14, fontweight="bold")
            ax1, ax2, ax3 = axes

            eq_x = list(range(len(equity)))
            ax1.fill_between(eq_x, 100, equity, where=[e>=100 for e in equity], alpha=0.15, color="#00c853")
            ax1.fill_between(eq_x, 100, equity, where=[e<100 for e in equity], alpha=0.15, color="#f44336")
            ax1.plot(eq_x, equity, color="#1976d2", linewidth=1.5, label="Equity")
            ax1.axhline(100, color="gray", linestyle="--", alpha=0.5, linewidth=0.8)
            ax1.set_ylabel("Equity (%)", fontsize=10)
            ax1.set_title(f"Modal Awal 100% -> {equity[-1]:.1f}%", fontsize=11)
            ax1.legend(loc="upper left", fontsize=8)
            ax1.grid(True, alpha=0.3)
            for j, r in enumerate(results):
                c = "#00c853" if r["outcome"] == "win" else "#f44336"
                ax1.plot(j+1, equity[j+1], marker="^", color=c, markersize=6, alpha=0.7)

            gains = [r["gain"] for r in results]
            ax2.bar(range(len(gains)), gains, color=["#00c853" if g>0 else "#f44336" for g in gains], width=0.8)
            ax2.axhline(0, color="gray", linewidth=0.8)
            ax2.set_ylabel("Gain %", fontsize=9)
            ax2.set_title("Per-Trade Return", fontsize=10)
            ax2.grid(True, alpha=0.3)

            pk = equity[0]; dds = []
            for ev in equity:
                if ev > pk: pk = ev
                dds.append((ev - pk) / pk * 100)
            ax3.fill_between(range(len(dds)), 0, dds, color="#f44336", alpha=0.3)
            ax3.plot(range(len(dds)), dds, color="#f44336", linewidth=1)
            ax3.set_ylabel("Drawdown %", fontsize=9)
            ax3.set_xlabel("Trade #", fontsize=9)
            ax3.grid(True, alpha=0.3)

            plt.tight_layout()
            buf = io.BytesIO()
            fig.savefig(buf, format="png", dpi=130, bbox_inches="tight")
            plt.close(fig)
            buf.seek(0)
            return results, buf

        results, chart_buf = await asyncio.to_thread(_run)
    await m.delete()
    if not results:
        await ctx.send(f"Tidak cukup sinyal swing untuk **{code.upper()}** dalam {period}"); return

    wins   = [r for r in results if r["outcome"] == "win"]
    losses = [r for r in results if r["outcome"] == "loss"]
    wr     = round(len(wins)/len(results)*100, 1)
    avg_g  = round(sum(r["gain"] for r in wins)/len(wins), 2) if wins else 0
    avg_l  = round(sum(r["gain"] for r in losses)/len(losses), 2) if losses else 0
    exp    = round((wr/100*avg_g) + ((1-wr/100)*avg_l), 2)
    pf     = round(abs(avg_g*len(wins)) / abs(avg_l*len(losses)), 2) if losses and avg_l!=0 else 999
    avg_hold = round(sum(r["hold"] for r in results)/len(results), 1)

    eq_final = 100.0
    for r in results: eq_final *= (1 + r["gain"]/100)
    total_return = round(eq_final - 100, 2)

    pk = 100.0; max_dd = 0; cur = 100.0
    for r in results:
        cur *= (1 + r["gain"]/100)
        if cur > pk: pk = cur
        dd = (cur - pk) / pk * 100
        if dd < max_dd: max_dd = dd
    max_dd = round(max_dd, 2)

    max_win_streak = max_loss_streak = cur_streak = 0; last_out = None
    for r in results:
        if r["outcome"] == last_out: cur_streak += 1
        else: cur_streak = 1; last_out = r["outcome"]
        if last_out == "win": max_win_streak = max(max_win_streak, cur_streak)
        else: max_loss_streak = max(max_loss_streak, cur_streak)

    exit_reasons = {}
    for r in results:
        reason = r.get("exit_reason", "unknown")
        exit_reasons[reason] = exit_reasons.get(reason, 0) + 1

    color = 0x00c853 if wr >= 55 else 0xffc107 if wr >= 45 else 0xf44336
    now_str = datetime.now(WIB).strftime("%d %b %Y %H:%M WIB")
    mh = {"3mo":15,"6mo":22,"1y":30,"2y":44,"3y":44}.get(period, 30)

    e = discord.Embed(
        title=f"Backtest Swing — {code.upper()} ({period})",
        description=(f"Swing Scoring (RSI+MACD+EMA+Volume+ST+ADX+OBV+CMF+BB) | "
                     f"{len(results)} sinyal | Max hold {mh} hari"),
        color=color, timestamp=datetime.now())

    e.add_field(name="Statistik", value=(
        f"Total sinyal: **{len(results)}**\n"
        f"Win: **{len(wins)}** | Loss: **{len(losses)}**\n"
        f"Win Rate: **{wr}%**\n"
        f"Profit Factor: **{pf}x**\n"
        f"Avg Hold: **{avg_hold}d**"), inline=True)

    e.add_field(name="Return & Risk", value=(
        f"Total Return: **{total_return:+.2f}%**\n"
        f"Avg Gain: **+{avg_g}%** | Avg Loss: **{avg_l}%**\n"
        f"Expected Value: **{exp:+.2f}%/trade**\n"
        f"Max Drawdown: **{max_dd}%**\n"
        f"R:R: **1:{round(abs(avg_g/avg_l),2) if avg_l else 'N/A'}**"), inline=True)

    e.add_field(name="Streak", value=(
        f"Win Streak: **{max_win_streak}**\n"
        f"Loss Streak: **{max_loss_streak}**"), inline=True)

    reason_text = " | ".join([f"{k}: {v}" for k, v in exit_reasons.items()])
    e.add_field(name="Exit Breakdown", value=f"**{reason_text}**", inline=False)

    sample = results[-5:]
    e.add_field(name="5 Trade Terakhir",
        value="\n".join([
            f"`{r['date_in']}` Rp {r['entry']:,.0f} -> Rp {r['exit']:,.0f} "
            f"({r['hold']}d) {'v +' if r['outcome']=='win' else 'x '}{r['gain']}% [{r.get('exit_reason','')}]"
            for r in sample]), inline=False)

    if wr >= 60 and exp > 0.5 and pf >= 1.5: rating = "A+ (Sangat Bagus)"
    elif wr >= 55 and exp > 0 and pf >= 1.2: rating = "A (Bagus)"
    elif wr >= 50 and exp > 0: rating = "B (Cukup)"
    elif wr >= 45: rating = "C (Kurang)"
    else: rating = "D (Buruk)"
    e.add_field(name="Rating", value=f"**{rating}**", inline=False)

    e.add_field(name="Disclaimer",
        value="Backtest swing menggunakan scoring yang sama dengan !swing. "
              "SL berbasis support/ATR, TP berbasis resistance/ATR. Past performance ≠ future results.",
        inline=False)
    e.set_footer(text=f"SignalBot IDX v2.0.6 | {now_str}")

    await ctx.message.add_reaction("\u2705")
    if chart_buf:
        await ctx.send(embed=e, file=discord.File(chart_buf, f"btswing_{code.upper()}.png"))
    else:
        await ctx.send(embed=e)


# ═══════════════════════════════════════════════════════════════════════════════
# WALK-FORWARD BACKTEST
# ═══════════════════════════════════════════════════════════════════════════════

@bot.command(name="wfbt")
async def wfbt_cmd(ctx, code: str = "BBCA", period: str = "2y"):
    """
    !wfbt [KODE] [period]
    Walk-Forward Backtest — data dibagi ke beberapa window (train + test).
    Optimasi threshold pada In-Sample, lalu diuji di Out-of-Sample.
    Period: 1y, 2y (default), 3y
    """
    if period not in ["1y", "2y", "3y"]:
        await ctx.send("⚠️ Period valid: `1y` `2y` `3y`"); return
    m = await ctx.send(f"⏳ Walk-Forward Backtest **{code.upper()}** ({period})...\n"
                       "Optimasi + validasi beberapa window, harap tunggu...")
    async with ctx.typing():
        def _run_wfbt():
            df = get_df(code, period, "1d")
            if df is None or len(df) < 60:
                return None

            close  = df["Close"].squeeze()
            high   = df["High"].squeeze()
            low    = df["Low"].squeeze()
            vol    = df["Volume"].squeeze()

            # ── Pre-compute semua indikator ──────────────────────────
            rsi_s           = calc_rsi(close)
            macd_l, macd_sg, macd_h = calc_macd(close)
            bb_u, bb_l, bb_m = calc_bb(close)
            ema20_s         = close.ewm(span=20,  adjust=False).mean()
            ema50_s         = close.ewm(span=50,  adjust=False).mean()
            ema100_s        = close.ewm(span=100, adjust=False).mean()
            ema200_s        = close.ewm(span=200, adjust=False).mean()
            atr_s           = calc_atr(df)
            adx_s, _, pdi_s, ndi_s = calc_adx(df)
            st_s, st_sup, st_res = calc_supertrend(df)
            psar_s, _       = calc_psar(df)
            stoch_k, stoch_d = calc_stoch(df)
            obv_s           = calc_obv(df)
            obv_ema_s       = obv_s.ewm(span=20, adjust=False).mean()
            mfi_s           = calc_mfi(df)
            cmf_s           = calc_cmf(df)
            srsi_k_s, srsi_d_s = calc_stoch_rsi_series(close)
            vol_avg_s       = vol.rolling(20).mean()

            # ── Pre-compute series untuk _swing_ctx (sama dengan !backtest) ──
            rsi_s              = calc_rsi(close)
            macd_l, macd_sg, macd_h = calc_macd(close)
            ema20_s            = close.ewm(span=20,  adjust=False).mean()
            ema50_s            = close.ewm(span=50,  adjust=False).mean()
            ema100_s           = close.ewm(span=100, adjust=False).mean()
            ema200_s           = close.ewm(span=200, adjust=False).mean()
            atr_s              = calc_atr(df)
            adx_s, _, pdi_s, ndi_s = calc_adx(df)
            st_s, st_sup_s, st_res_s = calc_supertrend(df)
            psar_s, _          = calc_psar(df)
            bb_u, bb_l, bb_m   = calc_bb(close)
            _bb_w_pct_s        = ((bb_u - bb_l) / bb_m.replace(0, np.nan) * 100).fillna(0)
            bb_w_avg_s         = _bb_w_pct_s.rolling(50, min_periods=10).mean()
            mfi_s              = calc_mfi(df)
            cmf_s              = calc_cmf(df)
            vol_avg_s          = vol.rolling(20).mean()

            def _setup_at(i, min_quality):
                """Deteksi swing setup pada bar ke-i menggunakan detect_swing_setup()."""
                if i < 60:
                    return None
                px     = _safe_float(close.iloc[i])
                atr_v  = _safe_float(atr_s.iloc[i])
                if px <= 0 or atr_v <= 0:
                    return None

                bbu_v  = _safe_float(bb_u.iloc[i])
                bbl_v  = _safe_float(bb_l.iloc[i])
                bbm_v  = _safe_float(bb_m.iloc[i])
                bb_w   = round((bbu_v - bbl_v) / bbm_v * 100, 2) if bbm_v > 0 else 0
                bb_w_a = _safe_float(bb_w_avg_s.iloc[i]) if not pd.isna(bb_w_avg_s.iloc[i]) else bb_w
                vol_now = _safe_float(vol.iloc[i])
                vol_a   = _safe_float(vol_avg_s.iloc[i]) if not pd.isna(vol_avg_s.iloc[i]) else vol_now
                vol_ratio = round(vol_now / vol_a, 2) if vol_a > 0 else 1.0
                st_line_v = (_safe_float(st_res_s.iloc[i])
                             if int(st_s.iloc[i]) == 1
                             else _safe_float(st_sup_s.iloc[i]))

                _swing_ctx = {
                    "df": df.iloc[:i + 1],
                    "price": px,
                    "rsi": _safe_float(rsi_s.iloc[i]),
                    "macd_hist": _safe_float(macd_h.iloc[i]),
                    "ema20": _safe_float(ema20_s.iloc[i]),
                    "ema50": _safe_float(ema50_s.iloc[i]),
                    "ema100": _safe_float(ema100_s.iloc[i]),
                    "ema200": _safe_float(ema200_s.iloc[i]),
                    "atr": atr_v,
                    "adx": _safe_float(adx_s.iloc[i]),
                    "st_bull": int(st_s.iloc[i]) == 1,
                    "st_line": st_line_v,
                    "bb_upper": bbu_v, "bb_lower": bbl_v,
                    "bb_width": bb_w, "bb_width_avg": bb_w_a,
                    "mfi": _safe_float(mfi_s.iloc[i]),
                    "cmf": _safe_float(cmf_s.iloc[i]),
                    "vol_ratio": vol_ratio,
                    "support": [], "resist": [],
                    "divergence": "", "strong_bull_candle": False,
                    "regime": "", "mtf_data": {},
                    "trend_profile": {}, "trendiness": {},
                    "_st_series": st_s.iloc[:i + 1],
                }
                try:
                    # Override SWING_MIN_QUALITY sementara untuk optimasi
                    import builtins
                    _orig = globals().get("SWING_MIN_QUALITY", 60)
                    # Inject min_quality ke ctx agar dispatcher bisa pakai
                    _swing_ctx["_wf_min_quality"] = min_quality
                    setup = detect_swing_setup(_swing_ctx)
                except Exception:
                    setup = None
                return setup

            def _backtest_window(start_i, end_i, min_quality, max_hold):
                """Jalankan backtest pada window menggunakan detect_swing_setup()."""
                results = []
                equity  = [100.0]
                pos     = None
                hd      = 0
                for i in range(start_i, end_i):
                    px  = _safe_float(close.iloc[i])
                    dt  = str(df.index[i])[:10]
                    h_v = _safe_float(high.iloc[i])
                    l_v = _safe_float(low.iloc[i])
                    if px <= 0:
                        continue

                    if pos is not None:
                        hd += 1
                        ph = pos["phase"]
                        outcome = None; exit_price = None; exit_reason = None

                        if l_v <= pos["sl"]:
                            if ph == 1:
                                exit_price = pos["sl"]; exit_reason = "hit SL"; outcome = "loss"
                            elif ph == 2:
                                exit_price = pos["entry"]; exit_reason = "breakeven"; outcome = "win"
                            else:
                                exit_price = pos["tp1"]; exit_reason = "lock TP1"; outcome = "win"
                        elif ph == 1 and h_v >= pos["tp1"]:
                            pos["phase"] = 2; pos["sl"] = pos["entry"]
                        elif ph == 2 and h_v >= pos["tp2"]:
                            pos["phase"] = 3; pos["sl"] = pos["tp1"]
                        elif hd >= max_hold:
                            exit_price = px; exit_reason = "max hold"
                            outcome = "win" if px >= pos["entry"] else "loss"

                        if outcome is not None:
                            gain = round((exit_price - pos["entry"]) / pos["entry"] * 100, 2)
                            results.append({
                                "outcome": outcome, "gain": gain,
                                "entry": pos["entry"], "exit": exit_price,
                                "date_in": pos["date"], "date_out": dt,
                                "hold": hd, "exit_reason": exit_reason,
                                "setup": pos.get("setup", ""),
                            })
                            equity.append(equity[-1] * (1 + gain / 100))
                            pos = None; hd = 0
                        continue

                    setup = _setup_at(i, min_quality)
                    if setup is None:
                        continue
                    # Filter quality
                    if setup.get("quality", 0) < min_quality:
                        continue

                    atr_v   = _safe_float(atr_s.iloc[i])
                    sltp    = _swing_sltp(
                        setup["setup_type"], "bullish",
                        setup.get("entry_zone_lo", px), atr_v,
                        [], [],
                        swing_lo=setup.get("swing_lo"),
                        swing_hi=setup.get("swing_hi"),
                        pattern_target=setup.get("pattern_target"),
                    )
                    entry   = setup.get("entry_zone_lo", px)
                    sl      = sltp["sl"]; tp1 = sltp["tp1"]; tp2 = sltp["tp2"]
                    if sl >= entry or tp1 <= entry:
                        continue
                    pos = {"entry": entry, "sl": sl, "tp1": tp1, "tp2": tp2,
                           "date": dt, "setup": setup["setup_type"], "phase": 1}
                    hd = 0

                # Close open position
                if pos is not None:
                    px  = _safe_float(close.iloc[min(end_i - 1, len(df) - 1)])
                    dt  = str(df.index[min(end_i - 1, len(df) - 1)])[:10]
                    gain = round((px - pos["entry"]) / pos["entry"] * 100, 2)
                    results.append({
                        "outcome": "win" if px >= pos["entry"] else "loss",
                        "gain": gain, "entry": pos["entry"], "exit": px,
                        "date_in": pos["date"], "date_out": dt + " (open)",
                        "hold": hd, "exit_reason": "still open",
                        "setup": pos.get("setup", ""),
                    })
                    equity.append(equity[-1] * (1 + gain / 100))

                return results, equity

            def _optimize_threshold(start_i, end_i, max_hold):
                """Cari min_quality optimal pada in-sample window."""
                best_q   = 60
                best_exp = -999
                for q in [45, 50, 55, 60, 65, 70]:
                    res, _ = _backtest_window(start_i, end_i, q, max_hold)
                    if not res:
                        continue
                    wins   = [r for r in res if r["outcome"] == "win"]
                    losses = [r for r in res if r["outcome"] == "loss"]
                    wr     = len(wins) / len(res)
                    ag     = sum(r["gain"] for r in wins) / len(wins) if wins else 0
                    al     = sum(r["gain"] for r in losses) / len(losses) if losses else 0
                    exp    = wr * ag + (1 - wr) * al
                    if exp > best_exp:
                        best_exp = exp
                        best_q   = q
                return best_q, best_exp

            # ── Rolling Walk-Forward Windows ─────────────────────────
            #
            #  Tipe ROLLING: train size fixed, geser maju sebesar test_bars.
            #  OOS window TIDAK overlap → hasil out-of-sample bersih.
            #
            #  W1: [===TRAIN===][==TEST==]
            #  W2:       [===TRAIN===][==TEST==]
            #  W3:             [===TRAIN===][==TEST==]
            #               ↑ step = test_bars
            #
            n = len(df)

            # Train window besar untuk optimasi, test lebih kecil → banyak window
            if period == "1y":
                train_bars = 90;  test_bars = 30
            elif period == "2y":
                train_bars = 120; test_bars = 44
            else:  # 3y
                train_bars = 150; test_bars = 60
            max_hold = 22
            step = test_bars  # geser sebesar test → OOS tidak overlap

            warmup = min(50, n - (train_bars + test_bars))
            if warmup < 0 or n < warmup + train_bars + test_bars:
                return None

            windows = []
            all_oos_results = []     # semua out-of-sample results
            all_oos_equity  = [100.0]
            window_stats    = []

            i = warmup
            while i + train_bars + test_bars <= n:
                train_start = i
                train_end   = i + train_bars
                test_start  = train_end
                test_end    = min(train_end + test_bars, n)

                # Phase 1: Optimize min_quality pada In-Sample (train)
                opt_q, is_exp = _optimize_threshold(train_start, train_end, max_hold)

                # Phase 2: Test pada Out-of-Sample dgn min_quality optimal
                oos_res, oos_eq = _backtest_window(test_start, test_end, opt_q, max_hold)

                # Stats per window
                w_stat = {
                    "window": len(windows) + 1,
                    "train_period": f"{str(df.index[train_start])[:10]} → {str(df.index[train_end-1])[:10]}",
                    "test_period":  f"{str(df.index[test_start])[:10]} → {str(df.index[min(test_end-1, n-1)])[:10]}",
                    "opt_threshold": opt_q,
                    "is_exp": round(is_exp, 2),
                    "trades": len(oos_res),
                    "wins": len([r for r in oos_res if r["outcome"] == "win"]),
                    "losses": len([r for r in oos_res if r["outcome"] == "loss"]),
                    "oos_return": round(oos_eq[-1] - 100, 2) if oos_eq else 0,
                }
                w_stat["wr"] = round(w_stat["wins"] / w_stat["trades"] * 100, 1) if w_stat["trades"] > 0 else 0
                window_stats.append(w_stat)
                windows.append((train_start, train_end, test_start, test_end))

                # Stitching equity dari window sebelumnya
                for r in oos_res:
                    all_oos_equity.append(all_oos_equity[-1] * (1 + r["gain"] / 100))
                all_oos_results.extend(oos_res)

                i += step  # geser train maju sebesar test_bars

            if not all_oos_results or len(windows) < 2:
                return None

            # ── Aggregate OOS stats ──────────────────────────────────
            wins   = [r for r in all_oos_results if r["outcome"] == "win"]
            losses = [r for r in all_oos_results if r["outcome"] == "loss"]
            total_trades = len(all_oos_results)
            wr     = round(len(wins) / total_trades * 100, 1)
            avg_g  = round(sum(r["gain"] for r in wins) / len(wins), 2) if wins else 0
            avg_l  = round(sum(r["gain"] for r in losses) / len(losses), 2) if losses else 0
            exp    = round((wr/100 * avg_g) + ((1 - wr/100) * avg_l), 2)
            pf     = round(abs(avg_g * len(wins)) / abs(avg_l * len(losses)), 2) if losses and avg_l != 0 else 999
            avg_hold = round(sum(r["hold"] for r in all_oos_results) / total_trades, 1)
            total_return = round(all_oos_equity[-1] - 100, 2)

            pk = 100.0; max_dd = 0; cur = 100.0
            for r in all_oos_results:
                cur *= (1 + r["gain"] / 100)
                if cur > pk: pk = cur
                dd = (cur - pk) / pk * 100
                if dd < max_dd: max_dd = dd
            max_dd = round(max_dd, 2)

            # Streak
            mws = mls = cs = 0; lo = None
            for r in all_oos_results:
                if r["outcome"] == lo: cs += 1
                else: cs = 1; lo = r["outcome"]
                if lo == "win": mws = max(mws, cs)
                else: mls = max(mls, cs)

            # Rating
            if wr >= 60 and exp > 0.5 and pf >= 1.5: rating = "A+ (Sangat Bagus)"
            elif wr >= 55 and exp > 0 and pf >= 1.2: rating = "A (Bagus)"
            elif wr >= 50 and exp > 0: rating = "B (Cukup)"
            elif wr >= 45: rating = "C (Kurang)"
            else: rating = "D (Buruk)"

            # ── Generate Chart ───────────────────────────────────────
            fig, axes = plt.subplots(4, 1, figsize=(14, 10),
                                     gridspec_kw={"height_ratios": [3, 1, 1, 1.2]},
                                     sharex=False)
            fig.suptitle(f"Walk-Forward Backtest — {code.upper()} ({period}) — "
                         f"{len(windows)} Windows",
                         fontsize=13, fontweight="bold")

            # Panel 1: Stitched equity curve + window boundaries
            ax1 = axes[0]
            eq_x = list(range(len(all_oos_equity)))
            ax1.fill_between(eq_x, 100, all_oos_equity,
                             where=[e >= 100 for e in all_oos_equity], alpha=0.15, color="#00c853")
            ax1.fill_between(eq_x, 100, all_oos_equity,
                             where=[e < 100 for e in all_oos_equity], alpha=0.15, color="#f44336")
            ax1.plot(eq_x, all_oos_equity, color="#1976d2", linewidth=1.5, label="OOS Equity")
            ax1.axhline(100, color="gray", linestyle="--", alpha=0.5, linewidth=0.8)

            # Window boundaries vertical lines
            trade_idx = 0
            colors_w = ["#4fc3f7", "#ff9800", "#ce93d8", "#00bcd4", "#ffeb3b",
                        "#f44336", "#7c4dff", "#00c853"]
            for wi, ws in enumerate(window_stats):
                trade_idx += ws["trades"]
                if trade_idx < len(all_oos_equity):
                    ax1.axvline(trade_idx, color=colors_w[wi % len(colors_w)],
                                linestyle=":", alpha=0.5, linewidth=0.8)
                    ax1.text(trade_idx, ax1.get_ylim()[1] if ax1.get_ylim()[1] > 100 else 102,
                             f"W{wi+1}", fontsize=7, ha="center", alpha=0.7)

            ax1.set_ylabel("Equity (%)", fontsize=10)
            ax1.set_title(f"Out-of-Sample Equity: 100% → {all_oos_equity[-1]:.1f}%", fontsize=11)
            ax1.legend(loc="upper left", fontsize=8)
            ax1.grid(True, alpha=0.3)

            # Panel 2: Per-trade gain/loss
            ax2 = axes[1]
            gains = [r["gain"] for r in all_oos_results]
            ax2.bar(range(len(gains)), gains,
                    color=["#00c853" if g > 0 else "#f44336" for g in gains], width=0.8)
            ax2.axhline(0, color="gray", linewidth=0.8)
            ax2.set_ylabel("Gain %", fontsize=9)
            ax2.set_title("Per-Trade OOS Return", fontsize=10)
            ax2.grid(True, alpha=0.3)

            # Panel 3: Drawdown
            ax3 = axes[2]
            pk_c = all_oos_equity[0]; dds = []
            for ev in all_oos_equity:
                if ev > pk_c: pk_c = ev
                dds.append((ev - pk_c) / pk_c * 100)
            ax3.fill_between(range(len(dds)), 0, dds, color="#f44336", alpha=0.3)
            ax3.plot(range(len(dds)), dds, color="#f44336", linewidth=1)
            ax3.set_ylabel("Drawdown %", fontsize=9)
            ax3.grid(True, alpha=0.3)

            # Panel 4: Per-window OOS return bar chart
            ax4 = axes[3]
            w_returns = [ws["oos_return"] for ws in window_stats]
            w_labels  = [f"W{ws['window']}\n{ws['wr']}%" for ws in window_stats]
            bar_c = ["#00c853" if r > 0 else "#f44336" for r in w_returns]
            bars = ax4.bar(range(len(w_returns)), w_returns, color=bar_c, width=0.6)
            ax4.set_xticks(range(len(w_labels)))
            ax4.set_xticklabels(w_labels, fontsize=7)
            ax4.set_ylabel("OOS Return %", fontsize=9)
            ax4.set_title("Return per Window (Out-of-Sample)", fontsize=10)
            ax4.axhline(0, color="gray", linewidth=0.8)
            ax4.grid(True, alpha=0.3, axis="y")
            for bar, val in zip(bars, w_returns):
                ax4.text(bar.get_x() + bar.get_width() / 2, bar.get_height(),
                         f"{val:+.1f}%", ha="center",
                         va="bottom" if val >= 0 else "top", fontsize=7, fontweight="bold")

            plt.tight_layout()
            buf = io.BytesIO()
            fig.savefig(buf, format="png", dpi=130, bbox_inches="tight")
            plt.close(fig)
            buf.seek(0)

            return {
                "code": code.upper(), "period": period,
                "windows": len(windows), "window_stats": window_stats,
                "total_trades": total_trades, "wins": len(wins), "losses": len(losses),
                "wr": wr, "avg_g": avg_g, "avg_l": avg_l, "exp": exp, "pf": pf,
                "avg_hold": avg_hold, "total_return": total_return, "max_dd": max_dd,
                "max_win_streak": mws, "max_loss_streak": mls,
                "rating": rating, "chart_buf": buf,
                "train_bars": train_bars, "test_bars": test_bars,
            }

        result = await asyncio.to_thread(_run_wfbt)
    await m.delete()

    if not result:
        _cfg = {"1y": (90,30), "2y": (120,44), "3y": (150,60)}.get(period, (120,44))
        await ctx.send(f"⚠️ Data tidak cukup untuk walk-forward backtest **{code.upper()}** ({period}).\n"
                       f"Butuh minimal {_cfg[0]+_cfg[1]+50} bar (train {_cfg[0]} + test {_cfg[1]} + warmup 50). "
                       f"Coba period lebih panjang.")
        return

    R = result
    now_str = datetime.now(WIB).strftime("%d %b %Y %H:%M WIB")
    color = 0x00c853 if R["wr"] >= 55 else 0xffc107 if R["wr"] >= 45 else 0xf44336

    e = discord.Embed(
        title=f"🔄 Walk-Forward Backtest — {R['code']} ({R['period']})",
        description=(
            f"**Rolling Walk-Forward** — **{R['windows']} windows** | Setup Engine (sama dengan `!signal`)\n"
            f"Train: {R['train_bars']} bar | Test: {R['test_bars']} bar | Step: {R['test_bars']} bar (no OOS overlap)\n"
            f"Optimasi: `min_quality` (45/50/55/60/65/70) → diterapkan di OOS\n"
            f"Total **{R['total_trades']}** trade (hanya data Out-of-Sample)"),
        color=color, timestamp=datetime.now())

    e.add_field(name="📈 Statistik OOS", value=(
        f"Win: **{R['wins']}** | Loss: **{R['losses']}**\n"
        f"Win Rate: **{R['wr']}%**\n"
        f"Profit Factor: **{R['pf']}x**\n"
        f"Avg Hold: **{R['avg_hold']}d**"), inline=True)

    e.add_field(name="💰 Return & Risk", value=(
        f"Total Return: **{R['total_return']:+.2f}%**\n"
        f"Avg Gain: **+{R['avg_g']}%** | Avg Loss: **{R['avg_l']}%**\n"
        f"Expected: **{R['exp']:+.2f}%/trade**\n"
        f"Max Drawdown: **{R['max_dd']}%**\n"
        f"R:R: **1:{round(abs(R['avg_g']/R['avg_l']),2) if R['avg_l'] else 'N/A'}**"), inline=True)

    e.add_field(name="🔥 Streak", value=(
        f"Win Streak: **{R['max_win_streak']}**\n"
        f"Loss Streak: **{R['max_loss_streak']}**"), inline=True)

    # Per-window detail table
    w_lines = []
    for ws in R["window_stats"]:
        icon = "🟢" if ws["oos_return"] > 0 else "🔴"
        w_lines.append(
            f"{icon} **W{ws['window']}** | MinQ: {ws['opt_threshold']} | "
            f"WR: {ws['wr']}% | Return: **{ws['oos_return']:+.1f}%** | "
            f"{ws['trades']} trades")
    # Limit to 8 windows in embed
    if len(w_lines) > 8:
        shown = w_lines[:6] + [f"_...+{len(w_lines)-6} windows lainnya_"]
    else:
        shown = w_lines
    e.add_field(name="📋 Detail per Window (OOS)", value="\n".join(shown), inline=False)

    # Robustness check
    positive_windows = sum(1 for ws in R["window_stats"] if ws["oos_return"] > 0)
    total_windows = len(R["window_stats"])
    robustness = round(positive_windows / total_windows * 100, 0) if total_windows > 0 else 0
    rob_icon = "🟢" if robustness >= 70 else "🟡" if robustness >= 50 else "🔴"
    e.add_field(name="🛡 Robustness Check", value=(
        f"Window profit: **{positive_windows}/{total_windows}** ({robustness:.0f}%) {rob_icon}\n"
        f"Rating: **{R['rating']}**"), inline=False)

    e.add_field(name="💡 Interpretasi", value=(
        "Walk-forward menguji strategi pada data **yang belum pernah dilihat** "
        "(out-of-sample). Jika robustness > 70% dan return OOS positif, "
        "strategi cukup reliable.\n"
        "⚠️ Past performance ≠ future results."), inline=False)

    e.set_footer(text=f"SignalBot IDX v2.0.6 • Walk-Forward • {now_str}")

    await ctx.message.add_reaction("✅")
    if R.get("chart_buf"):
        await ctx.send(embed=e, file=discord.File(R["chart_buf"], f"wfbt_{R['code']}.png"))
    else:
        await ctx.send(embed=e)


@bot.command(name="swing")
async def swing_cmd(ctx, arg: str = None):
    """
    !swing             → scan watchlist 60 saham
    !swing idx30       → scan IDX30
    !swing lq45        → scan LQ45
    !swing [sektor]    → scan per sektor (banking, energi, dll)
    !swing [KODE]      → analisis swing 1 saham detail
    """
    # ── Single stock ─────────────────────────────────────────────────────
    if arg and arg.upper() in WATCHLIST_FLAT + [c for c in IDX30 + LQ45 if c not in WATCHLIST_FLAT]:
        code = arg.upper()
        m = await ctx.send(f"⏳ Analisis swing **{code}**...")
        async with ctx.typing():
            r = await asyncio.to_thread(analyze_swing, code)
        await m.delete()
        if r is None:
            await ctx.send(f"⬜ **{code}** — tidak memenuhi kriteria swing saat ini.\n"
                           f"💡 Kriteria: RSI 35–65, MACD bullish, >EMA20, Supertrend bullish, volume OK")
        else:
            await ctx.message.add_reaction("✅")
            await ctx.send(embed=swing_embed(r), view=SignalView(code))
        return

    # ── Scan mode ────────────────────────────────────────────────────────
    if arg and arg.lower() == "idx30":
        target, label = IDX30, "IDX30"
    elif arg and arg.lower() == "lq45":
        target, label = LQ45, "LQ45"
    elif arg and arg.lower() in SEKTOR_MAP:
        target, label = SEKTOR_MAP[arg.lower()], arg.upper()
    elif arg:
        # Coba sebagai kode saham yang tidak ada di watchlist
        m = await ctx.send(f"⏳ Analisis swing **{arg.upper()}**...")
        async with ctx.typing():
            r = await asyncio.to_thread(analyze_swing, arg.upper())
        await m.delete()
        if r is None:
            await ctx.send(f"⬜ **{arg.upper()}** — tidak memenuhi kriteria swing atau data tidak tersedia.\n"
                           f"💡 Gunakan: `!swing idx30` `!swing lq45` `!swing [sektor]` `!swing [KODE]`")
        else:
            await ctx.message.add_reaction("✅")
            await ctx.send(embed=swing_embed(r), view=SignalView(arg.upper()))
        return
    else:
        target, label = WATCHLIST_FLAT, f"Watchlist ({len(WATCHLIST_FLAT)} saham)"

    m = await ctx.send(f"⏳ Swing screening **{label}**... (~{len(target)*2}s)")
    results = []
    async with ctx.typing():
        for code in target:
            r = await asyncio.to_thread(analyze_swing, code)
            if r:
                results.append(r)
    await m.delete()
    await ctx.message.add_reaction("✅")
    await ctx.send(embed=swing_scan_embed(results, label))

@bot.command(name="breakout")
async def breakout_cmd(ctx, sektor: str = None):
    """
    !breakout           → scan seluruh watchlist
    !breakout [sektor]  → scan sektor tertentu
    !breakout [KODE]    → cek satu saham
    """
    # Cek apakah argumen adalah kode saham tunggal
    if sektor and sektor.upper() in WATCHLIST_FLAT:
        m = await ctx.send(f"⏳ Menganalisa breakout **{sektor.upper()}**...")
        async with ctx.typing():
            b = await asyncio.to_thread(detect_breakout, sektor.upper())
        await m.delete()
        if b is None:
            await ctx.send(f"⬜ **{sektor.upper()}** — tidak ada sinyal breakout saat ini")
        else:
            await ctx.message.add_reaction("✅")
            await ctx.send(embed=breakout_embed(b))
        return

    target = SEKTOR_MAP.get(sektor.lower(), WATCHLIST_FLAT) if sektor else WATCHLIST_FLAT
    label  = sektor.upper() if sektor and sektor.lower() in SEKTOR_MAP else f"Semua ({len(target)} saham)"
    m = await ctx.send(f"⏳ Scanning breakout **{label}**...")

    confirmed, near = [], []
    for code in target:
        b = await asyncio.to_thread(detect_breakout, code)
        if b is None: continue
        if b["status"] in ("breakout", "breakdown"):
            confirmed.append(b)
        else:
            near.append(b)

    await m.delete()
    now_str = datetime.now(WIB).strftime("%d %b %Y %H:%M WIB")

    if not confirmed and not near:
        await ctx.send(f"⬜ Tidak ada sinyal breakout/near-breakout di **{label}** saat ini.")
        return

    # Kirim ringkasan
    e = discord.Embed(
        title=f"🔍 Breakout Scan — {label}",
        description=f"{now_str} | {len(confirmed)} breakout | {len(near)} mendekati level",
        color=0x4f98a3, timestamp=datetime.now())

    if confirmed:
        lines = []
        for b in confirmed:
            vol_icon = "✅" if b["vol_ok"] else "⚠️"
            lines.append(
                f"{b['type'].split()[0]} `{b['code']}` Rp {b['price']:,.0f} | "
                f"Level: {b['level']:,.0f} | Vol {vol_icon} {b['vol_ratio']}x")
        e.add_field(name=f"🔥 Breakout Terkonfirmasi ({len(confirmed)})",
            value="\n".join(lines), inline=False)

    if near:
        lines = []
        for b in near[:8]:
            pct = b.get("pct_to_level", 0)
            lines.append(
                f"{b['type'].split()[0]} `{b['code']}` Rp {b['price']:,.0f} → "
                f"Level {b['level']:,.0f} ({pct:.1f}% lagi)")
        e.add_field(name=f"👀 Mendekati Level ({len(near)})",
            value="\n".join(lines), inline=False)

    e.add_field(name="",
        value="Gunakan `!breakout [KODE]` untuk detail lengkap per saham", inline=False)
    e.set_footer(text="SignalBot IDX v2.0.6 • ⚠️ Bukan rekomendasi investasi")
    await ctx.message.add_reaction("✅")
    await ctx.send(embed=e)

    # Kirim embed detail untuk setiap breakout terkonfirmasi
    for b in confirmed[:5]:
        await ctx.send(embed=breakout_embed(b))

@bot.command(name="fullchart")
async def fullchart_cmd(ctx, code: str = "BBCA", period: str = "6mo"):
    """
    !fullchart [KODE]          → Chart teknikal + pattern dalam 1 gambar
    !fullchart [KODE] [period] → Period: 3mo, 6mo (default), 1y, ytd, 3y, 5y
    """
    valid_periods = ["3mo", "6mo", "1y", "ytd", "3y", "5y"]
    if period not in valid_periods:
        await ctx.send(f"⚠️ Period valid: `{'` `'.join(valid_periods)}`"); return

    await ctx.message.add_reaction("⏳")
    async with ctx.typing():
        try:
            buf, patterns, levels = await asyncio.to_thread(generate_full_chart, code.upper(), period)
        except Exception as _fe:
            import traceback; traceback.print_exc()
            buf = None
    await ctx.message.remove_reaction("⏳", bot.user)

    if buf is None:
        await ctx.send(
            f"❌ Data **{code.upper()}** tidak tersedia atau tidak cukup.\n"
            f"Kemungkinan: data yfinance kosong, saham baru IPO (<60 hari), "
            f"atau error internal (cek log bot).")
        await ctx.message.add_reaction("❌"); return

    now_str = datetime.now(WIB).strftime("%d %b %Y %H:%M WIB")
    period_label = {"3mo": "3 Bulan", "6mo": "6 Bulan", "1y": "1 Tahun"}.get(period, period)

    color = 0x4f98a3
    if patterns:
        bullish = [p for p in patterns if p["type"] == "bullish"]
        bearish = [p for p in patterns if p["type"] == "bearish"]
        if len(bullish) > len(bearish):
            color = 0x00e676
        elif len(bearish) > len(bullish):
            color = 0xff1744

    e = discord.Embed(
        title=f"📊 Full Chart — {code.upper()} ({period_label})",
        color=color, timestamp=datetime.now())

    # Trading levels
    st_icon = "🟢" if levels["st_bull"] else "🔴"
    bias = levels["bias"]
    bias_icon = "🟢 BUY" if bias == "BUY" else "🔴 SELL" if bias == "SELL" else "🟡 WAIT"
    e.add_field(name=f"🎯 {bias_icon}", value=(
        f"• Harga: **Rp {levels['price']:,.0f}**\n"
        f"• Entry: **Rp {levels['entry']:,.0f}** ({levels['entry_note']})\n"
        f"• TP1: **Rp {levels['tp1']:,.0f}**\n"
        f"• TP2: **Rp {levels['tp2']:,.0f}**\n"
        f"• SL: **Rp {levels['sl']:,.0f}**\n"
        f"• R:R = **1:{levels['rr']}**"
    ), inline=True)

    adx_v = levels["adx"]
    adx_icon = "💪" if adx_v > 25 else "😴"
    adx_trend = "Trending Kuat" if adx_v > 40 else "Trending" if adx_v > 25 else "Sideways"
    e.add_field(name="📊 Kondisi", value=(
        f"• RSI: **{levels['rsi']}**\n"
        f"• ATR: **{levels['atr']:,.0f}**\n"
        f"• Supertrend: {st_icon} **{'Bullish' if levels['st_bull'] else 'Bearish'}**\n"
        f"• ADX: {adx_icon} **{adx_v}** ({adx_trend})"
    ), inline=True)

    # Pattern info
    if patterns:
        pat_lines = []
        for p in patterns:
            status = ""
            if "confirmed" in p:
                status = " ✓" if p["confirmed"] else " (forming)"
            pat_lines.append(f"• **{p['pattern']}**{status}"
                           + (f" → Target Rp {p['target']:,.0f}" if p.get("target") else ""))
        e.add_field(name=f"📐 Pattern ({len(patterns)})", value="\n".join(pat_lines), inline=False)
    else:
        e.add_field(name="📐 Pattern", value="Tidak ada chart pattern terdeteksi", inline=False)

    e.set_footer(text=f"SignalBot IDX v2.0.6 • {now_str} • ⚠️ Bukan rekomendasi investasi")

    file = discord.File(buf, filename=f"{code.upper()}_fullchart.png")
    await ctx.message.add_reaction("✅")
    await ctx.send(embed=e, file=file)

@bot.command(name="pattern")
async def pattern_cmd(ctx, code: str = "BBCA", period: str = "6mo"):
    """
    !pattern [KODE]          → Deteksi chart pattern lengkap
    !pattern [KODE] [period] → Pilih period: 3mo, 6mo (default), 1y
    """
    valid_periods = ["3mo", "6mo", "1y"]
    if period not in valid_periods:
        await ctx.send(f"⚠️ Period valid: `{'` `'.join(valid_periods)}`"); return

    await ctx.message.add_reaction("⏳")
    async with ctx.typing():
        buf, patterns = await asyncio.to_thread(generate_pattern_chart, code.upper(), period)
    await ctx.message.remove_reaction("⏳", bot.user)

    if buf is None:
        await ctx.send(f"❌ Data **{code.upper()}** tidak tersedia atau tidak cukup")
        await ctx.message.add_reaction("❌"); return

    now_str = datetime.now(WIB).strftime("%d %b %Y %H:%M WIB")
    period_label = {"3mo":"3 Bulan","6mo":"6 Bulan","1y":"1 Tahun"}.get(period, period)

    # Embed info pattern
    if patterns:
        desc_lines = []
        for p in patterns:
            pn = p["pattern"]
            if "Double" in pn:
                status = "**CONFIRMED** ✓" if p["confirmed"] else "Forming..."
                desc_lines.append(
                    f"{p['emoji']} **{pn}** — {status}\n"
                    f"  Level: Rp {p['p1_val']:,.0f} & Rp {p['p2_val']:,.0f}\n"
                    f"  Neckline: Rp {p['neckline']:,.0f}"
                    + (f" | Target: Rp {p['target']:,.0f}" if p.get('target') else "")
                )
            elif "Head" in pn:
                status = "**CONFIRMED** ✓" if p["confirmed"] else "Forming..."
                desc_lines.append(
                    f"{p['emoji']} **{pn}** — {status}\n"
                    f"  Left: Rp {p['left_val']:,.0f} | Head: Rp {p['head_val']:,.0f} | Right: Rp {p['right_val']:,.0f}\n"
                    f"  Neckline: Rp {p['neckline']:,.0f}"
                    + (f" | Target: Rp {p['target']:,.0f}" if p.get('target') else "")
                )
            elif "Cup" in pn:
                status = "**CONFIRMED** ✓" if p["confirmed"] else "Forming..."
                desc_lines.append(
                    f"{p['emoji']} **{pn}** — {status}\n"
                    f"  Rim: Rp {p['rim']:,.0f} | Bottom: Rp {p['bottom_val']:,.0f} (depth {p['depth_pct']}%)"
                    + (f"\n  Target: Rp {p['target']:,.0f}" if p.get('target') else "")
                )
            elif "Rectangle" in pn:
                status = "**BREAKOUT** ✓" if p["confirmed"] else f"Range {p['range_pct']}%"
                desc_lines.append(
                    f"{p['emoji']} **{pn}** — {status}\n"
                    f"  Resistance: Rp {p['resistance']:,.0f} | Support: Rp {p['support']:,.0f}"
                    + (f"\n  Target: Rp {p['target']:,.0f}" if p.get('target') else "")
                )
            elif "Flag" in pn or "Pennant" in pn:
                desc_lines.append(
                    f"{p['emoji']} **{pn}** ({p['type']})\n"
                    f"  Pole: {p['pole_pct']:+.1f}%"
                    + (f" | Target: Rp {p['target']:,.0f}" if p.get('target') else "")
                )
            elif "Triangle" in pn or "Wedge" in pn or "Channel" in pn:
                desc_lines.append(
                    f"{p['emoji']} **{pn}** ({p['type']})"
                    + (f"\n  Breakout: Rp {p['breakout_level']:,.0f}" if p.get('breakout_level') else "")
                    + (f" | Target: Rp {p['target']:,.0f}" if p.get('target') else "")
                )

        bullish = [p for p in patterns if p["type"] == "bullish"]
        bearish = [p for p in patterns if p["type"] == "bearish"]
        color = 0x00e676 if len(bullish) > len(bearish) else \
                0xff1744 if len(bearish) > len(bullish) else 0xffc107

        e = discord.Embed(
            title=f"📐 Chart Pattern — {code.upper()} ({period_label})",
            description="\n\n".join(desc_lines),
            color=color, timestamp=datetime.now())

        # Ringkasan bias
        bias = f"🟢 {len(bullish)} Bullish" if bullish else ""
        if bearish:
            bias += f"{'  |  ' if bias else ''}🔴 {len(bearish)} Bearish"
        netral = [p for p in patterns if p["type"] == "netral"]
        if netral:
            bias += f"{'  |  ' if bias else ''}🟡 {len(netral)} Netral"
        e.add_field(name=f"📊 {len(patterns)} Pattern Terdeteksi", value=bias, inline=False)

        e.add_field(name="💡 Panduan", value=(
            "• **Double Top/H&S** → Reversal bearish, konfirmasi saat tembus neckline\n"
            "• **Double Bottom/Inv H&S/Cup** → Reversal bullish, konfirmasi tembus neckline/rim\n"
            "• **Triangle/Wedge** → Breakout bisa ke atas atau bawah\n"
            "• **Flag/Pennant** → Continuation, lanjut arah pole\n"
            "• **Channel** → Trading bounce antara garis atas-bawah\n"
            "• **Rectangle** → Tunggu breakout dari range"
        ), inline=False)
    else:
        e = discord.Embed(
            title=f"📐 Chart Pattern — {code.upper()} ({period_label})",
            description="Tidak ada chart pattern yang terdeteksi saat ini.",
            color=0x546e7a, timestamp=datetime.now())
        e.add_field(name="💡 Tips", value=(
            "• Coba period lebih panjang: `!pattern BBCA 1y`\n"
            "• Pattern tidak selalu ada — itu normal\n"
            "• Gunakan `!signal` dan `!sr` untuk analisis lain"
        ), inline=False)

    e.set_footer(text=f"SignalBot IDX v2.0.6 • {now_str} • ⚠️ Bukan rekomendasi investasi")

    file = discord.File(buf, filename=f"{code.upper()}_pattern.png")
    await ctx.message.add_reaction("✅")
    await ctx.send(embed=e, file=file)

# ═══════════════════════════════════════════════════════════════════════════════
# VOLUME SPIKE SCANNER
# ═══════════════════════════════════════════════════════════════════════════════
def scan_volume_spike(code, threshold=2.0):
    """Deteksi volume spike — volume hari ini vs rata-rata 20 hari."""
    df = get_df(code, "3mo", "1d")
    if df is None or len(df) < 25:
        return None
    close = df["Close"].squeeze()
    vol = df["Volume"].squeeze()
    price = _safe_float(close.iloc[-1])
    prev = _safe_float(close.iloc[-2])
    chg = round((price - prev) / prev * 100, 2)
    vol_now = _safe_float(vol.iloc[-1])
    vol_avg = _safe_float(vol.iloc[-20:].mean())
    vol_ratio = round(vol_now / vol_avg, 2) if vol_avg > 0 else 0
    if vol_ratio < threshold:
        return None

    # Cek apakah akumulasi atau distribusi
    obv = calc_obv(df)
    obv_up = _safe_float(obv.iloc[-1]) > _safe_float(obv.iloc[-5])
    cmf_v = round(_safe_float(calc_cmf(df).iloc[-1]), 4)

    if price > prev and cmf_v > 0:
        signal = "🟢 AKUMULASI"
        desc = "Volume tinggi + harga naik + uang masuk"
    elif price < prev and cmf_v < 0:
        signal = "🔴 DISTRIBUSI"
        desc = "Volume tinggi + harga turun + uang keluar"
    elif price > prev:
        signal = "🟡 VOLUME SPIKE (naik)"
        desc = "Harga naik tapi CMF belum konfirmasi"
    else:
        signal = "🟡 VOLUME SPIKE (turun)"
        desc = "Harga turun, perlu pantau lanjutan"

    return {
        "code": code.upper(), "price": price, "chg": chg,
        "vol_now": vol_now, "vol_avg": vol_avg, "vol_ratio": vol_ratio,
        "signal": signal, "desc": desc,
        "obv_up": obv_up, "cmf": cmf_v,
    }


@bot.command(name="volume")
async def volume_cmd(ctx, arg: str = None):
    """
    !volume              → Scan volume spike seluruh watchlist (>2x avg)
    !volume [sektor]     → Scan per sektor
    !volume [KODE]       → Cek volume satu saham
    !volume idx30/lq45   → Scan IDX30/LQ45
    """
    # ── Single stock ─────────────────────────────────────────────────────
    if arg and arg.upper() in WATCHLIST_FLAT + IDX30 + LQ45:
        code = arg.upper()
        m = await ctx.send(f"⏳ Cek volume **{code}**...")
        async with ctx.typing():
            r = await asyncio.to_thread(scan_volume_spike, code, 1.0)
        await m.delete()
        if r is None:
            # Tetap tampilkan info volume meskipun tidak spike
            df = await asyncio.to_thread(get_df, code, "3mo", "1d")
            if df is None or len(df) < 25:
                await ctx.send(f"❌ Data **{code}** tidak tersedia"); return
            vol = df["Volume"].squeeze()
            vol_now = _safe_float(vol.iloc[-1])
            vol_avg = _safe_float(vol.iloc[-20:].mean())
            vol_ratio = round(vol_now / vol_avg, 2) if vol_avg > 0 else 0
            await ctx.send(
                f"📊 **{code}** — Volume: **{vol_now:,.0f}** | "
                f"Avg 20d: **{vol_avg:,.0f}** | Rasio: **{vol_ratio}x**\n"
                f"{'✅ Di atas rata-rata' if vol_ratio >= 1 else '⚠️ Di bawah rata-rata'} — "
                f"tidak ada spike signifikan")
            return
        now_str = datetime.now(WIB).strftime("%d %b %Y %H:%M WIB")
        e = discord.Embed(
            title=f"📊 Volume — {r['code']}",
            description=f"{r['signal']}\n{r['desc']}",
            color=0x00e676 if "AKUMULASI" in r["signal"] else
                  0xf44336 if "DISTRIBUSI" in r["signal"] else 0xffc107,
            timestamp=datetime.now())
        e.add_field(name="📦 Volume", value=(
            f"• Hari ini: **{r['vol_now']:,.0f}**\n"
            f"• Avg 20 hari: **{r['vol_avg']:,.0f}**\n"
            f"• Rasio: **{r['vol_ratio']}x** rata-rata 🔥"
        ), inline=True)
        e.add_field(name="💰 Money Flow", value=(
            f"• Harga: Rp {r['price']:,.0f} ({r['chg']:+.2f}%)\n"
            f"• OBV: **{'Naik ✅' if r['obv_up'] else 'Turun ❌'}**\n"
            f"• CMF: **{r['cmf']:+.4f}** {'✅' if r['cmf'] > 0 else '❌'}"
        ), inline=True)
        e.set_footer(text=f"SignalBot IDX v2.0.6 • {now_str}")
        await ctx.message.add_reaction("✅")
        await ctx.send(embed=e)
        return

    # ── Scan mode ────────────────────────────────────────────────────────
    if arg and arg.lower() == "idx30":
        target, label = IDX30, "IDX30"
    elif arg and arg.lower() == "lq45":
        target, label = LQ45, "LQ45"
    elif arg and arg.lower() in SEKTOR_MAP:
        target, label = SEKTOR_MAP[arg.lower()], arg.upper()
    else:
        target, label = WATCHLIST_FLAT, f"Watchlist ({len(WATCHLIST_FLAT)} saham)"

    m = await ctx.send(f"⏳ Scanning volume spike **{label}**...")
    results = []
    async with ctx.typing():
        for code in target:
            r = await asyncio.to_thread(scan_volume_spike, code, 2.0)
            if r:
                results.append(r)
    await m.delete()

    now_str = datetime.now(WIB).strftime("%d %b %Y %H:%M WIB")
    results.sort(key=lambda x: x["vol_ratio"], reverse=True)

    e = discord.Embed(
        title=f"📊 Volume Spike Scanner — {label}",
        description=f"{now_str} | **{len(results)}** saham volume >2x rata-rata",
        color=0x4f98a3, timestamp=datetime.now())

    if results:
        akum = [r for r in results if "AKUMULASI" in r["signal"]]
        dist = [r for r in results if "DISTRIBUSI" in r["signal"]]
        other = [r for r in results if "SPIKE" in r["signal"]]

        if akum:
            e.add_field(name=f"🟢 Akumulasi ({len(akum)})", value="\n".join([
                f"`{r['code']}` Rp {r['price']:,.0f} ({r['chg']:+.2f}%) | "
                f"Vol **{r['vol_ratio']}x** | CMF {r['cmf']:+.3f}"
                for r in akum[:8]
            ]), inline=False)
        if dist:
            e.add_field(name=f"🔴 Distribusi ({len(dist)})", value="\n".join([
                f"`{r['code']}` Rp {r['price']:,.0f} ({r['chg']:+.2f}%) | "
                f"Vol **{r['vol_ratio']}x** | CMF {r['cmf']:+.3f}"
                for r in dist[:8]
            ]), inline=False)
        if other:
            e.add_field(name=f"🟡 Volume Spike ({len(other)})", value="\n".join([
                f"`{r['code']}` Rp {r['price']:,.0f} ({r['chg']:+.2f}%) | "
                f"Vol **{r['vol_ratio']}x**"
                for r in other[:8]
            ]), inline=False)
    else:
        e.add_field(name="", value="Tidak ada saham dengan volume spike >2x saat ini.", inline=False)

    e.add_field(name="💡 Tips", value=(
        "• **Akumulasi** = volume tinggi + harga naik + uang masuk → potensi lanjut naik\n"
        "• **Distribusi** = volume tinggi + harga turun + uang keluar → waspada\n"
        "• Gunakan `!volume [KODE]` untuk detail per saham"
    ), inline=False)
    e.set_footer(text=f"⚠️ Bukan rekomendasi investasi • {random.choice(TIPS)}")
    await ctx.message.add_reaction("✅")
    await ctx.send(embed=e)


# ═══════════════════════════════════════════════════════════════════════════════
# DIVIDEND INFO
# ═══════════════════════════════════════════════════════════════════════════════
def get_dividend_info(code):
    """Ambil info dividen dari yfinance."""
    sym = f"{code.upper()}.JK"
    try:
        ticker = yf.Ticker(sym)
        info = ticker.info
        if not info:
            return None

        def safe(key):
            v = info.get(key)
            return None if v in (None, "N/A", float("inf"), float("-inf"), 0.0) else v

        price = safe("currentPrice") or safe("regularMarketPrice") or safe("previousClose")
        if price is None:
            return None

        div_yield = safe("dividendYield")
        div_rate = safe("dividendRate")
        payout_ratio = safe("payoutRatio")
        ex_date = safe("exDividendDate")
        eps = safe("trailingEps")

        # Ambil history dividen
        divs = ticker.dividends
        recent_divs = []
        if divs is not None and len(divs) > 0:
            for date, amount in divs.tail(5).items():
                recent_divs.append({
                    "date": str(date)[:10],
                    "amount": float(amount),
                })

        # Hitung total dividen 1 tahun terakhir
        annual_div = 0
        if divs is not None and len(divs) > 0:
            one_year_ago = pd.Timestamp.now() - pd.DateOffset(years=1)
            recent = divs[divs.index >= one_year_ago]
            annual_div = float(recent.sum()) if len(recent) > 0 else 0

        # Hitung yield manual jika yfinance tidak kasih
        calc_yield = round(annual_div / price * 100, 2) if annual_div > 0 and price > 0 else None

        return {
            "code": code.upper(),
            "name": info.get("shortName", code.upper()),
            "price": price,
            "div_yield": div_yield,
            "div_rate": div_rate,
            "payout_ratio": payout_ratio,
            "ex_date": ex_date,
            "eps": eps,
            "annual_div": annual_div,
            "calc_yield": calc_yield,
            "recent_divs": recent_divs,
        }
    except Exception as e:
        print(f"[DIV] {code}: {e}")
        return None


@bot.command(name="dividend")
async def dividend_cmd(ctx, code: str = "BBCA"):
    """
    !dividend [KODE]  → Info dividen: yield, payout ratio, history
    """
    m = await ctx.send(f"⏳ Mengambil data dividen **{code.upper()}**...")
    async with ctx.typing():
        r = await asyncio.to_thread(get_dividend_info, code.upper())
    await m.delete()

    if r is None:
        await ctx.send(f"❌ Data dividen **{code.upper()}** tidak tersedia"); return

    now_str = datetime.now(WIB).strftime("%d %b %Y %H:%M WIB")
    has_div = r["annual_div"] > 0 or r["div_yield"]

    if has_div:
        # Yield
        yld = r["div_yield"]
        yld_str = f"{yld*100:.2f}%" if yld else (f"{r['calc_yield']}%" if r["calc_yield"] else "N/A")
        # Rating yield
        yld_val = (yld * 100 if yld else r["calc_yield"]) or 0
        if yld_val >= 5:
            rating = "⭐⭐⭐ Sangat Menarik"
            color = 0x00e676
        elif yld_val >= 3:
            rating = "⭐⭐ Menarik"
            color = 0x66bb6a
        elif yld_val >= 1:
            rating = "⭐ Cukup"
            color = 0xffc107
        else:
            rating = "Rendah"
            color = 0x546e7a

        e = discord.Embed(
            title=f"💰 Dividen — {r['code']} ({r['name']})",
            description=f"Harga: **Rp {r['price']:,.0f}** | {rating}",
            color=color, timestamp=datetime.now())

        e.add_field(name="📊 Ringkasan", value=(
            f"• Dividend Yield: **{yld_str}**\n"
            f"• Dividen per Tahun: **Rp {r['annual_div']:,.0f}** /saham\n"
            f"• Payout Ratio: **{r['payout_ratio']*100:.1f}%**\n" if r["payout_ratio"] else
            f"• Dividend Yield: **{yld_str}**\n"
            f"• Dividen per Tahun: **Rp {r['annual_div']:,.0f}** /saham\n"
            f"• Payout Ratio: **N/A**\n"
        ) + (f"• EPS: **Rp {r['eps']:,.0f}**" if r["eps"] else ""), inline=False)

        # History dividen
        if r["recent_divs"]:
            div_lines = [f"`{d['date']}` — Rp {d['amount']:,.0f}" for d in r["recent_divs"]]
            e.add_field(name="📅 History Dividen (5 Terakhir)",
                        value="\n".join(div_lines), inline=False)

        # Simulasi income
        lots = [10, 50, 100]
        if r["annual_div"] > 0:
            sim_lines = [f"• {lot} lot ({lot*100:,} lembar) → **Rp {lot*100*r['annual_div']:,.0f}** /tahun"
                         for lot in lots]
            e.add_field(name="💵 Simulasi Passive Income",
                        value="\n".join(sim_lines), inline=False)

        e.add_field(name="💡 Panduan", value=(
            "• Yield >5% = sangat menarik untuk income investor\n"
            "• Payout Ratio >80% = dividen mungkin tidak sustainable\n"
            "• Cek konsistensi: dividen stabil/naik tiap tahun = lebih baik"
        ), inline=False)
    else:
        color = 0x546e7a
        e = discord.Embed(
            title=f"💰 Dividen — {r['code']} ({r['name']})",
            description=f"Harga: **Rp {r['price']:,.0f}**\n⚠️ Saham ini **belum/tidak membagikan dividen** dalam 1 tahun terakhir.",
            color=color, timestamp=datetime.now())
        e.add_field(name="💡 Info", value=(
            "• Tidak semua saham membagikan dividen\n"
            "• Saham growth biasanya reinvest profit → tidak bagi dividen\n"
            "• Cek fundamental: `!fa " + r['code'] + "`"
        ), inline=False)

    e.set_footer(text=f"SignalBot IDX v2.0.6 • {now_str} • ⚠️ Bukan rekomendasi investasi")
    await ctx.message.add_reaction("✅")
    await ctx.send(embed=e)


# ═══════════════════════════════════════════════════════════════════════════════
# SIGNAL REPLAY — Validasi Akurasi Signal Historis
# ═══════════════════════════════════════════════════════════════════════════════
@bot.command(name="replay")
async def replay_cmd(ctx, code: str = "BBCA", period: str = "3mo"):
    """
    !replay [KODE]          → Replay signal 3 bulan (default)
    !replay [KODE] [period] → Period: 1mo, 3mo, 6mo
    Cek signal BUY/SELL yang dihasilkan, lalu bandingkan dengan harga N hari kemudian.
    """
    valid = ["1mo", "3mo", "6mo"]
    if period not in valid:
        await ctx.send(f"⚠️ Period valid: `{'` `'.join(valid)}`"); return

    m = await ctx.send(f"⏳ Replaying signal **{code.upper()}** ({period})...")
    async with ctx.typing():
        def _run_replay():
            df = get_df(code, period, "1d")
            if df is None or len(df) < 60:
                return None
            close = df["Close"].squeeze()

            # Hitung indikator pada seluruh data
            rsi_s = calc_rsi(close)
            _, _, mh_s = calc_macd(close)
            ema20_s = close.ewm(span=20, adjust=False).mean()
            ema50_s = close.ewm(span=50, adjust=False).mean()
            ema200_s = close.ewm(span=200, adjust=False).mean()
            atr_s = calc_atr(df)
            st_s, _, _ = calc_supertrend(df)
            obv_s = calc_obv(df)
            obv_ema_s = obv_s.ewm(span=20, adjust=False).mean()

            signals = []
            for i in range(50, len(df) - 5):
                rsi_v = _safe_float(rsi_s.iloc[i])
                mh_v = _safe_float(mh_s.iloc[i])
                ema20 = _safe_float(ema20_s.iloc[i])
                ema200 = _safe_float(ema200_s.iloc[i])
                atr_v = _safe_float(atr_s.iloc[i])
                st_b = int(st_s.iloc[i]) == 1
                obv_up = _safe_float(obv_s.iloc[i]) > _safe_float(obv_ema_s.iloc[i])
                p = _safe_float(close.iloc[i])

                if any(v != v for v in [rsi_v, mh_v, ema20, ema200, atr_v]):
                    continue
                if atr_v <= 0:
                    continue

                # Deteksi BUY signal
                buy_cond = (rsi_v < 50 and mh_v > 0 and p > ema20 and
                            p > ema200 and st_b)
                # Deteksi SELL signal
                sell_cond = (rsi_v > 55 and mh_v < 0 and p < ema20 and
                             p < ema200 and not st_b)

                if not buy_cond and not sell_cond:
                    continue

                sig_type = "BUY" if buy_cond else "SELL"
                sl = p - 1.5 * atr_v if sig_type == "BUY" else p + 1.5 * atr_v
                tp = p + 2.0 * atr_v if sig_type == "BUY" else p - 2.0 * atr_v

                # Cek hasil 5 hari ke depan
                future = close.iloc[i+1:i+6]
                if len(future) == 0:
                    continue

                if sig_type == "BUY":
                    hit_tp = any(_safe_float(v) >= tp for v in future)
                    hit_sl = any(_safe_float(v) <= sl for v in future)
                else:
                    hit_tp = any(float(v) <= tp for v in future)
                    hit_sl = any(float(v) >= sl for v in future)

                last = _safe_float(future.iloc[-1])

                if hit_tp and not hit_sl:
                    outcome = "✅ WIN"
                    pnl = abs(tp - p) / p * 100
                elif hit_sl:
                    outcome = "❌ LOSS"
                    pnl = -abs(sl - p) / p * 100
                else:
                    chg = (last - p) / p * 100 if sig_type == "BUY" else (p - last) / p * 100
                    outcome = "✅ WIN" if chg > 0 else "❌ LOSS"
                    pnl = chg

                signals.append({
                    "date": str(df.index[i])[:10],
                    "type": sig_type,
                    "price": round(p, 0),
                    "sl": round(sl, 0), "tp": round(tp, 0),
                    "last_5d": round(last, 0),
                    "outcome": outcome,
                    "pnl": round(pnl, 2),
                    "obv_up": obv_up,
                })

            return signals

        signals = await asyncio.to_thread(_run_replay)
    await m.delete()

    if not signals:
        await ctx.send(f"⬜ Tidak ada signal BUY/SELL yang terdeteksi untuk **{code.upper()}** dalam {period}")
        return

    now_str = datetime.now(WIB).strftime("%d %b %Y %H:%M WIB")

    buys = [s for s in signals if s["type"] == "BUY"]
    sells = [s for s in signals if s["type"] == "SELL"]
    wins = [s for s in signals if "WIN" in s["outcome"]]
    losses = [s for s in signals if "LOSS" in s["outcome"]]
    total = len(signals)
    wr = round(len(wins) / total * 100, 1) if total > 0 else 0
    avg_win = round(sum(s["pnl"] for s in wins) / len(wins), 2) if wins else 0
    avg_loss = round(sum(s["pnl"] for s in losses) / len(losses), 2) if losses else 0
    expectancy = round((wr/100 * avg_win) + ((1-wr/100) * avg_loss), 2)
    pf = round(abs(avg_win * len(wins)) / abs(avg_loss * len(losses)), 2) \
         if losses and avg_loss != 0 else 999

    color = 0x00c853 if wr >= 55 else 0xffc107 if wr >= 45 else 0xf44336
    period_label = {"1mo":"1 Bulan","3mo":"3 Bulan","6mo":"6 Bulan"}.get(period, period)

    e = discord.Embed(
        title=f"🔁 Signal Replay — {code.upper()} ({period_label})",
        description=f"Validasi **{total}** signal historis (5 hari ke depan setiap signal)",
        color=color, timestamp=datetime.now())

    e.add_field(name="📊 Akurasi", value=(
        f"• Total Signal: **{total}** (BUY: {len(buys)} | SELL: {len(sells)})\n"
        f"• Win: **{len(wins)}** | Loss: **{len(losses)}**\n"
        f"• Win Rate: **{wr}%** {'✅' if wr >= 55 else '⚠️' if wr >= 45 else '❌'}\n"
        f"• Profit Factor: **{pf}x** {'✅' if pf >= 1.5 else '⚠️'}"
    ), inline=True)

    e.add_field(name="💰 Return", value=(
        f"• Avg Win: **+{avg_win:.2f}%**\n"
        f"• Avg Loss: **{avg_loss:.2f}%**\n"
        f"• Expectancy: **{expectancy:+.2f}%** {'✅' if expectancy > 0 else '❌'}\n"
        f"• R:R Aktual: **1:{abs(avg_win/avg_loss):.2f}**" if avg_loss != 0 else
        f"• Avg Win: **+{avg_win:.2f}%**\n"
        f"• Avg Loss: **{avg_loss:.2f}%**\n"
        f"• Expectancy: **{expectancy:+.2f}%** ✅\n"
        f"• Semua WIN!"
    ), inline=True)

    # Terakhir 8 signal
    recent = signals[-8:]
    lines = []
    for s in recent:
        emoji = "🟢" if s["type"] == "BUY" else "🔴"
        lines.append(
            f"`{s['date']}` {emoji} {s['type']} Rp {s['price']:,.0f} → "
            f"5d: Rp {s['last_5d']:,.0f} | {s['outcome']} ({s['pnl']:+.2f}%)"
        )
    e.add_field(name=f"🕐 {len(recent)} Signal Terakhir",
                value="\n".join(lines), inline=False)

    # Verdict
    if wr >= 60 and expectancy > 0:
        verdict = "🟢 **Signal cukup akurat** untuk saham ini. Bisa dijadikan referensi."
    elif wr >= 45 and expectancy > 0:
        verdict = "🟡 **Signal cukup baik** tapi perlu konfirmasi indikator lain."
    elif wr >= 45:
        verdict = "🟡 **Win rate OK** tapi expectancy negatif — perlu perbaiki R:R."
    else:
        verdict = "🔴 **Signal kurang akurat** untuk saham ini. Gunakan analisis tambahan."
    e.add_field(name="📋 Kesimpulan", value=verdict, inline=False)

    e.add_field(name="⚠️ Disclaimer", value=(
        "Replay menggunakan kondisi sinyal yang disederhanakan. "
        "Past performance ≠ future results."
    ), inline=False)
    e.set_footer(text=f"SignalBot IDX v2.0.6 • {now_str}")
    await ctx.message.add_reaction("✅")
    await ctx.send(embed=e)


# ═══════════════════════════════════════════════════════════════════════════════
# STRATEGY LAB COMMAND
# ═══════════════════════════════════════════════════════════════════════════════

@bot.command(name="lab")
async def lab_cmd(ctx, code: str = "BBCA", period: str = "1y"):
    """
    !lab [KODE] [period]
    Strategy Lab — backtest & bandingkan 11 strategi TA berbeda.
    Pilih strategi via dropdown, atau test semua sekaligus.
    Period: 3mo, 6mo, 1y (default), 2y, 3y
    """
    if period not in ["3mo", "6mo", "1y", "2y", "3y"]:
        await ctx.send("⚠️ Period valid: `3mo` `6mo` `1y` `2y` `3y`"); return

    code = code.upper()
    now_str = datetime.now(WIB).strftime("%d %b %Y %H:%M WIB")
    e = discord.Embed(
        title=f"🔬 Strategy Lab — {code} ({period})",
        description=(
            "Pilih strategi dari dropdown untuk backtest, "
            "atau klik **Test Semua** untuk membandingkan 11 strategi sekaligus.\n\n"
            "Setelah test ≥2 strategi, klik **Bandingkan Semua** untuk ranking & overlay chart."),
        color=0x7c4dff, timestamp=datetime.now())

    strat_list = "\n".join([
        f"{s['emoji']} **{s['name']}** — {s['desc']}"
        for s in LAB_STRATEGIES.values()])
    e.add_field(name="📋 Strategi Tersedia", value=_trunc(strat_list), inline=False)
    e.add_field(name="⚙️ Parameter", value=(
        f"SL: **1.5x ATR** | TP: **2.0–2.5x ATR**\n"
        f"Max Hold: **{dict(zip(['3mo','6mo','1y','2y','3y'],[10,15,22,30,44])).get(period,22)} hari**\n"
        f"Warmup: **200 bar**"), inline=True)
    e.add_field(name="📊 Metrik", value=(
        "Win Rate, Profit Factor, Expected Value\n"
        "Max Drawdown, R:R Ratio, Streak\n"
        "Equity Curve + Per-Trade Chart"), inline=True)
    e.set_footer(text=f"SignalBot IDX v2.0.6 • Strategy Lab • {now_str}")

    await ctx.message.add_reaction("🔬")
    await ctx.send(embed=e, view=LabView(code, period))


@bot.command(name="labmatrix")
async def labmatrix_cmd(ctx, strategy: str = "live_signal", period: str = "1y"):
    """
    !labmatrix [strategy] [period]
    Test 1 strategi di banyak saham sekaligus untuk lihat konsistensi.
    """
    if strategy not in LAB_STRATEGIES:
        await ctx.send(f"❌ Strategy `{strategy}` tidak ditemukan. "
                       f"Pilihan: {', '.join(LAB_STRATEGIES.keys())}")
        return
    if period not in ["3mo", "6mo", "1y", "2y", "3y"]:
        await ctx.send("⚠️ Period valid: `3mo` `6mo` `1y` `2y` `3y`")
        return

    stocks = DEFAULT_LABMATRIX_STOCKS
    msg = await ctx.send(f"⏳ Running **{LAB_STRATEGIES[strategy]['name']}** di "
                         f"{len(stocks)} saham ({period})...")

    matrix_results = []
    for code in stocks:
        try:
            _, _, st = await asyncio.to_thread(_run_lab_backtest, code, period, strategy)
            if st is None:
                matrix_results.append({"code": code, "status": "no_data",
                    "wr": None, "return": None, "dd": None,
                    "trades": 0, "calmar": None, "rating": "N/A",
                    "sample_quality": "-", "survivability": "-"})
            else:
                matrix_results.append({"code": code, "status": "ok",
                    "wr": st["wr"], "return": st["total_return"], "dd": st["max_dd"],
                    "trades": st["total"], "calmar": st.get("calmar", 0),
                    "rating": st["rating"],
                    "sample_quality": st.get("sample_quality", "?"),
                    "survivability": st.get("survivability", "?")})
        except Exception:
            matrix_results.append({"code": code, "status": "error",
                "wr": None, "return": None, "dd": None,
                "trades": 0, "calmar": None, "rating": "ERR",
                "sample_quality": "-", "survivability": "-"})
        await asyncio.sleep(0.5)

    valid = [r for r in matrix_results if r["status"] == "ok" and r["return"] is not None]

    if not valid:
        await msg.edit(content=f"❌ Tidak ada hasil valid untuk **{strategy}** ({period})")
        return

    avg_return = round(sum(r["return"] for r in valid) / len(valid), 2)
    avg_wr     = round(sum(r["wr"] for r in valid) / len(valid), 1)
    avg_dd     = round(sum(r["dd"] for r in valid) / len(valid), 2)
    avg_calmar = round(sum(r["calmar"] for r in valid) / len(valid), 2)

    profitable = sum(1 for r in valid if r["return"] > 0)
    consistency_pct = round(profitable / len(valid) * 100, 0)

    if len(valid) >= 2:
        return_stdev = round(statistics.stdev([r["return"] for r in valid]), 2)
    else:
        return_stdev = 0

    strat_name = LAB_STRATEGIES[strategy]["name"]

    e = discord.Embed(
        title=f"📊 LabMatrix — {strat_name}",
        description=(f"Period: **{period}** | Saham: **{len(stocks)}** | "
                     f"Valid: **{len(valid)}**\n"
                     f"Incl. biaya IDX ~0.55%/trade | Next-bar entry"),
        color=0x00c853 if avg_return > 0 and consistency_pct >= 60 else
              0xffc107 if avg_return > 0 else 0xf44336,
        timestamp=datetime.now())

    # Monospace table
    tbl = ["```"]
    tbl.append(f"{'Kode':<6} {'Ret%':>7} {'WR%':>6} {'DD%':>7} {'Cal':>5} {'N':>4} {'Rate':>4}")
    tbl.append("─" * 44)
    for r in sorted(matrix_results, key=lambda x: (x["return"] or -999), reverse=True):
        if r["status"] == "ok":
            tbl.append(f"{r['code']:<6} {r['return']:>+7.1f} {r['wr']:>5.1f} "
                       f"{r['dd']:>+7.1f} {r['calmar']:>5.2f} {r['trades']:>4} "
                       f"{r['rating']:>4}")
        else:
            tbl.append(f"{r['code']:<6} {'--':>7} {'--':>6} {'--':>7} {'--':>5} {'--':>4} {'--':>4}")
    tbl.append("```")
    e.add_field(name="📋 Per-Stock Results", value="\n".join(tbl), inline=False)

    e.add_field(name="📈 Avg Return", value=f"**{avg_return:+.2f}%**", inline=True)
    e.add_field(name="🎯 Avg WR", value=f"**{avg_wr:.1f}%**", inline=True)
    e.add_field(name="📉 Avg DD", value=f"**{avg_dd:+.2f}%**", inline=True)
    e.add_field(name="⚖️ Avg Calmar", value=f"**{avg_calmar:.2f}**", inline=True)
    e.add_field(name="✅ Profitable", value=f"**{profitable}/{len(valid)}** ({consistency_pct:.0f}%)", inline=True)
    e.add_field(name="📊 Return σ", value=f"**{return_stdev:.1f}%**", inline=True)

    # Verdict
    vlines = []
    if consistency_pct >= 70:
        vlines.append("✅ **Consistent**: profitable di mayoritas saham")
    elif consistency_pct >= 50:
        vlines.append("⚠️ **Mixed**: profit di sebagian saham, perhatikan risk")
    else:
        vlines.append("❌ **Inconsistent**: hanya profit di minoritas saham — strategi tidak generalize")

    if return_stdev > abs(avg_return) * 2 and avg_return != 0:
        vlines.append("⚠️ Volatilitas hasil tinggi — strategi tidak stabil antar saham")
    if avg_calmar < 1:
        vlines.append("❌ Avg Calmar < 1: return tidak sebanding dengan drawdown")
    elif avg_calmar < 1.5:
        vlines.append("⚠️ Avg Calmar < 1.5: marginal risk-adjusted return")

    avg_trades = round(sum(r["trades"] for r in valid) / len(valid), 0)
    if avg_trades < 20:
        vlines.append(f"⚠️ Avg trades {avg_trades:.0f}: sample borderline untuk validasi")

    e.add_field(name="🎓 Verdict", value="\n".join(vlines) if vlines else "—", inline=False)
    e.set_footer(text=f"SignalBot IDX v2.0.6 • !labmatrix {strategy} {period}")

    await msg.edit(content=None, embed=e)


@bot.command(name="ping")
async def ping_cmd(ctx):
    await ctx.send(f"🏓 Pong! Latensi: **{round(bot.latency*1000)}ms**")

# ─── Auto Signal Loop ─────────────────────────────────────────────────────────
@tasks.loop(minutes=5)
async def auto_signal_loop():
    if SIGNAL_CHANNEL==0: return
    now=datetime.now(WIB)
    if now.weekday()>=5: return
    h,m=now.hour,now.minute
    if not ((h==9 and 15<=m<20) or (h==15 and 45<=m<50)): return
    channel=bot.get_channel(SIGNAL_CHANNEL)
    if not channel: return
    label="🌅 **SIGNAL PAGI**" if h==9 else "🌆 **SIGNAL SORE**"
    await channel.send(f"{label} — Scanning {len(WATCHLIST_FLAT)} saham (v2.0.6 Full TA)...")
    top=[]
    for code in WATCHLIST_FLAT:
        r=await asyncio.to_thread(generate_signal, code)
        if r and "BUY" in r["signal"]: top.append(r)
    top.sort(key=lambda x:x["score"],reverse=True)
    for r in top[:5]:
        await channel.send(embed=signal_embed(r), view=SignalView(r["code"]))
        await log_signal_to_journal(r, bot)
        if r.get("swing_setup"):
            try: setup_memory_save(r)
            except Exception: pass
        await asyncio.sleep(1)
    if not top: await channel.send("🟡 Tidak ada sinyal BUY kuat saat ini.")

# ─── Market Brief Loop ────────────────────────────────────────────────────────
@tasks.loop(minutes=1)
async def market_brief_loop():
    if BRIEF_CHANNEL==0: return
    now=datetime.now(WIB)
    if now.weekday()>=5: return
    h,m=now.hour,now.minute
    channel=bot.get_channel(BRIEF_CHANNEL)
    if not channel: return
    if h==8 and m==30 and now.weekday()==0:   # Senin 08:30 — Weekly Fundamental Brief
        e=await build_weekly_brief()
        await channel.send(embed=e)
    elif h==8 and m==45:
        e=await build_morning_brief()
        await channel.send(embed=e)
    elif h==12 and m==15:
        e=await build_midday_brief()
        await channel.send(embed=e)
    elif h==16 and m==15:
        e=await build_closing_brief()
        await channel.send(embed=e)

# ─── Edu Loop ─────────────────────────────────────────────────────────────────
@tasks.loop(minutes=1)
async def edu_loop():
    if EDU_CHANNEL == 0: return
    now = datetime.now(WIB)
    if now.weekday() >= 5: return          # skip Sabtu-Minggu
    h, m = now.hour, now.minute
    channel = bot.get_channel(EDU_CHANNEL)
    if not channel: return

    if h == 7 and m == 30:                 # 07:30 — Tip Pagi harian
        e = daily_tip_embed(now.weekday())
        await channel.send(embed=e)

    elif h == 8 and m == 0 and now.weekday() == 0:  # Senin 08:00 — Weekly Lesson
        e = await build_weekly_lesson()
        await channel.send(embed=e)


# ─── Swing Alert Loop ─────────────────────────────────────────────────────────
@tasks.loop(minutes=15)
async def breakout_alert_loop():
    """
    Scan swing setup setiap 15 menit jam bursa.
    Menggunakan generate_signal() — logika identik dengan !signal.
    Alert hanya dikirim jika:
      - signal BUY / STRONG BUY
      - swing_setup quality >= 60
      - Belum pernah alert hari ini untuk saham yang sama
        (kecuali quality naik >= 15 poin dari alert sebelumnya)
    """
    ch_id = ALERT_CHANNEL if ALERT_CHANNEL else SIGNAL_CHANNEL
    if ch_id == 0: return
    now = datetime.now(WIB)
    if now.weekday() >= 5: return                          # skip Sabtu-Minggu
    if not (9 <= now.hour < 16): return                    # hanya jam bursa
    channel = bot.get_channel(ch_id)
    if not channel: return

    today = now.strftime("%Y-%m-%d")
    found = []

    for code in WATCHLIST_FLAT:
        r = await asyncio.to_thread(generate_signal, code)
        if r is None: continue

        # Filter 1: harus BUY atau STRONG BUY
        if "BUY" not in r.get("signal", ""): continue

        # Filter 2: swing setup harus ada dan quality >= 60
        sw = r.get("swing_setup")
        quality = sw.get("quality", 0) if sw else 0
        if quality < 60: continue

        # Deduplication — skip jika sudah alert hari ini dengan quality serupa
        prev = _SWING_ALERTED.get(code)
        if prev and prev["date"] == today:
            if quality < prev["quality"] + 15:   # re-alert hanya jika naik >= 15 poin
                continue

        _SWING_ALERTED[code] = {"date": today, "quality": quality, "signal": r["signal"]}
        _cache_save()  # persist agar tidak hilang saat restart
        # Simpan ke setup memory untuk re-entry alert nanti
        try:
            setup_memory_save(r)
        except Exception as e:
            print(f"[SETUP_MEMORY] save error {code}: {e}")
        found.append(r)

    if not found: return

    # Kirim header ringkas
    lines = []
    for r in found:
        sw   = r.get("swing_setup") or {}
        q    = sw.get("quality", 0)
        name = sw.get("setup_name", "—")
        q_bar = "🟢" if q >= 80 else "🟡"
        lines.append(
            f"{q_bar} **{r['code']}** — {name} (Q={q}) | "
            f"Rp {r['price']:,.0f} | {r['signal']}")

    summary = discord.Embed(
        title=f"🔔 Swing Alert — {len(found)} setup aktif",
        description="\n".join(lines),
        color=0x00e676,
        timestamp=datetime.now())
    summary.set_footer(text=f"SignalBot IDX v2.0.6 • {now.strftime('%H:%M WIB')} • ⚠️ Bukan rekomendasi investasi")
    await channel.send(embed=summary)

    # Kirim detail per saham (maks 5) — embed identik dengan !signal
    for r in found[:5]:
        await channel.send(embed=signal_embed(r), view=SignalView(r["code"]))
        await asyncio.sleep(1)

# ─── Setup Re-Entry Alert Loop ─────────────────────────────────────────────
@tasks.loop(minutes=30)
async def reentry_alert_loop():
    """
    Cek setiap 30 menit jam bursa: apakah ada saham yang harganya sudah
    kembali ke entry zone dari swing setup sebelumnya.
    Alert ke ALERT_CHANNEL sebagai "kesempatan kedua".
    """
    ch_id = ALERT_CHANNEL if ALERT_CHANNEL else SIGNAL_CHANNEL
    if ch_id == 0: return
    now = datetime.now(WIB)
    if now.weekday() >= 5: return
    if not (9 <= now.hour < 16): return
    channel = bot.get_channel(ch_id)
    if not channel: return

    # Expire setup lama
    try:
        setup_memory_expire_old()
    except Exception:
        pass

    # Cek re-entry
    try:
        hits = await asyncio.to_thread(setup_memory_check_reentry)
    except Exception as e:
        print(f"[RE-ENTRY] check error: {e}")
        return

    if not hits:
        return

    # Validasi: pastikan kondisi teknikal masih layak (RSI tidak oversold extreme, EMA200 masih OK)
    valid_hits = []
    for h in hits:
        try:
            r = await asyncio.to_thread(generate_signal, h["code"])
            if r is None:
                continue
            # Tolak jika signal sekarang STRONG SELL atau SKIP
            sig_now = r.get("signal", "")
            if "STRONG SELL" in sig_now or "SKIP" in sig_now:
                continue
            h["current_signal"] = sig_now
            h["current_rsi"] = r.get("rsi", 0)
            h["current_score"] = r.get("score", 50)
            valid_hits.append(h)
        except Exception:
            continue

    if not valid_hits:
        return

    # Kirim alert
    lines = []
    for h in valid_hits[:8]:
        days = h["days_ago"]
        lines.append(
            f"🔄 **{h['code']}** — Re-entry zona {h['setup_name']} (Q={h['quality']})\n"
            f"   Setup {days} hari lalu di Rp {h['price_at_detect']:,.0f} → "
            f"sekarang Rp {h['price']:,.0f}\n"
            f"   Entry zone: Rp {h['entry_zone_lo']:,.0f} – {h['entry_zone_hi']:,.0f} | "
            f"SL: Rp {h['sl']:,.0f} | TP1: Rp {h['tp1']:,.0f}\n"
            f"   Signal saat ini: {h['current_signal']} | RSI: {h['current_rsi']}"
        )

    e = discord.Embed(
        title=f"🔄 Re-Entry Alert — {len(valid_hits)} saham kembali ke entry zone",
        description="\n\n".join(lines),
        color=0x00b0ff,
        timestamp=datetime.now())
    e.set_footer(text="SignalBot IDX • Setup Memory • Bukan rekomendasi investasi")
    await channel.send(embed=e)

    # Tandai sudah di-alert
    for h in valid_hits:
        try:
            setup_memory_mark_alerted(h["id"])
        except Exception:
            pass

@reentry_alert_loop.before_loop
async def _reentry_before():
    await bot.wait_until_ready()

# ─── Journal Eval Loop ──────────────────────────────────────────────────────
@tasks.loop(minutes=1)
async def journal_eval_loop():
    now = datetime.now(WIB)
    if now.weekday() >= 5: return
    if not (now.hour == 16 and now.minute == 30): return
    print("[JOURNAL] Running daily evaluation...")
    await evaluate_pending_signals(bot)

@journal_eval_loop.before_loop
async def _journal_eval_before():
    await bot.wait_until_ready()

# ─── Commands: Signal Journal ────────────────────────────────────────────────
@bot.command(name="stats")
async def stats_cmd(ctx, period: str = "all"):
    """!stats [all|7d|30d|90d|regime] — Win rate & performance dari journal."""
    conn = sqlite3.connect(JOURNAL_DB_PATH)
    conn.row_factory = sqlite3.Row
    c = conn.cursor()

    where_clause = "WHERE outcome IS NOT NULL"
    if period == "7d":
        where_clause += " AND timestamp >= datetime('now', '-7 days')"
    elif period == "30d":
        where_clause += " AND timestamp >= datetime('now', '-30 days')"
    elif period == "90d":
        where_clause += " AND timestamp >= datetime('now', '-90 days')"

    c.execute(f"SELECT * FROM signals {where_clause}")
    rows = c.fetchall()

    if not rows:
        await ctx.send("📊 Belum ada data signal dengan outcome untuk periode ini.")
        conn.close()
        return

    total = len(rows)
    wins = sum(1 for r in rows if r["outcome"] and "tp" in r["outcome"])
    losses = sum(1 for r in rows if r["outcome"] == "sl_hit")
    expired = sum(1 for r in rows if r["outcome"] == "expired")

    win_rate = wins / total * 100 if total else 0
    avg_pnl = sum(r["pnl_pct"] or 0 for r in rows) / total if total else 0
    avg_win = (sum(r["pnl_pct"] or 0 for r in rows if r["outcome"] and "tp" in r["outcome"])
               / wins) if wins else 0
    avg_loss = (sum(r["pnl_pct"] or 0 for r in rows if r["outcome"] == "sl_hit")
                / losses) if losses else 0

    e = discord.Embed(
        title=f"📊 Signal Journal Stats \u00b7 {period}",
        color=0x00c853 if win_rate >= 50 else 0xf44336,
        timestamp=datetime.now(),
    )
    e.add_field(name="Total Signals", value=str(total), inline=True)
    e.add_field(name="Win Rate", value=f"{win_rate:.1f}%", inline=True)
    e.add_field(name="Avg PnL", value=f"{avg_pnl:+.2f}%", inline=True)
    e.add_field(name="Wins (TP)", value=str(wins), inline=True)
    e.add_field(name="Losses (SL)", value=str(losses), inline=True)
    e.add_field(name="Expired", value=str(expired), inline=True)
    e.add_field(name="Avg Win", value=f"{avg_win:+.2f}%", inline=True)
    e.add_field(name="Avg Loss", value=f"{avg_loss:+.2f}%", inline=True)

    if wins and losses:
        expectancy = (win_rate / 100 * avg_win) + ((1 - win_rate / 100) * avg_loss)
        e.add_field(name="Expectancy", value=f"{expectancy:+.2f}%/trade", inline=True)

    if period == "regime":
        c.execute("""
            SELECT regime, COUNT(*) as total,
                   SUM(CASE WHEN outcome LIKE 'tp%' THEN 1 ELSE 0 END) as wins
            FROM signals
            WHERE outcome IS NOT NULL
            GROUP BY regime
        """)
        regime_rows = c.fetchall()
        regime_text = "\n".join(
            f"{r['regime']}: {r['wins']}/{r['total']} "
            f"({r['wins']/r['total']*100:.0f}%)"
            for r in regime_rows if r['total'] > 0
        )
        e.add_field(name="Per Regime", value=regime_text or "N/A", inline=False)

    # Pending count
    c.execute("SELECT COUNT(*) as cnt FROM signals WHERE outcome IS NULL")
    pending_cnt = c.fetchone()["cnt"]
    e.set_footer(text=f"SignalBot IDX \u00b7 {pending_cnt} sinyal masih pending")

    conn.close()
    await ctx.send(embed=e)

@bot.command(name="journal")
async def journal_cmd(ctx, code: str = None):
    """!journal [KODE] — History sinyal per saham (max 10 terakhir)."""
    conn = sqlite3.connect(JOURNAL_DB_PATH)
    conn.row_factory = sqlite3.Row
    c = conn.cursor()

    if code:
        code = code.upper()
        if not code.endswith(".JK"):
            code += ".JK"
        c.execute("SELECT * FROM signals WHERE code = ? ORDER BY id DESC LIMIT 10", (code,))
    else:
        c.execute("SELECT * FROM signals ORDER BY id DESC LIMIT 10")

    rows = c.fetchall()
    conn.close()

    if not rows:
        label = f"**{code}**" if code else "watchlist"
        await ctx.send(f"📝 Belum ada sinyal tercatat untuk {label}.")
        return

    title = f"📝 Journal — {code}" if code else "📝 Journal — 10 Terakhir"
    e = discord.Embed(title=title, color=0x4f98a3, timestamp=datetime.now())

    for row in rows:
        outcome = row["outcome"] or "pending"
        emoji = {"tp1_hit": "✅", "tp2_hit": "✅✅", "tp3_hit": "🎯",
                 "sl_hit": "❌", "expired": "⌛", "pending": "⏳"}.get(outcome, "❓")
        pnl_str = f" ({row['pnl_pct']:+.2f}%)" if row["pnl_pct"] is not None else ""
        sig_date = row["timestamp"][:10] if row["timestamp"] else "?"
        e.add_field(
            name=f"{emoji} #{row['id']} {row['code']} \u00b7 {row['signal']}",
            value=(
                f"Entry: Rp {row['entry_price']:,.0f} \u00b7 {sig_date}\n"
                f"Outcome: **{outcome}**{pnl_str}"
            ),
            inline=True,
        )

    e.set_footer(text="SignalBot IDX \u00b7 Signal Journal")
    await ctx.send(embed=e)

# ─── Commands: Setup Memory / Re-Entry ────────────────────────────────────────
@bot.command(name="reentry")
async def reentry_cmd(ctx, arg: str = None, arg2: str = None):
    """
    !reentry              → Cek saham yg harganya sudah masuk entry zone
    !reentry list         → Semua setup aktif tersimpan
    !reentry [KODE]       → Setup memory untuk saham tertentu
    !reentry close [KODE] → Tutup manual setup (sudah cut loss / TP)
    !reentry history      → Riwayat semua setup (aktif, closed, expired)
    !reentry eval         → Evaluasi: mana yg TP hit, SL hit, masih open
    """
    sub = (arg or "").lower()

    # ── !reentry close [KODE] ─────────────────────────────────────────────
    if sub == "close":
        if not arg2:
            await ctx.send("⚠️ Format: `!reentry close [KODE]`\nContoh: `!reentry close BBCA`")
            return
        code = arg2.upper()
        count = await asyncio.to_thread(setup_memory_close, code)
        if count:
            await ctx.send(f"✅ {count} setup **{code}** ditutup manual.")
        else:
            await ctx.send(f"📭 Tidak ada setup aktif untuk **{code}**.")
        return

    # ── !reentry list ─────────────────────────────────────────────────────
    if sub == "list":
        rows = await asyncio.to_thread(setup_memory_get_active)
        if not rows:
            await ctx.send("📭 Tidak ada setup tersimpan yang masih aktif.")
            return
        lines = []
        for r in rows[:20]:
            days = (datetime.now(WIB) - datetime.strptime(r["detected_date"], "%Y-%m-%d").replace(tzinfo=WIB)).days
            exp = r["expires_date"]
            alert_icon = "✅" if r["alerted_reentry"] else "⏳"
            lines.append(
                f"{alert_icon} **{r['code']}** — {r['setup_name']} (Q={r['quality']})\n"
                f"   {days}d lalu | Entry: Rp {r['entry_zone_lo']:,.0f}–{r['entry_zone_hi']:,.0f} | "
                f"Exp: {exp}")
        e = discord.Embed(
            title=f"📋 Setup Memory — {len(rows)} aktif",
            description="\n".join(lines),
            color=0x00b0ff, timestamp=datetime.now())
        e.set_footer(text="✅ = sudah re-entry alert | ⏳ = menunggu harga masuk zona | !reentry close [KODE] untuk tutup manual")
        await ctx.send(embed=e)
        return

    # ── !reentry history ──────────────────────────────────────────────────
    if sub == "history":
        rows = await asyncio.to_thread(setup_memory_get_history, 20)
        if not rows:
            await ctx.send("📭 Belum ada history setup memory.")
            return
        lines = []
        status_icon = {"active": "🟢", "closed": "⬜", "expired": "⏰", "invalidated": "❌"}
        for r in rows:
            icon = status_icon.get(r["status"], "❓")
            lines.append(
                f"{icon} **{r['code']}** — {r['setup_name']} (Q={r['quality']})\n"
                f"   {r['detected_date']} | Entry: Rp {r['entry_zone_lo']:,.0f}–{r['entry_zone_hi']:,.0f} | "
                f"Status: {r['status']}")
        e = discord.Embed(
            title=f"📜 Setup Memory History — {len(rows)} terbaru",
            description="\n".join(lines),
            color=0x78909c, timestamp=datetime.now())
        e.set_footer(text="🟢 aktif | ⬜ closed manual | ⏰ expired | ❌ invalidated (kondisi berubah)")
        await ctx.send(embed=e)
        return

    # ── !reentry eval ─────────────────────────────────────────────────────
    if sub == "eval":
        await ctx.message.add_reaction("⏳")
        async with ctx.typing():
            results = await asyncio.to_thread(setup_memory_evaluate)
        await ctx.message.remove_reaction("⏳", bot.user)

        if not results:
            await ctx.send("📭 Belum ada setup untuk dievaluasi.")
            return

        tp_count = sum(1 for r in results if r["tp_hit"])
        sl_count = sum(1 for r in results if r["sl_hit"] and not r["tp_hit"])
        open_count = sum(1 for r in results if not r["tp_hit"] and not r["sl_hit"])
        total = len(results)
        wr = round(tp_count / total * 100, 1) if total > 0 else 0

        lines = []
        for r in results[:15]:
            icon = "✅" if r["tp_hit"] else "❌" if r["sl_hit"] else "🔵"
            lines.append(
                f"{icon} **{r['code']}** — {r['setup_name']} (Q={r['quality']})\n"
                f"   Entry: Rp {r['entry_lo']:,.0f} | Hi: {r['high_since']:,.0f} | "
                f"Lo: {r['low_since']:,.0f} | Now: {r['current']:,.0f}\n"
                f"   → {r['outcome']}")

        desc = (
            f"**Win Rate: {wr}%** ({tp_count} TP / {total} total)\n"
            f"✅ TP hit: {tp_count} | ❌ SL hit: {sl_count} | 🔵 Open: {open_count}\n\n"
            + "\n".join(lines)
        )
        e = discord.Embed(
            title=f"📊 Setup Memory Evaluation — {total} setup",
            description=desc,
            color=0x00e676 if wr >= 50 else 0xff9800 if wr >= 30 else 0xf44336,
            timestamp=datetime.now())
        e.set_footer(text="SignalBot IDX • Evaluasi otomatis berdasarkan harga setelah setup terdeteksi")
        await ctx.send(embed=e)
        return

    # ── !reentry [KODE] ──────────────────────────────────────────────────
    if arg and sub not in ("list", "close", "history", "eval"):
        code = arg.upper()
        rows = await asyncio.to_thread(setup_memory_get_active, code)
        p = await asyncio.to_thread(get_price, code)
        price = p["price"] if p else 0
        if not rows:
            await ctx.send(f"📭 Tidak ada setup tersimpan untuk **{code}**.\n"
                           f"Gunakan `!reentry history` untuk lihat yang sudah expired.")
            return
        lines = []
        for r in rows:
            days = (datetime.now(WIB) - datetime.strptime(r["detected_date"], "%Y-%m-%d").replace(tzinfo=WIB)).days
            lo, hi = r["entry_zone_lo"], r["entry_zone_hi"]
            in_zone = lo * 0.99 <= price <= hi if price else False
            zone_icon = "🟢 DI ZONA ENTRY!" if in_zone else "⏳ Di luar zona"
            lines.append(
                f"**{r['setup_name']}** (Q={r['quality']}) — {days} hari lalu\n"
                f"   Harga saat detect: Rp {r['price_at_detect']:,.0f}\n"
                f"   Entry zone: Rp {lo:,.0f} – {hi:,.0f}\n"
                f"   SL: Rp {r['sl']:,.0f} | TP1: Rp {r['tp1']:,.0f} | R:R 1:{r['rr']}\n"
                f"   Harga sekarang: Rp {price:,.0f} → {zone_icon}")
        e = discord.Embed(
            title=f"🔄 Setup Memory — {code}",
            description="\n\n".join(lines),
            color=0x00e676 if any(r["entry_zone_lo"] * 0.99 <= price <= r["entry_zone_hi"] for r in rows if price) else 0x00b0ff,
            timestamp=datetime.now())
        e.set_footer(text="SignalBot IDX • Setup Memory • !reentry close " + code + " untuk tutup manual")
        await ctx.send(embed=e)
        return

    # ── Default: cek re-entry sekarang ────────────────────────────────────
    await ctx.message.add_reaction("⏳")
    async with ctx.typing():
        hits = await asyncio.to_thread(setup_memory_check_reentry)
    await ctx.message.remove_reaction("⏳", bot.user)

    if not hits:
        await ctx.send(
            "📭 Tidak ada saham yang saat ini berada di zona entry dari setup sebelumnya.\n"
            "**Sub-command:**\n"
            "`!reentry list` — Semua setup aktif\n"
            "`!reentry history` — Riwayat setup\n"
            "`!reentry eval` — Evaluasi win rate\n"
            "`!reentry close [KODE]` — Tutup manual\n"
            "`!reentry [KODE]` — Cek per saham")
        return

    lines = []
    for h in hits[:10]:
        lines.append(
            f"🔄 **{h['code']}** — {h['setup_name']} (Q={h['quality']})\n"
            f"   Setup {h['days_ago']} hari lalu di Rp {h['price_at_detect']:,.0f} → "
            f"sekarang Rp {h['price']:,.0f}\n"
            f"   Entry zone: Rp {h['entry_zone_lo']:,.0f} – {h['entry_zone_hi']:,.0f}\n"
            f"   SL: Rp {h['sl']:,.0f} | TP1: Rp {h['tp1']:,.0f} | R:R 1:{h['rr']}")
    e = discord.Embed(
        title=f"🔄 Re-Entry — {len(hits)} saham di zona entry",
        description="\n\n".join(lines),
        color=0x00e676, timestamp=datetime.now())
    e.set_footer(text="SignalBot IDX • Setup masih valid secara teknikal • Bukan rekomendasi investasi")
    await ctx.send(embed=e)

@bot.event
async def on_command_error(ctx, error):
    if isinstance(error, commands.MissingRequiredArgument):
        await ctx.send("⚠️ Ketik `!help` untuk format perintah.")
    elif isinstance(error, commands.CommandNotFound):
        await ctx.send("❓ Perintah tidak dikenal. Ketik `!help`")
    else:
        print(f"[ERR] {error}")

if __name__=="__main__":
    if not DISCORD_TOKEN:
        print("❌ DISCORD_TOKEN tidak ada di .env!"); exit(1)
    print(f"🚀 SignalBot IDX v2.0.6 Full Edition | {len(WATCHLIST_FLAT)} saham")
    bot.run(DISCORD_TOKEN)
"}"