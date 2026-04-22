#!/bin/bash
# tmux_start.sh — Jalankan semua bot Orion di tmux session

SESSION="orion"
ROOT="$(cd "$(dirname "$0")" && pwd)"
PYTHON="$ROOT/venv/bin/activate"

# Kalau session sudah ada, attach saja
if tmux has-session -t "$SESSION" 2>/dev/null; then
    echo "Session '$SESSION' sudah ada. Attach..."
    tmux attach -t "$SESSION"
    exit 0
fi

# Buat session baru dengan window pertama: Telegram
tmux new-session -d -s "$SESSION" -n "telegram" -x 220 -y 50

# Window 1: Telegram bot
tmux send-keys -t "$SESSION:telegram" "cd $ROOT && source $PYTHON && python -m telegram_bot.main" Enter

# Window 2: Discord bot
tmux new-window -t "$SESSION" -n "discord"
tmux send-keys -t "$SESSION:discord" "cd $ROOT && source $PYTHON && python bot.py" Enter

# Window 3: Dashboard
tmux new-window -t "$SESSION" -n "dashboard"
tmux send-keys -t "$SESSION:dashboard" "cd $ROOT && source $PYTHON && uvicorn dashboard.server:app --host 127.0.0.1 --port 8000" Enter

# Window 4: Ollama (local AI)
tmux new-window -t "$SESSION" -n "ollama"
tmux send-keys -t "$SESSION:ollama" "ollama serve" Enter

# Kembali ke window telegram
tmux select-window -t "$SESSION:telegram"

echo "✅ Orion started di tmux session '$SESSION'"
echo ""
echo "Navigasi:"
echo "  tmux attach -t $SESSION        — attach ke session"
echo "  Ctrl+B, 1  — Telegram"
echo "  Ctrl+B, 2  — Discord"
echo "  Ctrl+B, 3  — Dashboard"
echo "  Ctrl+B, 4  — Ollama (local AI)"
echo "  Ctrl+B, d  — detach (semua tetap jalan)"
echo "  tmux kill-session -t $SESSION  — stop semua"
echo ""

tmux attach -t "$SESSION"
