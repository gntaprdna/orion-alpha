import sys
import os
sys.path.append(os.path.dirname(os.path.abspath(__file__)))

from core.charts import generate_full_chart

def main():
    print("Testing generate_full_chart for KOTA at 2026-07-02...")
    buf, patterns, err = generate_full_chart("KOTA", period="3mo", skip_levels=False, target_date="2026-07-02")
    if err:
        print("Error:", err)
    else:
        print("Chart generated successfully, buffer size:", buf.getbuffer().nbytes)
        with open("test_chart_kota.png", "wb") as f:
            f.write(buf.getvalue())
        print("Saved to test_chart_kota.png")

if __name__ == "__main__":
    main()
