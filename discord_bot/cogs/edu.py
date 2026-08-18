"""EduCog — !edu, !kamus."""
from datetime import datetime

import discord
from discord.ext import commands

from core.config import EDU_TOPICS, EDU_ALIASES, KAMUS

from discord_bot.embeds import edu_topic_embed


class EduCog(commands.Cog):
    def __init__(self, bot):
        self.bot = bot

    @commands.command(name="edu")
    async def edu_cmd(self, ctx, *, topik: str = None):
        if topik is None:
            keys = list(EDU_TOPICS.keys())
            cats = {}
            for k in keys:
                cat = EDU_TOPICS[k]["kategori"]
                cats.setdefault(cat, []).append(k)
            e = discord.Embed(
                title="📚 Daftar Topik Edukasi",
                description="Gunakan `!edu [topik]` untuk belajar. Contoh: `!edu rsi`",
                color=0x4f98a3)
            for cat, ks in cats.items():
                e.add_field(name=cat,
                    value=" ".join([f"`{k}`" for k in ks]), inline=False)
            e.add_field(name="🔍 Alias yang tersedia",
                value="`bb`, `sr`, `per`, `pbv`, `bi rate`, `kurs`, dll → ketik `!edu [alias]`", inline=False)
            e.set_footer(text="!kamus [istilah] | !edu [topik] | !weeklybrief")
            await ctx.send(embed=e)
            return

        key = topik.lower().strip()
        key = EDU_ALIASES.get(key, key)
        if key not in EDU_TOPICS:
            matches = [k for k in EDU_TOPICS if key in k or key in EDU_TOPICS[k]["judul"].lower()]
            if matches:
                key = matches[0]
            else:
                await ctx.send(f"❌ Topik `{topik}` tidak ditemukan. Ketik `!edu` untuk daftar lengkap."); return

        await ctx.message.add_reaction("✅")
        await ctx.send(embed=edu_topic_embed(key))

    @commands.command(name="kamus")
    async def kamus_cmd(self, ctx, *, istilah: str = None):
        if istilah is None:
            e = discord.Embed(title="📖 Kamus Istilah Saham & Ekonomi",
                description="Ketik `!kamus [istilah]` untuk definisi lengkap", color=0x4f98a3)
            e.add_field(name="Tersedia",
                value=" ".join([f"`{k}`" for k in KAMUS.keys()]), inline=False)
            await ctx.send(embed=e)
            return

        key = istilah.lower().strip().replace(" ", "_").replace("/", "_")
        key = EDU_ALIASES.get(istilah.lower().strip(), key)
        if key not in KAMUS:
            matches = [k for k in KAMUS if key in k]
            if matches:
                key = matches[0]
            else:
                await ctx.send(f"❌ Istilah `{istilah}` tidak ada di kamus. Ketik `!kamus` untuk daftar."); return

        e = discord.Embed(
            title=f"📖 {key.upper()}",
            description=KAMUS[key],
            color=0x4f98a3, timestamp=datetime.now())
        e.set_footer(text="Orion Alpha — Kamus Istilah | !edu [topik] untuk penjelasan lengkap")
        await ctx.message.add_reaction("✅")
        await ctx.send(embed=e)


async def setup(bot):
    await bot.add_cog(EduCog(bot))
