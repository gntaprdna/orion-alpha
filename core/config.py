"""core.config — Konfigurasi & konstanta Orion Alpha

Semua env var, watchlist, konten edukasi, dan konstanta statis.
Tidak ada dependency ke Discord, bot.py, atau modul core lain.
"""
import os
from pathlib import Path
from dotenv import load_dotenv
import pytz

load_dotenv()
DISCORD_TOKEN       = os.getenv("DISCORD_TOKEN")
SIGNAL_CHANNEL      = int(os.getenv("SIGNAL_CHANNEL_ID", "0"))
BRIEF_CHANNEL       = int(os.getenv("BRIEF_CHANNEL_ID", "0"))
EDU_CHANNEL         = int(os.getenv("EDU_CHANNEL_ID", "0"))
ALERT_CHANNEL       = int(os.getenv("ALERT_CHANNEL_ID", "0"))  # channel breakout alert
JOURNAL_CHANNEL_ID  = int(os.getenv("JOURNAL_CHANNEL_ID", os.getenv("JOURNAL_CHANNEL", "0")))
_DATA_DIR           = Path(os.getenv("SIGNALBOT_DATA_DIR", "").strip() or Path(__file__).parent.parent / "data")
JOURNAL_DB_PATH     = _DATA_DIR / "signals.db"
WIB = pytz.timezone("Asia/Jakarta")

# Admin telegram IDs — dipakai saas.py untuk grant effective-pro tanpa bayar.
# Di core/ supaya ga circular dep ke telegram_bot/.
ADMIN_IDS: set[int] = {
    int(_id.strip())
    for _id in os.getenv("ADMIN_TELEGRAM_IDS", "").split(",")
    if _id.strip().isdigit()
}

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

# ── Broadcast universe (Pro auto-broadcast 15-menit) ─────────────────────────
# Subset yang dirancang khusus untuk swing setup engine — saham bandar /
# konglomerat / momentum yang historically punya trend bersih, likuiditas
# cukup (Rp ≥10B/d), dan σ harian 3-7% (sweet spot untuk EMA200-Bounce,
# Pullback-Uptrend, Donchian-Break, Accumulation-Zone).
#
# Distinct dari WATCHLIST_FLAT yang masih dipakai untuk /scan, /regime,
# /fascreen, news fetching, dan sektor scoping (butuh blue chip BBCA/BBRI/
# TLKM untuk konteks IHSG). Daftar ini sengaja tidak include blue chip
# range-bound karena setup engine jarang fire setup berkualitas di sana.
#
# Validated by walkforward v4 (2024-05 → 2026-04, 4 folds × 6mo): 51 dari
# 64 saham yang punya history cukup → 1,040 trades, WR 52.3%, exp top
# setup +9.5% (EMA200-Bounce), +15% (Accumulation-Zone). Lihat
# data/reports/walkforward_summary.csv.
WATCHLIST_BROADCAST = sorted([
    # Bakrie group
    "BUMI","BIPI","BRMS","DEWA","ENRG","VKTR","BNBR",
    # Prajogo group (lengkap, termasuk yang lagi koreksi: TPIA, BREN, CDIA)
    "BREN","BRPT","CUAN","PTRO","TPIA","CDIA",
    # Sinar Mas group
    "INKP","TKIM","DSNG",
    # MNC group
    "EMTK","MDIA",
    # Adaro group
    "ADRO","AADI","ADMR",
    # Mina Padi
    "MINA","PADI",
    # Pertamina + Energy
    "RATU","PGEO","INDY","ELSA",
    # Mineral & Metal
    "ANTM","INCO","MDKA","MBMA","NCKL","TINS","ESSA",
    # Gold/Mining
    "ARCI","HRTA","PSAB","EMAS",
    # Cigarettes (rokok besar)
    "GGRM","HMSP",
    # Banking momentum
    "BDMN",
    # Property speculative
    "BUVA","BKSL",
    # Construction / distribution
    "WMUU","SSIA","AKRA",
    # Transport / Logistic
    "BULL",
    # Telco / Internet narrative play
    "WIFI","INET",
    # Tech / Media / Other narrative
    "KOTA","FORE","OASA","SCMA","JPFA","EXCL","RAJA","TAPG",
    # Consumer / Retail
    "MAPI",
    # Misc
    "MEDC",
])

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
