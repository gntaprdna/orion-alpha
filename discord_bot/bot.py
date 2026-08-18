"""
discord_bot.bot — Shared bot instance + lifecycle events.

The `bot` object is imported by main.py and every cog. on_ready and
status_rotation live here because they involve the bot object itself.
"""
import os
import random
import sqlite3
import asyncio
import discord
from discord.ext import commands, tasks
from datetime import datetime
from dotenv import load_dotenv

load_dotenv()

# ══════════════════════════════════════════════════════════════════════════════
# CORE imports — re-used across cogs
# ══════════════════════════════════════════════════════════════════════════════
from core.config import (
    DISCORD_TOKEN, SIGNAL_CHANNEL, BRIEF_CHANNEL, EDU_CHANNEL, ALERT_CHANNEL,
    JOURNAL_CHANNEL_ID, JOURNAL_DB_PATH, WIB, EIDO_OVERNIGHT_THRESHOLD,
    WATCHLIST, WATCHLIST_FLAT, SEKTOR_MAP, IDX30, LQ45, ALL_IDX_STOCKS,
    TIPS, EDU_TOPICS, EDU_ALIASES, KAMUS,
    DAILY_TIPS,
)
from core.journal import _journal_init_db
from core.market import _cache_load


# ══════════════════════════════════════════════════════════════════════════════
# Bot instance
# ══════════════════════════════════════════════════════════════════════════════
intents = discord.Intents.default()
intents.message_content = True
bot = commands.Bot(command_prefix="!", intents=intents)
bot.remove_command("help")


# ══════════════════════════════════════════════════════════════════════════════
# Lifecycle events
# ══════════════════════════════════════════════════════════════════════════════
@bot.event
async def on_ready():
    print(f"✅ Orion Alpha v2.0.6 Online: {bot.user}")
    _journal_init_db()
    _cache_load()  # restore cache dari restart sebelumnya
    # Tasks are started in TasksCog via cog_load().
    # status_rotation started here karena related to bot presence.
    if not status_rotation.is_running():
        status_rotation.start()
    print(f"📋 Watchlist: {len(WATCHLIST_FLAT)} saham")
    print("🕐 Auto Brief: 08:45 / 12:15 / 16:15 WIB (Senin-Jumat)")
    print("📚 Edu Loop: 07:30 tip harian | Senin 08:00 weekly lesson | 13:00 quiz siang")
    print("🔔 Breakout Alert: setiap 15 menit jam 09:00–16:00 WIB (Senin-Jumat)")
    print(f"📝 Signal Journal: aktif" + (f" → channel {JOURNAL_CHANNEL_ID}" if JOURNAL_CHANNEL_ID else " (SQLite only)"))


@tasks.loop(seconds=30)
async def status_rotation():
    statuses = [
        f"📈 {len(WATCHLIST_FLAT)} saham BEI | !help",
        "🔍 !signal [KODE] — Full TA",
        "📊 !chart [KODE] — Candlestick Chart",
        "🕐 !mtf [KODE] — Multi-Timeframe",
        "📐 !sr [KODE] — Support & Resistance",
        "🔄 !scan — Scan 60 Saham",
    ]
    await bot.change_presence(activity=discord.Activity(
        type=discord.ActivityType.watching, name=random.choice(statuses)))


@bot.event
async def on_command_error(ctx, error):
    if isinstance(error, commands.MissingRequiredArgument):
        await ctx.send("⚠️ Ketik `!help` untuk format perintah.")
    elif isinstance(error, commands.CommandNotFound):
        await ctx.send("❓ Perintah tidak dikenal. Ketik `!help`")
    else:
        import traceback
        tb = traceback.format_exception(type(error), error, error.__traceback__)
        print(f"[ERR] {''.join(tb)}")
        await ctx.send(f"❌ Error: `{type(error).__name__}: {str(error)[:200]}`")
