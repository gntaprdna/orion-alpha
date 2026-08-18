"""telegram_bot.keyboards — Inline keyboard builders

Callback data format:  action:code[:param]
Examples:
  chart:BBCA:3mo  |  fa:BBCA  |  detail:BBCA
"""
from telegram import InlineKeyboardButton, InlineKeyboardMarkup


def signal_keyboard(code: str, sl: float | None = None,
                    tp1: float | None = None) -> InlineKeyboardMarkup:
    """Tombol di bawah pesan /signal.

    Args:
        sl, tp1: Kalau di-pass, tampilkan quick-action row buat one-tap
            "Alert SL" / "Alert TP1" / "+Watchlist". Tanpa nilai → quick row
            dilewati (signal SELL atau IHSG yang gak punya level).
    """
    code = code.upper()
    rows = [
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
    ]
    quick = []
    if sl and sl > 0:
        sl_int = int(sl)
        quick.append(InlineKeyboardButton(
            f"🔔 Alert SL {sl_int:,}".replace(",", "."),
            callback_data=f"qalert:{code}:sl:{sl_int}",
        ))
    if tp1 and tp1 > 0:
        tp1_int = int(tp1)
        quick.append(InlineKeyboardButton(
            f"🔔 Alert TP1 {tp1_int:,}".replace(",", "."),
            callback_data=f"qalert:{code}:tp1:{tp1_int}",
        ))
    quick.append(InlineKeyboardButton("⭐ +Watchlist", callback_data=f"qwl:{code}"))
    rows.append(quick)
    return InlineKeyboardMarkup(rows)


def chart_period_keyboard(code: str, active_period: str = "3mo",
                          show_back: bool = True) -> InlineKeyboardMarkup:
    """Tombol periode chart.

    show_back=False untuk IHSG (index ga punya /signal view yang meaningful).
    """
    code = code.upper()
    periods    = [("1M", "1m"), ("3M", "3mo"), ("6M", "6mo"), ("1Y", "1y"), ("3Y", "3y")]   # daily candles
    timeframes = [("⏱ 1-Day", "1d"), ("📅 Weekly", "1wk"), ("📅 Monthly", "1mo")]  # intraday + candle timeframe

    def label(disp, period):
        return f"· {disp} ·" if period == active_period else disp

    rows = [
        [InlineKeyboardButton(label(d, p), callback_data=f"chart:{code}:{p}") for d, p in periods],
        [InlineKeyboardButton(label(d, p), callback_data=f"chart:{code}:{p}") for d, p in timeframes],
    ]
    if show_back:
        rows.append([
            InlineKeyboardButton("← Kembali", callback_data=f"signal:{code}"),
        ])
    return InlineKeyboardMarkup(rows)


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
        [
            InlineKeyboardButton("🎁 Coba Starter Gratis 1 Bulan", callback_data="upgrade:trial"),
        ],
    ])


def upgrade_back_keyboard() -> InlineKeyboardMarkup:
    """Tombol kembali dari detail paket."""
    return InlineKeyboardMarkup([[
        InlineKeyboardButton("← Kembali", callback_data="upgrade:home"),
    ]])


# ── Admin tap-to-upgrade flow (dipakai /checkuser + owner claim DM) ────────────
# callback prefix `aup:` ditangani admin.callback_admin_upgrade.
def admin_upgrade_plan_keyboard(target_uid: int) -> InlineKeyboardMarkup:
    """Pilih plan. callback: aup:plan:<uid>:<plan>."""
    return InlineKeyboardMarkup([
        [InlineKeyboardButton("⭐ Starter", callback_data=f"aup:plan:{target_uid}:starter"),
         InlineKeyboardButton("💎 Pro",     callback_data=f"aup:plan:{target_uid}:pro")],
        [InlineKeyboardButton("✖️ Tutup",   callback_data="aup:cancel")],
    ])


def admin_upgrade_duration_keyboard(target_uid: int, plan: str) -> InlineKeyboardMarkup:
    """Pilih durasi. callback: aup:do:<uid>:<plan>:<months>."""
    return InlineKeyboardMarkup([
        [InlineKeyboardButton("1 bln",  callback_data=f"aup:do:{target_uid}:{plan}:1"),
         InlineKeyboardButton("3 bln",  callback_data=f"aup:do:{target_uid}:{plan}:3")],
        [InlineKeyboardButton("6 bln",  callback_data=f"aup:do:{target_uid}:{plan}:6"),
         InlineKeyboardButton("12 bln", callback_data=f"aup:do:{target_uid}:{plan}:12")],
        [InlineKeyboardButton("« Plan",  callback_data=f"aup:menu:{target_uid}"),
         InlineKeyboardButton("✖️ Tutup", callback_data="aup:cancel")],
    ])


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
            InlineKeyboardButton("🛠 Personal",    callback_data="help:personal"),
        ],
        [
            InlineKeyboardButton("📰 Berita & Edu",callback_data="help:news"),
            InlineKeyboardButton("💎 Paket",       callback_data="help:premium"),
        ],
        [
            InlineKeyboardButton("🏠 Home",         callback_data="help:home"),
        ],
    ])


def quick_help_keyboard() -> InlineKeyboardMarkup:
    """Tombol ringkas — Help + Upgrade, untuk error/dead-end pages."""
    return InlineKeyboardMarkup([[
        InlineKeyboardButton("📖 Help",     callback_data="help:home"),
        InlineKeyboardButton("⭐ Upgrade",  callback_data="upgrade:home"),
    ]])
