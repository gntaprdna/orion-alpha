# 🤖 SignalBot IDX — Discord Trading Signal Bot

Bot Discord untuk signal trading saham Indonesia (BEI/IDX) berbasis analisis teknikal otomatis.

---

## ✨ Fitur

| Perintah | Fungsi |
|---|---|
| `!signal BBCA` | Analisa sinyal lengkap: RSI, MACD, BB, MA Cross, Stochastic, ADX |
| `!price TLKM` | Harga terkini + perubahan harian |
| `!scan` | Scan 20 saham watchlist sekaligus |
| `!ihsg` | Info IHSG + sentimen pasar |
| `!watchlist` | Tampilkan daftar saham yang dipantau |
| Auto-Signal | Kirim sinyal otomatis jam 09:15 & 15:45 WIB (Senin–Jumat) |

---

## 🛠 Cara Install & Jalankan

### Step 1 — Install Python 3.10+
https://python.org

### Step 2 — Install library
```bash
pip install -r requirements.txt
```

### Step 3 — Buat Discord Bot
1. Buka https://discord.com/developers/applications
2. **New Application** → beri nama → masuk menu **Bot**
3. Klik **Reset Token** → copy token
4. Aktifkan **MESSAGE CONTENT INTENT** di bagian Privileged Gateway Intents
5. Pergi ke **OAuth2 → URL Generator**:
   - Scope: `bot`
   - Permissions: `Send Messages`, `Embed Links`, `Read Message History`
6. Buka URL yang muncul → tambahkan bot ke server Discord kamu

### Step 4 — Konfigurasi .env
```bash
cp .env.example .env
# Edit .env, isi DISCORD_TOKEN dengan token botmu
```

### Step 5 — Jalankan!
```bash
python bot.py
```

---

## 📊 API Data Saham

| API | Keterangan | Biaya |
|---|---|---|
| **Yahoo Finance** (`yfinance`) | Data OHLCV harian IDX, delay ~15 menit | ✅ GRATIS |
| **IDX API (OHLC.dev / RapidAPI)** | Real-time tick data IDX via RapidAPI | 💰 Berbayar |
| **GOAPI.io Stock IDX** | API saham IDX lokal Indonesia | 💰 Mulai Rp540.000/bln |

Bot ini default menggunakan **yfinance (gratis)**. Ticker Yahoo Finance untuk IDX:
tambahkan `.JK` → `BBCA.JK`, `TLKM.JK`, dst.

---

## 🧮 Sistem Penilaian Sinyal

| Indikator | Logika |
|---|---|
| RSI < 30 | +2 poin (oversold = potensi naik) |
| RSI > 70 | -2 poin (overbought) |
| MACD histogram positif | +2 poin (momentum bullish) |
| MACD histogram negatif | -2 poin |
| Harga dekat BB lower | +2 poin |
| Harga dekat BB upper | -2 poin |
| MA20 > MA50 (golden cross) | +1 poin |
| Stochastic < 20 | +1 poin |

**Total skor → Sinyal:**
- ≥ +4 = 🟢 STRONG BUY
- ≥ +2 = 🟩 BUY
- ≤ -4 = 🔴 STRONG SELL
- ≤ -2 = 🟥 SELL
- Sisanya = 🟡 HOLD

---

## ⚙️ Kustomisasi

Edit `WATCHLIST` di `bot.py` untuk tambah/hapus saham:
```python
WATCHLIST = ["BBCA", "BBRI", "TLKM", "SAHAM_LAINNYA", ...]
```

Edit jadwal auto-signal:
```python
is_open  = (h == 9 and 15 <= m < 20)   # 09:15 WIB
is_close = (h == 15 and 45 <= m < 50)  # 15:45 WIB
```

---

## ⚠️ Disclaimer

Bot ini dibuat untuk **tujuan edukatif**. Sinyal yang dihasilkan **BUKAN rekomendasi investasi resmi**.
Investasi saham mengandung risiko kehilangan modal. Selalu lakukan riset mandiri (DYOR).
