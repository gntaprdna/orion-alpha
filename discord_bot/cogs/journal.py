"""JournalCog — !stats, !journal, !winrate, !reentry."""
import asyncio
from collections import defaultdict
from datetime import datetime, timedelta

import discord
from discord.ext import commands

from core.config import WIB, JOURNAL_DB_PATH
from core.data import get_price
from core.journal import (
    setup_memory_close, setup_memory_get_active, setup_memory_get_history,
    setup_memory_evaluate, setup_memory_check_reentry,
)
from core.paths import open_db


class JournalCog(commands.Cog):
    def __init__(self, bot):
        self.bot = bot

    @commands.command(name="stats")
    async def stats_cmd(self, ctx, period: str = "all"):
        """!stats [all|7d|30d|90d|regime] — Win rate & performance."""
        conn = open_db(JOURNAL_DB_PATH)
        c = conn.cursor()

        where_clause = "WHERE outcome IS NOT NULL"
        if period == "7d":
            where_clause += " AND timestamp >= datetime('now', '-7 days')"
        elif period == "30d":
            where_clause += " AND timestamp >= datetime('now', '-30 days')"
        elif period == "90d":
            where_clause += " AND timestamp >= datetime('now', '-90 days')"

        c.execute(f"SELECT * FROM signals {where_clause}")
        rows = c.fetchall()

        if not rows:
            await ctx.send("📊 Belum ada data signal dengan outcome untuk periode ini.")
            conn.close()
            return

        total = len(rows)
        wins = sum(1 for r in rows if r["outcome"] and "tp" in r["outcome"])
        losses = sum(1 for r in rows if r["outcome"] == "sl_hit")
        expired = sum(1 for r in rows if r["outcome"] == "expired")

        win_rate = wins / total * 100 if total else 0
        avg_pnl = sum(r["pnl_pct"] or 0 for r in rows) / total if total else 0
        avg_win = (sum(r["pnl_pct"] or 0 for r in rows if r["outcome"] and "tp" in r["outcome"])
                   / wins) if wins else 0
        avg_loss = (sum(r["pnl_pct"] or 0 for r in rows if r["outcome"] == "sl_hit")
                    / losses) if losses else 0

        e = discord.Embed(
            title=f"📊 Signal Journal Stats · {period}",
            color=0x00c853 if win_rate >= 50 else 0xf44336,
            timestamp=datetime.now(),
        )
        e.add_field(name="Total Signals", value=str(total), inline=True)
        e.add_field(name="Win Rate", value=f"{win_rate:.1f}%", inline=True)
        e.add_field(name="Avg PnL", value=f"{avg_pnl:+.2f}%", inline=True)
        e.add_field(name="Wins (TP)", value=str(wins), inline=True)
        e.add_field(name="Losses (SL)", value=str(losses), inline=True)
        e.add_field(name="Expired", value=str(expired), inline=True)
        e.add_field(name="Avg Win", value=f"{avg_win:+.2f}%", inline=True)
        e.add_field(name="Avg Loss", value=f"{avg_loss:+.2f}%", inline=True)

        if wins and losses:
            expectancy = (win_rate / 100 * avg_win) + ((1 - win_rate / 100) * avg_loss)
            e.add_field(name="Expectancy", value=f"{expectancy:+.2f}%/trade", inline=True)

        if period == "regime":
            c.execute("""
                SELECT regime, COUNT(*) as total,
                       SUM(CASE WHEN outcome LIKE 'tp%' THEN 1 ELSE 0 END) as wins
                FROM signals
                WHERE outcome IS NOT NULL
                GROUP BY regime
            """)
            regime_rows = c.fetchall()
            regime_text = "\n".join(
                f"{r['regime']}: {r['wins']}/{r['total']} "
                f"({r['wins']/r['total']*100:.0f}%)"
                for r in regime_rows if r['total'] > 0
            )
            e.add_field(name="Per Regime", value=regime_text or "N/A", inline=False)

        c.execute("SELECT COUNT(*) as cnt FROM signals WHERE outcome IS NULL")
        pending_cnt = c.fetchone()["cnt"]
        e.set_footer(text=f"Orion Alpha · {pending_cnt} sinyal masih pending")

        conn.close()
        await ctx.send(embed=e)

    @commands.command(name="journal")
    async def journal_cmd(self, ctx, code: str = None):
        """!journal [KODE] — History sinyal per saham (max 10 terakhir)."""
        conn = open_db(JOURNAL_DB_PATH)
        c = conn.cursor()

        if code:
            code = code.upper()
            if not code.endswith(".JK"):
                code += ".JK"
            c.execute("SELECT * FROM signals WHERE code = ? ORDER BY id DESC LIMIT 10", (code,))
        else:
            c.execute("SELECT * FROM signals ORDER BY id DESC LIMIT 10")

        rows = c.fetchall()
        conn.close()

        if not rows:
            label = f"**{code}**" if code else "watchlist"
            await ctx.send(f"📝 Belum ada sinyal tercatat untuk {label}.")
            return

        title = f"📝 Journal — {code}" if code else "📝 Journal — 10 Terakhir"
        e = discord.Embed(title=title, color=0x4f98a3, timestamp=datetime.now())

        for row in rows:
            outcome = row["outcome"] or "pending"
            emoji = {"tp1_hit": "✅", "tp2_hit": "✅✅", "tp3_hit": "🎯",
                     "sl_hit": "❌", "expired": "⌛", "pending": "⏳"}.get(outcome, "❓")
            pnl_str = f" ({row['pnl_pct']:+.2f}%)" if row["pnl_pct"] is not None else ""
            sig_date = row["timestamp"][:10] if row["timestamp"] else "?"
            e.add_field(
                name=f"{emoji} #{row['id']} {row['code']} · {row['signal']}",
                value=(
                    f"Entry: Rp {row['entry_price']:,.0f} · {sig_date}\n"
                    f"Outcome: **{outcome}**{pnl_str}"
                ),
                inline=True,
            )

        e.set_footer(text="Orion Alpha · Signal Journal")
        await ctx.send(embed=e)

    @commands.command(name="winrate")
    async def winrate_cmd(self, ctx, code: str = None, period: str = "all"):
        """!winrate / !winrate BBCA / !winrate BBCA 30d"""
        conn = open_db(JOURNAL_DB_PATH)
        c = conn.cursor()

        conditions = ["outcome IS NOT NULL", "outcome != 'pending'", "outcome != 'no_entry'"]
        params = []

        if code:
            code = code.upper()
            tk = code if code.endswith(".JK") else f"{code}.JK"
            conditions.append("code = ?")
            params.append(tk)

        period_days = {"7d": 7, "30d": 30, "90d": 90}.get(period.lower())
        if period_days:
            cutoff = (datetime.now() - timedelta(days=period_days)).strftime("%Y-%m-%d")
            conditions.append("timestamp >= ?")
            params.append(cutoff)

        where = " AND ".join(conditions)
        c.execute(f"SELECT * FROM signals WHERE {where} ORDER BY timestamp DESC", params)
        rows = c.fetchall()
        conn.close()

        if not rows:
            label = f"**{code}**" if code else "semua saham"
            await ctx.send(f"📊 Belum ada sinyal selesai untuk {label}.")
            return

        total = len(rows)
        wins = [r for r in rows if r["outcome"] in ("tp1_hit", "tp2_hit", "tp3_hit")]
        losses = [r for r in rows if r["outcome"] == "sl_hit"]
        expired = [r for r in rows if r["outcome"] in ("expired", "no_entry")]
        win_n = len(wins)
        loss_n = len(losses)
        exp_n = len(expired)

        win_rate = win_n / total * 100 if total else 0
        avg_win = sum(r["pnl_pct"] for r in wins if r["pnl_pct"]) / win_n if win_n else 0
        avg_loss = sum(r["pnl_pct"] for r in losses if r["pnl_pct"]) / loss_n if loss_n else 0
        avg_pnl = sum(r["pnl_pct"] for r in rows if r["pnl_pct"]) / total if total else 0

        gross_profit = sum(r["pnl_pct"] for r in wins if r["pnl_pct"] and r["pnl_pct"] > 0)
        gross_loss = abs(sum(r["pnl_pct"] for r in losses if r["pnl_pct"] and r["pnl_pct"] < 0))
        pf = round(gross_profit / gross_loss, 2) if gross_loss > 0 else "∞"

        pnl_rows = [r for r in rows if r["pnl_pct"] is not None]
        best_row = max(pnl_rows, key=lambda r: r["pnl_pct"]) if pnl_rows else None
        worst_row = min(pnl_rows, key=lambda r: r["pnl_pct"]) if pnl_rows else None

        stock_stats: dict = defaultdict(lambda: {"w": 0, "l": 0, "pnl": 0.0})
        for r in rows:
            cd = r["code"].replace(".JK", "")
            if r["outcome"] in ("tp1_hit", "tp2_hit", "tp3_hit"):
                stock_stats[cd]["w"] += 1
            elif r["outcome"] == "sl_hit":
                stock_stats[cd]["l"] += 1
            if r["pnl_pct"]:
                stock_stats[cd]["pnl"] += r["pnl_pct"]

        top_stocks = sorted(stock_stats.items(), key=lambda x: x[1]["pnl"], reverse=True)[:5]

        color = 0x2ecc71 if win_rate >= 55 else 0xe67e22 if win_rate >= 45 else 0xe74c3c
        wr_emoji = "🟢" if win_rate >= 55 else "🟡" if win_rate >= 45 else "🔴"

        title_parts = ["📊 Win Rate"]
        if code:
            title_parts.append(f"— {code}")
        if period != "all":
            title_parts.append(f"({period})")
        title = " ".join(title_parts)

        period_label = f"periode {period}" if period != "all" else "semua waktu"
        e = discord.Embed(title=title, color=color, timestamp=datetime.now(),
                          description=f"Statistik akurasi sinyal · {period_label} · **{total} sinyal**")

        e.add_field(name=f"{wr_emoji} Win Rate",
                    value=f"**{win_rate:.1f}%** ({win_n}W / {loss_n}L / {exp_n} expired)",
                    inline=False)
        e.add_field(name="📈 Avg Profit (TP)", value=f"**+{avg_win:.2f}%**", inline=True)
        e.add_field(name="📉 Avg Loss (SL)", value=f"**{avg_loss:.2f}%**", inline=True)
        e.add_field(name="💡 Avg PnL/trade", value=f"**{avg_pnl:+.2f}%**", inline=True)
        e.add_field(name="⚖️ Profit Factor", value=f"**{pf}**", inline=True)

        if best_row:
            e.add_field(name="🏆 Best Trade",
                        value=f"`{best_row['code'].replace('.JK','')}` {best_row['pnl_pct']:+.2f}% ({best_row['outcome']})",
                        inline=True)
        if worst_row:
            e.add_field(name="💀 Worst Trade",
                        value=f"`{worst_row['code'].replace('.JK','')}` {worst_row['pnl_pct']:+.2f}% ({worst_row['outcome']})",
                        inline=True)

        if top_stocks:
            lines = []
            for cd, st in top_stocks:
                wr_s = st["w"] / (st["w"] + st["l"]) * 100 if (st["w"] + st["l"]) > 0 else 0
                lines.append(f"`{cd}` {st['pnl']:+.1f}% · WR {wr_s:.0f}% ({st['w']}W/{st['l']}L)")
            e.add_field(name="🏅 Top 5 Saham (by PnL)", value="\n".join(lines), inline=False)

        e.set_footer(text="Orion Alpha · Signal Journal · Hanya trade yg entry tersentuh · Bukan rekomendasi investasi")
        await ctx.send(embed=e)

    @commands.command(name="reentry")
    async def reentry_cmd(self, ctx, arg: str = None, arg2: str = None):
        """!reentry / !reentry list / !reentry [KODE] / !reentry close [KODE] / !reentry history / !reentry eval"""
        sub = (arg or "").lower()

        if sub == "close":
            if not arg2:
                await ctx.send("⚠️ Format: `!reentry close [KODE]`\nContoh: `!reentry close BBCA`")
                return
            code = arg2.upper()
            count = await asyncio.to_thread(setup_memory_close, code)
            if count:
                await ctx.send(f"✅ {count} setup **{code}** ditutup manual.")
            else:
                await ctx.send(f"📭 Tidak ada setup aktif untuk **{code}**.")
            return

        if sub == "list":
            rows = await asyncio.to_thread(setup_memory_get_active)
            if not rows:
                await ctx.send("📭 Tidak ada setup tersimpan yang masih aktif.")
                return
            lines = []
            for r in rows[:20]:
                days = (datetime.now(WIB) - datetime.strptime(r["detected_date"], "%Y-%m-%d").replace(tzinfo=WIB)).days
                exp = r["expires_date"]
                alert_icon = "✅" if r["alerted_reentry"] else "⏳"
                lines.append(
                    f"{alert_icon} **{r['code']}** — {r['setup_name']} (Q={r['quality']})\n"
                    f"   {days}d lalu | Entry: Rp {r['entry_zone_lo']:,.0f}–{r['entry_zone_hi']:,.0f} | "
                    f"Exp: {exp}")
            e = discord.Embed(
                title=f"📋 Setup Memory — {len(rows)} aktif",
                description="\n".join(lines),
                color=0x00b0ff, timestamp=datetime.now())
            e.set_footer(text="✅ = sudah re-entry alert | ⏳ = menunggu harga masuk zona | !reentry close [KODE] untuk tutup manual")
            await ctx.send(embed=e)
            return

        if sub == "history":
            rows = await asyncio.to_thread(setup_memory_get_history, 20)
            if not rows:
                await ctx.send("📭 Belum ada history setup memory.")
                return
            lines = []
            status_icon = {"active": "🟢", "closed": "⬜", "expired": "⏰", "invalidated": "❌"}
            for r in rows:
                icon = status_icon.get(r["status"], "❓")
                lines.append(
                    f"{icon} **{r['code']}** — {r['setup_name']} (Q={r['quality']})\n"
                    f"   {r['detected_date']} | Entry: Rp {r['entry_zone_lo']:,.0f}–{r['entry_zone_hi']:,.0f} | "
                    f"Status: {r['status']}")
            e = discord.Embed(
                title=f"📜 Setup Memory History — {len(rows)} terbaru",
                description="\n".join(lines),
                color=0x78909c, timestamp=datetime.now())
            e.set_footer(text="🟢 aktif | ⬜ closed manual | ⏰ expired | ❌ invalidated (kondisi berubah)")
            await ctx.send(embed=e)
            return

        if sub == "eval":
            await ctx.message.add_reaction("⏳")
            async with ctx.typing():
                results = await asyncio.to_thread(setup_memory_evaluate)
            await ctx.message.remove_reaction("⏳", self.bot.user)

            if not results:
                await ctx.send("📭 Belum ada setup untuk dievaluasi.")
                return

            tp_count = sum(1 for r in results if r["tp_hit"])
            sl_count = sum(1 for r in results if r["sl_hit"] and not r["tp_hit"])
            open_count = sum(1 for r in results if not r["tp_hit"] and not r["sl_hit"])
            total = len(results)
            wr = round(tp_count / total * 100, 1) if total > 0 else 0

            lines = []
            for r in results[:15]:
                icon = "✅" if r["tp_hit"] else "❌" if r["sl_hit"] else "🔵"
                lines.append(
                    f"{icon} **{r['code']}** — {r['setup_name']} (Q={r['quality']})\n"
                    f"   Entry: Rp {r['entry_lo']:,.0f} | Hi: {r['high_since']:,.0f} | "
                    f"Lo: {r['low_since']:,.0f} | Now: {r['current']:,.0f}\n"
                    f"   → {r['outcome']}")

            desc = (
                f"**Win Rate: {wr}%** ({tp_count} TP / {total} total)\n"
                f"✅ TP hit: {tp_count} | ❌ SL hit: {sl_count} | 🔵 Open: {open_count}\n\n"
                + "\n".join(lines)
            )
            e = discord.Embed(
                title=f"📊 Setup Memory Evaluation — {total} setup",
                description=desc,
                color=0x00e676 if wr >= 50 else 0xff9800 if wr >= 30 else 0xf44336,
                timestamp=datetime.now())
            e.set_footer(text="Orion Alpha • Evaluasi otomatis berdasarkan harga setelah setup terdeteksi")
            await ctx.send(embed=e)
            return

        if arg and sub not in ("list", "close", "history", "eval"):
            code = arg.upper()
            rows = await asyncio.to_thread(setup_memory_get_active, code)
            p = await asyncio.to_thread(get_price, code)
            price = p["price"] if p else 0
            if not rows:
                await ctx.send(f"📭 Tidak ada setup tersimpan untuk **{code}**.\n"
                               f"Gunakan `!reentry history` untuk lihat yang sudah expired.")
                return
            lines = []
            for r in rows:
                days = (datetime.now(WIB) - datetime.strptime(r["detected_date"], "%Y-%m-%d").replace(tzinfo=WIB)).days
                lo, hi = r["entry_zone_lo"], r["entry_zone_hi"]
                in_zone = lo * 0.99 <= price <= hi if price else False
                zone_icon = "🟢 DI ZONA ENTRY!" if in_zone else "⏳ Di luar zona"
                lines.append(
                    f"**{r['setup_name']}** (Q={r['quality']}) — {days} hari lalu\n"
                    f"   Harga saat detect: Rp {r['price_at_detect']:,.0f}\n"
                    f"   Entry zone: Rp {lo:,.0f} – {hi:,.0f}\n"
                    f"   SL: Rp {r['sl']:,.0f} | TP1: Rp {r['tp1']:,.0f} | R:R 1:{r['rr']}\n"
                    f"   Harga sekarang: Rp {price:,.0f} → {zone_icon}")
            e = discord.Embed(
                title=f"🔄 Setup Memory — {code}",
                description="\n\n".join(lines),
                color=0x00e676 if any(r["entry_zone_lo"] * 0.99 <= price <= r["entry_zone_hi"] for r in rows if price) else 0x00b0ff,
                timestamp=datetime.now())
            e.set_footer(text="Orion Alpha • Setup Memory • !reentry close " + code + " untuk tutup manual")
            await ctx.send(embed=e)
            return

        await ctx.message.add_reaction("⏳")
        async with ctx.typing():
            hits = await asyncio.to_thread(setup_memory_check_reentry)
        await ctx.message.remove_reaction("⏳", self.bot.user)

        if not hits:
            await ctx.send(
                "📭 Tidak ada saham yang saat ini berada di zona entry dari setup sebelumnya.\n"
                "**Sub-command:**\n"
                "`!reentry list` — Semua setup aktif\n"
                "`!reentry history` — Riwayat setup\n"
                "`!reentry eval` — Evaluasi win rate\n"
                "`!reentry close [KODE]` — Tutup manual\n"
                "`!reentry [KODE]` — Cek per saham")
            return

        lines = []
        for h in hits[:10]:
            lines.append(
                f"🔄 **{h['code']}** — {h['setup_name']} (Q={h['quality']})\n"
                f"   Setup {h['days_ago']} hari lalu di Rp {h['price_at_detect']:,.0f} → "
                f"sekarang Rp {h['price']:,.0f}\n"
                f"   Entry zone: Rp {h['entry_zone_lo']:,.0f} – {h['entry_zone_hi']:,.0f}\n"
                f"   SL: Rp {h['sl']:,.0f} | TP1: Rp {h['tp1']:,.0f} | R:R 1:{h['rr']}")
        e = discord.Embed(
            title=f"🔄 Re-Entry — {len(hits)} saham di zona entry",
            description="\n\n".join(lines),
            color=0x00e676, timestamp=datetime.now())
        e.set_footer(text="Orion Alpha • Setup masih valid secara teknikal • Bukan rekomendasi investasi")
        await ctx.send(embed=e)


async def setup(bot):
    await bot.add_cog(JournalCog(bot))
