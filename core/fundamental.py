"""core.fundamental — Analisis fundamental saham IDX

Fungsi utama:
- get_fundamental(code): ambil data fundamental via yfinance .info
  (PER, PBV, ROE, DER, dividen, EPS, book value, growth, dll)
- analyze_fundamental(r): scoring 0-100 berdasarkan valuasi, profitabilitas,
  kesehatan, growth + Graham Number margin of safety

Embed formatter (fundamental_embed) tetap di bot.py karena pakai discord.Embed.
"""
import yfinance as yf

def get_fundamental(code):
    """Ambil data fundamental via yfinance .info"""
    sym = f"{code.upper()}.JK"
    try:
        info = yf.Ticker(sym).info
        if not info:
            return None

        def safe(key):
            v = info.get(key)
            if v is None or v == "N/A":
                return None
            try:
                f = float(v)
                return None if (f != f or abs(f) == float("inf")) else f
            except (TypeError, ValueError):
                return None

        price = safe("currentPrice") or safe("regularMarketPrice") or safe("previousClose")
        if price is None:
            return None

        eps  = safe("trailingEps")
        bvps = safe("bookValue")
        graham = None
        if eps and bvps and eps > 0 and bvps > 0:
            graham = (22.5 * eps * bvps) ** 0.5

        mcap = safe("marketCap")
        return {
            "code":         code.upper(),
            "name":         info.get("shortName", code.upper()),
            "sector":       info.get("sector",   "N/A"),
            "industry":     info.get("industry", "N/A"),
            "price":        price,
            "market_cap":   mcap,
            # Valuation
            "pe":           safe("trailingPE"),
            "forward_pe":   safe("forwardPE"),
            "pb":           safe("priceToBook"),
            "ps":           safe("priceToSalesTrailing12Months"),
            "ev_ebitda":    safe("enterpriseToEbitda"),
            "peg":          safe("pegRatio"),
            # Profitability
            "roe":          safe("returnOnEquity"),
            "roa":          safe("returnOnAssets"),
            "net_margin":   safe("profitMargins"),
            "gross_margin": safe("grossMargins"),
            "ebitda_margin":safe("ebitdaMargins"),
            # Financial Health
            "de_ratio":     safe("debtToEquity"),
            "current_ratio":safe("currentRatio"),
            "quick_ratio":  safe("quickRatio"),
            "total_debt":   safe("totalDebt"),
            # Growth
            "rev_growth":   safe("revenueGrowth"),
            "eps_growth":   safe("earningsGrowth"),
            # Dividend
            "div_yield":    safe("dividendYield"),
            "payout_ratio": safe("payoutRatio"),
            # Per-share
            "eps":          eps,
            "forward_eps":  safe("forwardEps"),
            "bvps":         bvps,
            # Graham
            "graham":       graham,
            # 52-week
            "high52":       safe("fiftyTwoWeekHigh"),
            "low52":        safe("fiftyTwoWeekLow"),
        }
    except Exception as e:
        print(f"[FA] {code}: {e}")
        return None

def analyze_fundamental(r):
    """
    Scoring 0-100 untuk penilaian fundamental saham.
    Kategori: Valuation (30), Profitability (25), Health (25), Growth (20).
    """
    score = 0
    details = {}

    # ── Valuation (30 pts) ────────────────────────────────────────────────
    v = 0
    pe = r.get("pe"); pb = r.get("pb"); peg = r.get("peg")
    graham = r.get("graham"); price = r.get("price")

    if pe  is not None:
        v += 10 if pe < 10 else 8 if pe < 15 else 6 if pe < 20 else 3 if pe < 25 else 0
    if pb  is not None:
        v += 10 if pb < 1 else 8 if pb < 1.5 else 5 if pb < 2.5 else 2 if pb < 4 else 0
    if peg is not None:
        v += 5 if peg < 0.5 else 4 if peg < 1 else 2 if peg < 1.5 else 0

    graham_margin = None
    if graham and price and price > 0:
        graham_margin = (graham - price) / graham * 100
        v += 5 if graham_margin > 30 else 3 if graham_margin > 0 else 1 if graham_margin > -20 else 0

    details["valuation"] = min(v, 30); score += details["valuation"]

    # ── Profitability (25 pts) ────────────────────────────────────────────
    p = 0
    roe = r.get("roe"); roa = r.get("roa"); nm = r.get("net_margin")

    if roe is not None:
        p += 10 if roe > 0.20 else 8 if roe > 0.15 else 5 if roe > 0.10 else 2 if roe > 0.05 else 0
    if roa is not None:
        p += 7  if roa > 0.10 else 5 if roa > 0.07 else 3 if roa > 0.04 else 1 if roa > 0 else 0
    if nm  is not None:
        p += 8  if nm  > 0.20 else 6 if nm  > 0.10 else 3 if nm  > 0.05 else 1 if nm  > 0 else 0

    details["profitability"] = min(p, 25); score += details["profitability"]

    # ── Financial Health (25 pts) ─────────────────────────────────────────
    h = 0
    de = r.get("de_ratio"); cr = r.get("current_ratio"); qr = r.get("quick_ratio")

    if de is not None:
        h += 10 if de < 30 else 8 if de < 60 else 5 if de < 100 else 2 if de < 150 else 0
    if cr is not None:
        h += 8  if cr > 2   else 6 if cr > 1.5  else 3 if cr > 1   else 0
    if qr is not None:
        h += 7  if qr > 1.5 else 5 if qr > 1    else 2 if qr > 0.7 else 0

    details["health"] = min(h, 25); score += details["health"]

    # ── Growth (20 pts) ───────────────────────────────────────────────────
    g = 0
    rg = r.get("rev_growth"); eg = r.get("eps_growth")

    if rg is not None:
        g += 10 if rg > 0.20 else 8 if rg > 0.10 else 5 if rg > 0.05 else 2 if rg > 0 else 0
    if eg is not None:
        g += 10 if eg > 0.20 else 8 if eg > 0.10 else 5 if eg > 0.05 else 2 if eg > 0 else 0

    details["growth"] = min(g, 20); score += details["growth"]

    # ── Verdict ───────────────────────────────────────────────────────────
    verdict = (
        "🟢 **UNDERVALUED** — Sangat menarik secara fundamental"  if score >= 70 else
        "🟩 **CUKUP MURAH** — Di bawah nilai wajar"              if score >= 55 else
        "🟡 **FAIR VALUE** — Harga wajar"                        if score >= 40 else
        "🟠 **AGAK MAHAL** — Di atas nilai wajar"                if score >= 25 else
        "🔴 **OVERVALUED** — Terlalu mahal secara fundamental"
    )

    return {"score": score, "verdict": verdict, "details": details, "graham_margin": graham_margin}
