#!/usr/bin/env python3
"""
Generate user-friendly PDF: "How Does Orion Find Signals?"
Plain English explanation for end users.

Usage:  python docs/generate_how_orion_finds_setup_pdf.py
Output: docs/how_orion_finds_setup.pdf
"""
from datetime import datetime
from fpdf import FPDF


class HowOrionPDF(FPDF):
    def __init__(self):
        super().__init__()
        self.set_auto_page_break(auto=True, margin=20)

    def header(self):
        if self.page_no() > 1:
            self.set_font("Helvetica", "I", 8)
            self.set_text_color(120, 120, 120)
            self.cell(0, 8, "Orion Alpha - How Does It Find Signals?",
                      align="L")
            self.cell(0, 8, f"Page {self.page_no()}", align="R",
                      new_x="LMARGIN", new_y="NEXT")
            self.set_draw_color(200, 200, 200)
            self.line(10, 14, 200, 14)
            self.ln(4)

    def footer(self):
        self.set_y(-15)
        self.set_font("Helvetica", "I", 7)
        self.set_text_color(150, 150, 150)
        self.cell(0, 10,
                  "Educational purpose only - not investment advice. DYOR.",
                  align="C")

    def section_title(self, num, title):
        self.ln(4)
        self.set_font("Helvetica", "B", 15)
        self.set_text_color(25, 80, 140)
        self.cell(0, 10, f"Chapter {num}. {title}",
                  new_x="LMARGIN", new_y="NEXT")
        self.set_draw_color(25, 80, 140)
        self.line(10, self.get_y(), 200, self.get_y())
        self.ln(3)

    def sub_title(self, title):
        self.set_font("Helvetica", "B", 11.5)
        self.set_text_color(50, 50, 50)
        self.cell(0, 7, title, new_x="LMARGIN", new_y="NEXT")
        self.ln(1)

    def body(self, text):
        self.set_font("Helvetica", "", 10)
        self.set_text_color(60, 60, 60)
        self.multi_cell(0, 5.5, text)
        self.ln(2)

    def bullet(self, text, indent=0):
        self.set_font("Helvetica", "", 10)
        self.set_text_color(60, 60, 60)
        x = 14 + indent
        self.set_x(x)
        self.cell(4, 5.5, "-")
        self.multi_cell(186 - indent, 5.5, text)
        self.ln(0.5)

    def table_row(self, cols, widths, bold=False, fill=False, size=9):
        style = "B" if bold else ""
        if fill:
            self.set_fill_color(230, 238, 248)
        self.set_font("Helvetica", style, size)
        self.set_text_color(40, 40, 40)
        h = 7
        for col, w in zip(cols, widths):
            self.cell(w, h, str(col), border=1, fill=fill)
        self.ln()

    def info_box(self, title, text, color="blue"):
        if color == "yellow":
            fill_rgb = (255, 248, 225)
            border_rgb = (220, 180, 50)
            title_rgb = (130, 90, 0)
            body_rgb = (100, 70, 0)
        elif color == "green":
            fill_rgb = (232, 245, 232)
            border_rgb = (76, 175, 80)
            title_rgb = (40, 110, 50)
            body_rgb = (60, 90, 60)
        else:  # blue
            fill_rgb = (230, 240, 250)
            border_rgb = (60, 130, 200)
            title_rgb = (25, 80, 140)
            body_rgb = (50, 80, 110)
        self.set_fill_color(*fill_rgb)
        self.set_draw_color(*border_rgb)
        self.set_font("Helvetica", "", 9.5)
        text_lines = self.multi_cell(184, 5.3, text,
                                     dry_run=True, output="LINES")
        block_h = 7 + 5.3 * len(text_lines) + 4
        y = self.get_y()
        if y + block_h > 270:
            self.add_page()
            y = self.get_y()
        self.rect(10, y, 190, block_h, style="DF")
        self.set_xy(13, y + 2)
        self.set_font("Helvetica", "B", 10)
        self.set_text_color(*title_rgb)
        self.cell(0, 5, title, new_x="LMARGIN", new_y="NEXT")
        self.set_x(13)
        self.set_font("Helvetica", "", 9.5)
        self.set_text_color(*body_rgb)
        self.multi_cell(184, 5.3, text)
        self.set_y(y + block_h + 3)


