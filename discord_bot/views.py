"""
discord_bot.views — Discord UI Views (button/select classes).

Contains: SignalView, FAView, HelpView.
LabView lives in discord_bot.lab alongside the lab backtest machinery.
"""
import asyncio
from datetime import datetime

import discord
from discord import ui

from core.config import WIB, SEKTOR_MAP
from core.charts import generate_full_chart, generate_chart
from core.data import get_emiten_news, fmt_news
from core.fundamental import get_fundamental, analyze_fundamental
from core.signal_engine import generate_signal, mtf_signal, analyze_sr

from .embeds import (
    signal_embed, signal_detail_embed, sr_embed, fundamental_embed,
    log_signal_to_journal,
    _help_home, _help_teknikal, _help_fundamental, _help_risk,
    _help_edukasi, _help_news, _help_lainnya,
)
from .gating import gate_pro_embed
from .helpers import _pct, _x


# ══════════════════════════════════════════════════════════════════════════════
# SIGNAL VIEW
# ══════════════════════════════════════════════════════════════════════════════
class SignalView(ui.View):
    def __init__(self, code: str):
        super().__init__(timeout=300)
        self.code = code

    @ui.button(label="📈 Chart", style=discord.ButtonStyle.primary)
    async def chart_btn(self, interaction: discord.Interaction, button: ui.Button):
        await interaction.response.defer(thinking=True)
        # Skip Entry/SL/TP untuk index (IHSG) atau SELL — level dari signal engine
        # selalu struktur bullish, misleading kalau ditampilkan di chart bearish.
        is_index = self.code.upper() in ("IHSG", "^JKSE")
        skip_levels = is_index
        if not is_index:
            try:
                sig = await asyncio.to_thread(generate_signal, self.code)
                if sig and "SELL" in (sig.get("signal", "") or "").upper():
                    skip_levels = True
            except Exception:
                pass
        buf, _, _ = await asyncio.to_thread(generate_full_chart, self.code, "6mo", skip_levels)
        if buf is None:
            await interaction.followup.send(f"❌ Chart **{self.code}** tidak tersedia", ephemeral=True); return
        file = discord.File(buf, filename=f"{self.code}_fullchart.png")
        await interaction.followup.send(file=file)

    @ui.button(label="📐 S&R", style=discord.ButtonStyle.secondary)
    async def sr_btn(self, interaction: discord.Interaction, button: ui.Button):
        await interaction.response.defer(thinking=True)
        r = await asyncio.to_thread(analyze_sr, self.code)
        if r is None:
            await interaction.followup.send(f"❌ Data S/R **{self.code}** tidak tersedia", ephemeral=True); return
        await interaction.followup.send(embed=sr_embed(r))

    @ui.button(label="🕐 MTF", style=discord.ButtonStyle.secondary)
    async def mtf_btn(self, interaction: discord.Interaction, button: ui.Button):
        await interaction.response.defer(thinking=True)
        r = await asyncio.to_thread(mtf_signal, self.code)
        now = datetime.now(WIB).strftime("%d %b %Y %H:%M WIB")
        e = discord.Embed(title=f"🕐 Multi-Timeframe — {self.code}", color=0x4f98a3, timestamp=datetime.now())
        icons = {"Daily": "📅", "Weekly": "📆", "4H": "⏰"}; bulls = 0
        for tf, d in r.items():
            if d is None:
                e.add_field(name=f"{icons[tf]} {tf}", value="❌ Data tidak tersedia", inline=True); continue
            b = d['bull_count']; bulls += b
            trend = "🟢 BULLISH" if b >= 3 else "🔴 BEARISH" if b <= 1 else "🟡 NETRAL"
            e.add_field(name=f"{icons[tf]} {tf}",
                value=f"{trend} ({b}/4)\nRSI: **{d['rsi']}** | MACD: {'📈' if d['macd_pos'] else '📉'}\nEMA20: {'✅' if d['above_ema'] else '❌'}",
                inline=True)
        overall = ("🟢 KUAT BULLISH" if bulls >= 9 else "🟩 BULLISH" if bulls >= 6 else
                   "🔴 KUAT BEARISH" if bulls <= 3 else "🟥 BEARISH" if bulls <= 5 else "🟡 MIXED")
        e.add_field(name="📊 Konsensus MTF", value=f"**{overall}** (total bull: {bulls}/12)", inline=False)
        e.set_footer(text=f"{now}  ·  Edukatif")
        await interaction.followup.send(embed=e)

    @ui.button(label="🔎 Detail", style=discord.ButtonStyle.secondary)
    async def detail_btn(self, interaction: discord.Interaction, button: ui.Button):
        """Tampilkan breakdown indikator lengkap (verbose embed lama)."""
        await interaction.response.defer(thinking=True)
        r = await asyncio.to_thread(generate_signal, self.code)
        if r is None:
            await interaction.followup.send(f"❌ Data **{self.code}** tidak tersedia", ephemeral=True); return
        await interaction.followup.send(embed=signal_detail_embed(r))

    @ui.button(label="🔄 Scan Sektor", style=discord.ButtonStyle.success)
    async def scan_sector_btn(self, interaction: discord.Interaction, button: ui.Button):
        # Scan sektor = bypass demo gate (multi-saham, termasuk non-demo codes).
        # Sama tier kayak !scan command — Starter+ di Telegram.
        await interaction.response.send_message(
            embed=gate_pro_embed("Scan Sektor (multi-saham)", "Starter"),
            ephemeral=True,
        )


