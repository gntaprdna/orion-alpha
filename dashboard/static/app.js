/* SignalBot IDX Dashboard — app.js */

// ── State ─────────────────────────────────────────────────────────────────────
let allData       = [];
let currentSektor = 'all';
let sortKey       = 'pct_score';
let sortDir       = -1;
let refreshTimer  = 300; // detik
let refreshInterval;

// ── Clock ─────────────────────────────────────────────────────────────────────
function updateClock() {
  const wib = new Date(new Date().toLocaleString('en-US', { timeZone: 'Asia/Jakarta' }));
  const pad = n => String(n).padStart(2, '0');
  document.getElementById('clock').textContent =
    `${pad(wib.getHours())}:${pad(wib.getMinutes())}:${pad(wib.getSeconds())} WIB`;
}

// ── Market Hours ──────────────────────────────────────────────────────────────
function updateMarketStatus() {
  const wib  = new Date(new Date().toLocaleString('en-US', { timeZone: 'Asia/Jakarta' }));
  const day  = wib.getDay(); // 0=Sun, 6=Sat
  const hour = wib.getHours();
  const min  = wib.getMinutes();
  const time = hour * 60 + min;
  const el   = document.getElementById('market-status');
  if (!el) return;

  const isWeekday = day >= 1 && day <= 5;
  const isOpen    = isWeekday && time >= 9 * 60 && time < 16 * 60;

  el.className = 'market-status ' + (isOpen ? 'open' : 'closed');
  el.innerHTML = `<span class="dot-pulse"></span>${isOpen ? 'BURSA BUKA' : 'BURSA TUTUP'}`;
}

// ── Refresh Countdown ─────────────────────────────────────────────────────────
function startRefreshCountdown() {
  clearInterval(refreshInterval);
  refreshTimer = 300;
  refreshInterval = setInterval(() => {
    refreshTimer--;
    const el = document.getElementById('refresh-countdown');
    if (el) {
      const m = Math.floor(refreshTimer / 60);
      const s = String(refreshTimer % 60).padStart(2, '0');
      el.textContent = `refresh ${m}:${s}`;
    }
    if (refreshTimer <= 0) {
      loadAll();
      refreshTimer = 300;
    }
  }, 1000);
}

// ── Helpers ───────────────────────────────────────────────────────────────────
function fmtNum(n, decimals = 0) {
  if (n == null || isNaN(n)) return '—';
  return n.toLocaleString('id-ID', { minimumFractionDigits: decimals, maximumFractionDigits: decimals });
}
function pctClass(v) { return v > 0 ? 'up' : v < 0 ? 'down' : 'flat'; }
function pctSign(v)  { return v > 0 ? '+' : ''; }

function scoreColor(s) {
  if (s >= 65) return '#22c55e';
  if (s >= 55) return '#4ade80';
  if (s >= 45) return '#f59e0b';
  return '#ef4444';
}
function confColor(c) {
  if (c >= 8) return '#22c55e';
  if (c >= 5) return '#f59e0b';
  return '#ef4444';
}

function setStatus(msg, showSpinner = false) {
  document.getElementById('status-bar').innerHTML =
    (showSpinner ? '<span class="spinner"></span>' : '') + msg;
}
function setProgress(pct) {
  document.getElementById('progress-fill').style.width = pct + '%';
}

// ── Skeleton Loading ──────────────────────────────────────────────────────────
function showSkeleton(rows = 10) {
  const skRow = () => `
    <tr class="skeleton-row">
      <td><div class="skel w-sm"></div></td>
      <td><div class="skel w-md"></div></td>
      <td><div class="skel w-sm"></div></td>
      <td><div class="skel w-lg"></div></td>
      <td><div class="skel w-xl"></div></td>
      <td><div class="skel w-md"></div></td>
      <td><div class="skel w-sm"></div></td>
      <td><div class="skel w-sm"></div></td>
      <td><div class="skel w-sm"></div></td>
      <td><div class="skel w-md"></div></td>
      <td><div class="skel w-sm"></div></td>
      <td><div class="skel w-sm"></div></td>
    </tr>`;
  document.getElementById('signal-tbody').innerHTML = Array(rows).fill(skRow()).join('');
}

// ── Summary Bar ───────────────────────────────────────────────────────────────
function updateSummary(data) {
  const counts = { 'STRONG BUY': 0, 'BUY': 0, 'NETRAL': 0, 'SELL': 0, 'STRONG SELL': 0 };
  data.forEach(r => {
    const s = r.signal?.toUpperCase();
    if (counts[s] !== undefined) counts[s]++;
  });

  document.getElementById('sum-sb').textContent  = counts['STRONG BUY'];
  document.getElementById('sum-b').textContent   = counts['BUY'];
  document.getElementById('sum-n').textContent   = counts['NETRAL'];
  document.getElementById('sum-s').textContent   = counts['SELL'];
  document.getElementById('sum-ss').textContent  = counts['STRONG SELL'];
}

