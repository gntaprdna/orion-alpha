"""NewsCog — !news, !watchlist."""
import asyncio
from datetime import datetime

import discord
from discord.ext import commands

from core.config import WIB, WATCHLIST, WATCHLIST_FLAT
from core.data import get_global_news, get_indonesia_news, get_emiten_news, fmt_news


class NewsCog(commands.Cog):
    def __init__(self, bot):
        self.bot = bot

    @commands.command(name="news")
    async def news_cmd(self, ctx, code: str = None):
        """!news / !news global / !news id / !news [KODE]"""
        async with ctx.typing():
            now_str = datetime.now(WIB).strftime("%d %b %Y %H:%M WIB")
            e = discord.Embed(color=0x4f98a3, timestamp=datetime.now())
            e.set_footer(text=f"Orion Alpha v2.0.6 • {now_str}")

            if code is None:
                global_news, id_news = await asyncio.gather(
                    asyncio.to_thread(get_global_news, 7),
                    asyncio.to_thread(get_indonesia_news, 7),
                )
                e.title = "📰 News Pasar — Global & Indonesia"
                e.description = "Berita terkini dari sumber global dan lokal"
                e.add_field(name="🌐 Global", value=fmt_news(global_news), inline=False)
                e.add_field(name="🇮🇩 Indonesia", value=fmt_news(id_news), inline=False)
            elif code.lower() == "global":
                news = await asyncio.to_thread(get_global_news, 7)
                e.title = "🌐 News Pasar Global"
                e.description = "Reuters · Investing.com · Yahoo Finance"
                e.add_field(name="", value=fmt_news(news), inline=False)
            elif code.lower() in ("id", "indonesia"):
                news = await asyncio.to_thread(get_indonesia_news, 7)
                e.title = "🇮🇩 News Pasar Modal Indonesia"
                e.description = "CNBC Indonesia · Bisnis.com · Kontan"
                e.add_field(name="", value=fmt_news(news), inline=False)
            else:
                news = await asyncio.to_thread(get_emiten_news, code.upper(), 5)
                e.title = f"📋 News — {code.upper()}"
                e.description = f"Yahoo Finance + RSS Indonesia (keyword: **{code.upper()}**)"
                e.add_field(name="", value=fmt_news(news), inline=False)

        await ctx.message.add_reaction("✅")
        await ctx.send(embed=e)

    @commands.command(name="watchlist")
    async def wl_cmd(self, ctx):
        e = discord.Embed(title=f"📋 Watchlist — {len(WATCHLIST_FLAT)} Saham",
            description="LQ45 + IDX30 + IDX80 (Feb–Apr 2026)", color=0x4f98a3)
        for sek, codes in WATCHLIST.items():
            e.add_field(name=sek, value=" ".join([f"`{c}`" for c in codes]), inline=False)
        e.set_footer(text="!scan [sektor] | !signal [KODE] | !mtf [KODE] | !chart [KODE]")
        await ctx.send(embed=e)


async def setup(bot):
    await bot.add_cog(NewsCog(bot))
