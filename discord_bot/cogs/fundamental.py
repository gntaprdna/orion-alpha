"""FundamentalCog — !fa, !compare, !fascan, !dividend."""
import asyncio
from datetime import datetime

import discord
import pandas as pd
import yfinance as yf
from discord.ext import commands

from core.config import WIB, WATCHLIST_FLAT, SEKTOR_MAP
from core.fundamental import get_fundamental, analyze_fundamental

from discord_bot.embeds import fundamental_embed
from discord_bot.gating import gate_pro_embed
from discord_bot.helpers import score_bar, _pct, _x, _rp
from discord_bot.views import FAView


def get_dividend_info(code):
    """Ambil info dividen dari yfinance."""
    sym = f"{code.upper()}.JK"
    try:
        ticker = yf.Ticker(sym)
        info = ticker.info
        if not info:
            return None

        def safe(key):
            v = info.get(key)
            return None if v in (None, "N/A", float("inf"), float("-inf"), 0.0) else v

        price = safe("currentPrice") or safe("regularMarketPrice") or safe("previousClose")
        if price is None:
            return None

        div_yield = safe("dividendYield")
        div_rate = safe("dividendRate")
        payout_ratio = safe("payoutRatio")
        ex_date = safe("exDividendDate")
        eps = safe("trailingEps")

        divs = ticker.dividends
        recent_divs = []
        if divs is not None and len(divs) > 0:
            for date, amount in divs.tail(5).items():
                recent_divs.append({
                    "date": str(date)[:10],
                    "amount": float(amount),
                })

        annual_div = 0
        if divs is not None and len(divs) > 0:
            one_year_ago = pd.Timestamp.now() - pd.DateOffset(years=1)
            recent = divs[divs.index >= one_year_ago]
            annual_div = float(recent.sum()) if len(recent) > 0 else 0

        calc_yield = round(annual_div / price * 100, 2) if annual_div > 0 and price > 0 else None

        return {
            "code": code.upper(),
            "name": info.get("shortName", code.upper()),
            "price": price,
            "div_yield": div_yield,
            "div_rate": div_rate,
            "payout_ratio": payout_ratio,
            "ex_date": ex_date,
            "eps": eps,
            "annual_div": annual_div,
            "calc_yield": calc_yield,
            "recent_divs": recent_divs,
        }
    except Exception as e:
        print(f"[DIV] {code}: {e}")
        return None


