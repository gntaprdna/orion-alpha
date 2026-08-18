"""HelpCog — !help."""
from discord.ext import commands

from discord_bot.embeds import _help_home
from discord_bot.views import HelpView


class HelpCog(commands.Cog):
    def __init__(self, bot):
        self.bot = bot

    @commands.command(name="help")
    async def help_cmd(self, ctx):
        await ctx.send(embed=_help_home(), view=HelpView())


async def setup(bot):
    await bot.add_cog(HelpCog(bot))
