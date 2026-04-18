"""telegram_bot.keyboards — Inline keyboard builders

Tombol interaktif di bawah pesan. Callback data format:
  action:code[:param]

Examples:
  chart:BBCA:3mo
  fa:BBCA
  detail:BBCA
"""
from telegram import InlineKeyboardButton, InlineKeyboardMarkup


def signal_keyboard(code: str) -> InlineKeyboardMarkup:
    """Tombol di bawah pesan /signal — akses fitur lanjutan."""
    code = code.upper()
    rows = [
        [
            InlineKeyboardButton("📈 Chart", callback_data=f"chart:{code}:3mo"),
            InlineKeyboardButton("🎯 S/R", callback_data=f"sr:{code}"),
            InlineKeyboardButton("⚡ Swing", callback_data=f"swing:{code}"),
        ],
        [
            InlineKeyboardButton("💰 Fundamental", callback_data=f"fa:{code}"),
            InlineKeyboardButton("🔍 Detail", callback_data=f"detail:{code}"),
        ],
        [
            InlineKeyboardButton("📰 Berita", callback_data=f"news:{code}"),
        ],
    ]
    return InlineKeyboardMarkup(rows)


def chart_period_keyboard(code: str, active_period: str = "3mo") -> InlineKeyboardMarkup:
    """Tombol periode chart.

    Note: 1mo tidak di-support karena generate_full_chart butuh min 20 bars.
    """
    code = code.upper()
    periods = [("3M", "3mo"), ("6M", "6mo"), ("1Y", "1y"), ("3Y", "3y")]

    def label(disp, period):
        return f"✅ {disp}" if period == active_period else disp

    rows = [
        [
            InlineKeyboardButton(label(disp, p), callback_data=f"chart:{code}:{p}")
            for disp, p in periods
        ],
        [
            InlineKeyboardButton("⬅️ Kembali ke Signal", callback_data=f"signal:{code}"),
        ],
    ]
    return InlineKeyboardMarkup(rows)


def scan_sektor_keyboard() -> InlineKeyboardMarkup:
    """Tombol pilih sektor untuk /scan."""
    rows = [
        [
            InlineKeyboardButton("🏦 Perbankan", callback_data="scan:Perbankan"),
            InlineKeyboardButton("⛏️ Energi", callback_data="scan:Energi & Tambang"),
        ],
        [
            InlineKeyboardButton("🏭 Industri", callback_data="scan:Industri"),
            InlineKeyboardButton("📡 Telko", callback_data="scan:Telko & Teknologi"),
        ],
        [
            InlineKeyboardButton("🛒 Consumer", callback_data="scan:Consumer & Ritel"),
            InlineKeyboardButton("🥇 Emas", callback_data="scan:Emas & Mineral"),
        ],
        [
            InlineKeyboardButton("🏘️ Properti", callback_data="scan:Properti"),
            InlineKeyboardButton("🌐 Semua", callback_data="scan:all"),
        ],
    ]
    return InlineKeyboardMarkup(rows)


def news_source_keyboard(active: str = "all") -> InlineKeyboardMarkup:
    """Tombol pilih sumber berita."""
    def label(disp, src):
        return f"✅ {disp}" if src == active else disp

    rows = [
        [
            InlineKeyboardButton(label("🌐 Semua", "all"), callback_data="news:all"),
            InlineKeyboardButton(label("🌏 Global", "global"), callback_data="news:global"),
            InlineKeyboardButton(label("🇮🇩 Indonesia", "id"), callback_data="news:id"),
        ],
    ]
    return InlineKeyboardMarkup(rows)


def help_keyboard() -> InlineKeyboardMarkup:
    """Tombol help — kategori command."""
    rows = [
        [
            InlineKeyboardButton("📊 Teknikal", callback_data="help:teknikal"),
            InlineKeyboardButton("💰 Fundamental", callback_data="help:fundamental"),
        ],
        [
            InlineKeyboardButton("🔍 Screener", callback_data="help:screener"),
            InlineKeyboardButton("📰 Berita & Edu", callback_data="help:news"),
        ],
        [
            InlineKeyboardButton("💎 Paket & Harga", callback_data="help:premium"),
            InlineKeyboardButton("🏠 Home", callback_data="help:home"),
        ],
    ]
    return InlineKeyboardMarkup(rows)
