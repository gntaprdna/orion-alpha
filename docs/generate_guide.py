#!/usr/bin/env python3
"""
Generate Orion Guide PDF
Usage: python generate_guide.py
Output: SignalBot_IDX_Guide.pdf
"""
from fpdf import FPDF
from datetime import datetime


class GuidePDF(FPDF):
    def __init__(self):
        super().__init__()
        self.set_auto_page_break(auto=True, margin=20)

    def header(self):
        if self.page_no() > 1:
            self.set_font("Helvetica", "I", 8)
            self.set_text_color(120, 120, 120)
            self.cell(0, 8, "Orion Guide", align="L")
            self.cell(0, 8, f"Halaman {self.page_no()}", align="R", new_x="LMARGIN", new_y="NEXT")
            self.set_draw_color(200, 200, 200)
            self.line(10, 14, 200, 14)
            self.ln(4)

    def footer(self):
        self.set_y(-15)
        self.set_font("Helvetica", "I", 7)
        self.set_text_color(150, 150, 150)
        self.cell(0, 10, "Orion v2.0.6 - Bukan rekomendasi investasi resmi. DYOR.", align="C")

    def section_title(self, num, title):
        self.ln(4)
        self.set_font("Helvetica", "B", 15)
        self.set_text_color(25, 118, 210)
        self.cell(0, 10, f"{num}. {title}", new_x="LMARGIN", new_y="NEXT")
        self.set_draw_color(25, 118, 210)
        self.line(10, self.get_y(), 200, self.get_y())
        self.ln(3)

    def sub_title(self, title):
        self.set_font("Helvetica", "B", 11)
        self.set_text_color(50, 50, 50)
        self.cell(0, 7, title, new_x="LMARGIN", new_y="NEXT")
        self.ln(1)

    def body_text(self, text):
        self.set_font("Helvetica", "", 10)
        self.set_text_color(60, 60, 60)
        self.multi_cell(0, 5.5, text)
        self.ln(2)

    def code_block(self, text):
        self.set_font("Courier", "", 9)
        self.set_fill_color(240, 240, 245)
        self.set_text_color(40, 40, 40)
        x = self.get_x()
        y = self.get_y()
        lines = text.strip().split("\n")
        block_h = len(lines) * 5.5 + 6
        if y + block_h > 270:
            self.add_page()
        self.rect(10, self.get_y(), 190, block_h, style="F")
        self.set_xy(13, self.get_y() + 3)
        for line in lines:
            self.cell(0, 5.5, line, new_x="LMARGIN", new_y="NEXT")
            self.set_x(13)
        self.ln(5)

    def bullet(self, text, indent=0):
        self.set_font("Helvetica", "", 10)
        self.set_text_color(60, 60, 60)
        x = 14 + indent
        self.set_x(x)
        self.cell(4, 5.5, "-")
        self.multi_cell(190 - indent - 4, 5.5, text)
        self.ln(0.5)

    def table_row(self, cols, widths, bold=False, fill=False):
        style = "B" if bold else ""
        if fill:
            self.set_fill_color(235, 242, 250)
        self.set_font("Helvetica", style, 9)
        self.set_text_color(40, 40, 40)
        h = 6.5
        for i, (col, w) in enumerate(zip(cols, widths)):
            self.cell(w, h, str(col), border=1, fill=fill)
        self.ln()

    def info_box(self, title, text):
        self.set_fill_color(255, 248, 225)
        self.set_draw_color(255, 193, 7)
        y = self.get_y()
        block_h = 16
        self.rect(10, y, 190, block_h, style="DF")
        self.set_xy(13, y + 2)
        self.set_font("Helvetica", "B", 9)
        self.set_text_color(150, 100, 0)
        self.cell(0, 5, title, new_x="LMARGIN", new_y="NEXT")
        self.set_x(13)
        self.set_font("Helvetica", "", 9)
        self.set_text_color(100, 70, 0)
        self.cell(0, 5, text, new_x="LMARGIN", new_y="NEXT")
        self.set_y(y + block_h + 3)


