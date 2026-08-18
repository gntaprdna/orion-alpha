"""run_all.py — Jalankan Discord bot, Telegram bot, dan Dashboard sekaligus.

Usage:
    python run_all.py
    python run_all.py --no-discord      # skip Discord

Tekan Ctrl+C untuk stop semua.
"""
import os
import subprocess
import sys
import time
import signal
import threading
import argparse
from pathlib import Path

ROOT = Path(__file__).parent

# ANSI color codes
COLORS = {
    "discord":   "\033[34m",  # biru
    "telegram":  "\033[32m",  # hijau
    "api":       "\033[35m",  # magenta
    "reset":     "\033[0m",
}

# Pilih Python: Pakai venv jika ada (lokal), jika tidak ada pakai sys.executable (Render)
VENV_PYTHON = ROOT / "venv" / "bin" / "python"
if VENV_PYTHON.exists():
    PYTHON = str(VENV_PYTHON)
else:
    PYTHON = sys.executable

# API server (api_server.py) menangani semua HTTP request termasuk health check.
# HealthCheckHandler lama sudah tidak diperlukan.


def stream_output(proc: subprocess.Popen, label: str):
    """Stream output dari subprocess ke terminal dengan label berwarna."""
    color = COLORS.get(label, "")
    reset = COLORS["reset"]
    prefix = f"{color}[{label.upper()}]{reset} "
    for line in proc.stdout:
        print(prefix + line, end="", flush=True)


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--no-discord",   action="store_true")
    parser.add_argument("--no-telegram",  action="store_true")
    args = parser.parse_args()

    processes: dict[str, subprocess.Popen] = {}

    commands = {}
    if not args.no_discord:
        commands["discord"] = [PYTHON, "-m", "discord_bot.main"]
    if not args.no_telegram:
        commands["telegram"] = [PYTHON, "-m", "telegram_bot.main"]
    # API server selalu jalan (untuk ORIS Agent)
    commands["api"] = [PYTHON, "api_server.py"]

    print(f"\n🚀 Starting {len(commands)} service(s)...\n")

    # API server menangani health check Railway via /health
    # (tidak perlu lagi run_health_check_server)

    # Start semua proses
    for label, cmd in commands.items():
        try:
            proc = subprocess.Popen(
                cmd,
                cwd=str(ROOT),
                stdout=subprocess.PIPE,
                stderr=subprocess.STDOUT,
                text=True,
                bufsize=1,
            )
            processes[label] = proc
            # Stream output di thread terpisah
            t = threading.Thread(target=stream_output, args=(proc, label), daemon=True)
            t.start()
            print(f"  ✅ {label.capitalize()} started (PID {proc.pid})")
        except Exception as e:
            print(f"  ❌ {label.capitalize()} failed to start: {e}")

    if not processes:
        print("Tidak ada service yang berjalan. Exit.")
        sys.exit(1)

    print(f"\n  Tekan Ctrl+C untuk stop semua.\n")

    # Handle Ctrl+C — kill semua proses
    def shutdown(sig, frame):
        print("\n\n🛑 Stopping all services...\n")
        for label, proc in processes.items():
            if proc.poll() is None:
                proc.terminate()
                print(f"  ⏹  {label.capitalize()} stopped.")
        sys.exit(0)

    signal.signal(signal.SIGINT, shutdown)
    signal.signal(signal.SIGTERM, shutdown)

    # Monitor proses — restart kalau crash (optional)
    while True:
        for label, proc in list(processes.items()):
            ret = proc.poll()
            if ret is not None:
                color = COLORS.get(label, "")
                reset = COLORS["reset"]
                print(f"\n{color}[{label.upper()}]{reset} ⚠️  Crashed (exit {ret}). Restarting in 5s...")
                time.sleep(5)
                # Restart
                new_proc = subprocess.Popen(
                    commands[label],
                    cwd=str(ROOT),
                    stdout=subprocess.PIPE,
                    stderr=subprocess.STDOUT,
                    text=True,
                    bufsize=1,
                )
                processes[label] = new_proc
                t = threading.Thread(target=stream_output, args=(new_proc, label), daemon=True)
                t.start()
                print(f"{color}[{label.upper()}]{reset} ✅ Restarted (PID {new_proc.pid})")
        time.sleep(2)


if __name__ == "__main__":
    main()
