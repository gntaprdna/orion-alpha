#!/usr/bin/env python3
"""
Generate Orion — Quantitative Analysis Presentation PDF
Menggabungkan penjelasan model analisis kuantitatif + detail 20 swing setup.

Usage: python generate_quant_presentation.py
Output: Orion_Quantitative_Presentation.pdf
"""
from fpdf import FPDF
from datetime import datetime


class PresentationPDF(FPDF):
    def __init__(self):
        super().__init__()
        self.set_auto_page_break(auto=True, margin=22)

    def header(self):
        if self.page_no() > 1:
            self.set_font("Helvetica", "I", 8)
            self.set_text_color(130, 130, 130)
            self.cell(0, 8, "Orion - Quantitative Analysis Engine", align="L")
            self.cell(0, 8, f"Hal. {self.page_no()}", align="R", new_x="LMARGIN", new_y="NEXT")
            self.set_draw_color(200, 200, 200)
            self.line(10, 14, 200, 14)
            self.ln(3)

    def footer(self):
        self.set_y(-14)
        self.set_font("Helvetica", "I", 7)
        self.set_text_color(160, 160, 160)
        self.cell(0, 10, "Orion - Bukan rekomendasi investasi resmi. DYOR.", align="C")

    def section_title(self, title, add_line=True):
        self.ln(5)
        self.set_font("Helvetica", "B", 14)
        self.set_text_color(25, 100, 190)
        self.cell(0, 9, title, new_x="LMARGIN", new_y="NEXT")
        if add_line:
            self.set_draw_color(25, 100, 190)
            self.line(10, self.get_y(), 200, self.get_y())
        self.ln(3)

    def setup_header(self, number, name, direction, holding):
        self.ln(4)
        # Badge direction
        if direction == "bullish":
            self.set_fill_color(27, 150, 80)
        else:
            self.set_fill_color(200, 50, 50)
        self.set_text_color(255, 255, 255)
        self.set_font("Helvetica", "B", 8)
        badge = "BULLISH" if direction == "bullish" else "BEARISH"
        self.cell(18, 6, badge, fill=True, align="C")
        self.set_text_color(30, 30, 30)
        self.set_font("Helvetica", "B", 12)
        self.cell(0, 6, f"  {number}. {name}", new_x="LMARGIN", new_y="NEXT")
        self.set_font("Helvetica", "I", 9)
        self.set_text_color(100, 100, 100)
        self.cell(0, 5, f"     Holding: {holding} hari trading", new_x="LMARGIN", new_y="NEXT")
        self.set_draw_color(220, 220, 220)
        self.line(10, self.get_y(), 200, self.get_y())
        self.ln(2)

    def desc_text(self, text):
        self.set_font("Helvetica", "B", 10)
        self.set_text_color(50, 50, 50)
        self.cell(0, 5.5, "Apa itu:", new_x="LMARGIN", new_y="NEXT")
        self.set_font("Helvetica", "", 10)
        self.set_text_color(70, 70, 70)
        self.multi_cell(0, 5.2, text)
        self.ln(1)

    def conditions_title(self):
        self.set_font("Helvetica", "B", 10)
        self.set_text_color(50, 50, 50)
        self.cell(0, 5.5, "Kondisi yang diperiksa:", new_x="LMARGIN", new_y="NEXT")

    def bullet(self, text, indent=0, bold_prefix=None):
        self.set_font("Helvetica", "", 9.5)
        self.set_text_color(70, 70, 70)
        x = 14 + indent
        self.set_x(x)
        self.cell(5, 5.2, "-")
        if bold_prefix:
            self.set_font("Helvetica", "B", 9.5)
            self.cell(0, 5.2, bold_prefix, new_x="LMARGIN", new_y="NEXT")
            self.set_x(19 + indent)
            self.set_font("Helvetica", "", 9.5)
            self.multi_cell(175 - indent, 5.2, text)
        else:
            self.multi_cell(185 - indent, 5.2, text)
        self.ln(0.3)

    def logic_box(self, text):
        self.ln(2)
        self.set_fill_color(240, 245, 255)
        self.set_draw_color(180, 200, 230)
        y = self.get_y()
        lines = text.split("\n")
        est_h = len(lines) * 5.2 + 8
        if y + est_h > 268:
            self.add_page()
            y = self.get_y()
        self.rect(10, y, 190, est_h, style="DF")
        self.set_xy(14, y + 3)
        self.set_font("Helvetica", "B", 9)
        self.set_text_color(40, 80, 140)
        self.cell(0, 5, "Logika:", new_x="LMARGIN", new_y="NEXT")
        self.set_x(14)
        self.set_font("Helvetica", "", 9)
        self.set_text_color(50, 70, 100)
        self.multi_cell(182, 5.2, text)
        self.set_y(y + est_h + 3)

    def body_text(self, text):
        self.set_font("Helvetica", "", 10)
        self.set_text_color(65, 65, 65)
        self.multi_cell(0, 5.5, text)
        self.ln(2)

    def sub_title(self, title):
        self.ln(3)
        self.set_font("Helvetica", "B", 11)
        self.set_text_color(40, 40, 40)
        self.cell(0, 7, title, new_x="LMARGIN", new_y="NEXT")
        self.ln(1)

    def info_box(self, text, color="blue"):
        if color == "yellow":
            self.set_fill_color(255, 250, 220)
            self.set_draw_color(220, 180, 50)
            self.set_text_color(100, 70, 0)
        else:
            self.set_fill_color(230, 240, 255)
            self.set_draw_color(150, 190, 230)
            self.set_text_color(30, 60, 120)
        y = self.get_y()
        lines = text.split("\n")
        est_h = len(lines) * 5.5 + 8
        if y + est_h > 268:
            self.add_page()
            y = self.get_y()
        self.rect(10, y, 190, est_h, style="DF")
        self.set_xy(14, y + 4)
        self.set_font("Helvetica", "", 9.5)
        self.multi_cell(182, 5.5, text)
        self.set_y(y + est_h + 3)

    def table_header(self, cols, widths):
        self.set_fill_color(25, 100, 190)
        self.set_text_color(255, 255, 255)
        self.set_font("Helvetica", "B", 9)
        for col, w in zip(cols, widths):
            self.cell(w, 7, col, border=1, fill=True, align="C")
        self.ln()

    def table_row(self, cols, widths, alt=False):
        if alt:
            self.set_fill_color(240, 245, 252)
        else:
            self.set_fill_color(255, 255, 255)
        self.set_text_color(50, 50, 50)
        self.set_font("Helvetica", "", 8.5)
        for col, w in zip(cols, widths):
            self.cell(w, 6, str(col), border=1, fill=True)
        self.ln()


