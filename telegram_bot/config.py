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
_admin_raw = os.getenv("ADMIN_TELEGRAM_IDS", "").strip()
ADMIN_IDS: set[int] = set()
for _id in _admin_raw.split(","):
    _id = _id.strip()
    if _id.isdigit():
        ADMIN_IDS.add(int(_id))

# ── Payment info ──────────────────────────────────────────────────────────────
PAYMENT_REKENING = os.getenv("PAYMENT_REKENING", "").strip()
PAYMENT_QRIS     = os.getenv("PAYMENT_QRIS", "").strip()

# Admin Telegram username untuk kontak pembayaran (tanpa @)
ADMIN_CONTACT_USERNAME = os.getenv("ADMIN_CONTACT_USERNAME", "").strip().lstrip("@")

# ── Owner AI (restricted access) ─────────────────────────────────────────────
_owner_raw = os.getenv("OWNER_TELEGRAM_ID", "").strip()
OWNER_TELEGRAM_ID: int = int(_owner_raw) if _owner_raw.isdigit() else 0

# ── UI constants ─────────────────────────────────────────────────────────────
BOT_NAME    = "Orion"
BOT_VERSION = "1.0"

# Disclaimer yang muncul di setiap analisis
DISCLAIMER = (
    "_⚠️ Bot ini untuk edukasi, bukan rekomendasi investasi resmi. "
    "Data delay ~15 menit (yfinance). DYOR._"
)