def build_pdf():
    pdf = HowOrionPDF()

    # ── COVER ────────────────────────────────────────────────────────────────
    pdf.add_page()
    pdf.ln(38)
    pdf.set_font("Helvetica", "B", 30)
    pdf.set_text_color(25, 80, 140)
    pdf.cell(0, 14, "Orion Alpha", align="C",
             new_x="LMARGIN", new_y="NEXT")
    pdf.set_font("Helvetica", "B", 16)
    pdf.set_text_color(80, 80, 80)
    pdf.cell(0, 10, "How Does Orion Find Signals?",
             align="C", new_x="LMARGIN", new_y="NEXT")
    pdf.set_font("Helvetica", "I", 12)
    pdf.set_text_color(120, 120, 120)
    pdf.cell(0, 8, "A simple explanation for every user",
             align="C", new_x="LMARGIN", new_y="NEXT")
    pdf.ln(4)
    pdf.set_draw_color(25, 80, 140)
    pdf.line(70, pdf.get_y(), 140, pdf.get_y())
    pdf.ln(12)
    pdf.set_font("Helvetica", "", 11)
    pdf.set_text_color(90, 90, 90)
    lines = [
        "Market weather (Market Regime)",
        "Two signal engines: /signal & /swing",
        "Indicator weights that adapt to conditions",
        "Stock personality (Trendy vs Choppy)",
    ]
    for line in lines:
        pdf.cell(0, 7, line, align="C",
                 new_x="LMARGIN", new_y="NEXT")
    pdf.ln(35)
    pdf.set_font("Helvetica", "I", 9)
    pdf.set_text_color(150, 150, 150)
    pdf.cell(0, 6,
             f"Generated {datetime.now().strftime('%d %B %Y')}  |  "
             "Educational only  |  Not investment advice",
             align="C", new_x="LMARGIN", new_y="NEXT")

    # ══════════════════════════════════════════════════════════════════════════
    # CHAPTER 1 - BIG PICTURE
    # ══════════════════════════════════════════════════════════════════════════
    pdf.add_page()
    pdf.section_title("1", "The Big Picture - 4 Steps")

    pdf.body(
        "Every time Orion looks for a buy signal on a stock, it "
        "doesn't just check one indicator and call it a day. It "
        "goes through 4 steps in order:"
    )

    steps = [
        ("Step 1",
         "Check the market 'weather' on IHSG. Is it sunny "
         "(BULL), cloudy (SIDEWAYS), or pouring rain (BEAR)?"),
        ("Step 2",
         "Pick the right 'signal engine'. Orion has two: "
         "Confluence (used by /signal) and Setup Detector "
         "(used by /swing)."),
        ("Step 3",
         "Adjust indicator weights based on the weather. In "
         "sunny markets, trend indicators get more trust. In "
         "sideways markets, oversold indicators get more trust."),
        ("Step 4",
         "Check the stock's own personality. Trendy stocks get "
         "all setups. Choppy stocks only get the safer ones."),
    ]
    for label, desc in steps:
        pdf.set_font("Helvetica", "B", 10.5)
        pdf.set_text_color(25, 80, 140)
        pdf.cell(20, 6, label, new_x="END", new_y="LAST")
        pdf.set_font("Helvetica", "", 10)
        pdf.set_text_color(60, 60, 60)
        pdf.multi_cell(0, 5.5, desc)
        pdf.ln(1)

    pdf.ln(3)
    pdf.info_box(
        "Think of it like a doctor examining a patient:",
        "Check the season first (flu season or summer?), pick "
        "the right diagnostic tool (stethoscope or thermometer?), "
        "then interpret the result based on the patient's specific "
        "condition. Orion works exactly like that - it never "
        "trusts a single indicator blindly.",
        color="blue",
    )

    # ══════════════════════════════════════════════════════════════════════════
    # CHAPTER 2 - MARKET REGIME
    # ══════════════════════════════════════════════════════════════════════════
    pdf.add_page()
    pdf.section_title("2", "Check the Market Weather First")

    pdf.body(
        "Before looking at any individual stock, Orion looks at "
        "IHSG. The question is simple: is the market trending up, "
        "going sideways, or trending down? The answer is called "
        "the 'regime'."
    )

    pdf.body(
        "Orion uses 3 simple measurements on IHSG:"
    )
    pdf.bullet(
        "EMA200 and EMA50 - the 200-day and 50-day moving average. "
        "If IHSG is above both, that's an uptrend."
    )
    pdf.bullet(
        "ADX - measures trend strength. Above 20 = market is "
        "trending. Below 20 = sideways / flat."
    )
    pdf.bullet(
        "+DI vs -DI - direction of trend. +DI higher = bullish, "
        "-DI higher = bearish."
    )

    pdf.ln(2)
    pdf.sub_title("Four Types of Market Weather")

    w_reg = [50, 100, 40]
    pdf.table_row(["Regime", "IHSG Condition", "Weather"],
                  w_reg, bold=True, fill=True)
    pdf.table_row(
        ["BULL", "Above EMA200 & EMA50, ADX>20, +DI>-DI",
         "Sunny"],
        w_reg)
    pdf.table_row(
        ["BEAR", "Below EMA200 & EMA50, ADX>20, -DI>+DI",
         "Heavy rain"],
        w_reg)
    pdf.table_row(
        ["KOREKSI", "Still above EMA200 but dropped to EMA50",
         "Light clouds"],
        w_reg)
    pdf.table_row(
        ["SIDEWAYS", "ADX < 20 (no clear direction)",
         "Overcast"],
        w_reg)

    pdf.ln(3)
    pdf.body(
        "This result is cached for 30 minutes so Orion isn't "
        "constantly re-querying Yahoo Finance. Every stock you "
        "check within that window uses the same weather reading."
    )

    pdf.ln(2)
    pdf.sub_title("Why Does This Matter?")
    pdf.body(
        "The same indicator value can mean different things "
        "depending on the weather. RSI 35, for example - in a "
        "BULL market that's a golden opportunity (a discount "
        "during an uptrend), but in a BEAR market it's a trap "
        "(a falling knife). That's why Orion has to know the "
        "weather before it reads any indicator."
    )

    pdf.ln(2)
    pdf.info_box(
        "Bonus: EIDO as the 'Foreign Compass'",
        "EIDO is an Indonesia ETF that trades on the New York "
        "exchange. Since NY closes around 04:00 Jakarta time, "
        "EIDO's overnight movement gives a sneak peek at where "
        "IHSG might open. If EIDO dropped -2% overnight, Orion "
        "shows a 'gap-down warning'. This is supplementary info "
        "only - it doesn't override the main regime label.",
        color="green",
    )

    # ══════════════════════════════════════════════════════════════════════════
    # CHAPTER 3 - TWO ENGINES
    # ══════════════════════════════════════════════════════════════════════════
    pdf.add_page()
    pdf.section_title("3", "Two Ways to Find Signals")

    pdf.body(
        "Orion has two signal engines that work very differently. "
        "From the outside they look similar, but the philosophy "
        "behind each is completely different."
    )

    # ── Engine A ─────────────────────────────────────────────────────────────
    pdf.sub_title("Engine A: Confluence Score - used by /signal")

    pdf.body(
        "Philosophy: 'many witnesses agreeing'. Orion checks 13 "
        "indicators at once, each scored +1 (bullish), 0 "
        "(neutral), or -1 (bearish). When many agree on bullish, "
        "the signal is strong."
    )

    pdf.body("The 13 indicators it checks:")
    pdf.bullet("RSI - is the stock oversold or overbought?")
    pdf.bullet("MACD - is momentum rising or falling?")
    pdf.bullet("Bollinger Bands - is price near the upper or lower band?")
    pdf.bullet("EMA stack (20/50/100/200) - is price above all moving averages?")
    pdf.bullet("Volume + OBV - is money flowing in or out?")
    pdf.bullet("MFI & CMF - money flow direction")
    pdf.bullet("Supertrend - trend-follower signal")
    pdf.bullet("PSAR - parabolic stop and reverse")
    pdf.bullet("Stochastic & StochRSI - overbought/oversold oscillators")
    pdf.bullet("ADX - the stock's own trend strength")
    pdf.bullet("Ichimoku Cloud - price position vs the kumo cloud")

    pdf.ln(1)
    pdf.body(
        "Each indicator is multiplied by its weight, then summed. "
        "The result is a 'total score' between -1 and +1. From "
        "that score:"
    )

    w_lbl = [50, 50, 90]
    pdf.table_row(["Total Score", "Signal Label", "Meaning"],
                  w_lbl, bold=True, fill=True)
    pdf.table_row([">= +0.35", "STRONG BUY",
                   "Many indicators aligned bullish"], w_lbl)
    pdf.table_row(["+0.15 to +0.35", "BUY",
                   "Majority bullish"], w_lbl)
    pdf.table_row(["-0.15 to +0.15", "NEUTRAL",
                   "No clear direction"], w_lbl)
    pdf.table_row(["-0.15 to -0.35", "SELL",
                   "Majority bearish"], w_lbl)
    pdf.table_row(["<= -0.35", "STRONG SELL",
                   "Many indicators aligned bearish"], w_lbl)

    pdf.ln(3)

    # ── Engine B ─────────────────────────────────────────────────────────────
    pdf.sub_title("Engine B: Setup Detector - used by /swing")

    pdf.body(
        "Different philosophy: 'find specific patterns with a "
        "track record'. Instead of summing indicators, it hunts "
        "for concrete patterns like a pullback to EMA20, a "
        "breakout from resistance, or a cup-and-handle."
    )

    pdf.body(
        "Orion runs 17 bullish setup detectors. Each detector "
        "has a 7-11 item checklist. Quality = (items passed / "
        "total items) x 100. The detector with the highest "
        "quality wins."
    )

    pdf.ln(1)
    pdf.body("Some examples of what gets detected:")

    w_set = [60, 130]
    pdf.table_row(["Setup Name", "Pattern Detected"],
                  w_set, bold=True, fill=True)
    pdf.table_row(
        ["Pullback-Uptrend", "Uptrending stock pulling back to EMA20"],
        w_set)
    pdf.table_row(
        ["Donchian-Break",
         "Break of 20-day high with volume (Turtle System)"],
        w_set)
    pdf.table_row(
        ["VCP (Minervini)", "Three tightening contractions, then breakout"],
        w_set)
    pdf.table_row(
        ["EMA200-Bounce", "Price corrects to EMA200 and bounces"],
        w_set)
    pdf.table_row(
        ["Weakness-Recovery",
         "Stock corrected >5%, then fresh Golden Cross"],
        w_set)
    pdf.table_row(
        ["52W-High-Break", "Break above 1-year high with volume"],
        w_set)
    pdf.table_row(
        ["Cup & Handle", "Classic cup-and-handle continuation"],
        w_set)
    pdf.table_row(
        ["BB-Squeeze-Break", "Long Bollinger squeeze, then expansion"],
        w_set)

    pdf.ln(2)
    pdf.body(
        "There are 17 setups in total. If the highest quality is "
        ">= 60, you get a BUY label. >= 80 gets upgraded to "
        "STRONG BUY."
    )

    # ══════════════════════════════════════════════════════════════════════════
    # CHAPTER 4 - ADAPTIVE WEIGHTS
    # ══════════════════════════════════════════════════════════════════════════
    pdf.add_page()
    pdf.section_title("4", "Indicator Weights Adapt to the Weather")

    pdf.body(
        "This is what makes Orion 'smart'. Each indicator's "
        "weight isn't fixed - it changes based on the market "
        "regime."
    )

    pdf.info_box(
        "The analogy:",
        "Think of a soccer team with 13 players. Against a weak "
        "opponent (BULL), the coach feeds the ball more to the "
        "strikers (trend indicators like EMA & Supertrend). "
        "Against a strong opponent (BEAR), the ball still goes "
        "to strikers but more cautiously. In a tight midfield "
        "battle (SIDEWAYS), the coach gives more touches to the "
        "opportunistic midfielders (oversold indicators like "
        "RSI & Bollinger).",
        color="yellow",
    )

    pdf.sub_title("Weight Table per Regime")

    w_aw = [42, 28, 28, 28, 28, 28]
    pdf.table_row(
        ["Indicator", "Default", "BULL", "SIDEWAYS", "BEAR", "Type"],
        w_aw, bold=True, fill=True, size=8)
    rows = [
        ("EMA Stack",  "0.16", "0.20", "0.08", "0.20", "Trend follower"),
        ("Supertrend", "0.09", "0.11", "0.05", "0.12", "Trend follower"),
        ("MACD",       "0.12", "0.14", "0.10", "0.14", "Momentum"),
        ("PSAR",       "0.04", "0.05", "0.03", "0.06", "Trend follower"),
        ("RSI",        "0.12", "0.08", "0.16", "0.08", "Mean reversion"),
        ("Bollinger",  "0.08", "0.06", "0.12", "0.05", "Mean reversion"),
        ("Stochastic", "0.04", "0.03", "0.08", "0.03", "Mean reversion"),
        ("StochRSI",   "0.03", "0.03", "0.05", "0.02", "Mean reversion"),
        ("Volume",     "0.12", "0.10", "0.10", "0.09", "Confirmation"),
    ]
    for r in rows:
        pdf.table_row(r, w_aw, size=8)

    pdf.ln(3)
    pdf.body("The pattern in the table above:")
    pdf.bullet(
        "BULL: trend weights (EMA, Supertrend, MACD) go UP. "
        "Oversold weights (RSI, BB, Stoch) go DOWN. "
        "Logic: in a rising market, don't fight to buy what's "
        "oversold - just ride the trend."
    )
    pdf.bullet(
        "SIDEWAYS: trend weights go DOWN, oversold weights go UP. "
        "Logic: in a flat market, you make money buying low and "
        "selling high (mean reversion)."
    )
    pdf.bullet(
        "BEAR: trend weights go UP again but tilted bearish. "
        "Oversold weights are slashed. "
        "Logic: in a downtrend, don't try to catch a falling knife."
    )

    pdf.ln(2)
    pdf.sub_title("RSI: Example of a 'Smart' Indicator")
    pdf.body(
        "It's not just the weight that changes - the way the "
        "indicator is read can change too. Look at the RSI "
        "scoring rules:"
    )

    w_rsi = [42, 50, 50, 50]
    pdf.table_row(
        ["RSI Value", "In BULL", "In SIDEWAYS", "In BEAR"],
        w_rsi, bold=True, fill=True, size=8.5)
    rsi_rows = [
        ("RSI < 30", "+1.0 (oversold = buy)", "+1.0 (clear buy)",
         "0 (don't be tempted)"),
        ("RSI 30-50", "+0.5 (safe buy zone)", "+0.5 (ok)",
         "-0.5 (still falling)"),
        ("RSI 50-60", "0 (neutral)", "0 (neutral)",
         "-1.0 (false rebound)"),
        ("RSI > 70", "-0.3 (getting pricey)", "-1.0 (danger)",
         "-1.0 (clear top)"),
    ]
    for r in rsi_rows:
        pdf.table_row(r, w_rsi, size=8.5)

    pdf.ln(2)
    pdf.body(
        "Look closely: the same RSI value (say 35) can score "
        "+1.0 in BULL but only +0.3 in BEAR. Same indicator, "
        "different context, different conclusion."
    )

    # ══════════════════════════════════════════════════════════════════════════
    # CHAPTER 5 - TRENDINESS
    # ══════════════════════════════════════════════════════════════════════════
    pdf.add_page()
    pdf.section_title("5", "Stock Personality: Trendy vs Choppy")

    pdf.body(
        "After checking the market weather, Orion also checks "
        "the personality of the specific stock. Because not "
        "every stock moves the same way."
    )

    pdf.body(
        "Some stocks, when they go up, they really go up and "
        "stay up (trendy). Others zig-zag aimlessly without "
        "clear direction (choppy). Trend-following only works "
        "well on the trendy ones."
    )

    pdf.sub_title("How Trendiness Is Measured")
    pdf.body(
        "Orion calculates a 'Trendiness Score' (0-100) from the "
        "stock's last 6 months of data. Two ingredients:"
    )
    pdf.bullet(
        "Movement efficiency (60% weight): how straight the "
        "stock moves from point A to B. Straight = trendy. "
        "Zig-zag = choppy."
    )
    pdf.bullet(
        "Average trend episode length (40%): how many days the "
        "stock typically stays in one direction before flipping. "
        "Longer = trendier."
    )

    pdf.ln(2)
    w_tr = [38, 38, 114]
    pdf.table_row(["Trendiness Score", "Label", "Effect in Orion"],
                  w_tr, bold=True, fill=True)
    pdf.table_row(
        [">= 70", "TRENDY",
         "+5 quality bonus. All setups allowed."],
        w_tr)
    pdf.table_row(
        ["35-69", "MIXED", "No special adjustment."], w_tr)
    pdf.table_row(
        ["< 30", "CHOPPY",
         "-10 penalty. Many setups skipped entirely."], w_tr)

    pdf.ln(3)
    pdf.sub_title("Choppy Stocks: Setups That Get Skipped")
    pdf.body(
        "For CHOPPY stocks, Orion automatically blocks the "
        "following setups because they're prone to false signals:"
    )
    pdf.bullet("Donchian-Break, Breakout-Volume")
    pdf.bullet("Golden-Cross, Flag-Continuation, Ichimoku-Break")
    pdf.bullet("52W-High-Break, BB-Squeeze-Break, Inside-Bar-Break")
    pdf.bullet("Supertrend-Flip, VCP, Flat-Base")

    pdf.body(
        "What's still allowed: Pullback-Uptrend and Weakness-"
        "Recovery. These two work even on less trendy stocks "
        "because they're 'buy the support' setups, not "
        "'chase the breakout' setups."
    )

    pdf.ln(2)
    pdf.sub_title("Holding Period Override")
    pdf.body(
        "On top of that, the holding period (how many days to "
        "hold) gets adjusted to the stock's character. If a "
        "stock's average trend episode runs 20 days, Orion "
        "overrides the target hold to 8-24 days (= 0.4x to "
        "1.2x its historical average). The default is 5-15 "
        "days, but stocks with long trends (e.g. BBCA, BMRI) "
        "get longer targets."
    )

    pdf.ln(2)
    pdf.sub_title("Counter-Trend Mode")
    pdf.body(
        "If a stock is in a DOWNTREND but a bullish setup still "
        "appears, Orion lowers the quality threshold from 60 to "
        "50. The signal still fires but gets tagged "
        "'counter_trend' so the user knows it's against the tide "
        "- potential reversal play, but higher risk."
    )

    # ══════════════════════════════════════════════════════════════════════════
    # CHAPTER 6 - SUMMARY
    # ══════════════════════════════════════════════════════════════════════════
    pdf.add_page()
    pdf.section_title("6", "Summary: The Full Flow")

    pdf.body(
        "When you type /signal BBCA or /swing BBCA, here's what "
        "happens behind the scenes:"
    )

    flow = [
        ("1.",
         "Check the market weather on IHSG (regime) - cached "
         "for 30 minutes."),
        ("2.",
         "Compute the stock's trendiness score (is BBCA trendy "
         "or choppy?)."),
        ("3.",
         "Pull the indicator weights for the current weather "
         "(BULL = trend weights up, etc.)."),
        ("4.",
         "For /signal: compute 13 indicators x weights = "
         "Confluence Score. Decide the label STRONG BUY / BUY / "
         "NEUTRAL / SELL / STRONG SELL."),
        ("5.",
         "For /swing: run all 17 setup detectors. Skip the ones "
         "that don't fit if the stock is CHOPPY. Pick the highest "
         "quality. >= 60 = BUY, >= 80 = STRONG BUY."),
        ("6.",
         "Calculate SL & TP from support/resistance + ATR + "
         "setup-specific rules."),
        ("7.",
         "Deliver the result to you via Telegram or Discord."),
    ]
    for num, desc in flow:
        pdf.set_font("Helvetica", "B", 10.5)
        pdf.set_text_color(25, 80, 140)
        pdf.cell(8, 6, num, new_x="END", new_y="LAST")
        pdf.set_font("Helvetica", "", 10)
        pdf.set_text_color(60, 60, 60)
        pdf.multi_cell(0, 5.5, desc)
        pdf.ln(0.5)

    pdf.ln(3)
    pdf.sub_title("Why Is This Better Than Just 'Buy When RSI < 30'?")
    pdf.bullet(
        "Not trapped by a single indicator. Many witnesses have "
        "to agree first (Confluence) or a specific pattern has "
        "to pass a checklist (Setup)."
    )
    pdf.bullet(
        "Context-aware. The same indicator is read differently "
        "in BULL, SIDEWAYS, or BEAR. No rigid one-size-fits-all "
        "rules."
    )
    pdf.bullet(
        "Stock-aware. Trend-following setups don't get forced "
        "onto stocks that zig-zag."
    )
    pdf.bullet(
        "Always provides SL & TP. Every signal comes with a "
        "stop-loss and take-profit attached, so you know exactly "
        "where to exit."
    )

    pdf.ln(2)
    pdf.info_box(
        "Disclaimer",
        "Orion Alpha is an analysis tool, not a crystal ball. "
        "Yahoo Finance data is delayed ~15 minutes. Every signal "
        "still needs your own confirmation (news, fundamentals, "
        "your financial situation, your risk tolerance). Past "
        "performance does not guarantee future results. Stock "
        "trading involves risk - Do Your Own Research.",
        color="yellow",
    )

    pdf.ln(3)
    pdf.set_font("Helvetica", "I", 9.5)
    pdf.set_text_color(120, 120, 120)
    pdf.cell(0, 6,
             "Questions? Complaints? Feedback? Reach us at "
             "discord.gg/rSAPFDgewe or t.me/orion_idx_bot",
             align="C", new_x="LMARGIN", new_y="NEXT")

    output = "docs/how_orion_finds_setup.pdf"
    pdf.output(output)
    print(f"PDF generated: {output}")
    print(f"Total pages: {pdf.page_no()}")


if __name__ == "__main__":
    build_pdf()
