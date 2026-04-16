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

# ── UI constants ─────────────────────────────────────────────────────────────
BOT_NAME = "SignalBot IDX"
BOT_VERSION = "1.0"

# Disclaimer yang muncul di setiap analisis
DISCLAIMER = (
    "_⚠️ Bot ini untuk edukasi, bukan rekomendasi investasi resmi. "
    "Data delay ~15 menit (yfinance). DYOR._"
)