# ══════════════════════════════════════════════════════════════════════════════
# FA VIEW
# ══════════════════════════════════════════════════════════════════════════════
class FAView(ui.View):
    def __init__(self, code: str):
        super().__init__(timeout=300)
        self.code = code

    @ui.button(label="📈 Chart", style=discord.ButtonStyle.primary)
    async def chart_btn(self, interaction: discord.Interaction, button: ui.Button):
        await interaction.response.defer(thinking=True)
        buf = await asyncio.to_thread(generate_chart, self.code, "3mo")
        if buf is None:
            await interaction.followup.send(f"❌ Chart **{self.code}** tidak tersedia", ephemeral=True); return
        await interaction.followup.send(
            content=f"📊 **{self.code}** — Candlestick 3 Bulan",
            file=discord.File(buf, filename=f"{self.code}_chart.png"))

    @ui.button(label="📊 Signal TA", style=discord.ButtonStyle.secondary)
    async def signal_btn(self, interaction: discord.Interaction, button: ui.Button):
        await interaction.response.defer(thinking=True)
        r = await asyncio.to_thread(generate_signal, self.code)
        if r is None:
            await interaction.followup.send(f"❌ Data signal **{self.code}** tidak tersedia", ephemeral=True); return
        await interaction.followup.send(embed=signal_embed(r), view=SignalView(self.code))
        await log_signal_to_journal(r, interaction.client)

    @ui.button(label="📰 News", style=discord.ButtonStyle.secondary)
    async def news_btn(self, interaction: discord.Interaction, button: ui.Button):
        await interaction.response.defer(thinking=True)
        news = await asyncio.to_thread(get_emiten_news, self.code, 5)
        e = discord.Embed(title=f"📋 News — {self.code}", color=0x4f98a3, timestamp=datetime.now())
        e.add_field(name="", value=fmt_news(news), inline=False)
        e.set_footer(text=f"Orion Alpha v2.0.6 • {datetime.now(WIB).strftime('%d %b %Y %H:%M WIB')}")
        await interaction.followup.send(embed=e)

    @ui.button(label="🔬 FA Sektor", style=discord.ButtonStyle.success)
    async def fa_sector_btn(self, interaction: discord.Interaction, button: ui.Button):
        # FA sektor = Starter+ di Telegram. Catatan: button ini cuma reachable
        # via FAView (yg dibuka dari !fa command — sekarang udah di-block),
        # tapi defensive tetap gate kalau view di-create lewat path lain.
        await interaction.response.send_message(
            embed=gate_pro_embed("FA Sektor (head-to-head 6+ saham)", "Starter"),
            ephemeral=True,
        )


# ══════════════════════════════════════════════════════════════════════════════
# HELP VIEW
# ══════════════════════════════════════════════════════════════════════════════
class HelpView(ui.View):
    def __init__(self):
        super().__init__(timeout=120)

    @ui.button(label="📟 Teknikal", style=discord.ButtonStyle.primary, row=0)
    async def btn_teknikal(self, interaction: discord.Interaction, button: ui.Button):
        await interaction.response.edit_message(embed=_help_teknikal(), view=self)

    @ui.button(label="🔬 Fundamental", style=discord.ButtonStyle.success, row=0)
    async def btn_fundamental(self, interaction: discord.Interaction, button: ui.Button):
        await interaction.response.edit_message(embed=_help_fundamental(), view=self)

    @ui.button(label="🛡 Risk & Lab", style=discord.ButtonStyle.danger, row=0)
    async def btn_risk(self, interaction: discord.Interaction, button: ui.Button):
        await interaction.response.edit_message(embed=_help_risk(), view=self)

    @ui.button(label="📚 Edukasi", style=discord.ButtonStyle.secondary, row=1)
    async def btn_edukasi(self, interaction: discord.Interaction, button: ui.Button):
        await interaction.response.edit_message(embed=_help_edukasi(), view=self)

    @ui.button(label="📰 News & Brief", style=discord.ButtonStyle.secondary, row=1)
    async def btn_news(self, interaction: discord.Interaction, button: ui.Button):
        await interaction.response.edit_message(embed=_help_news(), view=self)

    @ui.button(label="📦 Lainnya", style=discord.ButtonStyle.secondary, row=1)
    async def btn_lainnya(self, interaction: discord.Interaction, button: ui.Button):
        await interaction.response.edit_message(embed=_help_lainnya(), view=self)

    @ui.button(label="🏠 Home", style=discord.ButtonStyle.primary, row=1)
    async def btn_home(self, interaction: discord.Interaction, button: ui.Button):
        await interaction.response.edit_message(embed=_help_home(), view=self)
