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
sleep 1

# Window 0: Telegram bot
tmux send-keys -t "$SESSION:0" "cd $ROOT && ./venv/bin/python3 -m telegram_bot.main" C-m

# Window 1: Discord bot (Cogs-based, new entry point)
tmux new-window -t "$SESSION" -n "discord"
sleep 0.5
tmux send-keys -t "$SESSION:1" "cd $ROOT && ./venv/bin/python3 -m discord_bot.main" C-m

# Window 2: Ollama (local AI)
tmux new-window -t "$SESSION" -n "ollama"
sleep 0.5
tmux send-keys -t "$SESSION:2" "ollama serve" C-m

# Kembali ke window telegram
tmux select-window -t "$SESSION:0"

echo "✅ Orion started di tmux session '$SESSION'"
echo ""
echo "Navigasi:"
echo "  tmux attach -t $SESSION        — attach ke session"
echo "  Ctrl+B, 0  — Telegram"
echo "  Ctrl+B, 1  — Discord"
echo "  Ctrl+B, 2  — Ollama (local AI)"
echo "  Ctrl+B, d  — detach (semua tetap jalan)"
echo "  tmux kill-session -t $SESSION  — stop semua"
echo ""

tmux attach -t "$SESSION"
