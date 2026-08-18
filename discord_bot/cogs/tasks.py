"""TasksCog — 6 scheduled background loops.

- auto_signal_loop        5-min check → 09:15 & 15:45 signal scan
- market_brief_loop       1-min check → 08:45/12:15/16:15 briefs + Mon 08:30 weekly
- edu_loop                1-min check → 07:30 daily tip + Mon 08:00 weekly lesson
- breakout_alert_loop     15-min scan swing setup (jam bursa)
- reentry_alert_loop      30-min scan re-entry zone (jam bursa)
- journal_eval_loop       1-min check → 16:30 daily journal evaluation
"""
import asyncio
import os
from datetime import datetime

import discord
from discord.ext import commands, tasks

from core.config import WIB, WATCHLIST_FLAT
from core.signal_engine import generate_signal
from core.journal import (
    setup_memory_save, setup_memory_expire_old,
    setup_memory_check_reentry, setup_memory_mark_alerted,
)
from core.market import _cache_save, _SWING_ALERTED

from discord_bot.embeds import (
    signal_embed,
    log_signal_to_journal,
    evaluate_pending_signals,
    build_morning_brief, build_midday_brief, build_closing_brief,
    build_weekly_brief, build_weekly_lesson,
    daily_tip_embed,
)
from discord_bot.views import SignalView

# Env channels
SIGNAL_CHANNEL = int(os.getenv("SIGNAL_CHANNEL_ID", "0"))
BRIEF_CHANNEL  = int(os.getenv("BRIEF_CHANNEL_ID", "0"))
EDU_CHANNEL    = int(os.getenv("EDU_CHANNEL_ID", "0"))
ALERT_CHANNEL  = int(os.getenv("ALERT_CHANNEL_ID", "0"))