// ── Macro ─────────────────────────────────────────────────────────────────────
async function loadMacro() {
  try {
    const d = await fetch('/api/macro').then(r => r.json());

    const setCard = (valueId, chgId, cardId, data, prefix = '', dec = 0) => {
      if (!data) return;
      document.getElementById(valueId).textContent = prefix + fmtNum(data.price, dec);
      document.getElementById(valueId).className   = 'mc-value ' + pctClass(data.pct);

      const sign = data.pct >= 0 ? '+' : '';
      const arrow = data.pct > 0 ? '▲' : data.pct < 0 ? '▼' : '—';
      document.getElementById(chgId).innerHTML =
        `<span>${arrow}</span> ${sign}${fmtNum(data.pct, 2)}%`;
      document.getElementById(chgId).className = 'mc-change ' + pctClass(data.pct);

      const card = document.getElementById(cardId);
      if (card) card.className = 'macro-card ' + (data.pct > 0 ? 'positive' : data.pct < 0 ? 'negative' : 'neutral');
    };

    setCard('m-ihsg', 'm-ihsg-chg', 'card-ihsg', d.IHSG, '', 0);
    setCard('m-usd',  'm-usd-chg',  'card-usd',  d.USDIDR, '', 0);
    setCard('m-gold', 'm-gold-chg', 'card-gold', d.GOLD, '$', 2);
    setCard('m-oil',  'm-oil-chg',  'card-oil',  d.OIL, '$', 2);
  } catch(e) { console.error('macro:', e); }
}

// ── Regime ────────────────────────────────────────────────────────────────────
async function loadRegime() {
  try {
    const d = await fetch('/api/regime').then(r => r.json());
    if (!d.regime) return;

    const badge = document.getElementById('regime-badge');
    const detail = document.getElementById('regime-detail');
    const adxEl  = document.getElementById('regime-adx');
    const ema50El = document.getElementById('regime-ema50');
    const ema200El= document.getElementById('regime-ema200');

    // strip emoji dari regime string
    const label = d.regime.replace(/[^\x00-\x7F]/g, '').trim();
    badge.textContent = label;
    badge.className   = 'regime-badge ' + (d.regime_class || 'sideways');
    detail.textContent = `IHSG ${fmtNum(d.ihsg, 0)}`;
    if (adxEl)   adxEl.textContent   = d.adx   ? fmtNum(d.adx, 1)   : '—';
    if (ema50El)  ema50El.textContent  = d.ema50  ? fmtNum(d.ema50, 0)  : '—';
    if (ema200El) ema200El.textContent = d.ema200 ? fmtNum(d.ema200, 0) : '—';
  } catch(e) { console.error('regime:', e); }
}

// ── Signal Scan ───────────────────────────────────────────────────────────────
async function loadSignals(sektor = 'all') {
  setStatus('Mengambil data...', true);
  setProgress(5);
  showSkeleton(12);

  try {
    const url = sektor === 'all' ? '/api/scan' : `/api/scan?sektor=${encodeURIComponent(sektor)}`;
    const data = await fetch(url).then(r => r.json());
    setProgress(90);

    allData  = data;
    sortKey  = 'pct_score';
    sortDir  = -1;
    renderTable();
    updateSummary(data);
    setProgress(100);

    const now = new Date().toLocaleTimeString('id-ID', { hour: '2-digit', minute: '2-digit' });
    setStatus(`${data.length} saham · diperbarui ${now}`);
    setTimeout(() => setProgress(0), 600);
    startRefreshCountdown();
  } catch(e) {
    setStatus('Gagal memuat data. Coba refresh.');
    setProgress(0);
    document.getElementById('signal-tbody').innerHTML =
      `<tr><td colspan="12" style="text-align:center;padding:40px;color:var(--muted)">
        Gagal memuat data. Periksa server.
      </td></tr>`;
  }
}