def build_pdf():
    pdf = PresentationPDF()

    # ══════════════════════════════════════════════════════════════════════
    # COVER
    # ══════════════════════════════════════════════════════════════════════
    pdf.add_page()
    pdf.ln(40)
    pdf.set_font("Helvetica", "B", 34)
    pdf.set_text_color(25, 100, 190)
    pdf.cell(0, 14, "Orion Alpha", align="C", new_x="LMARGIN", new_y="NEXT")

    pdf.set_font("Helvetica", "", 15)
    pdf.set_text_color(90, 90, 90)
    pdf.cell(0, 9, "Quantitative Analysis Engine", align="C", new_x="LMARGIN", new_y="NEXT")
    pdf.ln(4)

    pdf.set_draw_color(25, 100, 190)
    pdf.set_line_width(0.8)
    pdf.line(60, pdf.get_y(), 150, pdf.get_y())
    pdf.set_line_width(0.2)
    pdf.ln(10)

    pdf.set_font("Helvetica", "", 11)
    pdf.set_text_color(80, 80, 80)
    pdf.cell(0, 7, "Panduan Teknis: Cara Kerja Sistem Analisis Saham IDX", align="C", new_x="LMARGIN", new_y="NEXT")
    pdf.ln(3)
    pdf.cell(0, 7, "12 Indikator Teknikal  |  20 Swing Setup  |  Scoring Berbasis Aturan", align="C", new_x="LMARGIN", new_y="NEXT")
    pdf.cell(0, 7, "Market Regime  |  Analisis Fundamental  |  Position Sizing", align="C", new_x="LMARGIN", new_y="NEXT")
    pdf.ln(50)

    pdf.set_font("Helvetica", "I", 9)
    pdf.set_text_color(160, 160, 160)
    pdf.cell(0, 6, f"Dibuat: {datetime.now().strftime('%d %B %Y')}", align="C", new_x="LMARGIN", new_y="NEXT")
    pdf.cell(0, 6, "Data: yfinance (delay ~15 menit)  |  Bukan rekomendasi investasi resmi", align="C", new_x="LMARGIN", new_y="NEXT")

    # ══════════════════════════════════════════════════════════════════════
    # DAFTAR ISI
    # ══════════════════════════════════════════════════════════════════════
    pdf.add_page()
    pdf.set_font("Helvetica", "B", 18)
    pdf.set_text_color(25, 100, 190)
    pdf.cell(0, 12, "Daftar Isi", new_x="LMARGIN", new_y="NEXT")
    pdf.set_draw_color(25, 100, 190)
    pdf.line(10, pdf.get_y(), 200, pdf.get_y())
    pdf.ln(5)

    toc = [
        ("I",    "Apa itu Orion?"),
        ("II",   "Arsitektur Sistem"),
        ("III",  "12 Indikator Teknikal"),
        ("IV",   "Sistem Scoring Signal (Confluence)"),
        ("V",    "Deteksi Market Regime"),
        ("VI",   "Entry, Stop Loss, Take Profit, Position Sizing"),
        ("VII",  "Analisis Fundamental (Scoring 0-100)"),
        ("VIII", "Signal Journal & Win Rate"),
        ("IX",   "20 Swing Setup - Detail Lengkap"),
        ("  ",   "Bullish Setups (17)"),
        ("  ",   "Bearish Setups (3)"),
        ("X",    "Cara Bot Memilih Setup"),
        ("XI",   "Ringkasan & Disclaimer"),
    ]
    for num, title in toc:
        pdf.set_font("Helvetica", "B" if num.strip() else "", 11)
        pdf.set_text_color(50, 50, 50)
        pdf.cell(14, 7, num)
        pdf.set_text_color(25, 100, 190)
        pdf.set_font("Helvetica", "", 11)
        pdf.cell(0, 7, title, new_x="LMARGIN", new_y="NEXT")

    # ══════════════════════════════════════════════════════════════════════
    # I. APA ITU ORION?
    # ══════════════════════════════════════════════════════════════════════
    pdf.add_page()
    pdf.section_title("I. Apa itu Orion?")

    pdf.body_text(
        "Orion adalah alat analisis kuantitatif berbasis aturan (rule-based quantitative "
        "analysis tool) untuk pasar saham Indonesia (BEI/IDX). Bot ini BUKAN menggunakan AI atau "
        "machine learning - tidak ada model yang dilatih, tidak ada neural network, tidak ada prediksi "
        "berbasis data historis yang 'dipelajari'. Semua keputusan diambil berdasarkan aturan teknikal "
        "yang deterministik dan terukur."
    )

    pdf.info_box(
        "Prinsip dasar: Jika kondisi A terpenuhi DAN kondisi B terpenuhi DAN kondisi C terpenuhi, "
        "maka sinyal X dihasilkan dengan kekuatan Y%. Tidak ada 'kotak hitam' - setiap output "
        "dapat ditelusuri kembali ke kondisi spesifik yang memicunya.",
        color="blue"
    )

    pdf.sub_title("Kemampuan Bot")
    items = [
        "Tracking 60+ saham di 9 sektor BEI/IDX secara real-time (data delay ~15 menit via yfinance)",
        "Menganalisis 12+ indikator teknikal secara bersamaan dan menghasilkan skor keselarasan (confluence)",
        "Mendeteksi 20 jenis swing setup dengan scoring kualitas 0-100",
        "Membaca kondisi market IHSG (Bull/Bear/Sideways) dan menyesuaikan rekomendasi",
        "Menganalisis fundamental saham: valuasi, profitabilitas, kesehatan keuangan, pertumbuhan",
        "Menghitung Entry, Stop Loss, Take Profit, dan ukuran posisi secara otomatis",
        "Menyimpan histori sinyal dan menghitung win rate aktual berbasis entry yang benar-benar tersentuh",
        "Broadcast otomatis swing setup ke user Pro setiap 15 menit saat jam bursa",
    ]
    for item in items:
        pdf.bullet(item)

    pdf.sub_title("Batasan yang Perlu Dipahami")
    limits = [
        "Data yfinance delay ~15 menit - bukan real-time tick data",
        "Sinyal bersifat heuristik, bukan prediksi - tidak ada jaminan akurasi",
        "Bot tidak mempertimbangkan faktor makroekonomi global, kebijakan bank sentral, atau sentimen berita",
        "Optimized untuk swing trading (5-45 hari), bukan day trading atau investasi jangka panjang",
        "Tidak cocok untuk saham dengan likuiditas sangat rendah (volume < 500 juta/hari)",
    ]
    for item in limits:
        pdf.bullet(item)

    # ══════════════════════════════════════════════════════════════════════
    # II. ARSITEKTUR
    # ══════════════════════════════════════════════════════════════════════
    pdf.add_page()
    pdf.section_title("II. Arsitektur Sistem")

    pdf.body_text(
        "Bot dibangun dengan arsitektur modular berlapis. Semua logika analisis berada di lapisan "
        "core/ yang bebas dari dependensi platform manapun. Tiga interface (Discord, Telegram, "
        "Web Dashboard) mengonsumsi core/ secara langsung."
    )

    pdf.sub_title("Alur Data & Proses")
    steps = [
        ("yfinance API", "Ambil OHLCV + data fundamental saham (.JK suffix untuk IDX)"),
        ("core/data.py", "Bersihkan dan validasi data, handle missing values"),
        ("core/indicators.py", "Hitung 12+ indikator teknikal dari OHLCV"),
        ("core/market.py", "Deteksi regime IHSG, hitung adaptive weights"),
        ("core/swing_setups.py", "Jalankan 20 setup detector, beri quality score"),
        ("core/swing.py", "Pilih setup terbaik, hitung Entry/SL/TP"),
        ("core/signal_engine.py", "Gabungkan semua: confluence score, label sinyal, output final"),
        ("Interface", "Format dan kirim ke Discord/Telegram/Dashboard"),
    ]
    pdf.set_font("Helvetica", "B", 9)
    pdf.set_fill_color(25, 100, 190)
    pdf.set_text_color(255, 255, 255)
    pdf.cell(45, 7, "Komponen", border=1, fill=True, align="C")
    pdf.cell(0, 7, "Fungsi", border=1, fill=True, align="C")
    pdf.ln()
    for i, (comp, func) in enumerate(steps):
        alt = (i % 2 == 0)
        if alt:
            pdf.set_fill_color(240, 245, 252)
        else:
            pdf.set_fill_color(255, 255, 255)
        pdf.set_text_color(50, 50, 50)
        pdf.set_font("Helvetica", "B", 9)
        pdf.cell(45, 6.5, comp, border=1, fill=True)
        pdf.set_font("Helvetica", "", 9)
        pdf.cell(0, 6.5, func, border=1, fill=True)
        pdf.ln()

    pdf.ln(4)
    pdf.sub_title("Dependency Flow (tanpa circular import)")
    pdf.code_block = lambda t: None  # disable helper
    pdf.set_font("Courier", "", 9)
    pdf.set_fill_color(240, 240, 245)
    flow_text = (
        "config -> data -> indicators -> patterns -> swing_helpers\n"
        "                           -> market -> swing_helpers\n"
        "                                     -> swing_setups -> swing\n"
        "                                                     -> signal_engine\n"
        "                                                          ^-- fundamental, journal, charts, backtest"
    )
    y = pdf.get_y()
    lines = flow_text.split("\n")
    h = len(lines) * 5.5 + 8
    pdf.rect(10, y, 190, h, style="F")
    pdf.set_xy(14, y + 3)
    pdf.set_text_color(40, 40, 100)
    for line in flow_text.split("\n"):
        pdf.cell(0, 5.5, line, new_x="LMARGIN", new_y="NEXT")
        pdf.set_x(14)
    pdf.ln(8)

    # ══════════════════════════════════════════════════════════════════════
    # III. 12 INDIKATOR TEKNIKAL
    # ══════════════════════════════════════════════════════════════════════
    pdf.add_page()
    pdf.section_title("III. 12 Indikator Teknikal")

    pdf.body_text(
        "Setiap analisis saham menggunakan 12 indikator teknikal yang dihitung dari data OHLCV. "
        "Indikator-indikator ini dikelompokkan berdasarkan fungsinya:"
    )

    groups = [
        ("TREND", [
            ("EMA 20/50/100/200", "Exponential Moving Average. Stack EMA (20>50>100>200) = uptrend kuat. "
             "Digunakan sebagai dynamic support/resistance dan filter tren. EMA200 = institutional level."),
            ("MACD (12,26,9)", "Moving Average Convergence Divergence. Histogram positif = momentum bullish, "
             "negatif = bearish. Signal line crossover = perubahan arah. Divergence dengan harga = warning."),
            ("Supertrend (10,3)", "Indikator trend-following berbasis ATR. Nilai +1 = harga di atas = bullish, "
             "-1 = harga di bawah = bearish. Flip (berganti tanda) = setup Supertrend Flip."),
            ("Ichimoku Cloud", "Sistem 5-garis Jepang: Tenkan (9), Kijun (26), Senkou A/B (cloud), Chikou. "
             "Harga di atas cloud = bullish. Tenkan > Kijun = momentum bullish (TK cross)."),
        ]),
        ("MOMENTUM", [
            ("RSI (14)", "Relative Strength Index. Nilai 0-100. < 30 = oversold (potensi beli), "
             "> 70 = overbought (hati-hati). Divergence: harga baru low tapi RSI lebih tinggi = bullish divergence."),
            ("Stochastic (14,3,3)", "Oscillator momentum. %K dan %D. Crossover di zona oversold < 20 = "
             "sinyal beli. Di overbought > 80 = sinyal jual. Lebih responsif dari RSI."),
            ("StochRSI", "RSI dari RSI - lebih sensitif untuk divergence jangka pendek. "
             "Digunakan sebagai konfirmasi tambahan di swing setup."),
            ("ADX (14)", "Average Directional Index. Mengukur KEKUATAN tren (bukan arah). "
             "< 20 = range/sideways, 20-40 = tren sedang, > 40 = tren kuat. Penting untuk filter setup."),
        ]),
        ("VOLATILITAS", [
            ("ATR (14)", "Average True Range. Mengukur volatilitas rata-rata harga. Digunakan untuk: "
             "menentukan SL (1.5-2x ATR dari entry), lebar entry zone, filter breakout palsu."),
            ("Bollinger Bands (20,2)", "Upper/Middle/Lower band. BB squeeze = volatilitas rendah sebelum "
             "ledakan. Harga touch lower BB + RSI oversold = potensi reversal. Width < avg = squeeze."),
        ]),
        ("VOLUME / ALIRAN DANA", [
            ("OBV (On Balance Volume)", "Akumulasi volume berdasarkan arah harga. OBV naik saat harga "
             "sideways = akumulasi diam-diam (Accumulation Zone setup). Konfirmasi tren."),
            ("MFI (Money Flow Index, 14)", "RSI berbasis volume - mengukur tekanan beli/jual dengan "
             "mempertimbangkan volume. < 20 = oversold, > 80 = overbought. Lebih akurat dari RSI murni."),
            ("CMF (Chaikin Money Flow, 20)", "Aliran uang bersih: positif = net inflow, negatif = "
             "net outflow. Digunakan di Accumulation Zone, BB Squeeze, Reversal setups."),
        ]),
    ]

    for group_name, indicators in groups:
        pdf.set_font("Helvetica", "B", 10)
        pdf.set_text_color(25, 100, 190)
        pdf.cell(0, 7, f"Kelompok: {group_name}", new_x="LMARGIN", new_y="NEXT")
        for name, desc in indicators:
            pdf.set_font("Helvetica", "B", 9.5)
            pdf.set_text_color(40, 40, 40)
            pdf.cell(0, 5.5, f"  * {name}", new_x="LMARGIN", new_y="NEXT")
            pdf.set_font("Helvetica", "", 9)
            pdf.set_text_color(70, 70, 70)
            pdf.set_x(14)
            pdf.multi_cell(0, 5, desc)
            pdf.ln(1)
        pdf.ln(2)

    # Pola Chart
    pdf.sub_title("Pola Chart Tambahan (core/patterns.py)")
    pdf.body_text(
        "Selain 12 indikator di atas, bot juga mendeteksi pola chart secara geometris dari "
        "peak dan trough (puncak dan lembah) harga:"
    )
    patterns = [
        "Double Top / Double Bottom - pola pembalikan berbasis dua puncak/lembah yang setinggi",
        "Head & Shoulders / Inverse H&S - pola pembalikan tiga puncak",
        "Cup & Handle - pola akumulasi berbentuk mangkuk",
        "Flag & Pennant - pola continuation setelah kenaikan tajam",
        "Ascending / Descending Triangle - pola konsolidasi dengan arah breakout terindikasi",
        "Wedge - Rising/Falling Wedge untuk identifikasi konvergensi harga",
    ]
    for p in patterns:
        pdf.bullet(p)

    # ══════════════════════════════════════════════════════════════════════
    # IV. SISTEM SCORING
    # ══════════════════════════════════════════════════════════════════════
    pdf.add_page()
    pdf.section_title("IV. Sistem Scoring Signal (Confluence)")

    pdf.body_text(
        "Hasil dari setiap indikator dikombinasikan menjadi satu skor keselarasan (confluence score). "
        "Prinsip: semakin banyak indikator yang searah, semakin kuat sinyal. Ini disebut confluence - "
        "konfluensi atau pertemuan sinyal."
    )

    pdf.sub_title("Cara Scoring Bekerja")
    pdf.body_text(
        "Setiap indikator berkontribusi poin positif atau negatif ke total skor:\n"
        "  +2 poin: sinyal sangat bullish (contoh: RSI < 30 + MACD cross positif)\n"
        "  +1 poin: sinyal bullish ringan\n"
        "  -1 poin: sinyal bearish ringan\n"
        "  -2 poin: sinyal sangat bearish"
    )
    pdf.body_text(
        "Total skor dijumlahkan dari 12 kontributor, menghasilkan confluence score 0-12. "
        "Skor dikonversi ke label sinyal:"
    )

    labels = [
        (">= 8", "STRONG BUY", "Hampir semua indikator bullish"),
        ("6 - 7", "BUY", "Mayoritas indikator bullish"),
        ("4 - 5", "NETRAL", "Indikator campur, tidak ada sinyal kuat"),
        ("2 - 3", "SELL", "Mayoritas indikator bearish"),
        ("<= 1", "STRONG SELL", "Hampir semua indikator bearish"),
    ]
    pdf.table_header(["Skor", "Label", "Interpretasi"], [25, 40, 125])
    for i, (score, label, interp) in enumerate(labels):
        pdf.table_row([score, label, interp], [25, 40, 125], alt=(i % 2 == 0))

    pdf.ln(5)
    pdf.sub_title("Adaptive Weights per Market Regime")
    pdf.body_text(
        "Bobot setiap indikator BERUBAH tergantung kondisi market IHSG. Saat Bull market, "
        "indikator momentum (RSI, MACD) mendapat bobot lebih tinggi. Saat Bear market, "
        "indikator protektif (ATR, volume) lebih diprioritaskan. Saat Sideways, "
        "indikator range-bound (Bollinger Bands, Stochastic) lebih relevan."
    )

    pdf.info_box(
        "Contoh: RSI 45 di Bull market = kontribusi +1 (masih ada ruang naik).\n"
        "RSI 45 di Bear market = kontribusi 0 (tidak cukup oversold untuk counter-trend).\n"
        "Ini membuat sistem lebih adaptif daripada aturan statik.",
        color="blue"
    )

    # ══════════════════════════════════════════════════════════════════════
    # V. MARKET REGIME
    # ══════════════════════════════════════════════════════════════════════
    pdf.add_page()
    pdf.section_title("V. Deteksi Market Regime (IHSG)")

    pdf.body_text(
        "Sebelum menganalisis saham individual, bot membaca kondisi IHSG (Indeks Harga Saham Gabungan) "
        "sebagai konteks market. Kondisi ini disebut 'Market Regime' dan mempengaruhi semua analisis berikutnya."
    )

    pdf.sub_title("Empat Regime")
    regimes = [
        ("STRONG BULL", "IHSG > EMA20 > EMA50 > EMA200, MACD positif, ADX >= 25.",
         "Semua setup bullish aktif. Bobot momentum tinggi. Target lebih ambisius."),
        ("BULL",        "IHSG di atas EMA50 dan EMA200, tren umum positif.",
         "Setup bullish aktif normal. Bearish setup hanya yang sangat kuat."),
        ("SIDEWAYS",    "IHSG bergerak dalam range, ADX rendah (< 20), EMA berdekatan.",
         "Filter lebih ketat. Range-trading setup (BB Squeeze, Accumulation) lebih relevan."),
        ("BEAR",        "IHSG < EMA20 < EMA50, MACD negatif, tren turun dominan.",
         "Semua setup bullish mendapat quality penalty (-10 hingga -20 poin). Bearish setup diprioritaskan."),
    ]
    for regime, conditions, effect in regimes:
        pdf.set_font("Helvetica", "B", 10)
        pdf.set_text_color(25, 100, 190)
        pdf.cell(0, 6, f"Regime: {regime}", new_x="LMARGIN", new_y="NEXT")
        pdf.set_font("Helvetica", "", 9.5)
        pdf.set_text_color(70, 70, 70)
        pdf.set_x(14)
        pdf.multi_cell(0, 5.2, f"Kondisi: {conditions}")
        pdf.set_x(14)
        pdf.multi_cell(0, 5.2, f"Efek: {effect}")
        pdf.ln(2)

    pdf.info_box(
        "Contoh dampak regime: VCP setup dengan quality 72/100 di Bull market -> final quality 72.\n"
        "VCP setup yang sama di Bear market -> final quality 52 (penalty -20). Di bawah threshold\n"
        "broadcast (65), sinyal tidak dikirim ke user Pro. Ini mengurangi false signal saat pasar turun.",
        color="blue"
    )

    # ══════════════════════════════════════════════════════════════════════
    # VI. ENTRY / SL / TP / POSITION SIZING
    # ══════════════════════════════════════════════════════════════════════
    pdf.add_page()
    pdf.section_title("VI. Entry, Stop Loss, Take Profit, Position Sizing")

    pdf.sub_title("Entry Zone")
    pdf.body_text(
        "Setiap setup memberikan zona entry (bukan harga pasti) karena pasar tidak selalu "
        "memberikan harga ideal tepat saat sinyal muncul:\n"
        "  - Entry Zone Lo: batas bawah zona entry (harga ideal minimum)\n"
        "  - Entry Zone Hi: harga maksimum yang masih layak untuk masuk\n"
        "  - Actual Entry: harga saat sinyal dideteksi (worst-case entry)"
    )

    pdf.sub_title("Stop Loss (Chandelier Method)")
    pdf.body_text(
        "Stop Loss dihitung menggunakan metode Chandelier Exit: SL = swing_low - (ATR x multiplier). "
        "Multiplier bervariasi per setup (1.5x untuk setup agresif, 2.0-2.5x untuk setup konservatif). "
        "Swing low diambil dari low terendah dalam periode relevan setup tersebut."
    )
    pdf.body_text(
        "Prinsip: SL harus di bawah level yang secara logis 'membatalkan' thesis bullish. "
        "Jika harga turun ke swing low berarti struktur bullish sudah rusak."
    )

    pdf.sub_title("Take Profit Bertahap (3 Level)")
    tps = [
        ("TP1", "1.5x Risk dari Entry",  "Partial exit 30-50%. Setelah hit, SL digeser ke Entry (breakeven)."),
        ("TP2", "2.5x Risk dari Entry",  "Partial exit tambahan 30%. Setelah hit, SL digeser ke TP1."),
        ("TP3", "3.5-5x Risk dari Entry","Sisa posisi. Trail menggunakan Supertrend atau ATR trailing."),
    ]
    pdf.table_header(["Level", "Formula", "Aksi"], [20, 50, 120])
    for i, (level, formula, action) in enumerate(tps):
        pdf.table_row([level, formula, action], [20, 50, 120], alt=(i % 2 == 0))

    pdf.ln(5)
    pdf.sub_title("Risk:Reward Ratio")
    pdf.body_text(
        "R:R = (TP1 - Entry) / (Entry - SL). Bot hanya merekomendasikan setup dengan R:R >= 1.5 "
        "(minimal TP 1.5x lebih besar dari risiko). Setup dengan R:R < 1.5 tetap ditampilkan tapi "
        "dengan label peringatan."
    )

    pdf.sub_title("Position Sizing (/sizing command)")
    pdf.body_text(
        "Ukuran posisi dihitung berdasarkan modal dan persentase risiko yang diterima:"
    )
    pdf.body_text(
        "  Rumus: Lot = (Modal x %Risk) / (Entry - SL)\n"
        "  Contoh: Modal Rp 10.000.000, risk 2%, Entry 1.000, SL 950:\n"
        "  Lot = (10.000.000 x 0.02) / (1.000 - 950) = 200.000 / 50 = 4.000 lembar\n"
        "  Nilai posisi = 4.000 x 1.000 = Rp 4.000.000 (40% modal)"
    )

    scenarios = [
        ("Konservatif", "1% risk", "Posisi kecil, cocok saat market tidak jelas"),
        ("Normal",      "2% risk", "Standar swing trading profesional"),
        ("Agresif",     "4% risk", "Posisi besar, hanya untuk setup quality >= 80"),
    ]
    pdf.table_header(["Skenario", "% Risk", "Keterangan"], [40, 30, 120])
    for i, (sc, r, keterangan) in enumerate(scenarios):
        pdf.table_row([sc, r, keterangan], [40, 30, 120], alt=(i % 2 == 0))

    # ══════════════════════════════════════════════════════════════════════
    # VII. FUNDAMENTAL
    # ══════════════════════════════════════════════════════════════════════
    pdf.add_page()
    pdf.section_title("VII. Analisis Fundamental (Scoring 0-100)")

    pdf.body_text(
        "Selain analisis teknikal, bot menghitung skor fundamental saham dari 0 hingga 100. "
        "Skor ini mengukur 'kualitas' bisnis di balik saham tersebut."
    )

    categories = [
        ("Valuasi (30 poin)", [
            ("P/E Ratio",  "Price-to-Earnings. P/E rendah di bawah rata-rata sektor = murah. "
             "Negatif (rugi) = dikurangi. Dibandingkan dengan P/E rata-rata industri IDX."),
            ("P/B Ratio",  "Price-to-Book. P/B < 1 = harga di bawah nilai buku (potensial undervalue). "
             "P/B terlalu tinggi = premium berlebihan."),
            ("PEG Ratio",  "P/E dibagi growth EPS. PEG < 1 = valuasi murah relatif terhadap pertumbuhan. "
             "Metrik Warren Buffett untuk menilai 'fairness' valuasi."),
        ]),
        ("Profitabilitas (30 poin)", [
            ("ROE",        "Return on Equity. ROE > 15% = perusahaan efisien menggunakan modal sendiri. "
             "Konsisten ROE tinggi = moat kompetitif."),
            ("Net Margin", "Margin laba bersih. Semakin tinggi semakin baik. "
             "Dibandingkan threshold per sektor (perbankan berbeda dari consumer goods)."),
            ("ROA",        "Return on Assets. Efisiensi penggunaan total aset. > 5% dianggap baik."),
        ]),
        ("Kesehatan Keuangan (20 poin)", [
            ("Debt/Equity", "Rasio utang vs ekuitas. D/E < 0.5 = konservatif, D/E > 2 = leveraged tinggi. "
              "Penting saat suku bunga naik."),
            ("Current Ratio", "Aset lancar / Utang lancar. > 1.5 = likuiditas sehat. "
              "< 1 = potensi masalah bayar utang jangka pendek."),
        ]),
        ("Pertumbuhan (20 poin)", [
            ("EPS CAGR 3 tahun",     "Compound Annual Growth Rate laba per saham. "
             "EPS CAGR > 15% per tahun = pertumbuhan kuat."),
            ("Revenue CAGR 3 tahun", "Pertumbuhan pendapatan. Revenue stagnant dengan EPS naik "
             "bisa berarti efisiensi, tapi tanpa revenue growth sustain sulit."),
        ]),
    ]

    for cat, metrics in categories:
        pdf.set_font("Helvetica", "B", 10)
        pdf.set_text_color(25, 100, 190)
        pdf.cell(0, 6.5, cat, new_x="LMARGIN", new_y="NEXT")
        for name, desc in metrics:
            pdf.set_font("Helvetica", "B", 9.5)
            pdf.set_text_color(40, 40, 40)
            pdf.cell(0, 5.5, f"  * {name}", new_x="LMARGIN", new_y="NEXT")
            pdf.set_font("Helvetica", "", 9)
            pdf.set_text_color(70, 70, 70)
            pdf.set_x(14)
            pdf.multi_cell(0, 5, desc)
            pdf.ln(0.5)
        pdf.ln(2)

    pdf.sub_title("Graham Number")
    pdf.body_text(
        "Selain scoring 0-100, bot menghitung Graham Number - formula Benjamin Graham untuk "
        "mengestimasi nilai intrinsik saham:\n\n"
        "  Graham Number = sqrt(22.5 x EPS x Book Value per Share)\n\n"
        "Jika harga pasar < Graham Number = potensial undervalue (margin of safety positif). "
        "Semakin besar selisih = semakin besar margin keamanan."
    )

    # ══════════════════════════════════════════════════════════════════════
    # VIII. SIGNAL JOURNAL & WIN RATE
    # ══════════════════════════════════════════════════════════════════════
    pdf.add_page()
    pdf.section_title("VIII. Signal Journal & Win Rate")

    pdf.body_text(
        "Bot menyimpan setiap sinyal yang dihasilkan ke database SQLite. Setelah 10 hari, "
        "sistem mengevaluasi apakah sinyal tersebut menghasilkan profit atau tidak."
    )

    pdf.sub_title("Alur Evaluasi Sinyal")
    steps = [
        "Sinyal BUY/SELL dihasilkan dan disimpan ke journal dengan status 'pending'",
        "Setiap hari (Senin-Jumat), sistem mengecek harga OHLC saham-saham pending",
        "VALIDASI ENTRY: sinyal hanya dievaluasi jika harga pernah menyentuh zona entry (toleransi +-1%)",
        "Jika entry tidak pernah tersentuh dalam 10 hari: outcome = 'no_entry' (tidak dihitung di win rate)",
        "Jika entry tersentuh: baru cek apakah TP1/TP2/SL tersentuh",
        "Outcome TP1 atau TP2 = WIN, outcome SL = LOSS, expired tanpa hit = dianggap flat",
    ]
    for i, step in enumerate(steps, 1):
        pdf.set_font("Helvetica", "", 9.5)
        pdf.set_text_color(70, 70, 70)
        pdf.set_x(12)
        pdf.cell(8, 5.5, f"{i}.")
        pdf.multi_cell(170, 5.5, step)
        pdf.ln(0.5)

    pdf.ln(3)
    pdf.info_box(
        "Mengapa validasi entry penting?\n"
        "Tanpa validasi ini, sinyal yang harga entrynya tidak pernah tersentuh akan ikut dihitung.\n"
        "Misalnya: BUY di 1000, harga langsung turun ke 800 tanpa menyentuh 1000.\n"
        "Tanpa validasi = dihitung LOSS (tidak adil). Dengan validasi = no_entry (dikecualikan).\n"
        "Win rate menjadi lebih akurat karena hanya menghitung trade yang benar-benar terjadi.",
        color="yellow"
    )

    pdf.sub_title("Metrik Win Rate")
    metrics = [
        ("Win Rate",       "Jumlah WIN / (WIN + LOSS) x 100%"),
        ("Avg Win",        "Rata-rata PnL% dari trade yang menang"),
        ("Avg Loss",       "Rata-rata PnL% dari trade yang kalah"),
        ("Profit Factor",  "Total keuntungan / Total kerugian. > 1.5 = sistem profitable"),
        ("Avg PnL",        "Rata-rata PnL% semua trade (wins + losses)"),
    ]
    pdf.table_header(["Metrik", "Formula"], [50, 140])
    for i, (m, f) in enumerate(metrics):
        pdf.table_row([m, f], [50, 140], alt=(i % 2 == 0))

    # ══════════════════════════════════════════════════════════════════════
    # IX. 20 SWING SETUP
    # ══════════════════════════════════════════════════════════════════════
    pdf.add_page()
    pdf.section_title("IX. 20 Swing Setup - Detail Lengkap")

    pdf.body_text(
        "Swing setup adalah pola kondisi teknikal yang terbukti secara historis memiliki probabilitas "
        "gerakan harga tertentu. Bot menjalankan semua 20 detector secara bersamaan pada setiap saham "
        "dan memilih satu dengan quality score tertinggi."
    )

    pdf.info_box(
        "Quality Score (0-100): Persentase dari total kondisi yang terpenuhi.\n"
        "Contoh: setup dengan 8 kondisi, 6 terpenuhi -> quality = 75/100.\n"
        "Threshold broadcast ke user Pro: quality >= 65.",
        color="blue"
    )

    # ── BULLISH SETUPS ──────────────────────────────────────────────────
    pdf.ln(3)
    pdf.set_font("Helvetica", "B", 13)
    pdf.set_text_color(27, 150, 80)
    pdf.cell(0, 9, "BULLISH SETUPS (17)", new_x="LMARGIN", new_y="NEXT")
    pdf.set_draw_color(27, 150, 80)
    pdf.line(10, pdf.get_y(), 200, pdf.get_y())
    pdf.ln(3)

    # ── 1. Pullback in Uptrend ──────────────────────────────────────────
    pdf.setup_header("1", "Pullback in Uptrend", "bullish", "5-15")
    pdf.desc_text(
        "Setup dengan edge tertinggi di IDX. Saham sedang dalam uptrend kuat (harga di atas "
        "EMA20 > EMA50 > EMA100 > EMA200), lalu harga koreksi normal ke area EMA20 atau "
        "swing support - bukan reversal, hanya istirahat sementara dalam tren besar."
    )
    pdf.conditions_title()
    conds = [
        "WAJIB: Weekly uptrend (harga > EMA20 weekly + MACD >= 0)",
        "WAJIB: Daily EMA stack bullish (EMA20 > EMA50 > EMA100, harga > EMA20)",
        "WAJIB: Harga di atas EMA200 (konfirmasi major uptrend)",
        "WAJIB: Harga di zona pullback (dalam 1.2 ATR dari EMA20 atau 1.5 ATR dari support)",
        "RSI 38-62 (tidak overbought, mendingin dari puncak, ada ruang naik)",
        "Volume sehat, tidak panic dump (vol_ratio <= 2.5x)",
        "ADX >= 18 (tren masih aktif, bukan mulai melemah)",
        "IHSG tidak di regime Bear",
    ]
    for c in conds:
        pdf.bullet(c)
    pdf.logic_box(
        "Tren besar masih bullish, koreksi = kesempatan beli dengan risiko kecil.\n"
        "Entry di zona EMA20/support = level di mana buyer sebelumnya sudah terbukti masuk.\n"
        "Stop Loss di bawah swing low terdekat."
    )

    # ── 2. Breakout + Volume ────────────────────────────────────────────
    pdf.setup_header("2", "Breakout + Volume", "bullish", "10-30")
    pdf.desc_text(
        "Saham berhasil menembus harga tertinggi 20 bar terakhir dengan konfirmasi volume besar. "
        "Biasanya keluar dari fase konsolidasi atau squeeze (BB menyempit)."
    )
    pdf.conditions_title()
    conds = [
        "WAJIB: Close hari ini > high tertinggi 20 bar sebelumnya (margin 0.2%)",
        "WAJIB: Volume surge >= 1.5x rata-rata",
        "Sebelumnya dalam konsolidasi (BB width < avg x 0.85 dalam 5-10 bar)",
        "Di atas EMA50 (breakout dalam tren, bukan random pop dari zona bearish)",
        "ADX >= 18, IHSG dan weekly tidak bearish",
        "Tidak ada resistance kuat dalam 2% di atas (jalan terbuka)",
    ]
    for c in conds:
        pdf.bullet(c)
    pdf.logic_box(
        "Breakout dengan volume besar = banyak buyer masuk bersamaan - conviction tinggi.\n"
        "Level resistance lama menjadi support baru.\n"
        "Target (measured move): lebar range konsolidasi diproyeksikan ke atas."
    )

    # ── 3. Golden Cross Fresh ───────────────────────────────────────────
    pdf.setup_header("3", "Golden Cross Fresh", "bullish", "10-25")
    pdf.desc_text(
        "EMA20 baru saja memotong ke atas EMA50 dalam 5 bar terakhir. Sinyal early trend "
        "initiation - momentum mulai berbalik bullish setelah periode bearish."
    )
    pdf.conditions_title()
    conds = [
        "WAJIB: EMA20 cross di atas EMA50 dalam 5 bar terakhir",
        "WAJIB: Harga > EMA20 > EMA50 (posisi terkonfirmasi, bukan false cross)",
        "MACD histogram positif (konfirmasi momentum)",
        "ADX >= 18, volume uptick >= 1x",
        "Weekly tidak bearish",
        "Di atas EMA200 (bonus quality jika terpenuhi)",
    ]
    for c in conds:
        pdf.bullet(c)
    pdf.logic_box(
        "'Fresh' = crossover baru terjadi, bukan setelah 20 bar sehingga sudah terlambat.\n"
        "Golden cross klasik: momentum bullish dimulai. Stop Loss di bawah EMA50."
    )

    # ── 4. Reversal from Support ────────────────────────────────────────
    pdf.setup_header("4", "Reversal from Support", "bullish", "5-15")
    pdf.desc_text(
        "Harga jatuh ke area support terdekat, RSI oversold, dan ada tanda pembalikan berupa "
        "bullish RSI divergence atau candle reversal kuat (hammer, bullish engulfing)."
    )
    pdf.conditions_title()
    conds = [
        "WAJIB: Harga menyentuh support terdekat (dalam 1 ATR)",
        "WAJIB: RSI < 38 (oversold) ATAU bullish RSI divergence",
        "RSI divergence: harga baru low tapi RSI lebih tinggi dari low sebelumnya",
        "MFI < 35 (money flow oversold - buyer secara volume sudah habis jual)",
        "CMF > -0.1 (aliran uang mulai berbalik)",
        "Candle bullish kuat: hammer atau bullish engulfing",
        "Weekly bukan strong downtrend (hindari 'catching falling knife')",
    ]
    for c in conds:
        pdf.bullet(c)
    pdf.logic_box(
        "Support = area buyer historis terbukti masuk. RSI divergence = penjual mulai habis.\n"
        "Kombinasi keduanya = probabilitas pembalikan tinggi. SL di bawah support level."
    )

    # ── 5. Ichimoku Break ───────────────────────────────────────────────
    pdf.setup_header("5", "Ichimoku Cloud Breakout", "bullish", "15-30")
    pdf.desc_text(
        "Harga berhasil menembus ke atas Kumo (awan Ichimoku) dengan konfirmasi "
        "Tenkan-sen > Kijun-sen (TK cross bullish). Sistem Ichimoku adalah salah satu "
        "sistem trend-following paling komprehensif dalam analisis teknikal."
    )
    pdf.conditions_title()
    conds = [
        "WAJIB: Harga di atas Kumo cloud (above_cloud)",
        "WAJIB: Tenkan-sen > Kijun-sen (TK cross bullish)",
        "MACD histogram positif, ADX >= 20, Volume uptick",
        "Harga > EMA50",
        "Weekly price >= EMA20 weekly (selaras multi-timeframe)",
        "IHSG tidak bear",
    ]
    for c in conds:
        pdf.bullet(c)
    pdf.logic_box(
        "Posisi di atas cloud = area clear dari semua resistance Ichimoku.\n"
        "TK cross = konfirmasi momentum bullish jangka pendek dari dalam sistem itu sendiri.\n"
        "Stop Loss di bawah Kijun-sen (level support kuat Ichimoku)."
    )

    # ── 6. Cup & Handle ─────────────────────────────────────────────────
    pdf.setup_header("6", "Cup & Handle Breakout", "bullish", "15-40")
    pdf.desc_text(
        "Pola chart klasik: harga membentuk mangkuk (cup - turun bertahap lalu naik kembali "
        "ke level sebelumnya), kemudian konsolidasi kecil (handle) sebelum breakout ke atas "
        "rim (tepi mangkuk). Pola akumulasi panjang yang kuat."
    )
    pdf.conditions_title()
    conds = [
        "WAJIB: Pattern cup terdeteksi dari peak/trough analysis (depth ada, simetri cukup)",
        "WAJIB: Breakout dikonfirmasi - harga >= rim (tepi cup)",
        "Volume >= 1.2x saat breakout (konviksi)",
        "Handle ada: koreksi kecil setelah cup terbentuk (konsolidasi pendek)",
        "Di atas EMA50, ADX >= 18",
        "Weekly selaras",
    ]
    for c in conds:
        pdf.bullet(c)
    pdf.logic_box(
        "Semakin dalam cup = semakin besar potensi gerakan setelah breakout.\n"
        "Target (measured move): rim + (rim - bottom cup).\n"
        "Holding terpanjang kedua karena pola ini membutuhkan waktu terbentuk."
    )

    # ── 7. Flag Continuation ────────────────────────────────────────────
    pdf.setup_header("7", "Flag / Pennant Continuation", "bullish", "5-20")
    pdf.desc_text(
        "Setelah kenaikan tajam (pole), harga konsolidasi dalam pola flag (persegi panjang "
        "miring ke bawah) atau pennant (segitiga simetris kecil), lalu breakout ke atas. "
        "Pola continuation - tren besar masih berlanjut."
    )
    pdf.conditions_title()
    conds = [
        "WAJIB: Pattern flag atau pennant terdeteksi (pole + konsolidasi + breakout)",
        "Volume >= 1.2x saat breakout (konfirmasi)",
        "Harga > EMA20, MACD histogram positif",
        "ADX >= 18 (tren masih aktif)",
        "Weekly selaras",
    ]
    for c in conds:
        pdf.bullet(c)
    pdf.logic_box(
        "Setelah kenaikan kuat, pasar 'istirahat' sebentar - bukan reversal tapi jeda.\n"
        "Flag/pennant menandakan buyer masih mengontrol. Target = panjang pole dari breakout."
    )

    # ── 8. Weakness Recovery ────────────────────────────────────────────
    pdf.setup_header("8", "Weakness Recovery", "bullish", "7-25")
    pdf.desc_text(
        "Kombinasi dua sinyal: (1) saham koreksi >= 5% dari high 20 bar terakhir, DAN "
        "(2) EMA20 baru golden cross EMA50 dalam 7 bar. Double confirmation - harga sudah "
        "cukup turun untuk menarik buyer, momentum baru berbalik bullish."
    )
    pdf.conditions_title()
    conds = [
        "WAJIB: Koreksi >= 5% dari high 20 bar terakhir",
        "WAJIB: Fresh golden cross EMA20 x EMA50 dalam 7 bar terakhir",
        "Harga > EMA20 > EMA50 (cross terkonfirmasi, bukan false cross)",
        "Masih di atas EMA100 (belum collapse, tren mayor masih valid)",
        "Volume exhaustion selama fase turun (penjual menipis - red candle volume < avg)",
        "RSI 35-58 (ada ruang naik tanpa overbought)",
        "CMF membaik (aliran uang mulai positif)",
    ]
    for c in conds:
        pdf.bullet(c)
    pdf.logic_box(
        "Buy on weakness dikonfirmasi golden cross.\n"
        "Lebih kuat dari golden cross atau BoW sendiri-sendiri karena dua kondisi harus terpenuhi.\n"
        "Bonus quality: koreksi >= 10% (+5 poin), cross sangat fresh <= 2 bar (+5 poin)."
    )

    # ── 9. Donchian Breakout ────────────────────────────────────────────
    pdf.setup_header("9", "Donchian Breakout (Turtle Trading)", "bullish", "15-45")
    pdf.desc_text(
        "Sistem trend-following klasik ala Turtle Traders Richard Dennis. Ada dua sistem: "
        "System 1 (breakout 20-bar = entry cepat, lebih sering trigger) dan "
        "System 2 (breakout 55-bar = entry lebih selektif, potensi lebih besar)."
    )
    pdf.conditions_title()
    conds = [
        "WAJIB: Close > highest close 20 bar sebelumnya (System 1 breakout)",
        "WAJIB: Channel width >= 3% (hindari false breakout dari range terlalu sempit)",
        "WAJIB: Volume >= 1.2x rata-rata",
        "WAJIB: Trend profile bukan STRONG_DOWNTREND atau RANGE murni",
        "Close > highest close 55 bar (System 2 - bonus +5 quality jika terpenuhi)",
        "ADX >= 20, di atas EMA50",
    ]
    for c in conds:
        pdf.bullet(c)
    pdf.logic_box(
        "Prinsip Turtle: harga yang mencetak high baru = bukti tren baru sedang terbentuk.\n"
        "Stop Loss = Donchian low 10-bar (aturan asli Turtle). Holding terlama dari semua setup.\n"
        "System 2 (55-bar) dianggap lebih kuat karena menembus high lebih panjang."
    )

    # ── 10. EMA200 Bounce ───────────────────────────────────────────────
    pdf.setup_header("10", "EMA200 Bounce (Institutional Support)", "bullish", "7-20")
    pdf.desc_text(
        "Harga koreksi dari atas ke area EMA200 (rata-rata 200 hari = ~10 bulan trading) "
        "lalu bouncing. EMA200 adalah level support institusional - fund besar sering "
        "melakukan rebalancing di level ini."
    )
    pdf.conditions_title()
    conds = [
        "WAJIB: Sebelumnya pernah di atas EMA200+5% dalam 60 bar (bukan saham yang memang di bawah)",
        "WAJIB: Harga dekat EMA200 - dalam 2 ATR di atasnya",
        "WAJIB: Harga masih >= EMA200 x 0.99 (tidak break down, hanya menyentuh lalu naik)",
        "EMA50 > EMA200 (konfirmasi golden cross jangka panjang masih aktif)",
        "RSI <= 52 (koreksi cukup dalam untuk menarik buyer)",
        "Volume >= 1x rata-rata",
        "Candle reversal bullish (hammer/bullish engulfing) saat di area EMA200",
    ]
    for c in conds:
        pdf.bullet(c)
    pdf.logic_box(
        "EMA200 = level di mana fund besar sering lakukan rebalancing.\n"
        "Bounce dari EMA200 = 'manajer investasi beli di support jangka panjang'.\n"
        "Entry presisi dengan SL ketat di bawah EMA200."
    )

    # ── 11. Supertrend Flip ─────────────────────────────────────────────
    pdf.setup_header("11", "Supertrend Flip Bullish", "bullish", "7-25")
    pdf.desc_text(
        "Indikator Supertrend baru saja berganti dari bearish (merah, nilai -1) ke bullish "
        "(hijau, nilai +1) dalam 5 bar terakhir, dikonfirmasi volume. Sinyal direction "
        "change yang jelas dan mudah diinterpretasikan."
    )
    pdf.conditions_title()
    conds = [
        "WAJIB: Supertrend flip dari -1 ke +1 dalam <= 5 bar terakhir",
        "WAJIB: Volume >= 1.3x saat flip (konfirmasi konviksi)",
        "WAJIB: Harga di atas Supertrend line",
        "ADX >= 15 (momentum mulai membangun)",
        "RSI <= 70 (belum overbought, masih ada ruang naik)",
        "Harga di atas EMA20",
        "IHSG tidak bear",
    ]
    for c in conds:
        pdf.bullet(c)
    pdf.logic_box(
        "Supertrend flip = pergantian arah tren yang dikonfirmasi secara algoritmik.\n"
        "Sinyal paling 'bersih' karena sederhana: selama harga di atas garis = hold, di bawah = exit.\n"
        "Stop Loss di bawah Supertrend line (bukan arbitrary, tapi level sistem itu sendiri)."
    )

    # ── 12. BB Squeeze Breakout ─────────────────────────────────────────
    pdf.setup_header("12", "BB Squeeze Breakout", "bullish", "5-15")
    pdf.desc_text(
        "Bollinger Bands menyempit ekstrem (squeeze = volatilitas sangat rendah, pasar 'tidur'), "
        "kemudian harga breakout ke atas upper BB dengan volume besar. "
        "'Ledakan' setelah konsolidasi panjang."
    )
    pdf.conditions_title()
    conds = [
        "WAJIB: BB width < rata-rata x 0.8 (squeeze terkonfirmasi)",
        "WAJIB: Harga >= upper BB saat ini (breakout ke atas)",
        "WAJIB: Di atas EMA50 (bullish squeeze, bukan bearish breakdown)",
        "WAJIB: Volume surge >= 1.5x",
        "ADX >= 18, RSI <= 78 (belum exhausted), CMF positif",
    ]
    for c in conds:
        pdf.bullet(c)
    pdf.logic_box(
        "Volatilitas rendah selalu diikuti volatilitas tinggi (mean reversion volatilitas).\n"
        "BB squeeze = energi tertahan. Breakout ke atas = buyer yang tertahan akhirnya masuk.\n"
        "Target = lebar BB saat squeeze diproyeksikan ke atas dari titik breakout."
    )

    # ── 13. 52-Week High Breakout ───────────────────────────────────────
    pdf.setup_header("13", "52-Week High Breakout (Price Discovery)", "bullish", "10-30")
    pdf.desc_text(
        "Harga menembus high tertinggi dalam 252 bar (kira-kira 1 tahun trading). "
        "Di atas level ini tidak ada resistance historis - harga masuk zona price discovery "
        "di mana tidak ada penjual yang 'terjebak' di atas."
    )
    pdf.conditions_title()
    conds = [
        "WAJIB: Close >= N-bar high (N = min(252, semua data tersedia))",
        "WAJIB: Volume surge >= 1.5x (konviksi kuat - institutional buying)",
        "ADX >= 20, di atas EMA50 dan EMA200",
        "RSI 45-82 (momentum aktif tapi belum exhausted)",
        "CMF positif (inflow uang bersih)",
        "IHSG tidak bear",
    ]
    for c in conds:
        pdf.bullet(c)
    pdf.logic_box(
        "Saham yang mencetak 52-week high cenderung outperform dalam 3-12 bulan berikutnya\n"
        "(momentum anomaly yang terdokumentasi dalam literatur akademik).\n"
        "Tidak ada 'overhang' supply dari holder rugi di atas level ini - resistance lebih sedikit."
    )

    # ── 14. Inside Bar Breakout ─────────────────────────────────────────
    pdf.setup_header("14", "Inside Bar Breakout", "bullish", "3-10")
    pdf.desc_text(
        "Bar kemarin (inside bar) seluruh range high-low-nya berada di dalam range bar sebelumnya "
        "(mother bar). Hari ini harga breakout di atas high mother bar. Setup presisi berbasis "
        "2-3 bar dengan holding terpendek."
    )
    pdf.conditions_title()
    conds = [
        "WAJIB: Inside bar - bar[-2] high dan low dalam range bar[-3] (mother bar)",
        "WAJIB: Breakout hari ini di atas mother bar high",
        "WAJIB: Di atas EMA50 (trend filter - hanya valid dalam uptrend)",
        "Volume >= 1.3x saat breakout",
        "ADX >= 18, RSI <= 72",
        "IHSG tidak bear",
    ]
    for c in conds:
        pdf.bullet(c)
    pdf.logic_box(
        "Inside bar = periode ketidakpastian sangat singkat. Breakout di atas mother bar = buyer menang.\n"
        "Stop Loss di bawah inside bar low (bukan mother bar - lebih ketat, R:R lebih baik).\n"
        "Target = mother bar range diproyeksikan ke atas dari breakout."
    )

    # ── 15. Accumulation Zone ───────────────────────────────────────────
    pdf.setup_header("15", "Accumulation Zone (Pre-Breakout)", "bullish", "7-20")
    pdf.desc_text(
        "Saham bergerak sideways di atas EMA50 dengan ADX rendah (pasar tidak trending), "
        "tapi OBV dan CMF menunjukkan akumulasi diam-diam oleh smart money. "
        "Setup pre-breakout - entry sebelum breakout terjadi."
    )
    pdf.conditions_title()
    conds = [
        "WAJIB: Di atas EMA50 (sideways dalam area bullish, bukan bearish range)",
        "WAJIB: ADX <= 25 (sideways/konsolidasi - ADX rendah artinya tidak trending)",
        "WAJIB: CMF > 0.05 (inflow uang bersih positif = akumulasi)",
        "MFI 30-65 (tidak overbought, tidak dumping)",
        "OBV naik dalam 10 bar (volume akumulasi terdeteksi)",
        "Harga dekat EMA20 (dalam 1 ATR)",
        "RSI <= 60, IHSG tidak bear",
    ]
    for c in conds:
        pdf.bullet(c)
    pdf.logic_box(
        "OBV/CMF naik saat harga sideways = smart money mengumpulkan posisi diam-diam.\n"
        "Ini beda dari breakout setup - ini adalah early entry sebelum breakout.\n"
        "Target = resistance terdekat di atas. Risiko: breakout bisa tertunda atau tidak terjadi."
    )

    # ── 16. VCP ─────────────────────────────────────────────────────────
    pdf.setup_header("16", "VCP - Volatility Contraction Pattern", "bullish", "10-30")
    pdf.desc_text(
        "Metode Mark Minervini. Saham membentuk serangkaian 3 fase kontraksi harga yang "
        "makin mengecil (depth semakin sempit), volume mengering, lalu breakout dari "
        "pivot tertinggi dengan volume besar. 'Coiled spring' pattern."
    )
    pdf.conditions_title()
    conds = [
        "WAJIB: 3 fase kontraksi dalam 60 bar - depth tiap fase makin kecil (fase1 > fase2 > fase3)",
        "WAJIB: Breakout dari pivot (high 10-bar terakhir = fase terkecil)",
        "WAJIB: Volume surge >= 1.5x saat breakout",
        "WAJIB: Di atas EMA50",
        "Volume mengering selama kontraksi (volume akhir < 85% volume awal)",
        "Base terakhir sangat ketat (<= 10%) - bonus +5 quality",
        "Di atas EMA200 - bonus +5 quality",
        "ADX >= 18",
    ]
    for c in conds:
        pdf.bullet(c)
    pdf.logic_box(
        "Setiap fase kontraksi, supply makin habis, penjual lemah sudah keluar.\n"
        "Saat volume mengering + breakout dengan volume besar = hanya strong holder yang tersisa.\n"
        "Breakout berpotensi sangat kuat karena tidak ada hambatan supply dari trader lemah."
    )

    # ── 17. Flat Base ───────────────────────────────────────────────────
    pdf.setup_header("17", "Flat Base Breakout", "bullish", "15-40")
    pdf.desc_text(
        "Metode William O'Neil (CAN SLIM). Harga konsolidasi sangat ketat (< 15% depth) "
        "selama minimal 25 bar di dekat prior high, volume mengering, lalu breakout "
        "dengan volume. Setup favorit untuk saham growth berkualitas tinggi."
    )
    pdf.conditions_title()
    conds = [
        "WAJIB: Base depth < 15% dalam 25-40 bar terakhir (konsolidasi sangat ketat)",
        "WAJIB: Base terbentuk di dekat prior high (>= 85% dari high sebelumnya)",
        "WAJIB: Breakout dari base high",
        "WAJIB: Volume surge >= 1.4x saat breakout",
        "WAJIB: Di atas EMA50",
        "Volume mengering selama base (< 80% dari volume pre-base)",
        "Di atas EMA200 - bonus +5 quality",
        "Base sangat ketat (< 8%) - bonus +8 quality",
    ]
    for c in conds:
        pdf.bullet(c)
    pdf.logic_box(
        "Flat base di dekat high = pasar menolak turun meskipun ada tekanan jual = supply habis.\n"
        "Konsolidasi 15-40 bar = akumulasi institusi yang lebih panjang dan meyakinkan.\n"
        "Target = base height diproyeksikan ke atas dari breakout."
    )

    # ── BEARISH SETUPS ──────────────────────────────────────────────────
    pdf.add_page()
    pdf.set_font("Helvetica", "B", 13)
    pdf.set_text_color(200, 50, 50)
    pdf.ln(3)
    pdf.cell(0, 9, "BEARISH SETUPS (3)", new_x="LMARGIN", new_y="NEXT")
    pdf.set_draw_color(200, 50, 50)
    pdf.line(10, pdf.get_y(), 200, pdf.get_y())
    pdf.ln(3)

    # ── 18. Rejection Downtrend ─────────────────────────────────────────
    pdf.setup_header("18", "Rejection in Downtrend", "bearish", "5-15")
    pdf.desc_text(
        "Kebalikan dari Pullback in Uptrend. Saham dalam downtrend kuat di semua timeframe, "
        "harga pullback sementara ke EMA20 atau resistance lalu ditolak turun kembali. "
        "Mirror setup dari nomor 1."
    )
    pdf.conditions_title()
    conds = [
        "WAJIB: Weekly downtrend (harga < EMA20 weekly + MACD histogram <= 0)",
        "WAJIB: Daily EMA stack bearish (EMA20 < EMA50, harga < EMA20)",
        "WAJIB: Di bawah EMA200 (konfirmasi major downtrend)",
        "WAJIB: Harga di zona bounce (dekat EMA20 atau resistance dalam 1.5 ATR)",
        "RSI recovered ke 38-62 (bukan extreme oversold - masih ada ruang turun)",
        "ADX >= 18 (downtrend masih aktif)",
        "Strong bear candle: bearish engulfing atau shooting star",
    ]
    for c in conds:
        pdf.bullet(c)
    pdf.logic_box(
        "Tren besar masih bearish, bounce sementara = kesempatan short atau exit posisi long.\n"
        "Stop Loss di atas swing high terdekat / EMA20."
    )

    # ── 19. Breakdown + Volume ──────────────────────────────────────────
    pdf.setup_header("19", "Breakdown + Volume", "bearish", "10-30")
    pdf.desc_text(
        "Harga menembus ke bawah support 20 bar dengan volume besar. Kebalikan langsung "
        "dari Breakout + Volume. Menandakan panic selling atau distribusi institusi."
    )
    pdf.conditions_title()
    conds = [
        "WAJIB: Close < low 20 bar sebelumnya (margin 0.2%)",
        "WAJIB: Volume surge >= 1.5x",
        "WAJIB: Di bawah EMA50",
        "Di bawah EMA200 (konfirmasi downtrend)",
        "ADX >= 18",
        "IHSG tidak bull (hindari signal palsu di bull market kuat)",
        "Tidak ada support baru <= 2% di bawah (tidak ada floor yang memblok segera)",
    ]
    for c in conds:
        pdf.bullet(c)
    pdf.logic_box(
        "Breakdown dengan volume = panic selling atau distribusi institusi yang nyata.\n"
        "Level support lama menjadi resistance baru.\n"
        "Target = tinggi range 20 bar diproyeksikan ke bawah (measured move)."
    )

    # ── 20. Reversal from Resistance ────────────────────────────────────
    pdf.setup_header("20", "Reversal from Resistance", "bearish", "5-15")
    pdf.desc_text(
        "Harga naik ke area resistance, RSI overbought, ada bearish RSI divergence "
        "atau candle rejection kuat (bearish engulfing, shooting star, doji). "
        "Kebalikan dari Reversal from Support."
    )
    pdf.conditions_title()
    conds = [
        "WAJIB: Harga di dekat resistance terdekat (dalam 1 ATR di bawahnya)",
        "WAJIB: RSI > 62 (overbought) ATAU bearish RSI divergence - salah satu cukup",
        "RSI divergence: harga baru high tapi RSI lebih rendah = buyer kehabisan tenaga",
        "MFI > 65 (money flow overbought)",
        "CMF < 0.1 (aliran uang mulai melemah)",
        "Strong bear candle: bearish engulfing atau shooting star",
        "Weekly bukan strong uptrend, IHSG tidak bull",
    ]
    for c in conds:
        pdf.bullet(c)
    pdf.logic_box(
        "Resistance = area seller historis masuk. RSI divergence = buyer kehabisan tenaga.\n"
        "Kombinasi = probabilitas pembalikan tinggi. SL di atas resistance level."
    )

    # ══════════════════════════════════════════════════════════════════════
    # X. CARA BOT MEMILIH SETUP
    # ══════════════════════════════════════════════════════════════════════
    pdf.add_page()
    pdf.section_title("X. Cara Bot Memilih Setup")

    pdf.body_text(
        "Dispatcher detect_swing_setup() menjalankan SEMUA 20 setup secara berurutan "
        "pada setiap saham, lalu memilih satu dengan quality score tertinggi sebagai rekomendasi utama."
    )

    pdf.sub_title("Alur Seleksi")
    steps = [
        "generate_signal(code) dipanggil - mengambil data OHLCV + hitung semua indikator",
        "Market regime IHSG dideteksi (Bull/Bear/Sideways)",
        "Context (ctx) dibuat: price, EMA, RSI, ADX, ATR, volume, S/R levels, divergence, dll",
        "Semua 20 setup detector dijalankan dengan ctx yang sama",
        "Setup yang syarat wajibnya tidak terpenuhi langsung return None (di-skip)",
        "Setup yang lolos syarat wajib dihitung quality scorenya",
        "Regime adjustment diterapkan: Bear market -> penalty -10 sampai -20 poin untuk setup bullish",
        "Setup dengan quality tertinggi dipilih sebagai setup utama",
        "swing_build() menghitung Entry zone, SL, TP1/2/3, R:R, position sizing",
        "Output final: setup dict + sltp dict + label + checklist detail",
    ]
    for i, step in enumerate(steps, 1):
        pdf.set_font("Helvetica", "", 9.5)
        pdf.set_text_color(70, 70, 70)
        pdf.set_x(12)
        pdf.cell(8, 5.5, f"{i}.")
        pdf.multi_cell(170, 5.5, step)
        pdf.ln(0.5)

    pdf.ln(3)
    pdf.sub_title("Tabel Ringkasan 20 Setup")

    headers = ["#", "Setup", "Arah", "Hard Requirements", "Holding"]
    widths = [8, 42, 18, 105, 17]
    pdf.table_header(headers, widths)

    setups_summary = [
        ("1",  "Pullback in Uptrend",         "Bullish", "Weekly up + EMA stack + in_pullback + above_200",         "5-15"),
        ("2",  "Breakout + Volume",            "Bullish", "breakout 20-bar + vol_surge >= 1.5x",                    "10-30"),
        ("3",  "Golden Cross Fresh",           "Bullish", "EMA20 cross EMA50 <= 5 bar + price > EMA20 > EMA50",      "10-25"),
        ("4",  "Reversal from Support",        "Bullish", "at_support + (RSI < 38 OR bullish divergence)",           "5-15"),
        ("5",  "Ichimoku Cloud Breakout",      "Bullish", "above_cloud + TK cross bullish",                         "15-30"),
        ("6",  "Cup & Handle Breakout",        "Bullish", "cup detected + confirmed (price >= rim)",                 "15-40"),
        ("7",  "Flag/Pennant Continuation",    "Bullish", "pattern detected (bullish type)",                        "5-20"),
        ("8",  "Weakness Recovery",            "Bullish", "koreksi >= 5% + fresh golden cross <= 7 bar",             "7-25"),
        ("9",  "Donchian Breakout (Turtle)",   "Bullish", "broke_20 + channel_width >= 3% + vol >= 1.2x + trend ok", "15-45"),
        ("10", "EMA200 Bounce",                "Bullish", "near_ema200 + above_ema200 + above_200_recently",         "7-20"),
        ("11", "Supertrend Flip Bullish",      "Bullish", "flip <= 5 bar + vol >= 1.3x + above_st_line",             "7-25"),
        ("12", "BB Squeeze Breakout",          "Bullish", "squeeze + break upper BB + above EMA50 + vol >= 1.5x",    "5-15"),
        ("13", "52-Week High Breakout",        "Bullish", "broke_high + vol_surge >= 1.5x",                         "10-30"),
        ("14", "Inside Bar Breakout",          "Bullish", "is_inside + broke_out + above_ema50",                    "3-10"),
        ("15", "Accumulation Zone",            "Bullish", "above_ema50 + ADX <= 25 + CMF > 0.05",                   "7-20"),
        ("16", "VCP",                          "Bullish", "contracting + broke_pivot + vol >= 1.5x + above_ema50",   "10-30"),
        ("17", "Flat Base Breakout",           "Bullish", "is_flat + broke_base + vol >= 1.4x + above_ema50",        "15-40"),
        ("18", "Rejection in Downtrend",       "Bearish", "weekly_down + ema_stack_bear + in_pullback + below_200",  "5-15"),
        ("19", "Breakdown + Volume",           "Bearish", "breakdown 20-bar + vol_surge >= 1.5x + below_ema50",      "10-30"),
        ("20", "Reversal from Resistance",     "Bearish", "at_resist + (RSI > 62 OR bearish divergence)",            "5-15"),
    ]
    for i, row in enumerate(setups_summary):
        pdf.table_row(list(row), widths, alt=(i % 2 == 0))

    # ══════════════════════════════════════════════════════════════════════
    # XI. RINGKASAN & DISCLAIMER
    # ══════════════════════════════════════════════════════════════════════
    pdf.add_page()
    pdf.section_title("XI. Ringkasan & Disclaimer")

    pdf.sub_title("Mengapa Rule-Based Bukan AI/ML?")
    reasons = [
        "Transparan dan dapat dijelaskan: setiap output dapat ditelusuri ke kondisi spesifik yang memicunya",
        "Tidak overfit: tidak ada training pada data historis yang bisa menyebabkan overfitting",
        "Konsisten: aturan yang sama diterapkan secara seragam ke semua 60 saham",
        "Dapat diaudit: trader bisa memverifikasi setiap sinyal secara manual",
        "Pasar IDX lebih cocok untuk rule-based: volume relatif rendah, banyak retail, pola teknikal klasik lebih reliabel",
    ]
    for r in reasons:
        pdf.bullet(r)

    pdf.ln(3)
    pdf.sub_title("Stack Teknologi")
    techs = [
        ("Data",       "yfinance (OHLCV + fundamental, delay ~15 menit)"),
        ("Kalkulasi",  "pandas, numpy (semua indikator dihitung manual, tidak pakai TA-Lib)"),
        ("Database",   "SQLite (signal journal, setup memory, user SaaS data)"),
        ("Charts",     "mplfinance, matplotlib (generate chart PNG)"),
        ("Timezone",   "pytz WIB (Asia/Jakarta, UTC+7) untuk semua jadwal"),
        ("Interfaces", "Discord (discord.py 2.3+), Telegram (python-telegram-bot 21+), Web (FastAPI)"),
    ]
    for comp, desc in techs:
        pdf.set_font("Helvetica", "", 9.5)
        pdf.set_text_color(70, 70, 70)
        pdf.set_x(12)
        pdf.cell(28, 5.5, f"{comp}:")
        pdf.set_font("Helvetica", "", 9.5)
        pdf.multi_cell(0, 5.5, desc)
        pdf.ln(0.3)

    pdf.ln(5)
    pdf.set_fill_color(255, 235, 235)
    pdf.set_draw_color(200, 80, 80)
    y = pdf.get_y()
    disc = (
        "DISCLAIMER PENTING\n\n"
        "Orion adalah alat bantu analisis teknikal, BUKAN rekomendasi investasi resmi.\n"
        "Setiap keputusan investasi adalah tanggung jawab penuh investor masing-masing.\n\n"
        "Risiko yang perlu dipahami:\n"
        "- Analisis teknikal tidak menjamin profit - past performance tidak memprediksi future returns\n"
        "- Data yfinance delay ~15 menit - tidak cocok untuk trading intraday\n"
        "- Setup dengan quality 80/100 sekalipun bisa gagal jika ada berita mendadak (force majeure)\n"
        "- Bot tidak mempertimbangkan likuiditas, bid-ask spread, dan biaya transaksi secara penuh\n"
        "- DYOR (Do Your Own Research) - gunakan bot ini sebagai salah satu referensi, bukan satu-satunya"
    )
    lines = disc.split("\n")
    est_h = len(lines) * 5.5 + 10
    if y + est_h > 265:
        pdf.add_page()
        y = pdf.get_y()
    pdf.rect(10, y, 190, est_h, style="DF")
    pdf.set_xy(14, y + 4)
    pdf.set_font("Helvetica", "B", 10)
    pdf.set_text_color(180, 40, 40)
    for i, line in enumerate(disc.split("\n")):
        if i == 0:
            pdf.set_font("Helvetica", "B", 10)
            pdf.set_text_color(180, 40, 40)
        elif i == 1:
            pdf.set_font("Helvetica", "", 1)  # spacer
        else:
            pdf.set_font("Helvetica", "", 9)
            pdf.set_text_color(120, 40, 40)
        pdf.cell(0, 5.5, line, new_x="LMARGIN", new_y="NEXT")
        pdf.set_x(14)

    return pdf


if __name__ == "__main__":
    output = "Orion_Quantitative_Presentation.pdf"
    print("Generating PDF...")
    pdf = build_pdf()
    pdf.output(output)
    print(f"Done! Saved to: {output}")
