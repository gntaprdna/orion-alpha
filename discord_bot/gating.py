"""discord_bot.gating — Tier gating helpers for Discord bot (demo mode).

Discord public bot tanpa account-link sistem (beda dari Telegram). Strategi:
demo mode — fitur berat block ke Telegram supaya revenue tier ga bocor.

Konsisten dengan dashboard/server.py:
  - DEMO_CODES sama (5 saham populer)
  - HTTP 402 → discord embed dengan CTA Telegram

Pakai pattern explicit guard di top of command (no decorator) supaya gampang
di-grep & di-remove kalau strategy berubah:

    from discord_bot.gating import is_demo_allowed, gate_demo_embed

    @commands.command(name="chart")
    async def chart_cmd(self, ctx, code: str = "BBCA"):
        if not is_demo_allowed(code):
            await ctx.send(embed=gate_demo_embed(code))
            return
        ...
"""
import discord


# Mirror dashboard/server.py DEMO_CODES — single source of truth via convention,
# bukan import (dashboard ga di-load saat Discord run).
DEMO_CODES = {"BBCA", "TLKM", "BBRI", "ASII", "GOTO"}
TELEGRAM_BOT_URL = "https://t.me/orion_idx_bot"
PRICING_URL      = "https://orion-idx.com/pricing"  # fallback ke /pricing dashboard

# Embed colors konsisten — cyan untuk demo (free path), gold untuk pro (upgrade)
_DEMO_COLOR = 0x06b6d4  # cyan
_PRO_COLOR  = 0xfbbf24  # amber/gold


def is_demo_allowed(code: str) -> bool:
    """True kalau kode boleh dipakai di demo dashboard/Discord."""
    return (code or "").upper() in DEMO_CODES


def gate_demo_embed(code: str, feature: str = "analisis ini") -> discord.Embed:
    """Return embed untuk kasus 'code di luar 5 saham demo'."""
    e = discord.Embed(
        title="🔒 Di luar saham demo",
        description=(
            f"Kode **{code.upper()}** ga termasuk 5 saham demo Discord.\n"
            f"{feature.capitalize()} untuk **semua saham IDX** ada di Telegram bot."
        ),
        color=_DEMO_COLOR,
    )
    e.add_field(
        name="✅ Demo tersedia",
        value=" · ".join(f"`{c}`" for c in sorted(DEMO_CODES)),
        inline=False,
    )
    e.add_field(
        name="🚀 Akses lengkap",
        value=f"[Buka Orion Alpha di Telegram]({TELEGRAM_BOT_URL}) — 3×/signal/hari gratis · Starter Rp 49k · Pro Rp 99k",
        inline=False,
    )
    e.set_footer(text="⚠️ Bot ini untuk edukasi, bukan rekomendasi investasi")
    return e


def gate_pro_embed(feature: str, tier: str = "Starter") -> discord.Embed:
    """Return embed untuk fitur Pro/Starter — block total di Discord public."""
    tier_label = {
        "Starter": "Starter (Rp 49.000/bulan)",
        "Pro":     "Pro (Rp 99.000/bulan)",
        "Owner":   "Owner-only",
    }.get(tier, tier)

    e = discord.Embed(
        title=f"💎 {feature}",
        description=(
            f"Fitur ini cuma tersedia di **Telegram bot paket {tier_label}**.\n"
            f"Discord public sengaja dibatasi — channel ini buat preview dan komunitas."
        ),
        color=_PRO_COLOR,
    )
    e.add_field(
        name="🚀 Cara akses",
        value=(
            f"1. Buka [Orion Alpha di Telegram]({TELEGRAM_BOT_URL})\n"
            f"2. Jalanin `/upgrade` → pilih paket\n"
            f"3. Bayar via QRIS / transfer · aktivasi <10 menit"
        ),
        inline=False,
    )
    e.set_footer(text="⚠️ Bot ini untuk edukasi, bukan rekomendasi investasi")
    return e
