"""Entry point — run with: python -m discord_bot.main

Load all cogs dan start the Discord bot. Equivalent dengan legacy bot.py,
tapi dipecah ke folder structure yang idiomatic discord.py.
"""
import asyncio
import os
from dotenv import load_dotenv

load_dotenv()

from discord_bot.bot import bot

# Cogs loaded in order — basic + help first (lightweight), then feature cogs,
# tasks last (starts background loops on cog_load).
COGS = [
    "discord_bot.cogs.basic",
    "discord_bot.cogs.help_cog",
    "discord_bot.cogs.signal",
    "discord_bot.cogs.market",
    "discord_bot.cogs.fundamental",
    "discord_bot.cogs.analysis",
    "discord_bot.cogs.news",
    "discord_bot.cogs.edu",
    "discord_bot.cogs.journal",
    "discord_bot.cogs.tasks",
]


async def main():
    token = os.getenv("DISCORD_TOKEN")
    if not token:
        print("❌ DISCORD_TOKEN tidak ada di .env")
        return

    # Backup semua DB sebelum start — kalau user cuma jalanin Discord (bukan
    # Telegram), backup harian tetap ada. Rotasi 7 hari ditangani backup_all.
    try:
        from core.backup import backup_all
        result = backup_all()
        ok_count = sum(1 for v in result.values() if v == "ok")
        print(f"💾 Backup: {ok_count}/{len(result)} DB OK")
    except Exception as e:
        print(f"⚠️  Backup gagal (non-fatal): {e}")

    async with bot:
        for cog in COGS:
            try:
                await bot.load_extension(cog)
                print(f"✅ Loaded {cog}")
            except Exception as e:
                print(f"❌ Gagal load {cog}: {e}")
        await bot.start(token)


if __name__ == "__main__":
    try:
        asyncio.run(main())
    except KeyboardInterrupt:
        print("\n👋 Bot stopped.")