class FundamentalCog(commands.Cog):
    def __init__(self, bot):
        self.bot = bot

    @commands.command(name="fa")
    async def fa_cmd(self, ctx, code: str = "BBCA"):
        await ctx.send(embed=gate_pro_embed("Fundamental Analysis (P/E, ROE, Graham)", "Starter"))
        return  # noqa
        # ─── Original implementation di-skip di Discord public ───────────────
        m = await ctx.send(f"⏳ Menganalisa fundamental **{code.upper()}**...")
        async with ctx.typing():
            r = await asyncio.to_thread(get_fundamental, code)
        await m.delete()
        if r is None:
            await ctx.send(f"❌ Data fundamental **{code.upper()}** tidak tersedia"); return
        fa = analyze_fundamental(r)
        await ctx.message.add_reaction("✅")
        await ctx.send(embed=fundamental_embed(r, fa), view=FAView(code.upper()))

    @commands.command(name="compare")
    async def compare_cmd(self, ctx, code1: str = "BBCA", code2: str = "BBRI"):
        await ctx.send(embed=gate_pro_embed("FA Compare (head-to-head 2 saham)", "Starter"))
        return  # noqa
        c1, c2 = code1.upper(), code2.upper()
        m = await ctx.send(f"⏳ Membandingkan **{c1}** vs **{c2}**...")
        async with ctx.typing():
            r1, r2 = await asyncio.gather(
                asyncio.to_thread(get_fundamental, c1),
                asyncio.to_thread(get_fundamental, c2),
            )
        await m.delete()
        if r1 is None or r2 is None:
            missing = c1 if r1 is None else c2
            await ctx.send(f"❌ Data fundamental **{missing}** tidak tersedia"); return

        fa1, fa2 = analyze_fundamental(r1), analyze_fundamental(r2)
        now_str = datetime.now(WIB).strftime("%d %b %Y %H:%M WIB")

        def winner(v1, v2, lower_better=False):
            if v1 is None and v2 is None:
                return "⚪", "⚪"
            if v1 is None:
                return "⚪", "✅"
            if v2 is None:
                return "✅", "⚪"
            if lower_better:
                return ("✅", "❌") if v1 < v2 else ("❌", "✅") if v2 < v1 else ("✅", "✅")
            return ("✅", "❌") if v1 > v2 else ("❌", "✅") if v2 > v1 else ("✅", "✅")

        color = 0x4f98a3
        e = discord.Embed(
            title=f"⚔️ Perbandingan Fundamental — {c1} vs {c2}",
            description=(
                f"**{c1}**: {r1['name']} | Skor **{fa1['score']}pt** {fa1['verdict'].split(' ')[0]}\n"
                f"**{c2}**: {r2['name']} | Skor **{fa2['score']}pt** {fa2['verdict'].split(' ')[0]}"
            ),
            color=color, timestamp=datetime.now())

        def row(label, k, lower_better=True, fmt=_x):
            w1, w2 = winner(r1.get(k), r2.get(k), lower_better=lower_better)
            return f"`{label:<12}` {w1} **{fmt(r1.get(k))}** vs {w2} **{fmt(r2.get(k))}**"

        e.add_field(name="📊 Valuasi",
            value="\n".join([
                row("P/E", "pe"),
                row("Forward P/E", "forward_pe"),
                row("P/B", "pb"),
                row("P/S", "ps"),
                row("EV/EBITDA", "ev_ebitda"),
                row("PEG", "peg"),
            ]), inline=False)

        gn1, gn2 = r1.get("graham"), r2.get("graham")
        gm1, gm2 = fa1.get("graham_margin"), fa2.get("graham_margin")
        w1, w2 = winner(gm1, gm2, lower_better=False)
        e.add_field(name="🏆 Graham Number",
            value=(
                f"`Graham #   ` **{_rp(gn1)}** vs **{_rp(gn2)}**\n"
                f"`Margin of Safety` {w1} **{f'{gm1:.1f}%' if gm1 else 'N/A'}** vs {w2} **{f'{gm2:.1f}%' if gm2 else 'N/A'}**"
            ), inline=False)

        e.add_field(name="📈 Profitabilitas",
            value="\n".join([
                row("ROE", "roe", lower_better=False, fmt=_pct),
                row("ROA", "roa", lower_better=False, fmt=_pct),
                row("Net Margin", "net_margin", lower_better=False, fmt=_pct),
                row("Gross Margin", "gross_margin", lower_better=False, fmt=_pct),
            ]), inline=False)

        e.add_field(name="🏦 Kesehatan Keuangan",
            value="\n".join([
                row("D/E Ratio", "de_ratio", lower_better=True, fmt=lambda v: f"{v:.1f}" if v else "N/A"),
                row("Current Ratio", "current_ratio", lower_better=False, fmt=_x),
                row("Quick Ratio", "quick_ratio", lower_better=False, fmt=_x),
            ]), inline=False)

        e.add_field(name="🚀 Pertumbuhan (YoY)",
            value="\n".join([
                row("Rev Growth", "rev_growth", lower_better=False, fmt=_pct),
                row("EPS Growth", "eps_growth", lower_better=False, fmt=_pct),
            ]), inline=False)

        e.add_field(name="💰 Dividen",
            value="\n".join([
                row("Div Yield", "div_yield", lower_better=False, fmt=_pct),
                row("Payout Ratio", "payout_ratio", lower_better=True, fmt=_pct),
            ]), inline=False)

        w1, w2 = winner(fa1["score"], fa2["score"], lower_better=False)
        e.add_field(name="🎯 Skor Akhir",
            value=(
                f"{w1} **{c1}**: {score_bar(fa1['score'])} — {fa1['verdict']}\n"
                f"{w2} **{c2}**: {score_bar(fa2['score'])} — {fa2['verdict']}"
            ), inline=False)

        e.set_footer(text=f"Orion Alpha v2.0.6 • {now_str} • ⚠️ Bukan rekomendasi investasi")
        await ctx.message.add_reaction("✅")
        await ctx.send(embed=e)

    @commands.command(name="fascan")
    async def fascan_cmd(self, ctx, filter_str: str = "all"):
        await ctx.send(embed=gate_pro_embed("FA Screener (custom filter)", "Starter"))
        return  # noqa
        """!fascan / !fascan under / !fascan over / !fascan [sektor]"""
        target_codes = WATCHLIST_FLAT
        label = f"Semua ({len(WATCHLIST_FLAT)} saham)"
        if filter_str.lower() in SEKTOR_MAP:
            target_codes = SEKTOR_MAP[filter_str.lower()]
            label = f"Sektor {filter_str.upper()} ({len(target_codes)} saham)"

        m = await ctx.send(f"⏳ Scanning fundamental **{label}**... (~{len(target_codes)*2}s)")
        results = []
        for code in target_codes:
            r = await asyncio.to_thread(get_fundamental, code)
            if r:
                fa = analyze_fundamental(r)
                results.append((r, fa))
        results.sort(key=lambda x: x[1]["score"], reverse=True)

        fl = filter_str.lower()
        if fl == "under":
            show = [(r, fa) for r, fa in results if fa["score"] >= 55]
            title_tag = "🟢 Undervalued"
        elif fl == "over":
            show = [(r, fa) for r, fa in results if fa["score"] < 40]
            title_tag = "🔴 Overvalued"
        else:
            show = results
            title_tag = "📊 Semua"

        now_str = datetime.now(WIB).strftime("%d %b %Y %H:%M WIB")
        e = discord.Embed(
            title=f"🔬 FA Scan — {title_tag} | {label}",
            description=f"{now_str} | {len(results)} saham dianalisa",
            color=0x4f98a3, timestamp=datetime.now())

        under = [(r, fa) for r, fa in show if fa["score"] >= 55][:8]
        if under:
            lines = []
            for r, fa in under:
                gm = fa.get("graham_margin")
                gm_str = f" MoS:{gm:.0f}%" if gm and gm > 0 else ""
                lines.append(
                    f"`{r['code']}` **{fa['score']}pt** | "
                    f"P/E:{_x(r.get('pe'))} P/B:{_x(r.get('pb'))} "
                    f"ROE:{_pct(r.get('roe'))}{gm_str}"
                )
            e.add_field(name=f"🟢 Undervalued / Cukup Murah ({len(under)})",
                value="\n".join(lines), inline=False)

        fair = [(r, fa) for r, fa in show if 40 <= fa["score"] < 55][:5]
        if fair:
            lines = [
                f"`{r['code']}` **{fa['score']}pt** | P/E:{_x(r.get('pe'))} P/B:{_x(r.get('pb'))}"
                for r, fa in fair
            ]
            e.add_field(name=f"🟡 Fair Value ({len(fair)})", value="\n".join(lines), inline=False)

        over = [(r, fa) for r, fa in show if fa["score"] < 40][:5]
        if over:
            lines = [
                f"`{r['code']}` **{fa['score']}pt** | P/E:{_x(r.get('pe'))} P/B:{_x(r.get('pb'))}"
                for r, fa in over
            ]
            e.add_field(name=f"🔴 Overvalued ({len(over)})", value="\n".join(lines), inline=False)

        e.add_field(name="",
            value="Gunakan `!fa [KODE]` untuk detail lengkap per saham", inline=False)
        e.set_footer(text=f"Orion Alpha v2.0.6 • ⚠️ Bukan rekomendasi investasi")
        await m.delete()
        await ctx.message.add_reaction("✅")
        await ctx.send(embed=e)

    @commands.command(name="dividend")
    async def dividend_cmd(self, ctx, code: str = "BBCA"):
        await ctx.send(embed=gate_pro_embed("Dividend analysis & history", "Starter"))
        return  # noqa
        """!dividend [KODE] → Info dividen: yield, payout ratio, history."""
        m = await ctx.send(f"⏳ Mengambil data dividen **{code.upper()}**...")
        async with ctx.typing():
            r = await asyncio.to_thread(get_dividend_info, code.upper())
        await m.delete()

        if r is None:
            await ctx.send(f"❌ Data dividen **{code.upper()}** tidak tersedia"); return

        now_str = datetime.now(WIB).strftime("%d %b %Y %H:%M WIB")
        has_div = r["annual_div"] > 0 or r["div_yield"]

        if has_div:
            yld = r["div_yield"]
            yld_str = f"{yld*100:.2f}%" if yld else (f"{r['calc_yield']}%" if r["calc_yield"] else "N/A")
            yld_val = (yld * 100 if yld else r["calc_yield"]) or 0
            if yld_val >= 5:
                rating = "⭐⭐⭐ Sangat Menarik"
                color = 0x00e676
            elif yld_val >= 3:
                rating = "⭐⭐ Menarik"
                color = 0x66bb6a
            elif yld_val >= 1:
                rating = "⭐ Cukup"
                color = 0xffc107
            else:
                rating = "Rendah"
                color = 0x546e7a

            e = discord.Embed(
                title=f"💰 Dividen — {r['code']} ({r['name']})",
                description=f"Harga: **Rp {r['price']:,.0f}** | {rating}",
                color=color, timestamp=datetime.now())

            e.add_field(name="📊 Ringkasan", value=(
                f"• Dividend Yield: **{yld_str}**\n"
                f"• Dividen per Tahun: **Rp {r['annual_div']:,.0f}** /saham\n"
                f"• Payout Ratio: **{r['payout_ratio']*100:.1f}%**\n" if r["payout_ratio"] else
                f"• Dividend Yield: **{yld_str}**\n"
                f"• Dividen per Tahun: **Rp {r['annual_div']:,.0f}** /saham\n"
                f"• Payout Ratio: **N/A**\n"
            ) + (f"• EPS: **Rp {r['eps']:,.0f}**" if r["eps"] else ""), inline=False)

            if r["recent_divs"]:
                div_lines = [f"`{d['date']}` — Rp {d['amount']:,.0f}" for d in r["recent_divs"]]
                e.add_field(name="📅 History Dividen (5 Terakhir)",
                            value="\n".join(div_lines), inline=False)

            lots = [10, 50, 100]
            if r["annual_div"] > 0:
                sim_lines = [f"• {lot} lot ({lot*100:,} lembar) → **Rp {lot*100*r['annual_div']:,.0f}** /tahun"
                             for lot in lots]
                e.add_field(name="💵 Simulasi Passive Income",
                            value="\n".join(sim_lines), inline=False)

            e.add_field(name="💡 Panduan", value=(
                "• Yield >5% = sangat menarik untuk income investor\n"
                "• Payout Ratio >80% = dividen mungkin tidak sustainable\n"
                "• Cek konsistensi: dividen stabil/naik tiap tahun = lebih baik"
            ), inline=False)
        else:
            color = 0x546e7a
            e = discord.Embed(
                title=f"💰 Dividen — {r['code']} ({r['name']})",
                description=f"Harga: **Rp {r['price']:,.0f}**\n⚠️ Saham ini **belum/tidak membagikan dividen** dalam 1 tahun terakhir.",
                color=color, timestamp=datetime.now())
            e.add_field(name="💡 Info", value=(
                "• Tidak semua saham membagikan dividen\n"
                "• Saham growth biasanya reinvest profit → tidak bagi dividen\n"
                "• Cek fundamental: `!fa " + r['code'] + "`"
            ), inline=False)

        e.set_footer(text=f"Orion Alpha v2.0.6 • {now_str} • ⚠️ Bukan rekomendasi investasi")
        await ctx.message.add_reaction("✅")
        await ctx.send(embed=e)


async def setup(bot):
    await bot.add_cog(FundamentalCog(bot))