def build_pdf():
    pdf = GuidePDF()

    # ── COVER PAGE ────────────────────────────────────────────────────────
    pdf.add_page()
    pdf.ln(50)
    pdf.set_font("Helvetica", "B", 32)
    pdf.set_text_color(25, 118, 210)
    pdf.cell(0, 14, "Orion Alpha", align="C", new_x="LMARGIN", new_y="NEXT")
    pdf.set_font("Helvetica", "", 14)
    pdf.set_text_color(100, 100, 100)
    pdf.cell(0, 10, "Complete Guide v2.0.6", align="C", new_x="LMARGIN", new_y="NEXT")
    pdf.ln(8)
    pdf.set_draw_color(25, 118, 210)
    pdf.line(70, pdf.get_y(), 140, pdf.get_y())
    pdf.ln(10)
    pdf.set_font("Helvetica", "", 11)
    pdf.set_text_color(80, 80, 80)
    pdf.cell(0, 7, "Bot Discord untuk Analisis Teknikal & Fundamental", align="C", new_x="LMARGIN", new_y="NEXT")
    pdf.cell(0, 7, "Saham Bursa Efek Indonesia (BEI/IDX)", align="C", new_x="LMARGIN", new_y="NEXT")
    pdf.ln(6)
    pdf.cell(0, 7, "60 Saham | 9 Sektor | 16 Swing Setup | 12 Indikator TA", align="C", new_x="LMARGIN", new_y="NEXT")
    pdf.cell(0, 7, "+ Web Dashboard Real-time", align="C", new_x="LMARGIN", new_y="NEXT")
    pdf.ln(30)
    pdf.set_font("Helvetica", "I", 9)
    pdf.set_text_color(150, 150, 150)
    pdf.cell(0, 6, f"Dokumen ini di-generate pada {datetime.now().strftime('%d %B %Y')}", align="C", new_x="LMARGIN", new_y="NEXT")
    pdf.cell(0, 6, "Data yfinance (delay ~15 menit) | Bukan rekomendasi investasi resmi", align="C", new_x="LMARGIN", new_y="NEXT")

    # ── DAFTAR ISI ────────────────────────────────────────────────────────
    pdf.add_page()
    pdf.set_font("Helvetica", "B", 18)
    pdf.set_text_color(25, 118, 210)
    pdf.cell(0, 12, "Daftar Isi", new_x="LMARGIN", new_y="NEXT")
    pdf.ln(4)
    toc = [
        ("1", "Overview & Fitur Utama"),
        ("2", "Instalasi & Setup"),
        ("3", "Menjalankan Bot & Dashboard"),
        ("4", "Daftar Command Lengkap"),
        ("5", "Analisis Teknikal (!signal)"),
        ("6", "Swing Screener (!swing)"),
        ("7", "Analisis Fundamental (!fa)"),
        ("8", "Market Regime & Makro (!regime)"),
        ("9", "News & Edukasi"),
        ("10", "Web Dashboard"),
        ("11", "Jadwal Otomatis"),
        ("12", "Watchlist & Sektor"),
        ("13", "Struktur Project"),
        ("14", "FAQ & Troubleshooting"),
    ]
    for num, title in toc:
        pdf.set_font("Helvetica", "", 11)
        pdf.set_text_color(60, 60, 60)
        pdf.cell(12, 7, f"{num}.")
        pdf.set_text_color(25, 118, 210)
        pdf.cell(0, 7, title, new_x="LMARGIN", new_y="NEXT")

    # ── 1. OVERVIEW ───────────────────────────────────────────────────────
    pdf.add_page()
    pdf.section_title("1", "Overview & Fitur Utama")
    pdf.body_text(
        "Orion adalah bot Discord yang menyediakan analisis teknikal, fundamental, "
        "monitoring pasar, agregasi berita, dan edukasi keuangan untuk investor ritel Indonesia. "
        "Bot ini melacak 60 saham di 9 sektor BEI/IDX secara real-time."
    )
    pdf.sub_title("Fitur Utama")
    features = [
        "Analisis Teknikal - 12+ indikator: RSI, MACD, BB, EMA, Supertrend, Ichimoku, ADX, ATR, OBV, MFI, CMF, Stochastic, PSAR, StochRSI",
        "Swing Screener - 16 setup otomatis: VCP, Donchian Breakout, Pullback EMA, Flat Base, Cup & Handle, Flag, dll",
        "Chart Generator - Candlestick + indikator PNG, Full Chart, Pattern Chart (Double Top/Bottom, Triangle, H&S, dll)",
        "Analisis Fundamental - Scoring 0-100: Valuasi (P/E, P/B, PEG), Profitabilitas (ROE, Margin), Kesehatan (D/E), Growth",
        "Strategy Lab - Backtest 11 strategi TA dengan biaya IDX realistis",
        "Alert Otomatis - Breakout/breakdown resistance/support setiap 15 menit jam bursa",
        "News Aggregator - RSS global (Reuters, Investing.com) + Indonesia (CNBC ID, Bisnis.com, Kontan)",
        "Edukasi - 30 topik lengkap (teknikal, fundamental, makro, corporate action, strategi trading), kamus 30+ istilah",
        "Signal Journal - Log sinyal otomatis + evaluasi akurasi harian",
        "Web Dashboard - Dashboard real-time 60 saham dengan signal, score, confluence, macro, dan regime",
    ]
    for f in features:
        pdf.bullet(f)

    pdf.ln(2)
    pdf.sub_title("Tech Stack")
    techs = [
        "Python 3.10+ - Core language",
        "discord.py 2.3+ - Discord bot framework",
        "FastAPI + uvicorn - Web dashboard server",
        "yfinance - Data OHLCV IDX (delay ~15 menit)",
        "pandas / numpy - Kalkulasi indikator teknikal",
        "mplfinance / matplotlib - Chart generation (PNG)",
        "SQLite - Signal journal storage",
        "pytz - Timezone WIB (Asia/Jakarta, UTC+7)",
    ]
    for t in techs:
        pdf.bullet(t)

    # ── 2. INSTALASI ──────────────────────────────────────────────────────
    pdf.add_page()
    pdf.section_title("2", "Instalasi & Setup")

    pdf.sub_title("Persyaratan Sistem")
    pdf.bullet("Python 3.10 atau lebih baru")
    pdf.bullet("pip (Python package manager)")
    pdf.bullet("Git")
    pdf.bullet("Koneksi internet (untuk yfinance + Discord API)")
    pdf.bullet("Discord Bot Token (dari Discord Developer Portal)")

    pdf.ln(2)
    pdf.sub_title("Langkah 1: Clone Repository")
    pdf.code_block(
        "git clone https://github.com/gencode22/signalbot-idx.git\n"
        "cd signalbot-idx"
    )

    pdf.sub_title("Langkah 2: Buat Virtual Environment")
    pdf.code_block(
        "python -m venv venv\n"
        "source venv/bin/activate        # Linux / macOS\n"
        "venv\\Scripts\\activate           # Windows"
    )

    pdf.sub_title("Langkah 3: Install Dependencies")
    pdf.code_block("pip install -r requirements.txt")
    pdf.body_text(
        "File requirements.txt berisi semua library yang dibutuhkan: discord.py, yfinance, "
        "pandas, numpy, mplfinance, matplotlib, fastapi, uvicorn, jinja2, dll."
    )

    pdf.sub_title("Langkah 4: Konfigurasi .env")
    pdf.code_block("cp .env.example .env")
    pdf.body_text("Edit file .env dan isi dengan token dan channel ID:")
    pdf.code_block(
        "DISCORD_TOKEN=your_bot_token_here\n"
        "SIGNAL_CHANNEL_ID=123456789\n"
        "BRIEF_CHANNEL_ID=123456789\n"
        "EDU_CHANNEL_ID=123456789\n"
        "ALERT_CHANNEL_ID=123456789\n"
        "JOURNAL_CHANNEL_ID=123456789"
    )

    pdf.ln(1)
    pdf.info_box(
        "Cara Mendapatkan Discord Bot Token:",
        "Discord Developer Portal > Applications > New Application > Bot > Copy Token"
    )

    # ── 3. MENJALANKAN ────────────────────────────────────────────────────
    pdf.add_page()
    pdf.section_title("3", "Menjalankan Bot & Dashboard")

    pdf.sub_title("Opsi 1: Jalankan Semua Sekaligus (Rekomendasi)")
    pdf.code_block("./run.sh\n# Pilih [1] Bot Discord + Dashboard")
    pdf.body_text(
        "Script run.sh menyediakan 3 pilihan:\n"
        "[1] Bot Discord + Dashboard (keduanya)\n"
        "[2] Bot Discord saja\n"
        "[3] Dashboard saja"
    )

    pdf.sub_title("Opsi 2: Jalankan Terpisah (2 Terminal)")
    pdf.body_text("Terminal 1 - Bot Discord:")
    pdf.code_block(
        "source venv/bin/activate\n"
        "python -m discord_bot.main"
    )
    pdf.body_text("Terminal 2 - Web Dashboard:")
    pdf.code_block(
        "source venv/bin/activate\n"
        "uvicorn dashboard.server:app --host 127.0.0.1 --port 8000 --reload"
    )
    pdf.body_text("Dashboard terbuka di http://localhost:8000")

    pdf.ln(1)
    pdf.info_box(
        "Catatan Penting:",
        "Bot Discord dan Dashboard berjalan independen. Jika salah satu crash, yang lain tetap jalan."
    )

    # ── 4. COMMAND LIST ───────────────────────────────────────────────────
    pdf.add_page()
    pdf.section_title("4", "Daftar Command Lengkap")

    w = [42, 148]
    pdf.sub_title("Analisis Teknikal")
    commands_ta = [
        ("!signal [KODE]", "Full TA: 12+ indikator, scoring 0-100, SL/TP, swing setup, confluence 0-12"),
        ("!chart [KODE] [period]", "Candlestick chart PNG dengan EMA, BB, Supertrend, Volume, RSI, MACD"),
        ("!fullchart [KODE]", "Chart gabungan: teknikal + pattern dalam 1 gambar besar"),
        ("!sr [KODE]", "Support & Resistance + 52-Week Range"),
        ("!mtf [KODE]", "Multi-Timeframe: Daily / Weekly / 4H"),
        ("!scan [sektor]", "Scan 60 saham watchlist, filter per sektor"),
        ("!swing [KODE]", "Swing screener 16 setup dengan quality score"),
        ("!pattern [KODE]", "Chart pattern: Double Top/Bottom, Triangle, H&S, dll"),
        ("!breakout [KODE]", "Deteksi breakout resistance / breakdown support"),
        ("!volume [KODE]", "Scan volume spike > 2x (akumulasi/distribusi)"),
    ]
    pdf.table_row(["Command", "Deskripsi"], w, bold=True, fill=True)
    for cmd, desc in commands_ta:
        pdf.table_row([cmd, desc], w)

    pdf.ln(3)
    pdf.sub_title("Analisis Fundamental")
    commands_fa = [
        ("!fa [KODE]", "Scoring 0-100: Valuasi, Profitabilitas, Kesehatan, Growth + Graham Number"),
        ("!compare [K1] [K2]", "Perbandingan fundamental 2 saham side-by-side"),
        ("!fascan [filter]", "Scan undervalue seluruh watchlist (filter: under/over/sektor)"),
        ("!weeklybrief", "Digest mingguan top undervalue dari watchlist"),
        ("!dividend [KODE]", "Info dividen: yield, payout ratio, history, simulasi"),
    ]
    pdf.table_row(["Command", "Deskripsi"], w, bold=True, fill=True)
    for cmd, desc in commands_fa:
        pdf.table_row([cmd, desc], w)

    pdf.ln(3)
    pdf.sub_title("Market & News")
    commands_market = [
        ("!regime", "Kondisi pasar IHSG: Bull/Bear/Sideways/Koreksi + EIDO leading indicator"),
        ("!ihsg", "Info IHSG terkini"),
        ("!price [KODE]", "Harga terkini satu saham"),
        ("!news [KODE/global/id]", "Berita pasar global, Indonesia, atau per emiten"),
        ("!brief", "Trigger manual market brief"),
    ]
    pdf.table_row(["Command", "Deskripsi"], w, bold=True, fill=True)
    for cmd, desc in commands_market:
        pdf.table_row([cmd, desc], w)

    pdf.add_page()
    pdf.sub_title("Edukasi & Tools")
    commands_edu = [
        ("!edu [topik]", "Materi edukasi 30 topik (rsi, vcp, ipo, waran, trend, dll)"),
        ("!kamus [istilah]", "Definisi 30+ istilah keuangan"),
        ("!sizing [KODE] [modal]", "Kalkulasi position sizing otomatis"),
        ("!trail [KODE]", "Trailing stop recommendation"),
        ("!correlasi [K1] [K2]", "Korelasi harga 2 saham"),
        ("!backtest [KODE]", "Backtest strategi trading"),
        ("!replay [KODE] [period]", "Validasi akurasi sinyal historis"),
        ("!lab [KODE]", "Strategy Lab: backtest & bandingkan 11 strategi"),
        ("!watchlist", "Daftar 60 saham per sektor"),
        ("!ping", "Cek latensi bot"),
        ("!help", "Daftar lengkap command (multi-page)"),
    ]
    pdf.table_row(["Command", "Deskripsi"], w, bold=True, fill=True)
    for cmd, desc in commands_edu:
        pdf.table_row([cmd, desc], w)

    # ── 5. ANALISIS TEKNIKAL ─────────────────────────────────────────────
    pdf.add_page()
    pdf.section_title("5", "Analisis Teknikal (!signal)")
    pdf.body_text(
        "Command !signal adalah fitur utama bot. Saat dipanggil, bot menghitung 12+ indikator teknikal, "
        "menjalankan swing setup engine, dan menghasilkan scoring komprehensif."
    )

    pdf.sub_title("Alur Kerja !signal")
    steps = [
        "1. Ambil data OHLCV 1 tahun dari yfinance",
        "2. Hitung semua indikator teknikal (RSI, MACD, BB, EMA, ADX, OBV, MFI, CMF, Supertrend, PSAR, StochRSI, Ichimoku)",
        "3. Hitung scoring per indikator dengan bobot adaptive (berubah sesuai market regime)",
        "4. Multi-Timeframe check (Weekly + 4H) untuk penalty/bonus",
        "5. Jalankan Swing Setup Engine (16 setup pattern)",
        "6. Kalau swing setup terdeteksi, override signal utama",
        "7. Hitung Smart SL/TP berbasis S/R + ATR",
        "8. Quality Filter (gorengan, data kurang, likuiditas, volatilitas)",
        "9. Hitung Confluence Score (0-12), Risk Meter (0-100)",
        "10. Generate label: STRONG BUY / BUY / NETRAL / SELL / STRONG SELL",
    ]
    for s in steps:
        pdf.bullet(s)

    pdf.ln(2)
    pdf.sub_title("Sistem Scoring")
    pdf.body_text(
        "Scoring menggunakan sistem weighted. Setiap indikator memberikan skor -1.0 hingga +1.0, "
        "dikalikan bobot adaptive yang berubah sesuai market regime (bull/bear/sideways). "
        "Total skor dinormalisasi ke skala 0-100."
    )

    w2 = [35, 80, 75]
    indicators = [
        ("RSI", "Oversold/Overbought", "Adaptive: RSI<30 = +1.0 saat bear"),
        ("MACD", "Momentum + Direction", "Hist>0 + Line>Signal = +1.0"),
        ("Bollinger", "Posisi dalam band", "BB pos<20 = +1.0 (oversold)"),
        ("EMA", "Trend 20/50/100/200", "4 EMA bullish = +1.0"),
        ("Volume+OBV", "Konfirmasi volume", "Vol>1.5x + OBV konfirm = +1.0"),
        ("MFI", "Money Flow Index", "MFI<20 = +1.0"),
        ("CMF", "Chaikin Money Flow", "CMF>0.1 = +1.0"),
        ("Supertrend", "Trend direction", "Bull = +1.0, Bear = -1.0"),
        ("PSAR", "Parabolic SAR", "Bullish = +1.0"),
        ("Stochastic", "Overbought/Oversold", "K<20 = +1.0"),
        ("ADX", "Trend strength", "ADX>25 = +0.3 bonus"),
        ("StochRSI", "RSI momentum", "K<20 + K>D = +0.8"),
        ("Ichimoku", "Cloud + TK cross", "Above cloud + TK bull = +1.0"),
    ]
    pdf.table_row(["Indikator", "Fungsi", "Scoring"], w2, bold=True, fill=True)
    for ind in indicators:
        pdf.table_row(ind, w2)

    pdf.add_page()
    pdf.sub_title("Signal Label")
    w3 = [45, 45, 100]
    labels = [
        ("STRONG BUY", "Total >= 0.35", "Score tinggi, banyak konfirmasi bullish"),
        ("BUY", "Total >= 0.15", "Mayoritas indikator bullish"),
        ("NETRAL", "-0.15 < T < 0.15", "Belum ada edge, tunggu setup"),
        ("SELL", "Total <= -0.15", "Mayoritas indikator bearish"),
        ("STRONG SELL", "Total <= -0.35", "Score rendah, banyak konfirmasi bearish"),
    ]
    pdf.table_row(["Label", "Threshold", "Keterangan"], w3, bold=True, fill=True)
    for lb in labels:
        pdf.table_row(lb, w3)

    pdf.ln(3)
    pdf.sub_title("Confluence Score (0-12)")
    pdf.body_text(
        "Confluence menghitung berapa dari 12 checklist berikut yang terpenuhi:"
    )
    checks = [
        "RSI < 50 (oversold zone)", "MACD Histogram > 0 (momentum bull)",
        "Harga > EMA200 (uptrend mayor)", "Harga > EMA50 (uptrend menengah)",
        "Supertrend BULL", "PSAR bullish",
        "CMF > 0 (uang masuk)", "OBV konfirmasi tren",
        "ADX > 20 (trending)", "StochRSI K > D (cross bull)",
        "Harga di atas Cloud Ichimoku", "Tenkan > Kijun (TK cross)",
    ]
    for i, c in enumerate(checks, 1):
        pdf.bullet(f"{i}. {c}")

    pdf.ln(2)
    pdf.sub_title("Smart SL/TP")
    pdf.body_text(
        "Bot menghitung Stop Loss dan Take Profit berdasarkan gabungan S/R level dan ATR:\n"
        "- SL: Level support terdekat atau price - 1.5*ATR (mana yang lebih protektif)\n"
        "- TP1: Level resistance terdekat atau price + 2*ATR\n"
        "- TP2: Resistance berikutnya atau price + 3*ATR\n"
        "- Risk:Reward ratio dihitung otomatis"
    )

    # ── 6. SWING SCREENER ─────────────────────────────────────────────────
    pdf.add_page()
    pdf.section_title("6", "Swing Screener (!swing)")
    pdf.body_text(
        "Swing Screener menggunakan 16 setup pattern yang terintegrasi dalam !signal. "
        "Jika swing setup terdeteksi, signal utama akan di-override dengan label dan SL/TP dari setup tersebut."
    )

    pdf.sub_title("16 Swing Setup")
    setups = [
        ("VCP", "Volatility Contraction Pattern - koreksi semakin kecil + volume turun"),
        ("Donchian Breakout", "Harga tembus channel Donchian atas dengan volume"),
        ("Pullback EMA20", "Harga pullback ke EMA20 dalam uptrend"),
        ("Pullback EMA50", "Harga pullback ke EMA50 dalam uptrend"),
        ("Flat Base", "Sideways ketat setelah rally - siap breakout"),
        ("Golden Cross", "EMA20 cross di atas EMA50"),
        ("BB Squeeze Breakout", "Bollinger Band menyempit lalu breakout"),
        ("MACD Bullish Divergence", "Harga lower low tapi MACD higher low"),
        ("RSI Bounce 40-50", "RSI bounce dari zona 40-50 dalam uptrend"),
        ("Cup & Handle", "Pola cup & handle - rounded bottom + handle pullback"),
        ("Flag/Pennant", "Pola continuation setelah rally kuat"),
        ("Supertrend Flip", "Supertrend berubah dari bear ke bull"),
        ("Ichimoku TK Cross", "Tenkan cross Kijun di atas cloud"),
        ("Volume Spike Reversal", "Volume spike besar di area support"),
        ("Inside Bar Breakout", "Inside bar lalu breakout ke atas"),
        ("Weakness Recovery", "Koreksi >= 5% lalu fresh golden cross"),
    ]
    w4 = [50, 140]
    pdf.table_row(["Setup", "Deskripsi"], w4, bold=True, fill=True)
    for name, desc in setups:
        pdf.table_row([name, desc], w4)

    pdf.ln(3)
    pdf.sub_title("Quality Score")
    pdf.body_text(
        "Setiap swing setup yang terdeteksi mendapat Quality Score 0-100. "
        "Score dihitung dari seberapa sempurna kondisi teknikal cocok dengan kriteria setup. "
        "Score >= 70 dianggap high quality setup."
    )

    # ── 7. FUNDAMENTAL ────────────────────────────────────────────────────
    pdf.add_page()
    pdf.section_title("7", "Analisis Fundamental (!fa)")
    pdf.body_text(
        "Command !fa memberikan scoring fundamental 0-100 yang terdiri dari 4 komponen:"
    )

    w5 = [40, 50, 100]
    fa_data = [
        ("Valuasi", "25%", "P/E Ratio, P/B Ratio, PEG Ratio vs peers"),
        ("Profitabilitas", "25%", "ROE, Net Profit Margin, ROA"),
        ("Kesehatan", "25%", "Debt/Equity, Current Ratio"),
        ("Growth", "25%", "EPS CAGR, Revenue CAGR (3 tahun)"),
    ]
    pdf.table_row(["Komponen", "Bobot", "Metrik"], w5, bold=True, fill=True)
    for d in fa_data:
        pdf.table_row(d, w5)

    pdf.ln(3)
    pdf.sub_title("Graham Number")
    pdf.body_text(
        "Bot juga menghitung Graham Number (formula Benjamin Graham) sebagai estimasi fair value:\n"
        "Graham Number = sqrt(22.5 * EPS * Book Value per Share)\n"
        "Jika harga saat ini < Graham Number, saham dianggap undervalue menurut kriteria Graham."
    )

    pdf.ln(2)
    pdf.sub_title("Command Terkait")
    pdf.bullet("!compare [K1] [K2] - Perbandingan 2 saham side-by-side")
    pdf.bullet("!fascan - Scan seluruh watchlist, filter: under (undervalue), over (overvalue), atau nama sektor")
    pdf.bullet("!weeklybrief - Digest mingguan top undervalue")
    pdf.bullet("!dividend [KODE] - Dividend yield, payout ratio, history 5 tahun, simulasi income")

    # ── 8. REGIME & MAKRO ─────────────────────────────────────────────────
    pdf.add_page()
    pdf.section_title("8", "Market Regime & Makro (!regime)")
    pdf.body_text(
        "Command !regime mendeteksi kondisi pasar IHSG berdasarkan EMA dan ADX, "
        "serta menyediakan leading indicator dari EIDO (iShares MSCI Indonesia ETF)."
    )

    pdf.sub_title("Regime Detection Logic")
    w6 = [45, 65, 80]
    regimes = [
        ("BULL MARKET", "> EMA50 & > EMA200", "ADX > 20, +DI > -DI. Fokus BUY pullback."),
        ("BEAR MARKET", "< EMA50 & < EMA200", "ADX > 20, -DI > +DI. Hindari BUY agresif."),
        ("KOREKSI", "> EMA200, < EMA50", "Uptrend intact, sedang koreksi."),
        ("SIDEWAYS", "ADX < 20", "Tanpa trend. Sinyal rawan false signal."),
    ]
    pdf.table_row(["Regime", "Kondisi Harga", "Keterangan"], w6, bold=True, fill=True)
    for r in regimes:
        pdf.table_row(r, w6)

    pdf.ln(3)
    pdf.sub_title("EIDO Leading Indicator")
    pdf.body_text(
        "EIDO (iShares MSCI Indonesia ETF) diperdagangkan di NYSE dan tutup pukul ~04:00 WIB. "
        "Karena tutup lebih dulu dari IHSG, pergerakan EIDO overnight bisa menjadi early warning:\n"
        "- EIDO overnight >= +1.5%: potensi gap up / sentimen asing positif\n"
        "- EIDO overnight <= -1.5%: waspadai gap down / tekanan jual asing\n"
        "- Divergensi EIDO vs IHSG: jika arah berbeda, waspadai perubahan trend"
    )

    pdf.sub_title("Data Makro")
    pdf.body_text("Bot juga menampilkan data makro di morning brief dan dashboard:")
    pdf.bullet("IHSG (^JKSE) - Indeks Harga Saham Gabungan")
    pdf.bullet("USD/IDR - Kurs dollar terhadap rupiah")
    pdf.bullet("Gold (GC=F) - Harga emas dunia")
    pdf.bullet("Oil Brent (BZ=F) - Harga minyak mentah Brent")

    # ── 9. NEWS & EDUKASI ─────────────────────────────────────────────────
    pdf.add_page()
    pdf.section_title("9", "News & Edukasi")

    pdf.sub_title("News Aggregator (!news)")
    pdf.body_text("Bot mengagregasi berita dari beberapa sumber RSS:")

    w7 = [40, 80, 70]
    news = [
        ("Global", "Reuters, Investing.com", "!news global"),
        ("Indonesia", "CNBC ID, Bisnis.com, Kontan", "!news id"),
        ("Emiten", "yfinance + RSS keyword search", "!news BBCA"),
    ]
    pdf.table_row(["Kategori", "Sumber", "Command"], w7, bold=True, fill=True)
    for n in news:
        pdf.table_row(n, w7)

    pdf.ln(4)
    pdf.sub_title("Edukasi (!edu)")
    pdf.body_text(
        "Bot menyediakan 30 topik edukasi lengkap yang bisa diakses dengan !edu [topik]. "
        "Topik mencakup:"
    )
    edu_topics = [
        "Teknikal: RSI, MACD, Bollinger Band, EMA, Support/Resistance, Candlestick, Volume, ADX, Ichimoku",
        "Fundamental: P/E Ratio, Valuasi, Laporan Keuangan",
        "Strategi: Trend Following, Swing Setup, Breakout, Pullback Entry, VCP, Risk Management, Position Sizing",
        "Makro: Suku Bunga, Inflasi, GDP, Likuiditas Pasar",
        "Corporate Action: IPO, Rights Issue, Stock Split, Dividen, Waran, Buyback",
    ]
    for t in edu_topics:
        pdf.bullet(t)

    pdf.ln(2)
    pdf.sub_title("Kamus (!kamus)")
    pdf.body_text(
        "Command !kamus [istilah] memberikan definisi singkat untuk 30+ istilah keuangan. "
        "Contoh: !kamus pe, !kamus roe, !kamus dividen."
    )

    # ── 10. WEB DASHBOARD ─────────────────────────────────────────────────
    pdf.add_page()
    pdf.section_title("10", "Web Dashboard")
    pdf.body_text(
        "Orion dilengkapi web dashboard berbasis FastAPI yang berjalan di localhost:8000. "
        "Dashboard menampilkan data real-time dari engine yang sama persis dengan !signal di Discord."
    )

    pdf.sub_title("Fitur Dashboard")
    dash_features = [
        "Tabel 60 saham watchlist: harga, % change, signal, score 0-100, confluence 0-12",
        "Macro bar: IHSG, USD/IDR, Gold, Oil dengan border warna sesuai arah pergerakan",
        "Market Regime banner: BULL/BEAR/KOREKSI/SIDEWAYS + EMA50/200/ADX",
        "Summary bar: jumlah STRONG BUY, BUY, NETRAL, SELL, STRONG SELL",
        "Filter sektor: Perbankan, Energi, Industri, Telko, Consumer, Emas, Properti",
        "Search: cari kode saham",
        "Sort: klik header kolom untuk sort (ascending/descending)",
        "Indikator per saham: RSI, ADX, Vol Ratio, EMA50/200 trend, Supertrend, MACD Histogram",
        "Skeleton loading: placeholder animasi saat data dimuat",
        "Market status: indikator BURSA BUKA/TUTUP di header",
        "Auto-refresh setiap 5 menit dengan countdown",
        "Cache 5 menit: tidak membebani yfinance",
    ]
    for f in dash_features:
        pdf.bullet(f)

    pdf.ln(2)
    pdf.sub_title("Arsitektur Dashboard")
    pdf.body_text(
        "Dashboard berjalan sebagai proses terpisah dari bot Discord:\n"
        "- server.py import generate_signal() langsung dari bot.py\n"
        "- Logika signal 100% identik dengan !signal di Discord\n"
        "- Data dari yfinance, bukan dari bot Discord\n"
        "- Jika dashboard crash, bot tetap jalan (dan sebaliknya)"
    )
    pdf.code_block(
        "dashboard/\n"
        "  server.py          # FastAPI backend + API endpoints\n"
        "  static/\n"
        "    style.css         # Styling (dark theme)\n"
        "    app.js            # Logika frontend\n"
        "  templates/\n"
        "    index.html         # Struktur HTML"
    )

    pdf.ln(2)
    pdf.sub_title("API Endpoints")
    w8 = [50, 140]
    apis = [
        ("GET /", "Halaman dashboard (HTML)"),
        ("GET /api/macro", "Data makro: IHSG, USD/IDR, Gold, Oil"),
        ("GET /api/regime", "Market regime IHSG"),
        ("GET /api/signal/{code}", "Signal detail satu saham"),
        ("GET /api/scan?sektor=X", "Scan semua saham (atau per sektor)"),
        ("GET /api/watchlist", "Daftar watchlist per sektor"),
        ("GET /api/prices", "Batch harga semua saham"),
        ("GET /api/status", "Status server + jumlah cache"),
    ]
    pdf.table_row(["Endpoint", "Deskripsi"], w8, bold=True, fill=True)
    for a in apis:
        pdf.table_row(a, w8)

    # ── 11. JADWAL ────────────────────────────────────────────────────────
    pdf.add_page()
    pdf.section_title("11", "Jadwal Otomatis (WIB)")
    pdf.body_text(
        "Bot menjalankan tugas otomatis pada jam-jam berikut (semua dalam WIB/Asia/Jakarta). "
        "Tugas ini dikirim ke channel yang sudah dikonfigurasi di .env."
    )

    w9 = [35, 50, 105]
    schedule = [
        ("07:30", "Harian", "Tip Pagi (rotasi: Makro/Fundamental/Teknikal/Mikro/Mindset)"),
        ("08:00", "Senin", "Weekly Lesson (topik berputar tiap minggu)"),
        ("08:30", "Senin", "Weekly Fundamental Brief (top undervalue)"),
        ("08:45", "Harian", "Morning Brief: IHSG, makro, top pick, news global+ID"),
        ("09:15", "Harian", "Auto Signal Scan (top 5 BUY ke SIGNAL_CHANNEL)"),
        ("09:00-16:00", "Harian", "Breakout Alert scan setiap 15 menit jam bursa"),
        ("12:15", "Harian", "Midday Brief: update sesi pagi"),
        ("15:45", "Harian", "Auto Signal Scan sore (top 5 BUY)"),
        ("16:15", "Harian", "Closing Brief: penutupan, watchlist besok, news emiten"),
        ("16:30", "Harian", "Evaluasi Journal: cek akurasi sinyal kemarin"),
    ]
    pdf.table_row(["Waktu", "Frekuensi", "Tugas"], w9, bold=True, fill=True)
    for s in schedule:
        pdf.table_row(s, w9)

    pdf.ln(2)
    pdf.info_box(
        "Jam Bursa IDX:",
        "Senin-Jumat: Sesi 1 (09:00-12:00) | Sesi 2 (13:30-16:00). Sabtu-Minggu: Tutup."
    )

    # ── 12. WATCHLIST ─────────────────────────────────────────────────────
    pdf.add_page()
    pdf.section_title("12", "Watchlist & Sektor")
    pdf.body_text("Bot melacak 60 saham di 9 sektor utama BEI/IDX:")

    sectors = {
        "Perbankan (6)": "BBCA, BBRI, BMRI, BBNI, BBTN, BRIS",
        "Energi & Tambang (15)": "ADRO, AADI, BUMI, PTBA, MEDC, ITMG, INCO, RAJA, PGEO, PTRO, BIPI, DEWA, ENRG, HRUM, CUAN",
        "Industri (5)": "ASII, UNTR, SMSM, SMGR, INTP",
        "Telko & Teknologi (5)": "TLKM, EXCL, GOTO, EMTK, MTEL",
        "Consumer & Ritel (10)": "ICBP, INDF, AMRT, UNVR, MAPI, ACES, SIDO, KLBF, MINA, TAPG",
        "Emas & Mineral (8)": "ARCI, EMAS, BRMS, ANTM, HRTA, MBMA, NCKL, PSAB",
        "EBT & Renewables (4)": "BREN, TPIA, PGAS, PGEO",
        "Properti (5)": "BSDE, PWON, PANI, SMRA, BUVA",
        "Keuangan (4)": "BBTN, PNLF, ADMF, PADI",
    }
    for sector, stocks in sectors.items():
        pdf.sub_title(sector)
        pdf.body_text(stocks)

    pdf.ln(2)
    pdf.body_text(
        "Bot juga mengenali IDX30 dan LQ45 sebagai argument untuk command scan dan swing. "
        "Contoh: !swing idx30, !swing lq45, !scan perbankan."
    )

    # ── 13. STRUKTUR PROJECT ──────────────────────────────────────────────
    pdf.add_page()
    pdf.section_title("13", "Struktur Project")
    pdf.code_block(
        "signalbot-idx/\n"
        "  bot.py                 # Bot Discord - semua logika (~7000+ baris)\n"
        "  run.sh                 # Launcher: bot + dashboard sekaligus\n"
        "  requirements.txt       # Dependencies Python\n"
        "  .env                   # Token & channel IDs (tidak di-commit)\n"
        "  .env.example           # Template .env\n"
        "  .gitignore\n"
        "  CLAUDE.md              # Instruksi AI assistant\n"
        "  README.md              # Dokumentasi project\n"
        "  README_JOURNAL.md      # Dokumentasi fitur journal\n"
        "  dashboard/\n"
        "    server.py            # FastAPI web dashboard\n"
        "    static/\n"
        "      style.css          # Styling dashboard\n"
        "      app.js             # Logika frontend dashboard\n"
        "    templates/\n"
        "      index.html         # Struktur HTML dashboard\n"
        "  data/\n"
        "    signals.db           # Signal journal SQLite\n"
        "  venv/                  # Virtual environment"
    )

    pdf.ln(2)
    pdf.sub_title("Arsitektur bot.py")
    pdf.body_text("Seluruh logika bot berada dalam satu file bot.py (~7000+ baris) dengan pembagian:")

    w10 = [35, 155]
    sections = [
        ("Baris 1-615", "Config: watchlist 60 saham, IDX30/LQ45, tips/lessons, env vars"),
        ("618-810", "Data fetchers: get_df(), get_price(), get_macro(), RSS news"),
        ("817-995", "Indikator teknikal: RSI, MACD, BB, Stoch, ADX, ATR, OBV, MFI, CMF, dll"),
        ("998-1590", "Chart pattern detection: Double Top/Bottom, Triangle, H&S, Channel, dll"),
        ("1643-2400", "Chart generators: pattern chart, full chart"),
        ("2401-2575", "Breakout detection, swing analysis"),
        ("2913-3115", "Signal & regime: generate_signal(), get_market_regime()"),
        ("3197-3735", "UI components, embed builders, fundamental analysis"),
        ("3784-3912", "Auto broadcast: morning, midday, closing brief"),
        ("3915-6215", "Semua Discord commands (!signal, !chart, !fa, dll)"),
        ("6221-6356", "Background loops + error handler + bot.run()"),
    ]
    pdf.table_row(["Baris", "Isi"], w10, bold=True, fill=True)
    for s in sections:
        pdf.table_row(s, w10)

    # ── 14. FAQ ───────────────────────────────────────────────────────────
    pdf.add_page()
    pdf.section_title("14", "FAQ & Troubleshooting")

    faqs = [
        ("Bot tidak mau start / DISCORD_TOKEN error",
         "Pastikan file .env ada dan berisi DISCORD_TOKEN yang valid. "
         "Cek di Discord Developer Portal apakah token belum expired."),
        ("Data harga tidak update / menunjukkan harga kemarin",
         "yfinance menggunakan data delayed ~15 menit. Di luar jam bursa (09:00-16:00 WIB), "
         "data yang ditampilkan adalah close hari sebelumnya. Ini normal."),
        ("!signal menunjukkan SKIP (Gorengan) atau SKIP (Data Kurang)",
         "Bot memfilter saham dengan harga < Rp 50 (gorengan) atau data historis < 100 bar. "
         "Ini adalah quality filter untuk mencegah signal unreliable."),
        ("Dashboard Internal Server Error",
         "Jalankan: pip install -r requirements.txt (pastikan fastapi, uvicorn, jinja2 terinstall). "
         "Cek error di terminal uvicorn."),
        ("Dashboard menampilkan harga yang sama untuk banyak saham",
         "Ini terjadi jika yfinance kena rate-limit. Tunggu cache 5 menit expire lalu refresh."),
        ("Bot tidak mengirim broadcast otomatis",
         "Pastikan BRIEF_CHANNEL_ID, EDU_CHANNEL_ID, dan ALERT_CHANNEL_ID sudah diisi di .env. "
         "Bot harus online pada jam yang dijadwalkan."),
        ("Command !swing tidak menemukan saham apapun",
         "!swing hanya menampilkan saham yang LOLOS filter swing (RSI 35-65, Supertrend bull, "
         "volume di atas rata-rata, dll). Jika tidak ada yang lolos, berarti tidak ada setup saat ini."),
        ("Apakah sinyal bot bisa dipercaya untuk trading?",
         "Bot ini dibuat untuk EDUKASI. Sinyal bukan rekomendasi investasi resmi. "
         "Selalu lakukan riset mandiri (DYOR), gunakan risk management, dan jangan all-in."),
    ]

    for q, a in faqs:
        pdf.sub_title(f"Q: {q}")
        pdf.body_text(f"A: {a}")
        pdf.ln(1)

    # ── OUTPUT ────────────────────────────────────────────────────────────
    output = "SignalBot_IDX_Guide.pdf"
    pdf.output(output)
    print(f"PDF berhasil di-generate: {output}")
    print(f"Total halaman: {pdf.page_no()}")


if __name__ == "__main__":
    build_pdf()
