#!/bin/bash
# SignalBot IDX — Launcher
# Usage: ./run.sh

VENV="./venv/bin/activate"
if [ ! -f "$VENV" ]; then
  echo "[ERR] venv tidak ditemukan. Jalankan: python -m venv venv && pip install -r requirements.txt"
  exit 1
fi

source "$VENV"

echo ""
echo "======================================"
echo "     SignalBot IDX — Launcher"
echo "======================================"
echo ""
echo "  [1] Bot Discord + Dashboard (keduanya)"
echo "  [2] Bot Discord saja"
echo "  [3] Dashboard saja  →  http://localhost:8000"
echo ""
read -p "Pilih [1/2/3]: " PILIHAN

start_bot() {
  echo ""
  echo "[BOT] Menjalankan bot Discord..."
  python bot.py &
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

trap_exit() {
  echo ""
  echo "Menghentikan semua service..."
  [ -n "$BOT_PID"  ] && kill $BOT_PID  2>/dev/null
  [ -n "$DASH_PID" ] && kill $DASH_PID 2>/dev/null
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
    echo "  Semua service berjalan!"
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
  *)
    echo "[ERR] Pilihan tidak valid. Masukkan 1, 2, atau 3."
    exit 1
    ;;
esac
