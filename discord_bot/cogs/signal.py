"""SignalCog — !signal, !chart, !sr, !mtf, !fullchart, !pattern."""
import asyncio
from datetime import datetime

import discord
from discord.ext import commands

from core.config import WIB
from core.charts import generate_chart, generate_full_chart
from core.patterns import generate_pattern_chart
from core.journal import setup_memory_save
from core.signal_engine import generate_signal, mtf_signal, analyze_sr

from discord_bot.embeds import signal_embed, sr_embed, log_signal_to_journal
from discord_bot.gating import is_demo_allowed, gate_demo_embed
from discord_bot.views import SignalView


class SignalCog(commands.Cog):
    def __init__(self, bot):
        self.bot = bot

    @commands.command(name="signal")
    async def signal_cmd(self, ctx, code: str = "BBCA"):
        if not is_demo_allowed(code):
            await ctx.send(embed=gate_demo_embed(code, "Signal analysis"))
            return
        async with ctx.typing():
            r = await asyncio.to_thread(generate_signal, code)
        if r is None:
            await ctx.send(f"❌ Data **{code.upper()}** tidak tersedia")
            return
        await ctx.message.add_reaction("✅")
        await ctx.send(embed=signal_embed(r), view=SignalView(code.upper()))
        await log_signal_to_journal(r, self.bot)
        if r.get("swing_setup"):
            try:
                setup_memory_save(r)
            except Exception:
                pass

    @commands.command(name="chart")
    async def chart_cmd(self, ctx, code: str = "BBCA", period: str = "3mo"):
        if not is_demo_allowed(code):
            await ctx.send(embed=gate_demo_embed(code, "Chart"))
            return
        valid_periods = ["1mo", "3mo", "6mo", "1y", "ytd", "3y", "5y"]
        if period not in valid_periods:
            await ctx.send(f"⚠️ Period tidak valid. Pilih: `{'` `'.join(valid_periods)}`")
            return
        await ctx.message.add_reaction("⏳")
        async with ctx.typing():
            buf = await asyncio.to_thread(generate_chart, code, period)
        await ctx.message.remove_reaction("⏳", self.bot.user)
        if buf is None:
            await ctx.send(f"❌ Chart **{code.upper()}** tidak tersedia")
            await ctx.message.add_reaction("❌")
            return
        file = discord.File(buf, filename=f"{code.upper()}_chart.png")
        await ctx.message.add_reaction("✅")
        await ctx.send(
            content=f"📊 **{code.upper()}** — {period} | EMA 20/50/100/200 + BB + Supertrend + Volume + RSI + MACD",
            file=file)

    @commands.command(name="sr")
    async def sr_cmd(self, ctx, code: str = "BBCA"):
        if not is_demo_allowed(code):
            await ctx.send(embed=gate_demo_embed(code, "Support/Resistance"))
            return
        async with ctx.typing():
            r = await asyncio.to_thread(analyze_sr, code)
        if r is None:
            await ctx.send(f"❌ Data S/R **{code.upper()}** tidak tersedia")
            return
        await ctx.message.add_reaction("✅")
        await ctx.send(embed=sr_embed(r))

    @commands.command(name="mtf")
    async def mtf_cmd(self, ctx, code: str = "BBCA"):
        if not is_demo_allowed(code):
            await ctx.send(embed=gate_demo_embed(code, "Multi-timeframe"))
            return
        async with ctx.typing():
            r = await asyncio.to_thread(mtf_signal, code)
        now = datetime.now(WIB).strftime("%d %b %Y %H:%M WIB")
        e = discord.Embed(title=f"🕐 Multi-Timeframe — {code.upper()}", color=0x4f98a3, timestamp=datetime.now())
        icons = {"Daily": "📅", "Weekly": "📆", "4H": "⏰"}; bulls = 0
        for tf, d in r.items():
            if d is None:
                e.add_field(name=f"{icons[tf]} {tf}", value="❌ N/A", inline=True); continue
            b = d['bull_count']; bulls += b
            trend = "🟢 BULLISH" if b >= 3 else "🔴 BEARISH" if b <= 1 else "🟡 NETRAL"
            e.add_field(name=f"{icons[tf]} {tf}",
                value=f"{trend} ({b}/4)\nRSI: **{d['rsi']}** | MACD: {'📈' if d['macd_pos'] else '📉'}\nEMA20: {'✅' if d['above_ema'] else '❌'}",
                inline=True)
        overall = ("🟢 KUAT BULLISH" if bulls >= 9 else "🟩 BULLISH" if bulls >= 6 else
                   "🔴 KUAT BEARISH" if bulls <= 3 else "🟥 BEARISH" if bulls <= 5 else "🟡 MIXED")
        e.add_field(name="📊 Konsensus MTF", value=f"**{overall}** (total bull: {bulls}/12)", inline=False)
        e.set_footer(text=f"Orion Alpha v2.0.6 • {now} • ⚠️ Edukatif")
        await ctx.message.add_reaction("✅")
        await ctx.send(embed=e)

    @commands.command(name="fullchart")
    async def fullchart_cmd(self, ctx, code: str = "BBCA", period: str = "6mo"):
        """!fullchart [KODE] [period] — Chart teknikal + pattern gabungan."""
        if not is_demo_allowed(code):
            await ctx.send(embed=gate_demo_embed(code, "Full chart"))
            return
        valid_periods = ["3mo", "6mo", "1y", "ytd", "3y", "5y"]
        if period not in valid_periods:
            await ctx.send(f"⚠️ Period valid: `{'` `'.join(valid_periods)}`"); return

        await ctx.message.add_reaction("⏳")
        async with ctx.typing():
            try:
                # Skip Entry/SL/TP untuk index (IHSG) atau SELL — level dari signal
                # engine selalu struktur bullish, misleading kalau bearish signal.
                is_index = code.upper() in ("IHSG", "^JKSE")
                skip_levels = is_index
                if not is_index:
                    try:
                        sig = await asyncio.to_thread(generate_signal, code.upper())
                        if sig and "SELL" in (sig.get("signal", "") or "").upper():
                            skip_levels = True
                    except Exception:
                        pass
                buf, patterns, levels = await asyncio.to_thread(
                    generate_full_chart, code.upper(), period, skip_levels,
                )
            except Exception:
                import traceback; traceback.print_exc()
                buf = None
        await ctx.message.remove_reaction("⏳", self.bot.user)

        if buf is None:
            await ctx.send(
                f"❌ Data **{code.upper()}** tidak tersedia atau tidak cukup.\n"
                f"Kemungkinan: data yfinance kosong, saham baru IPO (<60 hari), "
                f"atau error internal (cek log bot).")
            await ctx.message.add_reaction("❌"); return

        now_str = datetime.now(WIB).strftime("%d %b %Y %H:%M WIB")
        period_label = {"3mo": "3 Bulan", "6mo": "6 Bulan", "1y": "1 Tahun"}.get(period, period)

        color = 0x4f98a3
        if patterns:
            bullish = [p for p in patterns if p["type"] == "bullish"]
            bearish = [p for p in patterns if p["type"] == "bearish"]
            if len(bullish) > len(bearish):
                color = 0x00e676
            elif len(bearish) > len(bullish):
                color = 0xff1744

        e = discord.Embed(
            title=f"📊 Full Chart — {code.upper()} ({period_label})",
            color=color, timestamp=datetime.now())

        st_icon = "🟢" if levels["st_bull"] else "🔴"
        bias = levels["bias"]
        bias_icon = "🟢 BUY" if bias == "BUY" else "🔴 SELL" if bias == "SELL" else "🟡 WAIT"
        e.add_field(name=f"🎯 {bias_icon}", value=(
            f"• Harga: **Rp {levels['price']:,.0f}**\n"
            f"• Entry: **Rp {levels['entry']:,.0f}** ({levels['entry_note']})\n"
            f"• TP1: **Rp {levels['tp1']:,.0f}**\n"
            f"• TP2: **Rp {levels['tp2']:,.0f}**\n"
            f"• SL: **Rp {levels['sl']:,.0f}**\n"
            f"• R:R = **1:{levels['rr']}**"
        ), inline=True)

        adx_v = levels["adx"]
        adx_icon = "💪" if adx_v > 25 else "😴"
        adx_trend = "Trending Kuat" if adx_v > 40 else "Trending" if adx_v > 25 else "Sideways"
        e.add_field(name="📊 Kondisi", value=(
            f"• RSI: **{levels['rsi']}**\n"
            f"• ATR: **{levels['atr']:,.0f}**\n"
            f"• Supertrend: {st_icon} **{'Bullish' if levels['st_bull'] else 'Bearish'}**\n"
            f"• ADX: {adx_icon} **{adx_v}** ({adx_trend})"
        ), inline=True)

        if patterns:
            pat_lines = []
            for p in patterns:
                status = ""
                if "confirmed" in p:
                    status = " ✓" if p["confirmed"] else " (forming)"
                pat_lines.append(f"• **{p['pattern']}**{status}"
                                 + (f" → Target Rp {p['target']:,.0f}" if p.get("target") else ""))
            e.add_field(name=f"📐 Pattern ({len(patterns)})", value="\n".join(pat_lines), inline=False)
        else:
            e.add_field(name="📐 Pattern", value="Tidak ada chart pattern terdeteksi", inline=False)

        e.set_footer(text=f"Orion Alpha v2.0.6 • {now_str} • ⚠️ Bukan rekomendasi investasi")

        file = discord.File(buf, filename=f"{code.upper()}_fullchart.png")
        await ctx.message.add_reaction("✅")
        await ctx.send(embed=e, file=file)

    @commands.command(name="pattern")
    async def pattern_cmd(self, ctx, code: str = "BBCA", period: str = "6mo"):
        """!pattern [KODE] [period] — Deteksi chart pattern lengkap."""
        if not is_demo_allowed(code):
            await ctx.send(embed=gate_demo_embed(code, "Pattern detection"))
            return
        valid_periods = ["3mo", "6mo", "1y"]
        if period not in valid_periods:
            await ctx.send(f"⚠️ Period valid: `{'` `'.join(valid_periods)}`"); return

        await ctx.message.add_reaction("⏳")
        async with ctx.typing():
            buf, patterns = await asyncio.to_thread(generate_pattern_chart, code.upper(), period)
        await ctx.message.remove_reaction("⏳", self.bot.user)

        if buf is None:
            await ctx.send(f"❌ Data **{code.upper()}** tidak tersedia atau tidak cukup")
            await ctx.message.add_reaction("❌"); return

        now_str = datetime.now(WIB).strftime("%d %b %Y %H:%M WIB")
        period_label = {"3mo": "3 Bulan", "6mo": "6 Bulan", "1y": "1 Tahun"}.get(period, period)

        if patterns:
            desc_lines = []
            for p in patterns:
                pn = p["pattern"]
                if "Double" in pn:
                    status = "**CONFIRMED** ✓" if p["confirmed"] else "Forming..."
                    desc_lines.append(
                        f"{p['emoji']} **{pn}** — {status}\n"
                        f"  Level: Rp {p['p1_val']:,.0f} & Rp {p['p2_val']:,.0f}\n"
                        f"  Neckline: Rp {p['neckline']:,.0f}"
                        + (f" | Target: Rp {p['target']:,.0f}" if p.get('target') else "")
                    )
                elif "Head" in pn:
                    status = "**CONFIRMED** ✓" if p["confirmed"] else "Forming..."
                    desc_lines.append(
                        f"{p['emoji']} **{pn}** — {status}\n"
                        f"  Left: Rp {p['left_val']:,.0f} | Head: Rp {p['head_val']:,.0f} | Right: Rp {p['right_val']:,.0f}\n"
                        f"  Neckline: Rp {p['neckline']:,.0f}"
                        + (f" | Target: Rp {p['target']:,.0f}" if p.get('target') else "")
                    )
                elif "Cup" in pn:
                    status = "**CONFIRMED** ✓" if p["confirmed"] else "Forming..."
                    desc_lines.append(
                        f"{p['emoji']} **{pn}** — {status}\n"
                        f"  Rim: Rp {p['rim']:,.0f} | Bottom: Rp {p['bottom_val']:,.0f} (depth {p['depth_pct']}%)"
                        + (f"\n  Target: Rp {p['target']:,.0f}" if p.get('target') else "")
                    )
                elif "Rectangle" in pn:
                    status = "**BREAKOUT** ✓" if p["confirmed"] else f"Range {p['range_pct']}%"
                    desc_lines.append(
                        f"{p['emoji']} **{pn}** — {status}\n"
                        f"  Resistance: Rp {p['resistance']:,.0f} | Support: Rp {p['support']:,.0f}"
                        + (f"\n  Target: Rp {p['target']:,.0f}" if p.get('target') else "")
                    )
                elif "Flag" in pn or "Pennant" in pn:
                    desc_lines.append(
                        f"{p['emoji']} **{pn}** ({p['type']})\n"
                        f"  Pole: {p['pole_pct']:+.1f}%"
                        + (f" | Target: Rp {p['target']:,.0f}" if p.get('target') else "")
                    )
                elif "Triangle" in pn or "Wedge" in pn or "Channel" in pn:
                    desc_lines.append(
                        f"{p['emoji']} **{pn}** ({p['type']})"
                        + (f"\n  Breakout: Rp {p['breakout_level']:,.0f}" if p.get('breakout_level') else "")
                        + (f" | Target: Rp {p['target']:,.0f}" if p.get('target') else "")
                    )

            bullish = [p for p in patterns if p["type"] == "bullish"]
            bearish = [p for p in patterns if p["type"] == "bearish"]
            color = 0x00e676 if len(bullish) > len(bearish) else \
                    0xff1744 if len(bearish) > len(bullish) else 0xffc107

            e = discord.Embed(
                title=f"📐 Chart Pattern — {code.upper()} ({period_label})",
                description="\n\n".join(desc_lines),
                color=color, timestamp=datetime.now())

            bias_str = f"🟢 {len(bullish)} Bullish" if bullish else ""
            if bearish:
                bias_str += f"{'  |  ' if bias_str else ''}🔴 {len(bearish)} Bearish"
            netral = [p for p in patterns if p["type"] == "netral"]
            if netral:
                bias_str += f"{'  |  ' if bias_str else ''}🟡 {len(netral)} Netral"
            e.add_field(name=f"📊 {len(patterns)} Pattern Terdeteksi", value=bias_str, inline=False)

            e.add_field(name="💡 Panduan", value=(
                "• **Double Top/H&S** → Reversal bearish, konfirmasi saat tembus neckline\n"
                "• **Double Bottom/Inv H&S/Cup** → Reversal bullish, konfirmasi tembus neckline/rim\n"
                "• **Triangle/Wedge** → Breakout bisa ke atas atau bawah\n"
                "• **Flag/Pennant** → Continuation, lanjut arah pole\n"
                "• **Channel** → Trading bounce antara garis atas-bawah\n"
                "• **Rectangle** → Tunggu breakout dari range"
            ), inline=False)
        else:
            e = discord.Embed(
                title=f"📐 Chart Pattern — {code.upper()} ({period_label})",
                description="Tidak ada chart pattern yang terdeteksi saat ini.",
                color=0x546e7a, timestamp=datetime.now())
            e.add_field(name="💡 Tips", value=(
                "• Coba period lebih panjang: `!pattern BBCA 1y`\n"
                "• Pattern tidak selalu ada — itu normal\n"
                "• Gunakan `!signal` dan `!sr` untuk analisis lain"
            ), inline=False)

        e.set_footer(text=f"Orion Alpha v2.0.6 • {now_str} • ⚠️ Bukan rekomendasi investasi")

        file = discord.File(buf, filename=f"{code.upper()}_pattern.png")
        await ctx.message.add_reaction("✅")
        await ctx.send(embed=e, file=file)


async def setup(bot):
    await bot.add_cog(SignalCog(bot))
