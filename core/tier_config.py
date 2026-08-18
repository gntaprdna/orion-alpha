"""core.tier_config — Single source of truth untuk SaaS tier pricing + features.

Dipakai oleh:
- telegram_bot/handlers/basic.py (_UPGRADE_HOME, _payment_caption, compare table)
- (future) docs auto-gen, share card, dashboard tier comparison

Saat add/edit fitur atau ubah harga: edit DI SINI saja, semua tempat lain
ikut update otomatis.

Schema TIERS[name]:
    label         — display name (e.g. "Starter")
    emoji         — visual marker (e.g. "⭐")
    price_idr     — int rupiah per bulan (0 untuk Free)
    price_label   — display string (e.g. "Rp 49.000/bulan")
    price_short   — inline-table display (e.g. "49rb")
    tagline       — 1-line value prop
    features      — list of feature strings (untuk /upgrade body + compare table)
"""

TIERS: dict[str, dict] = {
    "free": {
        "label":       "Free",
        "emoji":       "🆓",
        "price_idr":   0,
        "price_label": "Gratis",
        "price_short": "0",
        "tagline":     "Eksplorasi awal",
        "features": [
            "3× /signal per hari",
            "/scan per sektor",
            "/price · /ihsg · /regime",
            "/news · /edu",
            "/today (preview top 3)",
            "Closing digest 16:15 (preview)",
        ],
    },
    "starter": {
        "label":       "Starter",
        "emoji":       "⭐",
        "price_idr":   49000,
        "price_label": "Rp 49.000/bulan",
        "price_short": "49rb",
        "tagline":     "Full daily workflow",
        "features": [
            "/signal unlimited",
            "/chart · /swing",
            "/fa · /fascan · /fascreen",
            "/sizing · /kalkulator",
            "/scan semua sektor",
            "/alert · /watchlist pribadi",
            "🔔 Auto swing alert 15-menit",
            "Closing digest 16:15 (full)",
        ],
    },
    "pro": {
        "label":       "Pro",
        "emoji":       "💎",
        "price_idr":   99000,
        "price_label": "Rp 99.000/bulan",
        "price_short": "99rb",
        "tagline":     "Backtest + sosial sharing",
        "features": [
            "/backtest historis",
            "/wfbt walk-forward",
            "🎨 /share PNG signal card",
        ],
    },
}

# Order untuk display — Free dulu (cheapest), Pro terakhir.
TIER_ORDER = ("free", "starter", "pro")


def get_tier(name: str) -> dict:
    """Return tier dict by name, fallback to free kalau name tidak dikenal."""
    return TIERS.get((name or "").lower(), TIERS["free"])


def format_price_label(name: str) -> str:
    """E.g. 'Rp 49.000/bulan' atau 'Gratis'."""
    return get_tier(name)["price_label"]


def format_price_short(name: str) -> str:
    """E.g. '49rb', '99rb', '0' — untuk compare table."""
    return get_tier(name)["price_short"]


def get_features(name: str) -> list[str]:
    return get_tier(name)["features"]


def all_tiers() -> list[tuple[str, dict]]:
    """Ordered (free, starter, pro) → list of (name, tier_dict) tuples."""
    return [(k, TIERS[k]) for k in TIER_ORDER]


def price_idr(name: str) -> int:
    """Raw rupiah, untuk math (mis. estimasi MRR)."""
    return get_tier(name)["price_idr"]
