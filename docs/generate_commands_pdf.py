#!/usr/bin/env python3
"""Generate PDF cheat sheet — semua Telegram commands Orion bot.

Usage: python generate_commands_pdf.py
Output: Orion_Commands_Cheatsheet.pdf
"""
from fpdf import FPDF
from datetime import datetime


# ══════════════════════════════════════════════════════════════════════════════
# COMMAND CATALOG
# ══════════════════════════════════════════════════════════════════════════════

SECTIONS = [
    {
        "title": "BASIC & ONBOARDING",
        "tier":  "Free",
        "color": (100, 116, 139),   # slate
        "commands": [
            ("/start",     "Welcome + quick links + auto-register user"),
            ("/help",      "Menu bantuan — tombol kategori: Teknikal, FA, Screener, News, Premium"),
            ("/tutorial",  "Walkthrough 5-step interactive untuk user baru"),
            ("/ping",      "Latency check — apakah bot responsif"),
            ("/status",    "Cek plan aktif, kuota signal harian, expire date"),
            ("/upgrade",   "Info paket Free/Starter/Pro + tombol [DM Admin]"),
            ("/edu",       "Materi edukasi — 30 topik (RSI, MACD, BB, dll) + kamus"),
        ],
    },
    {
        "title": "ANALISIS SAHAM (Free — 3 signal/hari)",
        "tier":  "Free",
        "color": (8, 153, 129),   # teal
        "commands": [
            ("/signal KODE",      "Analisis lengkap: 12 indikator, score, entry/SL/TP, swing setup, Entry Now validation"),
            ("/price KODE",       "Harga terkini + % change + volume"),
            ("/ihsg",             "IHSG + makro (USDIDR, Gold, Oil)"),
            ("/regime",           "Kondisi pasar: Bull/Bear/Sideways + adaptive weights"),
            ("/scan [sektor]",    "Screener watchlist — tombol 10 sektor (Perbankan, Energi, dll)"),
            ("/news [sumber]",    "Berita pasar — tombol Global / Indonesia"),
        ],
    },
    {
        "title": "STARTER (Rp 49.000/bulan)",
        "tier":  "Starter",
        "color": (217, 119, 6),   # amber
        "commands": [
            ("/signal KODE",       "Unlimited (tanpa batas 3/hari)"),
            ("/chart KODE [period]", "Full chart PNG: candle TV-style, entry/SL/TP, setup marker. Period: 3mo/6mo/1y/3y/5y"),
            ("/fa KODE",           "Fundamental analysis: P/E, P/B, ROE, Graham Number, scoring 0-100"),
            ("/swing KODE",        "Swing screener 20 setup + quality score + checklist"),
            ("/sizing KODE",       "Kalkulasi position sizing: max lot, risk per lot, modal usage"),
            ("/fascan",            "Scan top 10 undervalue dari 62 watchlist"),
            ("/fascreen FILTER",   "Custom FA filter — e.g. `/fascreen pe<15 roe>15 score>60`"),
            ("/kalkulator",        "4 kalkulator: Avg Down, Avg Up, Position Sizing, Avg Porto"),
            ("/share KODE",        "Generate PNG kartu signal (IG 4:5) buat forward ke Threads/grup"),
        ],
    },
    {
        "title": "PRO (Rp 99.000/bulan)",
        "tier":  "Pro",
        "color": (124, 58, 237),   # purple
        "commands": [
            ("/backtest KODE [period]", "Historical simulation swing engine (1y/2y/3y) — win rate, max DD, profit factor"),
            ("/alert",                  "Personal price alert — set trigger custom `/alert BBCA >9500 cut loss plan`"),
            ("/alert del ID",           "Hapus alert by ID  ·  /alert clear — hapus semua"),
            ("/watchlist",              "Watchlist pribadi — max 50 saham di luar 62 default"),
            ("/watchlist add K1 K2",    "Tambah saham ke personal watchlist"),
            ("/watchlist del KODE",     "Hapus  ·  /watchlist scan — scan swing setup (default + personal)"),
            ("Auto broadcast",          "Swing alert quality >=65 setiap 15 menit jam bursa (09:00-16:00)"),
        ],
    },
    {
        "title": "OWNER-ONLY (Private)",
        "tier":  "Owner",
        "color": (220, 38, 38),   # red
        "commands": [
            ("/portfolio",              "Mode Portfolio AI — catat/tutup posisi natural language"),
            ("  beli BBCA 10 lot 9400", "Catat posisi beli (regex fast-path, <100ms)"),
            ("  tutup BBCA di 9700",    "Tutup posisi (by code) atau `tutup #3 di 9700` (by ID)"),
            ("  tgl 15 April 2026",     "Override tanggal — catat trade lampau"),
            ("  portofolio / riwayat",  "View positions + equity breakdown / pagination filter history"),
            ("/debrief",                "Trade stats: win rate, profit factor, best/worst, per-code"),
            ("/export",                 "Export portfolio ke XLSX (bold header, P&L color, fee columns)"),
            ("/prefs",                  "Lihat semua preferensi  ·  /prefs set KEY VAL  ·  /prefs reset [KEY|all]"),
            ("/ai",                     "Mode Orion AI umum (analisis saham natural language via Gemini)"),
            ("/content",                "Mode Content AI — draft post channel"),
            ("/trading",                "Mode Trading framework"),
            ("/threads",                "Generate konten Threads pakai Qwen 3B lokal — Morning/Closing/Edu/Swing/Custom"),
            ("/poreset",                "Reset Portfolio AI chat history"),
            ("/aireset",                "Reset Orion AI chat history"),
            ("/creset",                 "Reset Content AI chat history"),
        ],
    },
    {
        "title": "ADMIN",
        "tier":  "Admin",
        "color": (30, 41, 59),   # slate dark
        "commands": [
            ("/addpremium UID PLAN [DAYS]", "Upgrade user ke Starter/Pro (default 30 hari)"),
            ("/removepremium UID",          "Downgrade user ke Free"),
            ("/checkuser UID",              "Detail user: plan, expire date, signal count"),
            ("/listusers",                  "List semua user terdaftar"),
            ("/adminstats",                 "Admin statistics — plan distribution"),
            ("/cachestats",                 "Cache hit/miss statistics"),
            ("/clearcache",                 "Clear TTL cache"),
        ],
    },
]