class TasksCog(commands.Cog):
    def __init__(self, bot):
        self.bot = bot
        self._journal_eval_lock = asyncio.Lock()
        self.auto_signal_loop.start()
        self.market_brief_loop.start()
        self.edu_loop.start()
        self.breakout_alert_loop.start()
        self.reentry_alert_loop.start()
        self.journal_eval_loop.start()

    def cog_unload(self):
        self.auto_signal_loop.cancel()
        self.market_brief_loop.cancel()
        self.edu_loop.cancel()
        self.breakout_alert_loop.cancel()
        self.reentry_alert_loop.cancel()
        self.journal_eval_loop.cancel()

    # ─── Auto Signal Loop ────────────────────────────────────────────────────
    @tasks.loop(minutes=5)
    async def auto_signal_loop(self):
        if SIGNAL_CHANNEL == 0:
            return
        now = datetime.now(WIB)
        if now.weekday() >= 5:
            return
        h, m = now.hour, now.minute
        if not ((h == 9 and 15 <= m < 20) or (h == 15 and 45 <= m < 50)):
            return
        channel = self.bot.get_channel(SIGNAL_CHANNEL)
        if not channel:
            return
        label = "🌅 **SIGNAL PAGI**" if h == 9 else "🌆 **SIGNAL SORE**"
        await channel.send(f"{label} — Scanning {len(WATCHLIST_FLAT)} saham (v2.0.6 Full TA)...")
        top = []
        for code in WATCHLIST_FLAT:
            r = await asyncio.to_thread(generate_signal, code)
            if r and "BUY" in r["signal"]:
                top.append(r)
        top.sort(key=lambda x: x["score"], reverse=True)
        for r in top[:5]:
            await channel.send(embed=signal_embed(r), view=SignalView(r["code"]))
            await log_signal_to_journal(r, self.bot)
            if r.get("swing_setup"):
                try:
                    setup_memory_save(r)
                except Exception as e:
                    print(f"[AUTO_SIGNAL] setup_memory_save {r.get('code')}: {e}")
            await asyncio.sleep(1)
        if not top:
            await channel.send("🟡 Tidak ada sinyal BUY kuat saat ini.")

    @auto_signal_loop.before_loop
    async def _auto_signal_before(self):
        await self.bot.wait_until_ready()

    # ─── Market Brief Loop ───────────────────────────────────────────────────
    @tasks.loop(minutes=1)
    async def market_brief_loop(self):
        if BRIEF_CHANNEL == 0:
            return
        now = datetime.now(WIB)
        if now.weekday() >= 5:
            return
        h, m = now.hour, now.minute
        channel = self.bot.get_channel(BRIEF_CHANNEL)
        if not channel:
            return
        if h == 8 and m == 30 and now.weekday() == 0:
            e = await build_weekly_brief()
            await channel.send(embed=e)
        elif h == 8 and m == 45:
            e = await build_morning_brief()
            await channel.send(embed=e)
        elif h == 12 and m == 15:
            e = await build_midday_brief()
            await channel.send(embed=e)
        elif h == 16 and m == 15:
            e = await build_closing_brief()
            await channel.send(embed=e)

    @market_brief_loop.before_loop
    async def _brief_before(self):
        await self.bot.wait_until_ready()

    # ─── Edu Loop ────────────────────────────────────────────────────────────
    @tasks.loop(minutes=1)
    async def edu_loop(self):
        if EDU_CHANNEL == 0:
            return
        now = datetime.now(WIB)
        if now.weekday() >= 5:
            return
        h, m = now.hour, now.minute
        channel = self.bot.get_channel(EDU_CHANNEL)
        if not channel:
            return
        if h == 7 and m == 30:
            e = daily_tip_embed(now.weekday())
            await channel.send(embed=e)
        elif h == 8 and m == 0 and now.weekday() == 0:
            e = await build_weekly_lesson()
            await channel.send(embed=e)

    @edu_loop.before_loop
    async def _edu_before(self):
        await self.bot.wait_until_ready()

    # ─── Breakout / Swing Alert Loop ─────────────────────────────────────────
    @tasks.loop(minutes=15)
    async def breakout_alert_loop(self):
        ch_id = ALERT_CHANNEL if ALERT_CHANNEL else SIGNAL_CHANNEL
        if ch_id == 0:
            return
        now = datetime.now(WIB)
        if now.weekday() >= 5:
            return
        if not (9 <= now.hour < 16):
            return
        channel = self.bot.get_channel(ch_id)
        if not channel:
            return

        today = now.strftime("%Y-%m-%d")
        found = []

        for code in WATCHLIST_FLAT:
            r = await asyncio.to_thread(generate_signal, code)
            if r is None:
                continue
            if "BUY" not in r.get("signal", ""):
                continue
            sw = r.get("swing_setup")
            quality = sw.get("quality", 0) if sw else 0
            if quality < 60:
                continue
            prev = _SWING_ALERTED.get(code)
            if prev and prev["date"] == today:
                if quality < prev["quality"] + 15:
                    continue
            _SWING_ALERTED[code] = {"date": today, "quality": quality, "signal": r["signal"]}
            _cache_save()
            try:
                setup_memory_save(r)
            except Exception as e:
                print(f"[SETUP_MEMORY] save error {code}: {e}")
            found.append(r)

        if not found:
            return

        lines = []
        for r in found:
            sw = r.get("swing_setup") or {}
            q = sw.get("quality", 0)
            name = sw.get("setup_name", "—")
            q_bar = "🟢" if q >= 80 else "🟡"
            lines.append(
                f"{q_bar} **{r['code']}** — {name} (Q={q}) | "
                f"Rp {r['price']:,.0f} | {r['signal']}")

        summary = discord.Embed(
            title=f"🔔 Swing Alert — {len(found)} setup aktif",
            description="\n".join(lines),
            color=0x00e676,
            timestamp=datetime.now())
        summary.set_footer(
            text=f"Orion Alpha v2.0.6 • {now.strftime('%H:%M WIB')} • ⚠️ Bukan rekomendasi investasi")
        await channel.send(embed=summary)

        for r in found[:5]:
            await channel.send(embed=signal_embed(r), view=SignalView(r["code"]))
            await asyncio.sleep(1)

    @breakout_alert_loop.before_loop
    async def _breakout_before(self):
        await self.bot.wait_until_ready()

    # ─── Re-Entry Alert Loop ─────────────────────────────────────────────────
    @tasks.loop(minutes=30)
    async def reentry_alert_loop(self):
        ch_id = ALERT_CHANNEL if ALERT_CHANNEL else SIGNAL_CHANNEL
        if ch_id == 0:
            return
        now = datetime.now(WIB)
        if now.weekday() >= 5:
            return
        if not (9 <= now.hour < 16):
            return
        channel = self.bot.get_channel(ch_id)
        if not channel:
            return

        try:
            setup_memory_expire_old()
        except Exception:
            pass

        try:
            hits = await asyncio.to_thread(setup_memory_check_reentry)
        except Exception as e:
            print(f"[RE-ENTRY] check error: {e}")
            return

        if not hits:
            return

        valid_hits = []
        for h in hits:
            try:
                r = await asyncio.to_thread(generate_signal, h["code"])
                if r is None:
                    continue
                sig_now = r.get("signal", "")
                if "STRONG SELL" in sig_now or "SKIP" in sig_now:
                    continue
                h["current_signal"] = sig_now
                h["current_rsi"] = r.get("rsi", 0)
                h["current_score"] = r.get("score", 50)
                valid_hits.append(h)
            except Exception:
                continue

        if not valid_hits:
            return

        lines = []
        for h in valid_hits[:8]:
            days = h["days_ago"]
            lines.append(
                f"🔄 **{h['code']}** — Re-entry zona {h['setup_name']} (Q={h['quality']})\n"
                f"   Setup {days} hari lalu di Rp {h['price_at_detect']:,.0f} → "
                f"sekarang Rp {h['price']:,.0f}\n"
                f"   Entry zone: Rp {h['entry_zone_lo']:,.0f} – {h['entry_zone_hi']:,.0f} | "
                f"SL: Rp {h['sl']:,.0f} | TP1: Rp {h['tp1']:,.0f}\n"
                f"   Signal saat ini: {h['current_signal']} | RSI: {h['current_rsi']}"
            )

        e = discord.Embed(
            title=f"🔄 Re-Entry Alert — {len(valid_hits)} saham kembali ke entry zone",
            description="\n\n".join(lines),
            color=0x00b0ff,
            timestamp=datetime.now())
        e.set_footer(text="Orion Alpha • Setup Memory • Bukan rekomendasi investasi")
        await channel.send(embed=e)

        for h in valid_hits:
            try:
                setup_memory_mark_alerted(h["id"])
            except Exception:
                pass

    @reentry_alert_loop.before_loop
    async def _reentry_before(self):
        await self.bot.wait_until_ready()

    # ─── Journal Eval Loop ───────────────────────────────────────────────────
    @tasks.loop(minutes=1)
    async def journal_eval_loop(self):
        now = datetime.now(WIB)
        if now.weekday() >= 5:
            return
        if not (now.hour == 16 and now.minute == 30):
            return
        if self._journal_eval_lock.locked():
            return
        async with self._journal_eval_lock:
            print("[JOURNAL] Running daily evaluation...")
            await evaluate_pending_signals(self.bot)

    @journal_eval_loop.before_loop
    async def _journal_eval_before(self):
        await self.bot.wait_until_ready()


async def setup(bot):
    await bot.add_cog(TasksCog(bot))
