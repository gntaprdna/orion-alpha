"""MarketCog — !price, !ihsg, !scan, !regime, !brief, !weeklybrief, !breakout, !volume."""
import asyncio
import random
from datetime import datetime

import discord
from discord.ext import commands

from core.config import (
    WIB, WATCHLIST, WATCHLIST_FLAT, SEKTOR_MAP, IDX30, LQ45, ALL_IDX_STOCKS, TIPS,
)
from core.charts import generate_chart
from core.data import (
    _safe_float, get_df, get_price, idx_prefilter_bullish_volume,
)
from core.indicators import calc_obv, calc_cmf
from core.market import get_market_regime
from core.signal_engine import generate_signal
from core.swing import detect_breakout

from discord_bot.embeds import (
    signal_embed, breakout_embed, build_morning_brief, build_weekly_brief,
)
from discord_bot.gating import gate_pro_embed
from discord_bot.helpers import score_bar
from discord_bot.views import SignalView


def scan_volume_spike(code, threshold=2.0):
    """Deteksi volume spike — volume hari ini vs rata-rata 20 hari."""
    df = get_df(code, "3mo", "1d")
    if df is None or len(df) < 25:
        return None
    close = df["Close"].squeeze()
    vol = df["Volume"].squeeze()
    price = _safe_float(close.iloc[-1])
    prev = _safe_float(close.iloc[-2])
    chg = round((price - prev) / prev * 100, 2)
    vol_now = _safe_float(vol.iloc[-1])
    vol_avg = _safe_float(vol.iloc[-20:].mean())
    vol_ratio = round(vol_now / vol_avg, 2) if vol_avg > 0 else 0
    if vol_ratio < threshold:
        return None

    obv = calc_obv(df)
    obv_up = _safe_float(obv.iloc[-1]) > _safe_float(obv.iloc[-5])
    cmf_v = round(_safe_float(calc_cmf(df).iloc[-1]), 4)

    if price > prev and cmf_v > 0:
        signal = "🟢 AKUMULASI"
        desc = "Volume tinggi + harga naik + uang masuk"
    elif price < prev and cmf_v < 0:
        signal = "🔴 DISTRIBUSI"
        desc = "Volume tinggi + harga turun + uang keluar"
    elif price > prev:
        signal = "🟡 VOLUME SPIKE (naik)"
        desc = "Harga naik tapi CMF belum konfirmasi"
    else:
        signal = "🟡 VOLUME SPIKE (turun)"
        desc = "Harga turun, perlu pantau lanjutan"

    return {
        "code": code.upper(), "price": price, "chg": chg,
        "vol_now": vol_now, "vol_avg": vol_avg, "vol_ratio": vol_ratio,
        "signal": signal, "desc": desc,
        "obv_up": obv_up, "cmf": cmf_v,
    }


