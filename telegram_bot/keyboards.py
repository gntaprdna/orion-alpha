"""telegram_bot.keyboards — Inline keyboard builders

Callback data format:  action:code[:param]
Examples:
  chart:BBCA:3mo  |  fa:BBCA  |  detail:BBCA
"""
from telegram import InlineKeyboardButton, InlineKeyboardMarkup


def signal_keyboard(code: str) -> InlineKeyboardMarkup:
    """Tombol di bawah pesan /signal."""
    code = code.upper()
    return InlineKeyboardMarkup([
        [
            InlineKeyboardButton("📈 Chart",  callback_data=f"chart:{code}:3mo"),
            InlineKeyboardButton("⚡ Swing",  callback_data=f"swing:{code}"),
            InlineKeyboardButton("🎯 S/R",    callback_data=f"sr:{code}"),
        ],
        [
            InlineKeyboardButton("📊 FA",     callback_data=f"fa:{code}"),
            InlineKeyboardButton("🔍 Detail", callback_data=f"detail:{code}"),
            InlineKeyboardButton("📰 Berita", callback_data=f"news:{code}"),
        ],
    ])


def chart_period_keyboard(code: str, active_period: str = "3mo") -> InlineKeyboardMarkup:
    """Tombol periode chart."""
    code = code.upper()
    periods = [("3B", "3mo"), ("6B", "6mo"), ("1T", "1y"), ("3T", "3y")]

    def label(disp, period):
        return f"· {disp} ·" if period == active_period else disp

    return InlineKeyboardMarkup([
        [
            InlineKeyboardButton(label(d, p), callback_data=f"chart:{code}:{p}")
            for d, p in periods
        ],
        [
            InlineKeyboardButton("← Kembali", callback_data=f"signal:{code}"),
        ],
    ])


def scan_sektor_keyboard() -> InlineKeyboardMarkup:
    """Tombol pilih sektor untuk /scan."""
    return InlineKeyboardMarkup([
        [
            InlineKeyboardButton("🏦 Perbankan",  callback_data="scan:Perbankan"),
            InlineKeyboardButton("⛏️ Energi",     callback_data="scan:Energi & Tambang"),
        ],
        [
            InlineKeyboardButton("🏭 Industri",   callback_data="scan:Industri"),
            InlineKeyboardButton("📡 Telko",       callback_data="scan:Telko & Teknologi"),
        ],
        [
            InlineKeyboardButton("🛒 Consumer",   callback_data="scan:Consumer & Ritel"),
            InlineKeyboardButton("🥇 Emas",        callback_data="scan:Emas & Mineral"),
        ],
        [
            InlineKeyboardButton("🏘️ Properti",   callback_data="scan:Properti"),
            InlineKeyboardButton("🌐 Semua",       callback_data="scan:all"),
        ],
    ])


def news_source_keyboard(active: str = "all") -> InlineKeyboardMarkup:
    """Tombol pilih sumber berita."""
    def label(disp, src):
        return f"· {disp} ·" if src == active else disp

    return InlineKeyboardMarkup([
        [
            InlineKeyboardButton(label("🌐 Semua",    "all"),    callback_data="news:all"),
            InlineKeyboardButton(label("🌏 Global",   "global"), callback_data="news:global"),
            InlineKeyboardButton(label("🇮🇩 ID",     "id"),     callback_data="news:id"),
        ],
    ])


def upgrade_keyboard() -> InlineKeyboardMarkup:
    """Tombol pilih paket di /upgrade."""
    return InlineKeyboardMarkup([
        [
            InlineKeyboardButton("⭐ Pilih Starter",  callback_data="upgrade:starter"),
            InlineKeyboardButton("💎 Pilih Pro",       callback_data="upgrade:pro"),
        ],
        [
            InlineKeyboardButton("📊 Bandingkan Paket", callback_data="upgrade:compare"),
        ],
    ])


def upgrade_back_keyboard() -> InlineKeyboardMarkup:
    """Tombol kembali dari detail paket."""
    return InlineKeyboardMarkup([[
        InlineKeyboardButton("← Kembali", callback_data="upgrade:home"),
    ]])


def start_keyboard() -> InlineKeyboardMarkup:
    """Tombol di bawah /start."""
    return InlineKeyboardMarkup([
        [
            InlineKeyboardButton("📖 Panduan",     callback_data="help:home"),
            InlineKeyboardButton("⭐ Lihat Paket",  callback_data="upgrade:home"),
        ],
    ])


def help_keyboard() -> InlineKeyboardMarkup:
    """Tombol help — kategori command."""
    return InlineKeyboardMarkup([
        [
            InlineKeyboardButton("📊 Teknikal",    callback_data="help:teknikal"),
            InlineKeyboardButton("💰 Fundamental", callback_data="help:fundamental"),
        ],
        [
            InlineKeyboardButton("🔍 Screener",    callback_data="help:screener"),
            InlineKeyboardButton("📰 Berita & Edu",callback_data="help:news"),
        ],
        [
            InlineKeyboardButton("💎 Paket",       callback_data="help:premium"),
            InlineKeyboardButton("🏠 Home",         callback_data="help:home"),
        ],
    ])


def quick_help_keyboard() -> InlineKeyboardMarkup:
    """Tombol ringkas — Help + Upgrade, untuk error/dead-end pages."""
    return InlineKeyboardMarkup([[
        InlineKeyboardButton("📖 Help",     callback_data="help:home"),
        InlineKeyboardButton("⭐ Upgrade",  callback_data="upgrade:home"),
    ]])