// ── Render Table ──────────────────────────────────────────────────────────────
function renderTable() {
  const search = document.getElementById('search-input').value.toLowerCase().trim();
  let rows = [...allData];

  if (search) rows = rows.filter(r => r.code.toLowerCase().includes(search));

  rows.sort((a, b) => {
    let va = a[sortKey], vb = b[sortKey];
    if (typeof va === 'string') { va = va.toLowerCase(); vb = vb.toLowerCase(); }
    if (va == null) va = sortDir === -1 ? -Infinity : Infinity;
    if (vb == null) vb = sortDir === -1 ? -Infinity : Infinity;
    return sortDir * (va > vb ? -1 : va < vb ? 1 : 0);
  });

  // Sort indicators
  const HEADERS = ['code','price','pct','signal','pct_score','confluence','rsi','adx','vol_ratio','','macd_hist',''];
  document.querySelectorAll('th').forEach((th, i) => {
    th.classList.remove('sort-asc', 'sort-desc');
    if (HEADERS[i] === sortKey)
      th.classList.add(sortDir === -1 ? 'sort-desc' : 'sort-asc');
  });

  if (rows.length === 0) {
    document.getElementById('signal-tbody').innerHTML =
      `<tr><td colspan="12" style="text-align:center;padding:32px;color:var(--muted)">Tidak ada saham ditemukan.</td></tr>`;
    return;
  }

  document.getElementById('signal-tbody').innerHTML = rows.map(r => {
    const fillPct   = r.pct_score ?? 50;
    const confVal   = r.confluence ?? 0;
    const confFill  = Math.round((confVal / 12) * 100);

    const volCls = r.vol_ratio >= 2 ? 'up' : r.vol_ratio <= 0.5 ? 'down' : 'flat';
    const adxCls = r.adx >= 25 ? 'up' : 'flat';
    const rsiCls = r.rsi >= 70 ? 'rsi-ob' : r.rsi <= 30 ? 'rsi-os' : 'rsi-mid';
    const rsiTip = r.rsi >= 70 ? ' OB' : r.rsi <= 30 ? ' OS' : '';

    const ema50cls  = r.above_ema50  ? 'green' : 'red';
    const ema200cls = r.above_ema200 ? 'green' : 'red';
    const stCls     = r.supertrend === 'BULL' ? 'bull' : 'bear';
    const macdCls   = r.macd_hist > 0 ? 'up' : r.macd_hist < 0 ? 'down' : 'flat';

    const rowClass = {
      'STRONG BUY':  'row-strong-buy',
      'BUY':         'row-buy',
      'STRONG SELL': 'row-strong-sell',
      'SELL':        'row-sell',
    }[r.signal?.toUpperCase()] || '';

    return `<tr class="${rowClass}">
      <td><span class="code-cell">${r.code}</span></td>
      <td><span class="num">${fmtNum(r.price, 0)}</span></td>
      <td class="${pctClass(r.pct)}"><span class="num">${pctSign(r.pct)}${fmtNum(r.pct, 2)}%</span></td>
      <td><span class="sig ${r.signal_class}">${r.signal}</span></td>
      <td>
        <div class="score-wrap">
          <div class="score-bar"><div class="score-fill" style="width:${fillPct}%;background:${scoreColor(fillPct)}"></div></div>
          <span class="score-num">${fillPct}</span>
        </div>
      </td>
      <td>
        <div class="score-wrap">
          <div class="score-bar"><div class="score-fill" style="width:${confFill}%;background:${confColor(confVal)}"></div></div>
          <span class="score-num">${confVal}/12</span>
        </div>
      </td>
      <td><span class="rsi-val ${rsiCls} num">${r.rsi}${rsiTip}</span></td>
      <td class="${adxCls}"><span class="num">${fmtNum(r.adx, 1)}</span></td>
      <td class="${volCls}"><span class="num">${fmtNum(r.vol_ratio, 2)}x</span></td>
      <td>
        <div class="ema-cell">
          <span class="ema-item"><span class="dot ${ema50cls}"></span>50</span>
          <span class="ema-item"><span class="dot ${ema200cls}"></span>200</span>
          <span class="st-badge ${stCls}">${r.supertrend}</span>
        </div>
      </td>
      <td class="${macdCls}"><span class="num">${r.macd_hist > 0 ? '+' : ''}${fmtNum(r.macd_hist, 2)}</span></td>
      <td style="color:var(--dim);font-size:11px;font-family:var(--mono)">${r.updated}</td>
    </tr>`;
  }).join('');
}

// ── Sort & Filter ─────────────────────────────────────────────────────────────
function sortTable(key) {
  sortDir = sortKey === key ? sortDir * -1 : -1;
  sortKey = key;
  renderTable();
}

function filterTable() { renderTable(); }

function setSektor(btn, sektor) {
  document.querySelectorAll('.filter-btn').forEach(b => b.classList.remove('active'));
  btn.classList.add('active');
  currentSektor = sektor;
  loadSignals(sektor);
}

// ── Refresh Button ────────────────────────────────────────────────────────────
function manualRefresh() {
  const btn = document.querySelector('.refresh-btn');
  if (btn) btn.classList.add('spinning');
  loadAll().finally(() => {
    if (btn) btn.classList.remove('spinning');
  });
}

// ── Load All ──────────────────────────────────────────────────────────────────
async function loadAll() {
  await Promise.all([loadMacro(), loadRegime()]);
  await loadSignals(currentSektor);
}

// ── Init ──────────────────────────────────────────────────────────────────────
setInterval(updateClock, 1000);
setInterval(updateMarketStatus, 30000);
updateClock();
updateMarketStatus();
loadAll();