class MarketCog(commands.Cog):
    def __init__(self, bot):
        self.bot = bot

    @commands.command(name="price")
    async def price_cmd(self, ctx, code: str = "BBCA"):
        async with ctx.typing():
            r = await asyncio.to_thread(get_price, code)
        if r is None:
            await ctx.send(f"❌ Gagal mengambil harga **{code.upper()}**"); return
        c = 0x43aa2a if r['change'] >= 0 else 0xd163a7
        a = "▲" if r['change'] >= 0 else "▼"
        e = discord.Embed(title=f"💰 Harga — {r['code']}", color=c, timestamp=datetime.now())
        e.add_field(name="Harga", value=f"**Rp {r['price']:,.0f}**", inline=True)
        e.add_field(name="Perubahan", value=f"**{a} Rp {abs(r['change']):,.0f} ({r['pct']:+.2f}%)**", inline=True)
        e.add_field(name="Volume", value=f"{r['volume']:,}", inline=True)
        e.set_footer(text=f"Orion Alpha v2.0.6 • {datetime.now(WIB).strftime('%d %b %Y %H:%M WIB')}")
        await ctx.message.add_reaction("✅")
        await ctx.send(embed=e)

    @commands.command(name="ihsg")
    async def ihsg_cmd(self, ctx):
        async with ctx.typing():
            r = await asyncio.to_thread(get_price, "^JKSE")
        if r is None:
            await ctx.send("❌ Gagal mengambil data IHSG"); return
        c = 0x43aa2a if r['change'] >= 0 else 0xd163a7
        a = "▲" if r['change'] >= 0 else "▼"
        e = discord.Embed(title="🇮🇩 Indeks Harga Saham Gabungan (IHSG)", color=c, timestamp=datetime.now())
        e.add_field(name="Level", value=f"**{r['price']:,.2f}**", inline=True)
        e.add_field(name="Perubahan", value=f"**{a} {abs(r['change']):,.2f} ({r['pct']:+.2f}%)**", inline=True)
        e.add_field(name="Sentimen", value="🟢 **Bullish**" if r['change'] >= 0 else "🔴 **Bearish**", inline=True)
        e.set_footer(text=f"Orion Alpha v2.0.6 • {datetime.now(WIB).strftime('%d %b %Y %H:%M WIB')}")
        await ctx.message.add_reaction("✅")
        await ctx.send(embed=e)

    @commands.command(name="scan")
    async def scan_cmd(self, ctx, sektor: str = None):
        await ctx.send(embed=gate_pro_embed("Scan Sinyal per sektor (60+ saham)", "Starter"))
        return  # noqa
        _hot_aliases = {"hot", "bullish", "volume", "pick", "top"}
        hot_mode = sektor and sektor.lower() in _hot_aliases
        if hot_mode:
            sektor = None

        target = SEKTOR_MAP.get(sektor.lower(), WATCHLIST_FLAT) if sektor else WATCHLIST_FLAT
        label = sektor.upper() if sektor and sektor.lower() in SEKTOR_MAP else f"Semua ({len(WATCHLIST_FLAT)})"

        if hot_mode:
            total_stocks = len(ALL_IDX_STOCKS)
            m = await ctx.send(f"⏳ **Swing Scan seluruh IDX** ({total_stocks} saham)...\n"
                               f"Tahap 1: Batch pre-filter swing (~10 detik)\n"
                               f"Tahap 2: Full analysis pada yang lolos filter")

            prefilter = await asyncio.to_thread(idx_prefilter_bullish_volume, ALL_IDX_STOCKS, "3mo", 1.3)
            pre_codes = [h["code"] for h in prefilter]

            await m.edit(content=(
                f"⏳ **Swing Scan seluruh IDX** ({total_stocks} saham)\n"
                f"✅ Tahap 1: {len(pre_codes)} saham lolos pre-filter dari {total_stocks}\n"
                f"⏳ Tahap 2: Full analysis {len(pre_codes)} saham... (~{len(pre_codes)*3}s)"))

            results = []
            for code in pre_codes:
                r = await asyncio.to_thread(generate_signal, code)
                if r:
                    results.append(r)

            hot_picks = [r for r in results if r.get("swing_build") is not None]
            hot_picks.sort(
                key=lambda x: (
                    x["swing_setup"].get("quality", 0),
                    x.get("vol_ratio", 0)
                ), reverse=True)

            _watch = [r for r in results if r.get("swing_build") is None]
            _watch.sort(key=lambda x: x.get("score", 0), reverse=True)

            now = datetime.now(WIB).strftime("%d %b %Y %H:%M WIB")
            e = discord.Embed(
                title="🔥 Swing Scan — Seluruh IDX",
                description=(f"{now}\n"
                             f"📊 **{total_stocks}** saham di-scan → "
                             f"**{len(pre_codes)}** lolos pre-filter → "
                             f"**{len(hot_picks)}** ada swing setup\n\n"
                             f"_Hanya saham dengan setup engine aktif (VCP, Donchian, Flat-Base, dll.)_"),
                color=0xff6d00, timestamp=datetime.now())

            if hot_picks:
                lines = []
                for r in hot_picks[:15]:
                    _sp = r["swing_setup"]
                    _q = _sp.get("quality", 0)
                    _sname = _sp.get("setup_type", "")
                    _elo = _sp.get("entry_zone_lo", r["price"])
                    _ehi = _sp.get("entry_zone_hi", _elo)
                    _mf5 = r.get("mf_5d", 0)
                    _flow = "📈" if _mf5 > 0 else "📉" if _mf5 < 0 else "➖"
                    if _elo != _ehi:
                        _entry_str = f"{_elo:,.0f}–{_ehi:,.0f}"
                    else:
                        _entry_str = f"{_elo:,.0f}"
                    lines.append(
                        f"`{r['code']}` Rp {r['price']:,.0f} | "
                        f"**{_sname}** Q={_q}% | "
                        f"Entry {_entry_str} | "
                        f"Vol **{r['vol_ratio']}x** {_flow}"
                    )
                e.add_field(name=f"🟢 Swing Setup Aktif ({len(hot_picks)})",
                    value="\n".join(lines), inline=False)
            else:
                e.add_field(name="❌ Tidak ada setup",
                    value="Tidak ada swing setup yang terdeteksi saat ini. Coba lagi besok.",
                    inline=False)

            if _watch:
                e.add_field(
                    name=f"👀 Pantau — Belum Ada Setup ({len(_watch)})",
                    value=", ".join([
                        f"`{r['code']}` (RSI {r['rsi']}, {r['vol_ratio']}x)"
                        for r in _watch[:12]]),
                    inline=False)

            e.set_footer(text=f"!scan hot | !signal [KODE] untuk detail • {random.choice(TIPS)}")
            await m.delete()
            await ctx.send(embed=e)
            return

        m = await ctx.send(f"⏳ Scanning **{label}**... (~{len(target)*3}s)")
        results = []
        for code in target:
            r = await asyncio.to_thread(generate_signal, code)
            if r:
                results.append(r)
        buys = sorted([r for r in results if "BUY" in r["signal"]], key=lambda x: x["score"], reverse=True)
        sells = [r for r in results if "SELL" in r["signal"]]
        watch = [r for r in results if "BUY" not in r["signal"] and "SELL" not in r["signal"]]
        now = datetime.now(WIB).strftime("%d %b %Y %H:%M WIB")
        e = discord.Embed(title=f"🔍 Scan Result — {label}",
            description=f"{now} | {len(results)} dianalisa", color=0x4f98a3, timestamp=datetime.now())
        if buys:
            e.add_field(name=f"🟢 BUY ({len(buys)})",
                value="\n".join([f"`{r['code']}` Rp {r['price']:,.0f} | {score_bar(r['score'])} | {r['signal']}"
                                 for r in buys[:10]]), inline=False)
        if sells:
            e.add_field(name=f"🔴 SELL ({len(sells)})",
                value="\n".join([f"`{r['code']}` Rp {r['price']:,.0f} | Skor {r['score']}% | {r['signal']}"
                                 for r in sells[:5]]), inline=False)
        if watch:
            e.add_field(name=f"🟡 NETRAL / SKIP ({len(watch)})",
                value=", ".join([f"`{r['code']}`" for r in watch[:12]]), inline=False)
        e.set_footer(text=f"⚠️ Bukan rekomendasi investasi • {random.choice(TIPS)}")
        await m.delete()
        await ctx.send(embed=e)

    @commands.command(name="brief")
    async def brief_cmd(self, ctx):
        async with ctx.typing():
            e = await build_morning_brief()
        await ctx.message.add_reaction("✅")
        await ctx.send(embed=e)

    @commands.command(name="weeklybrief")
    async def weeklybrief_cmd(self, ctx):
        m = await ctx.send("⏳ Menyiapkan Weekly Fundamental Brief...")
        async with ctx.typing():
            e = await build_weekly_brief()
        await m.delete()
        await ctx.message.add_reaction("✅")
        await ctx.send(embed=e)

    @commands.command(name="regime")
    async def regime_cmd(self, ctx):
        """Deteksi kondisi pasar IHSG saat ini + chart 6 bulan."""
        async with ctx.typing():
            reg, chart_buf = await asyncio.gather(
                asyncio.to_thread(get_market_regime),
                asyncio.to_thread(generate_chart, "IHSG", "6mo"),
            )
        if reg is None:
            await ctx.send("❌ Gagal mengambil data IHSG untuk analisa regime"); return
        now_str = datetime.now(WIB).strftime("%d %b %Y %H:%M WIB")
        e = discord.Embed(
            title=f"🌐 Market Regime — IHSG",
            description=f"**{reg['regime']}**\n\n{reg['desc']}",
            color=reg["color"], timestamp=datetime.now())
        above200_str = "✅ Di atas" if reg["above200"] else "❌ Di bawah"
        above50_str = "✅ Di atas" if reg["above50"] else "❌ Di bawah"
        e.add_field(name="📊 Data IHSG", value=(
            f"• Level: **{reg['ihsg']:,.2f}**\n"
            f"• EMA 200: **{reg['ema200']:,.2f}** — {above200_str}\n"
            f"• EMA 50:  **{reg['ema50']:,.2f}** — {above50_str}"), inline=True)
        e.add_field(name="📉 Trend Strength", value=(
            f"• ADX: **{reg['adx']}** {'🟢 Trending' if reg['trending'] else '🟡 Sideways'}\n"
            f"• +DI: **{reg['pdi']:.1f}** | -DI: **{reg['ndi']:.1f}**\n"
            f"• Dominan: {'📈 Bullish' if reg['pdi']>reg['ndi'] else '📉 Bearish'}"), inline=True)

        eido = reg.get("eido")
        if eido:
            _p1 = eido.get("pct_1d")
            _p5 = eido.get("pct_5d")
            _p1_icon = "🟢" if (_p1 or 0) > 0 else "🔴" if (_p1 or 0) < 0 else "⚪"
            _p5_icon = "🟢" if (_p5 or 0) > 0 else "🔴" if (_p5 or 0) < 0 else "⚪"
            _p5_str = f"{_p5:+.2f}%" if _p5 is not None else "N/A"
            _ema200_flag = "✅ Di atas" if eido['above_ema200'] else "⚠️ Di bawah"
            _ema50_flag = "✅ Di atas" if eido['above_ema50'] else "⚠️ Di bawah"
            e.add_field(name="🌎 Sentimen Asing — EIDO (MSCI Indonesia)", value=(
                f"• Harga: **${eido['price']:.2f}**\n"
                f"• Overnight (1D): {_p1_icon} **{_p1:+.2f}%**\n"
                f"• 5-hari: {_p5_icon} **{_p5_str}**\n"
                f"• Trend: {eido['trend_label']}\n"
                f"• EMA50: {_ema50_flag} | EMA200: {_ema200_flag}\n"
                f"_Close NYSE **{eido['last_date_nyt']}** ≈ **{eido['wib_close_date']} 04:00 WIB** "
                f"(EIDO di-tag dengan tanggal NYT, tapi close-nya jatuh di dini hari WIB hari berikutnya — jadi ini data terbaru, bukan kadaluarsa)._"),
                inline=False)
            _flags = reg.get("eido_flags") or []
            if _flags:
                e.add_field(name="🚨 Flag EIDO ↔ IHSG",
                    value="\n".join([f"• {f}" for f in _flags]), inline=False)
        else:
            e.add_field(name="🌎 Sentimen Asing — EIDO",
                value="_Data EIDO tidak tersedia (weekend/holiday/network)._", inline=False)

        strategy = {
            "🟢 BULL MARKET": "BUY on dip ke EMA 20/50. Trailing stop ikuti EMA.",
            "🔴 BEAR MARKET": "Hindari BUY. Tunggu konfirmasi reversal. Prioritaskan cash.",
            "🟠 KOREKSI DALAM UPTREND": "Kurangi posisi. Beli kembali jika mantul dari EMA 200.",
            "🟡 SIDEWAYS / KONSOLIDASI": "Range trading. Beli di support, jual di resistance. SL ketat.",
            "🟡 MIXED": "Kurangi ukuran posisi 50%. Tunggu breakout arah.",
        }
        e.add_field(name="💡 Strategi yang Disarankan",
            value=strategy.get(reg["regime"], "Tunggu konfirmasi lebih lanjut."), inline=False)
        e.set_footer(text=f"Orion Alpha v2.0.6 • {now_str} • ⚠️ Bukan rekomendasi investasi")

        await ctx.message.add_reaction("✅")
        if chart_buf is not None:
            file = discord.File(chart_buf, filename="ihsg_chart.png")
            e.set_image(url="attachment://ihsg_chart.png")
            await ctx.send(embed=e, file=file)
        else:
            await ctx.send(embed=e)

    @commands.command(name="breakout")
    async def breakout_cmd(self, ctx, sektor: str = None):
        await ctx.send(embed=gate_pro_embed("Breakout Scanner (real-time)", "Starter"))
        return  # noqa
        """!breakout / !breakout [sektor] / !breakout [KODE]"""
        if sektor and sektor.upper() in WATCHLIST_FLAT:
            m = await ctx.send(f"⏳ Menganalisa breakout **{sektor.upper()}**...")
            async with ctx.typing():
                b = await asyncio.to_thread(detect_breakout, sektor.upper())
            await m.delete()
            if b is None:
                await ctx.send(f"⬜ **{sektor.upper()}** — tidak ada sinyal breakout saat ini")
            else:
                await ctx.message.add_reaction("✅")
                await ctx.send(embed=breakout_embed(b))
            return

        target = SEKTOR_MAP.get(sektor.lower(), WATCHLIST_FLAT) if sektor else WATCHLIST_FLAT
        label = sektor.upper() if sektor and sektor.lower() in SEKTOR_MAP else f"Semua ({len(target)} saham)"
        m = await ctx.send(f"⏳ Scanning breakout **{label}**...")

        confirmed, near = [], []
        for code in target:
            b = await asyncio.to_thread(detect_breakout, code)
            if b is None:
                continue
            if b["status"] in ("breakout", "breakdown"):
                confirmed.append(b)
            else:
                near.append(b)

        await m.delete()
        now_str = datetime.now(WIB).strftime("%d %b %Y %H:%M WIB")

        if not confirmed and not near:
            await ctx.send(f"⬜ Tidak ada sinyal breakout/near-breakout di **{label}** saat ini.")
            return

        e = discord.Embed(
            title=f"🔍 Breakout Scan — {label}",
            description=f"{now_str} | {len(confirmed)} breakout | {len(near)} mendekati level",
            color=0x4f98a3, timestamp=datetime.now())

        if confirmed:
            lines = []
            for b in confirmed:
                vol_icon = "✅" if b["vol_ok"] else "⚠️"
                lines.append(
                    f"{b['type'].split()[0]} `{b['code']}` Rp {b['price']:,.0f} | "
                    f"Level: {b['level']:,.0f} | Vol {vol_icon} {b['vol_ratio']}x")
            e.add_field(name=f"🔥 Breakout Terkonfirmasi ({len(confirmed)})",
                value="\n".join(lines), inline=False)

        if near:
            lines = []
            for b in near[:8]:
                pct = b.get("pct_to_level", 0)
                lines.append(
                    f"{b['type'].split()[0]} `{b['code']}` Rp {b['price']:,.0f} → "
                    f"Level {b['level']:,.0f} ({pct:.1f}% lagi)")
            e.add_field(name=f"👀 Mendekati Level ({len(near)})",
                value="\n".join(lines), inline=False)

        e.add_field(name="",
            value="Gunakan `!breakout [KODE]` untuk detail lengkap per saham", inline=False)
        e.set_footer(text="Orion Alpha v2.0.6 • ⚠️ Bukan rekomendasi investasi")
        await ctx.message.add_reaction("✅")
        await ctx.send(embed=e)

        for b in confirmed[:5]:
            await ctx.send(embed=breakout_embed(b))

    @commands.command(name="volume")
    async def volume_cmd(self, ctx, arg: str = None):
        await ctx.send(embed=gate_pro_embed("Volume Spike Scanner", "Starter"))
        return  # noqa
        """!volume / !volume [sektor] / !volume [KODE] / !volume idx30/lq45"""
        if arg and arg.upper() in WATCHLIST_FLAT + IDX30 + LQ45:
            code = arg.upper()
            m = await ctx.send(f"⏳ Cek volume **{code}**...")
            async with ctx.typing():
                r = await asyncio.to_thread(scan_volume_spike, code, 1.0)
            await m.delete()
            if r is None:
                df = await asyncio.to_thread(get_df, code, "3mo", "1d")
                if df is None or len(df) < 25:
                    await ctx.send(f"❌ Data **{code}** tidak tersedia"); return
                vol = df["Volume"].squeeze()
                vol_now = _safe_float(vol.iloc[-1])
                vol_avg = _safe_float(vol.iloc[-20:].mean())
                vol_ratio = round(vol_now / vol_avg, 2) if vol_avg > 0 else 0
                await ctx.send(
                    f"📊 **{code}** — Volume: **{vol_now:,.0f}** | "
                    f"Avg 20d: **{vol_avg:,.0f}** | Rasio: **{vol_ratio}x**\n"
                    f"{'✅ Di atas rata-rata' if vol_ratio >= 1 else '⚠️ Di bawah rata-rata'} — "
                    f"tidak ada spike signifikan")
                return
            now_str = datetime.now(WIB).strftime("%d %b %Y %H:%M WIB")
            e = discord.Embed(
                title=f"📊 Volume — {r['code']}",
                description=f"{r['signal']}\n{r['desc']}",
                color=0x00e676 if "AKUMULASI" in r["signal"] else
                      0xf44336 if "DISTRIBUSI" in r["signal"] else 0xffc107,
                timestamp=datetime.now())
            e.add_field(name="📦 Volume", value=(
                f"• Hari ini: **{r['vol_now']:,.0f}**\n"
                f"• Avg 20 hari: **{r['vol_avg']:,.0f}**\n"
                f"• Rasio: **{r['vol_ratio']}x** rata-rata 🔥"
            ), inline=True)
            e.add_field(name="💰 Money Flow", value=(
                f"• Harga: Rp {r['price']:,.0f} ({r['chg']:+.2f}%)\n"
                f"• OBV: **{'Naik ✅' if r['obv_up'] else 'Turun ❌'}**\n"
                f"• CMF: **{r['cmf']:+.4f}** {'✅' if r['cmf'] > 0 else '❌'}"
            ), inline=True)
            e.set_footer(text=f"Orion Alpha v2.0.6 • {now_str}")
            await ctx.message.add_reaction("✅")
            await ctx.send(embed=e)
            return

        if arg and arg.lower() == "idx30":
            target, label = IDX30, "IDX30"
        elif arg and arg.lower() == "lq45":
            target, label = LQ45, "LQ45"
        elif arg and arg.lower() in SEKTOR_MAP:
            target, label = SEKTOR_MAP[arg.lower()], arg.upper()
        else:
            target, label = WATCHLIST_FLAT, f"Watchlist ({len(WATCHLIST_FLAT)} saham)"

        m = await ctx.send(f"⏳ Scanning volume spike **{label}**...")
        results = []
        async with ctx.typing():
            for code in target:
                r = await asyncio.to_thread(scan_volume_spike, code, 2.0)
                if r:
                    results.append(r)
        await m.delete()

        now_str = datetime.now(WIB).strftime("%d %b %Y %H:%M WIB")
        results.sort(key=lambda x: x["vol_ratio"], reverse=True)

        e = discord.Embed(
            title=f"📊 Volume Spike Scanner — {label}",
            description=f"{now_str} | **{len(results)}** saham volume >2x rata-rata",
            color=0x4f98a3, timestamp=datetime.now())

        if results:
            akum = [r for r in results if "AKUMULASI" in r["signal"]]
            dist = [r for r in results if "DISTRIBUSI" in r["signal"]]
            other = [r for r in results if "SPIKE" in r["signal"]]

            if akum:
                e.add_field(name=f"🟢 Akumulasi ({len(akum)})", value="\n".join([
                    f"`{r['code']}` Rp {r['price']:,.0f} ({r['chg']:+.2f}%) | "
                    f"Vol **{r['vol_ratio']}x** | CMF {r['cmf']:+.3f}"
                    for r in akum[:8]
                ]), inline=False)
            if dist:
                e.add_field(name=f"🔴 Distribusi ({len(dist)})", value="\n".join([
                    f"`{r['code']}` Rp {r['price']:,.0f} ({r['chg']:+.2f}%) | "
                    f"Vol **{r['vol_ratio']}x** | CMF {r['cmf']:+.3f}"
                    for r in dist[:8]
                ]), inline=False)
            if other:
                e.add_field(name=f"🟡 Volume Spike ({len(other)})", value="\n".join([
                    f"`{r['code']}` Rp {r['price']:,.0f} ({r['chg']:+.2f}%) | "
                    f"Vol **{r['vol_ratio']}x**"
                    for r in other[:8]
                ]), inline=False)
        else:
            e.add_field(name="", value="Tidak ada saham dengan volume spike >2x saat ini.", inline=False)

        e.add_field(name="💡 Tips", value=(
            "• **Akumulasi** = volume tinggi + harga naik + uang masuk → potensi lanjut naik\n"
            "• **Distribusi** = volume tinggi + harga turun + uang keluar → waspada\n"
            "• Gunakan `!volume [KODE]` untuk detail per saham"
        ), inline=False)
        e.set_footer(text=f"⚠️ Bukan rekomendasi investasi • {random.choice(TIPS)}")
        await ctx.message.add_reaction("✅")
        await ctx.send(embed=e)


async def setup(bot):
    await bot.add_cog(MarketCog(bot))
