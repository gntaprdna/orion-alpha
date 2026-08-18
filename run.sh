#!/bin/bash
# Orion — Launcher
# Usage: ./run.sh

VENV="./venv/bin/activate"
if [ ! -f "$VENV" ]; then
  echo "[ERR] venv tidak ditemukan. Jalankan: python -m venv venv && pip install -r requirements.txt"
  exit 1
fi

source "$VENV"

echo ""
echo "======================================"
echo "     Orion — Launcher"
echo "======================================"
echo ""
echo "  [1] Bot Discord + Dashboard"
echo "  [2] Bot Discord saja"
echo "  [3] Dashboard saja  →  http://localhost:8000"
echo "  [4] Telegram bot saja"
echo "  [5] Semua (Discord + Dashboard + Telegram)"
echo ""
read -p "Pilih [1/2/3/4/5]: " PILIHAN

start_bot() {
  echo ""
  echo "[BOT] Menjalankan bot Discord (discord_bot package)..."
  python -m discord_bot.main &
  BOT_PID=$!
  echo "[BOT] PID: $BOT_PID"
}

start_dashboard() {
  echo ""
  echo "[DASH] Menjalankan web dashboard di port 8000..."
  uvicorn dashboard.server:app --host 127.0.0.1 --port 8000 &
  DASH_PID=$!
  echo "[DASH] PID: $DASH_PID"
  echo "[DASH] Buka → http://localhost:8000"
}

start_telegram() {
  echo ""
  echo "[TELE] Menjalankan Telegram bot..."
  python -m telegram_bot.main &
  TELE_PID=$!
  echo "[TELE] PID: $TELE_PID"
}

trap_exit() {
  echo ""
  echo "Menghentikan semua service..."
  [ -n "$BOT_PID"  ] && kill $BOT_PID  2>/dev/null
  [ -n "$DASH_PID" ] && kill $DASH_PID 2>/dev/null
  [ -n "$TELE_PID" ] && kill $TELE_PID 2>/dev/null
  exit 0
}
trap trap_exit SIGINT SIGTERM

case "$PILIHAN" in
  1)
    start_bot
    sleep 1
    start_dashboard
    echo ""
    echo "======================================"
    echo "  Discord + Dashboard berjalan!"
    echo "  Dashboard → http://localhost:8000"
    echo "  Ctrl+C untuk stop keduanya"
    echo "======================================"
    wait $BOT_PID $DASH_PID
    ;;
  2)
    start_bot
    echo ""
    echo "  Ctrl+C untuk stop"
    wait $BOT_PID
    ;;
  3)
    start_dashboard
    echo ""
    echo "  Ctrl+C untuk stop"
    wait $DASH_PID
    ;;
  4)
    start_telegram
    echo ""
    echo "  Ctrl+C untuk stop"
    wait $TELE_PID
    ;;
  5)
    start_bot
    sleep 1
    start_dashboard
    sleep 1
    start_telegram
    echo ""
    echo "======================================"
    echo "  Semua service berjalan!"
    echo "  Discord  : aktif"
    echo "  Dashboard → http://localhost:8000"
    echo "  Telegram : aktif"
    echo "  Ctrl+C untuk stop semua"
    echo "======================================"
    wait $BOT_PID $DASH_PID $TELE_PID
    ;;
  *)
    echo "[ERR] Pilihan tidak valid. Masukkan 1-5."
    exit 1
    ;;
esac
