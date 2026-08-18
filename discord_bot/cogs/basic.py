"""BasicCog — !ping."""
from discord.ext import commands


class BasicCog(commands.Cog):
    def __init__(self, bot):
        self.bot = bot

    @commands.command(name="ping")
    async def ping_cmd(self, ctx):
        await ctx.send(f"🏓 Pong! Latensi: **{round(self.bot.latency*1000)}ms**")


async def setup(bot):
    await bot.add_cog(BasicCog(bot))