# ══════════════════════════════════════════════════════════════════════════════
# PDF GENERATOR
# ══════════════════════════════════════════════════════════════════════════════

_FONT_DIR = "/usr/share/fonts/truetype/dejavu"


class CommandsPDF(FPDF):
    def __init__(self):
        super().__init__(orientation="P", unit="mm", format="A4")
        self.set_auto_page_break(auto=True, margin=18)
        self.set_margins(left=14, top=16, right=14)
        # Register DejaVu (Unicode-capable — support em dash, middle dot, etc)
        self.add_font("DejaVu",       "",  f"{_FONT_DIR}/DejaVuSans.ttf")
        self.add_font("DejaVu",       "B", f"{_FONT_DIR}/DejaVuSans-Bold.ttf")
        self.add_font("DejaVu",       "I", f"{_FONT_DIR}/DejaVuSans-Oblique.ttf")
        self.add_font("DejaVuMono",   "",  f"{_FONT_DIR}/DejaVuSansMono.ttf")
        self.add_font("DejaVuMono",   "B", f"{_FONT_DIR}/DejaVuSansMono-Bold.ttf")

    def footer(self):
        self.set_y(-14)
        self.set_font("DejaVu", "I", 8)
        self.set_text_color(150, 150, 150)
        self.cell(
            0, 8,
            f"Orion v2.3.0 Commands  -  Halaman {self.page_no()}  -  "
            f"Generated {datetime.now().strftime('%d %b %Y')}",
            align="C",
        )

    def cover(self):
        self.add_page()
        # Hero
        self.set_y(50)
        self.set_font("DejaVu", "B", 32)
        self.set_text_color(15, 23, 42)
        self.cell(0, 14, "ORION", align="C", new_x="LMARGIN", new_y="NEXT")

        self.set_font("DejaVu", "", 14)
        self.set_text_color(71, 85, 105)
        self.cell(0, 8, "Commands Cheat Sheet", align="C", new_x="LMARGIN", new_y="NEXT")

        self.set_font("DejaVu", "I", 10)
        self.set_text_color(148, 163, 184)
        self.cell(0, 6, "IDX Stock Analysis Bot - Telegram-first", align="C",
                  new_x="LMARGIN", new_y="NEXT")

        # Version pill
        self.set_y(90)
        self.set_font("DejaVu", "B", 10)
        self.set_fill_color(8, 153, 129)
        self.set_text_color(255, 255, 255)
        self.set_x((210 - 40) / 2)   # center 40mm pill
        self.cell(40, 8, "v2.3.0", align="C", fill=True,
                  new_x="LMARGIN", new_y="NEXT")

        # Summary stats
        self.set_y(115)
        self.set_font("DejaVu", "", 11)
        self.set_text_color(71, 85, 105)
        total_cmds = sum(len(s["commands"]) for s in SECTIONS)
        self.cell(0, 7, f"Total perintah: {total_cmds}", align="C",
                  new_x="LMARGIN", new_y="NEXT")
        self.cell(0, 7, f"Kategori: {len(SECTIONS)}", align="C",
                  new_x="LMARGIN", new_y="NEXT")

        # Footer tip
        self.set_y(-45)
        self.set_font("DejaVu", "", 10)
        self.set_text_color(100, 116, 139)
        self.cell(0, 6, "Simpan PDF ini buat referensi cepat.",
                  align="C", new_x="LMARGIN", new_y="NEXT")
        self.cell(0, 6, "Semua perintah pakai prefix /", align="C",
                  new_x="LMARGIN", new_y="NEXT")

        self.set_y(-22)
        self.set_font("DejaVu", "I", 8)
        self.set_text_color(148, 163, 184)
        self.cell(0, 5,
                  "Bukan rekomendasi investasi. DYOR sebelum keputusan trading.",
                  align="C", new_x="LMARGIN", new_y="NEXT")

    def section(self, sec):
        # Check if fits in current page, else new page
        if self.get_y() > 220:
            self.add_page()

        r, g, b = sec["color"]

        # Section header with colored bar on left
        self.set_fill_color(r, g, b)
        self.rect(14, self.get_y(), 2, 10, "F")   # vertical colored bar

        self.set_x(19)
        self.set_font("DejaVu", "B", 13)
        self.set_text_color(15, 23, 42)
        self.cell(0, 8, sec["title"], new_x="LMARGIN", new_y="NEXT")

        # Tier badge
        self.set_x(19)
        self.set_font("DejaVu", "I", 9)
        self.set_text_color(r, g, b)
        self.cell(0, 5, f"Tier: {sec['tier']}",
                  new_x="LMARGIN", new_y="NEXT")

        self.ln(3)

        # Commands table
        self.set_font("DejaVu", "", 10)
        self.set_text_color(15, 23, 42)

        cmd_w  = 62
        desc_w = 118

        for cmd, desc in sec["commands"]:
            # Page-break-aware
            if self.get_y() > 275:
                self.add_page()

            y_start = self.get_y()

            # Command column (monospace-like via Courier, colored)
            self.set_font("DejaVuMono", "B", 9)
            self.set_text_color(r, g, b)
            self.multi_cell(cmd_w, 5.5, cmd, align="L")
            y_after_cmd = self.get_y()

            # Description column
            self.set_y(y_start)
            self.set_x(14 + cmd_w)
            self.set_font("DejaVu", "", 9)
            self.set_text_color(71, 85, 105)
            self.multi_cell(desc_w, 5.5, desc, align="L")
            y_after_desc = self.get_y()

            # Jump past longer column
            self.set_y(max(y_after_cmd, y_after_desc))

            # Subtle separator line
            self.set_draw_color(226, 232, 240)
            self.set_line_width(0.1)
            self.line(14, self.get_y() + 1, 196, self.get_y() + 1)
            self.ln(3)

        self.ln(5)

    def appendix(self):
        self.add_page()

        self.set_font("DejaVu", "B", 16)
        self.set_text_color(15, 23, 42)
        self.cell(0, 10, "Quick Reference", new_x="LMARGIN", new_y="NEXT")

        self.set_font("DejaVu", "I", 10)
        self.set_text_color(100, 116, 139)
        self.cell(0, 6,
                  "Tips singkat buat pemakaian sehari-hari",
                  new_x="LMARGIN", new_y="NEXT")
        self.ln(6)

        tips = [
            ("Daily workflow pagi",
             "/ihsg -> cek regime market  |  /scan -> lihat sektor kuat  |  "
             "/signal KODE -> analisa kandidat  |  /swing KODE -> konfirmasi setup"),
            ("Catat trade baru",
             "/portfolio -> ketik: beli BBCA 10 lot 9400 sl 9200 tp 9700 tgl 15 April"),
            ("Review performa",
             "/portfolio -> [Portofolio] cek open  |  /debrief -> stats win rate  |  "
             "/export -> backup XLSX bulanan"),
            ("Set custom alert",
             "/alert BBCA >9500 entry plan  (muncul saat harga tembus, Pro only)"),
            ("Share signal ke IG/Threads",
             "/share BBCA -> dapat PNG card -> long-press Forward"),
            ("Kuota habis / rate limit",
             "Free 3 signal/hari, reset jam 00:00 WIB. Starter/Pro unlimited."),
            ("Hotkey portfolio",
             "Ketik langsung di mode /portfolio: 'riwayat' / 'portofolio' / 'posisi BBCA'"),
        ]

        for title, detail in tips:
            if self.get_y() > 270:
                self.add_page()

            self.set_font("DejaVu", "B", 11)
            self.set_text_color(8, 153, 129)
            self.cell(0, 6, title, new_x="LMARGIN", new_y="NEXT")

            self.set_font("DejaVu", "", 9)
            self.set_text_color(71, 85, 105)
            self.multi_cell(0, 5, detail, align="L")
            self.ln(4)

        # Contact & disclaimer
        self.ln(4)
        self.set_draw_color(226, 232, 240)
        self.line(14, self.get_y(), 196, self.get_y())
        self.ln(6)

        self.set_font("DejaVu", "B", 11)
        self.set_text_color(15, 23, 42)
        self.cell(0, 6, "Kontak & Disclaimer", new_x="LMARGIN", new_y="NEXT")

        self.set_font("DejaVu", "", 9)
        self.set_text_color(71, 85, 105)
        self.ln(2)
        self.multi_cell(0, 5,
            "- Bot Telegram: @OrionIDXBot (cek /start)\n"
            "- Admin kontak: /upgrade -> klik tombol DM Admin\n"
            "- Source code: github.com/gencode22/signalbot-idx (public, MIT license)\n"
            "\n"
            "Bot ini untuk edukasi. Data delay ~15 menit (yfinance).\n"
            "BUKAN rekomendasi investasi. DYOR dan pakai money management.",
            align="L",
        )


# ══════════════════════════════════════════════════════════════════════════════
# MAIN
# ══════════════════════════════════════════════════════════════════════════════

def main():
    pdf = CommandsPDF()

    # Cover page
    pdf.cover()

    # Commands by section
    pdf.add_page()
    for sec in SECTIONS:
        pdf.section(sec)

    # Appendix
    pdf.appendix()

    out = "Orion_Commands_Cheatsheet.pdf"
    pdf.output(out)
    print(f"Generated: {out}")
    print(f"Total commands: {sum(len(s['commands']) for s in SECTIONS)}")
    print(f"Total sections: {len(SECTIONS)}")


if __name__ == "__main__":
    main()
