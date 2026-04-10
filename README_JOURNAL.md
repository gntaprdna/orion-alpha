# Signal Journal — SignalBot IDX

Fitur tracking outcome sinyal untuk mengukur win rate dan performance.

## Setup

### 1. Set Environment Variable

Tambahkan di `.env`:

```
JOURNAL_CHANNEL=123456789012345678
```

Ganti dengan ID channel Discord `#signal-journal` yang sudah dibuat.
Jika tidak di-set atau `0`, fitur journal tetap menyimpan ke SQLite tapi tidak posting ke Discord.

### 2. Lokasi Database

```
signals.db    # di root folder bot (sama dengan bot.py)
```

Database dibuat otomatis saat bot start (`on_ready`).

## Cara Pakai

### Commands

| Command | Deskripsi |
|---------|-----------|
| `!stats` | Win rate & performance keseluruhan |
| `!stats 7d` | Stats 7 hari terakhir |
| `!stats 30d` | Stats 30 hari terakhir |
| `!stats 90d` | Stats 90 hari terakhir |
| `!stats regime` | Breakdown per market regime |
| `!journal` | 10 sinyal terakhir |
| `!journal BBCA` | History sinyal BBCA |

### Alur Kerja

1. Setiap sinyal BUY/SELL (non-vetoed, quality_ok) otomatis dicatat ke `signals.db`
2. Jika `JOURNAL_CHANNEL` aktif, embed ringkas dikirim ke channel tersebut
3. Setiap hari jam **16:30 WIB** (Senin-Jumat), bot evaluasi semua sinyal pending:
   - Cek apakah TP1/TP2/TP3 tercapai
   - Cek apakah SL terkena
   - Expired setelah 10 hari tanpa outcome
4. Embed di Discord channel di-update dengan warna & hasil outcome

### Warna Outcome

| Outcome | Warna | Emoji |
|---------|-------|-------|
| TP3 hit | Hijau terang | 🎯 |
| TP2 hit | Hijau terang | ✅✅ |
| TP1 hit | Hijau muda | ✅ |
| SL hit | Merah | ❌ |
| Expired | Abu-abu | ⌛ |

## Backup & Reset

### Backup

```bash
cp signals.db signals_backup_$(date +%Y%m%d).db
```

### Reset

```bash
rm signals.db
# Restart bot — database baru akan dibuat otomatis
```

## Schema Tabel `signals`

| Column | Type | Deskripsi |
|--------|------|-----------|
| id | INTEGER PK | Auto increment |
| timestamp | TEXT | Waktu sinyal (ISO format WIB) |
| code | TEXT | Kode saham (e.g. BBCA.JK) |
| signal | TEXT | Label sinyal (e.g. 🟩 BUY) |
| raw_score | REAL | Skor mentah weighted |
| pct_score | REAL | Skor persentase (0-100) |
| confluence | INTEGER | Confluence score (0-12) |
| regime | TEXT | Market regime IHSG saat sinyal |
| entry_price | REAL | Harga entry |
| sl | REAL | Stop loss |
| tp1 | REAL | Target profit 1 |
| tp2 | REAL | Target profit 2 |
| tp3 | REAL | Target profit 3 |
| rr | REAL | Risk:Reward ratio |
| atr | REAL | ATR(14) |
| rsi | REAL | RSI(14) |
| adx | REAL | ADX |
| vol_ratio | REAL | Volume ratio vs 20-day avg |
| discord_message_id | TEXT | ID message Discord (untuk edit) |
| outcome | TEXT | Hasil: tp1_hit/tp2_hit/tp3_hit/sl_hit/expired |
| outcome_price | REAL | Harga saat outcome |
| outcome_date | TEXT | Tanggal outcome |
| pnl_pct | REAL | Profit/loss persentase |
| days_to_outcome | INTEGER | Jumlah hari sampai outcome |
| created_at | TEXT | Timestamp insert |

### Indexes

- `idx_code` — pada kolom `code`
- `idx_outcome` — pada kolom `outcome`
- `idx_timestamp` — pada kolom `timestamp`
