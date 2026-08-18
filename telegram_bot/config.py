"""telegram_bot.config — Konfigurasi Telegram bot

Load TELEGRAM_TOKEN dari .env dan validasi.
"""
import os
import sys
from dotenv import load_dotenv

load_dotenv()

TELEGRAM_TOKEN = os.getenv("TELEGRAM_TOKEN", "").strip()

if not TELEGRAM_TOKEN:
    print("ERROR: TELEGRAM_TOKEN belum di-set di .env", file=sys.stderr)
    print("Buat bot via @BotFather di Telegram, lalu tambahkan:", file=sys.stderr)
    print("  TELEGRAM_TOKEN=your_token_here", file=sys.stderr)
    sys.exit(1)

# ── Admin IDs ─────────────────────────────────────────────────────────────────
# Source of truth di core.config — re-export supaya handler lama masih jalan.
from core.config import ADMIN_IDS  # noqa: E402,F401

# ── Payment info ──────────────────────────────────────────────────────────────
# QRIS image bundled di telegram_bot/assets/qris.png — bayar via scan.
# Admin Telegram username untuk konfirmasi bukti bayar (tanpa @).
ADMIN_CONTACT_USERNAME = os.getenv("ADMIN_CONTACT_USERNAME", "").strip().lstrip("@")

# ── Owner AI (restricted access) ─────────────────────────────────────────────
_owner_raw = os.getenv("OWNER_TELEGRAM_ID", "").strip()
OWNER_TELEGRAM_ID: int = int(_owner_raw) if _owner_raw.isdigit() else 0

# ── Trusted groups (untuk anonymous admin invocation di grup) ────────────────
# Anonymous admin posts ke grup ga expose user.id sebenarnya (Telegram pakai
# GroupAnonymousBot internal id 1087968824). Supaya AI tools bisa invoke
# dari anonymous mode, owner whitelist group_id(s) yang trusted.
# Format: comma-separated negative integers (e.g. -1001234567890,-1009876543210).
# Cara dapat group_id: forward pesan dari grup ke @userinfobot, atau pakai
# /whoami command dari bot di dalam grup target.
_trusted_raw = os.getenv("TRUSTED_GROUP_IDS", "")
TRUSTED_GROUP_IDS: set[int] = set()
for _s in _trusted_raw.split(","):
    _s = _s.strip()
    if _s and _s.lstrip("-").isdigit():
        TRUSTED_GROUP_IDS.add(int(_s))

# ── Channel auto-post (morning brief 08:30 + closing recap 16:30) ────────────
# Format: @username (public) atau -100xxx numeric ID (private).
# Empty/0/None disable channel automation di runtime.
_chan_raw = os.getenv("TELEGRAM_CHANNEL_ID", "").strip()
if _chan_raw and _chan_raw not in ("0", "None", "none"):
    # Numeric ID (-100xxx) cast ke int; @username biarin string
    TELEGRAM_CHANNEL_ID: str | int | None = (
        int(_chan_raw) if _chan_raw.lstrip("-").isdigit() else _chan_raw
    )
else:
    TELEGRAM_CHANNEL_ID = None

# ── UI constants ─────────────────────────────────────────────────────────────
BOT_NAME    = "Orion Alpha"
BOT_VERSION = "1.0"

# Disclaimer yang muncul di setiap analisis
DISCLAIMER = (
    "_⚠️ Bot ini untuk edukasi, bukan rekomendasi investasi resmi. "
    "Data delay ~15 menit (yfinance). DYOR._"
)
