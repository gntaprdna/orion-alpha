/* ══════════════════════════════════════════════════════════════════════════════
   Orion Dashboard — Refactored UI/UX
   ══════════════════════════════════════════════════════════════════════════════ */

// ── Theme ─────────────────────────────────────────────────────────────────────
function toggleTheme() {
  const html = document.documentElement;
  const next = (html.getAttribute('data-theme') || 'dark') === 'dark' ? 'light' : 'dark';
  html.setAttribute('data-theme', next);
  localStorage.setItem('orion-theme', next);
}

// ── State ────────────────────────────────────────────────────────────────────
let allData       = [];
let currentSektor = 'all';
let currentView   = 'table';
let sortKey       = 'pct_score';
let sortDir       = -1;
let refreshTimer  = 300;
let refreshInterval;
let panelCode     = '';
let chartInstance  = null;

// ── Helpers ──────────────────────────────────────────────────────────────────
const $ = id => document.getElementById(id);
const fmtNum = (n, d=0) => (n == null || isNaN(n)) ? '--' : n.toLocaleString('id-ID', {minimumFractionDigits:d, maximumFractionDigits:d});
const fmtPct = n => n == null ? '--' : `${(n*100).toFixed(1)}%`;
const pctClass = v => v > 0 ? 'up' : v < 0 ? 'down' : 'flat';
const pctSign = v => v > 0 ? '+' : '';
const scoreColor = s => s >= 65 ? '#22c55e' : s >= 55 ? '#4ade80' : s >= 45 ? '#f59e0b' : '#ef4444';
const confColor = c => c >= 8 ? '#22c55e' : c >= 5 ? '#f59e0b' : '#ef4444';

function setStatus(msg, spin=false) {
  $('status-bar').innerHTML = (spin ? '<span class="spinner"></span>' : '') + msg;
}
function setProgress(p) { $('progress-fill').style.width = p + '%'; }

// ── Clock ────────────────────────────────────────────────────────────────────
function updateClock() {
  const wib = new Date(new Date().toLocaleString('en-US', { timeZone: 'Asia/Jakarta' }));
  const pad = n => String(n).padStart(2, '0');
  $('clock').textContent = `${pad(wib.getHours())}:${pad(wib.getMinutes())}:${pad(wib.getSeconds())} WIB`;
}

// ── Market Status ────────────────────────────────────────────────────────────
function updateMarketStatus() {
  const wib = new Date(new Date().toLocaleString('en-US', { timeZone: 'Asia/Jakarta' }));
  const day = wib.getDay(), time = wib.getHours() * 60 + wib.getMinutes();
  const el = $('market-status');
  if (!el) return;
  const isOpen = day >= 1 && day <= 5 && time >= 540 && time < 960;
  el.className = 'market-status ' + (isOpen ? 'open' : 'closed');
  el.innerHTML = `<span class="status-dot"></span>${isOpen ? 'BURSA BUKA' : 'BURSA TUTUP'}`;
}

// ── Refresh Countdown ────────────────────────────────────────────────────────
function startRefreshCountdown() {
  clearInterval(refreshInterval);
  refreshTimer = 300;
  refreshInterval = setInterval(() => {
    refreshTimer--;
    const el = $('refresh-countdown');
    if (el) el.textContent = `${Math.floor(refreshTimer/60)}:${String(refreshTimer%60).padStart(2,'0')}`;
    if (refreshTimer <= 0) { loadAll(); refreshTimer = 300; }
  }, 1000);
}

// ══════════════════════════════════════════════════════════════════════════════
// SECTION NAVIGATION
// ══════════════════════════════════════════════════════════════════════════════
function goSection(name, btn) {
  document.querySelectorAll('.nav-tab').forEach(b => b.classList.remove('active'));
  if (btn) btn.classList.add('active');
  document.querySelectorAll('.section').forEach(s => s.classList.remove('active'));
  const sec = $('sec-' + name);
  if (sec) sec.classList.add('active');
  window.scrollTo({ top: 0, behavior: 'smooth' });
}

// ══════════════════════════════════════════════════════════════════════════════
// MACRO
// ══════════════════════════════════════════════════════════════════════════════
async function loadMacro() {
  try {
    const d = await fetch('/api/macro').then(r => r.json());
    const set = (vi, ci, cid, bid, data, pfx='', dec=0) => {
      if (!data) return;
      const valEl = $(vi), chgEl = $(ci), card = $(cid), badge = $(bid);
      valEl.textContent = pfx + fmtNum(data.price, dec);
      valEl.className = 'mc-value';

      const arrow = data.pct > 0 ? '\u25B2' : data.pct < 0 ? '\u25BC' : '';
      chgEl.innerHTML = `${arrow} ${pctSign(data.pct)}${fmtNum(data.pct,2)}%`;
      chgEl.className = 'mc-change ' + pctClass(data.pct);

      if (card) card.className = 'macro-card ' + (data.pct > 0 ? 'positive' : data.pct < 0 ? 'negative' : '');

      if (badge) {
        badge.textContent = `${pctSign(data.pct)}${fmtNum(data.pct,2)}%`;
        badge.className = 'mc-badge ' + pctClass(data.pct);
      }
    };
    set('m-ihsg','m-ihsg-chg','card-ihsg','m-ihsg-badge', d.IHSG,'',0);
    set('m-usd','m-usd-chg','card-usd','m-usd-badge', d.USDIDR,'',0);
    set('m-gold','m-gold-chg','card-gold','m-gold-badge', d.GOLD,'$',2);
    set('m-oil','m-oil-chg','card-oil','m-oil-badge', d.OIL,'$',2);
  } catch(e) { console.error('macro:', e); }
}

// ══════════════════════════════════════════════════════════════════════════════
// REGIME
// ══════════════════════════════════════════════════════════════════════════════
async function loadRegime() {
  try {
    const d = await fetch('/api/regime').then(r => r.json());
    if (!d.regime) return;
    const badge = $('regime-badge');
    badge.textContent = d.regime.replace(/[^\x00-\x7F]/g,'').trim();
    badge.className = 'regime-badge ' + (d.regime_class || 'sideways');
    $('regime-detail').textContent = `IHSG ${fmtNum(d.ihsg,0)}`;
    const a = $('regime-adx'), e5 = $('regime-ema50'), e2 = $('regime-ema200');
    if (a) a.textContent = d.adx ? fmtNum(d.adx,1) : '--';
    if (e5) e5.textContent = d.ema50 ? fmtNum(d.ema50,0) : '--';
    if (e2) e2.textContent = d.ema200 ? fmtNum(d.ema200,0) : '--';
  } catch(e) { console.error('regime:', e); }
}

// ══════════════════════════════════════════════════════════════════════════════
// NEWS
// ══════════════════════════════════════════════════════════════════════════════
async function loadNews(source='all', btn=null) {
  if (btn) {
    document.querySelectorAll('.news-tab').forEach(b => b.classList.remove('active'));
    btn.classList.add('active');
  }
  try {
    const data = await fetch(`/api/news?source=${source}`).then(r => r.json());
    const list = $('news-list');
    if (!data || data.length === 0) {
      list.innerHTML = '<div style="text-align:center;padding:40px;color:var(--dim)">Tidak ada berita tersedia.</div>';
      return;
    }
    list.innerHTML = data.slice(0, 12).map(n => {
      const srcCls = n.source === 'global' ? 'global' : 'id';
      const srcLabel = n.source === 'global' ? 'Global' : 'ID';
      return `<div class="news-item">
        <a href="${n.link}" target="_blank" rel="noopener">${n.title}</a>
        <div class="news-pub">
          <span class="news-source-badge ${srcCls}">${srcLabel}</span>
          ${n.publisher || ''}
        </div>
      </div>`;
    }).join('');
  } catch(e) { console.error('news:', e); }
}

// ══════════════════════════════════════════════════════════════════════════════
// SIGNAL SCAN
// ══════════════════════════════════════════════════════════════════════════════
function showSkeleton(n=10) {
  const row = `<tr class="skeleton-row">${Array(12).fill('<td><div class="skel w-md"></div></td>').join('')}</tr>`;
  $('signal-tbody').innerHTML = Array(n).fill(row).join('');
}

async function loadSignals(sektor='all') {
  setStatus('Mengambil data...', true);
  setProgress(5);
  showSkeleton(12);
  try {
    const url = sektor === 'all' ? '/api/scan' : `/api/scan?sektor=${encodeURIComponent(sektor)}`;
    const data = await fetch(url).then(r => r.json());
    setProgress(90);
    allData = data;
    sortKey = 'pct_score';
    sortDir = -1;
    renderTable();
    renderCards();
    updateSummary(data);
    updateMovers(data);
    setProgress(100);
    setStatus(`${data.length} saham \u00b7 ${new Date().toLocaleTimeString('id-ID',{hour:'2-digit',minute:'2-digit'})}`);
    setTimeout(() => setProgress(0), 600);
    startRefreshCountdown();
  } catch(e) {
    setStatus('Gagal memuat data.');
    setProgress(0);
    $('signal-tbody').innerHTML = `<tr><td colspan="12" style="text-align:center;padding:40px;color:var(--dim)">Gagal memuat data. Coba refresh.</td></tr>`;
  }
}

// ── Summary ──────────────────────────────────────────────────────────────────
function updateSummary(data) {
  const c = {'STRONG BUY':0,'BUY':0,'NETRAL':0,'SELL':0,'STRONG SELL':0};
  data.forEach(r => { const s = (r.signal||'').toUpperCase(); if (c[s] !== undefined) c[s]++; });
  $('sum-sb').textContent = c['STRONG BUY'];
  $('sum-b').textContent  = c['BUY'];
  $('sum-n').textContent  = c['NETRAL'];
  $('sum-s').textContent  = c['SELL'];
  $('sum-ss').textContent = c['STRONG SELL'];
}

// ── Top Movers ───────────────────────────────────────────────────────────────
function updateMovers(data) {
  const valid = data.filter(r => r.pct != null && r.price);

  // Top Gainers
  const gainers = [...valid].sort((a,b) => b.pct - a.pct).slice(0, 5);
  $('top-gainers').innerHTML = gainers.map(r =>
    `<div class="mover-item" onclick="openPanel('${r.code}')">
      <span class="mover-code">${r.code}</span>
      <span class="mover-price">${fmtNum(r.price,0)}</span>
      <span class="mover-pct up">${pctSign(r.pct)}${fmtNum(r.pct,2)}%</span>
    </div>`
  ).join('') || '<div style="color:var(--dim);font-size:12px;padding:8px">Tidak ada data</div>';

  // Top Losers
  const losers = [...valid].sort((a,b) => a.pct - b.pct).slice(0, 5);
  $('top-losers').innerHTML = losers.map(r =>
    `<div class="mover-item" onclick="openPanel('${r.code}')">
      <span class="mover-code">${r.code}</span>
      <span class="mover-price">${fmtNum(r.price,0)}</span>
      <span class="mover-pct down">${pctSign(r.pct)}${fmtNum(r.pct,2)}%</span>
    </div>`
  ).join('') || '<div style="color:var(--dim);font-size:12px;padding:8px">Tidak ada data</div>';

  // Top Volume
  const topVol = [...valid].filter(r => r.vol_ratio).sort((a,b) => b.vol_ratio - a.vol_ratio).slice(0, 5);
  $('top-volume').innerHTML = topVol.map(r =>
    `<div class="mover-item" onclick="openPanel('${r.code}')">
      <span class="mover-code">${r.code}</span>
      <span class="mover-price">${fmtNum(r.price,0)}</span>
      <span class="mover-vol">${fmtNum(r.vol_ratio,2)}x</span>
    </div>`
  ).join('') || '<div style="color:var(--dim);font-size:12px;padding:8px">Tidak ada data</div>';
}

// ══════════════════════════════════════════════════════════════════════════════
// TABLE RENDER
// ══════════════════════════════════════════════════════════════════════════════
function getFilteredSorted() {
  const search = $('search-input').value.toLowerCase().trim();
  let rows = [...allData];
  if (search) rows = rows.filter(r => r.code.toLowerCase().includes(search));
  rows.sort((a,b) => {
    let va = a[sortKey], vb = b[sortKey];
    if (typeof va === 'string') { va = va.toLowerCase(); vb = (vb||'').toLowerCase(); }
    if (va == null) va = sortDir === -1 ? -Infinity : Infinity;
    if (vb == null) vb = sortDir === -1 ? -Infinity : Infinity;
    return sortDir * (va > vb ? -1 : va < vb ? 1 : 0);
  });
  return rows;
}

function renderTable() {
  const rows = getFilteredSorted();
  const H = ['code','price','pct','signal','pct_score','confluence','rsi','adx','vol_ratio','','macd_hist',''];
  document.querySelectorAll('#table-view th').forEach((th, i) => {
    th.classList.remove('sort-asc','sort-desc');
    if (H[i] === sortKey) th.classList.add(sortDir === -1 ? 'sort-desc' : 'sort-asc');
  });

  if (!rows.length) {
    $('signal-tbody').innerHTML = `<tr><td colspan="12" style="text-align:center;padding:32px;color:var(--dim)">Tidak ada data.</td></tr>`;
    return;
  }

  $('signal-tbody').innerHTML = rows.map(r => {
    const fp = r.pct_score ?? 50, cv = r.confluence ?? 0, cf = Math.round(cv/12*100);
    const rc = {
      'STRONG BUY':'row-strong-buy','BUY':'row-buy',
      'STRONG SELL':'row-strong-sell','SELL':'row-sell'
    }[(r.signal||'').toUpperCase()] || '';

    return `<tr class="${rc}" onclick="openPanel('${r.code}')">
      <td><span class="code-cell">${r.code}</span></td>
      <td><span class="num">${fmtNum(r.price,0)}</span></td>
      <td class="${pctClass(r.pct)}"><span class="num">${pctSign(r.pct)}${fmtNum(r.pct,2)}%</span></td>
      <td><span class="sig ${r.signal_class}">${r.signal}</span></td>
      <td><div class="score-wrap"><div class="score-bar"><div class="score-fill" style="width:${fp}%;background:${scoreColor(fp)}"></div></div><span class="score-num">${fp}</span></div></td>
      <td><div class="score-wrap"><div class="score-bar"><div class="score-fill" style="width:${cf}%;background:${confColor(cv)}"></div></div><span class="score-num">${cv}/12</span></div></td>
      <td><span class="rsi-val ${r.rsi>=70?'rsi-ob':r.rsi<=30?'rsi-os':'rsi-mid'} num">${fmtNum(r.rsi,1)}${r.rsi>=70?' OB':r.rsi<=30?' OS':''}</span></td>
      <td class="${r.adx>=25?'up':'flat'}"><span class="num">${fmtNum(r.adx,1)}</span></td>
      <td class="${r.vol_ratio>=2?'up':r.vol_ratio<=0.5?'down':'flat'}"><span class="num">${fmtNum(r.vol_ratio,2)}x</span></td>
      <td><div class="ema-cell"><span class="ema-item"><span class="dot ${r.above_ema50?'green':'red'}"></span>50</span><span class="ema-item"><span class="dot ${r.above_ema200?'green':'red'}"></span>200</span><span class="st-badge ${r.supertrend==='BULL'?'bull':'bear'}">${r.supertrend}</span></div></td>
      <td class="${r.macd_hist>0?'up':r.macd_hist<0?'down':'flat'}"><span class="num">${r.macd_hist>0?'+':''}${fmtNum(r.macd_hist,2)}</span></td>
      <td style="color:var(--dim);font-size:11px;font-family:var(--mono)">${r.updated}</td>
    </tr>`;
  }).join('');
}

// ══════════════════════════════════════════════════════════════════════════════
// CARD VIEW RENDER
// ══════════════════════════════════════════════════════════════════════════════
function renderCards() {
  const rows = getFilteredSorted();
  const grid = $('card-view');

  if (!rows.length) {
    grid.innerHTML = '<div style="text-align:center;padding:40px;color:var(--dim);grid-column:1/-1">Tidak ada data.</div>';
    return;
  }

  grid.innerHTML = rows.map(r => {
    const fp = r.pct_score ?? 50;
    const cardCls = {
      'STRONG BUY':'card-strong-buy','BUY':'card-buy',
      'STRONG SELL':'card-strong-sell','SELL':'card-sell'
    }[(r.signal||'').toUpperCase()] || '';

    return `<div class="signal-card ${cardCls}" onclick="openPanel('${r.code}')">
      <div class="sc-header">
        <span class="sc-code">${r.code}</span>
        <span class="sig ${r.signal_class}">${r.signal}</span>
      </div>
      <div class="sc-body">
        <div>
          <div class="sc-item-label">Harga</div>
          <div class="sc-item-value">${fmtNum(r.price,0)}</div>
        </div>
        <div>
          <div class="sc-item-label">% Change</div>
          <div class="sc-item-value ${pctClass(r.pct)}">${pctSign(r.pct)}${fmtNum(r.pct,2)}%</div>
        </div>
        <div>
          <div class="sc-item-label">RSI</div>
          <div class="sc-item-value ${r.rsi>=70?'down':r.rsi<=30?'up':'flat'}">${fmtNum(r.rsi,1)}</div>
        </div>
        <div>
          <div class="sc-item-label">Confluence</div>
          <div class="sc-item-value">${r.confluence??0}/12</div>
        </div>
      </div>
      <div class="sc-score-row">
        <div class="sc-score-bar"><div class="sc-score-fill" style="width:${fp}%;background:${scoreColor(fp)}"></div></div>
        <span class="sc-score-num">Score ${fp}</span>
      </div>
    </div>`;
  }).join('');
}

// ── Sort, Filter, View Toggle ────────────────────────────────────────────────
function sortTable(key) {
  sortDir = sortKey === key ? sortDir * -1 : -1;
  sortKey = key;
  renderTable();
  renderCards();
}
function filterTable() { renderTable(); renderCards(); }

async function lookupCustomCode() {
  const input = $('custom-code-input');
  const code = (input.value || '').trim().toUpperCase().replace(/[^A-Z0-9]/g, '');
  if (!code) { input.focus(); return; }
  input.blur();
  await openPanel(code);
  input.value = '';
}

function setSektor(btn, sektor) {
  document.querySelectorAll('.filter-btn').forEach(b => b.classList.remove('active'));
  btn.classList.add('active');
  currentSektor = sektor;
  loadSignals(sektor);
}

function setView(view, btn) {
  document.querySelectorAll('.view-btn').forEach(b => b.classList.remove('active'));
  if (btn) btn.classList.add('active');
  currentView = view;
  $('table-view').style.display = view === 'table' ? '' : 'none';
  $('card-view').style.display  = view === 'card'  ? '' : 'none';
}

// ══════════════════════════════════════════════════════════════════════════════
// SLIDE PANEL — Detail per saham
// ══════════════════════════════════════════════════════════════════════════════
async function openPanel(code) {
  panelCode = code;
  const overlay = $('panel-overlay');
  overlay.classList.add('open');
  document.body.style.overflow = 'hidden';
  $('mod-code').textContent = code;
  $('mod-signal').innerHTML = '<span class="spinner"></span>';

  // Reset tabs
  panelTab('ta', document.querySelector('.ptab'));
  // Clear FA
  $('mod-fa-content').innerHTML = 'Klik tab Fundamental untuk memuat...';

  try {
    const d = await fetch(`/api/detail/${code}`).then(r => r.json());
    if (d.error) { $('mod-signal').textContent = 'Error'; return; }
    renderPanelTA(d);
  } catch(e) { console.error(e); }
}

function closePanel(e) {
  if (e && e.target !== $('panel-overlay')) return;
  $('panel-overlay').classList.remove('open');
  document.body.style.overflow = '';
  if (chartInstance) { chartInstance.remove(); chartInstance = null; }
}

function panelTab(tab, btn) {
  document.querySelectorAll('.ptab').forEach(b => b.classList.remove('active'));
  if (btn) btn.classList.add('active');
  document.querySelectorAll('.panel-content').forEach(p => p.classList.remove('active'));
  $('tab-' + tab).classList.add('active');
  if (tab === 'chart') loadChart(panelCode, '3mo');
  if (tab === 'fa') loadFA(panelCode);
}

function renderPanelTA(d) {
  // Signal badge
  const sigCls = d.signal.includes('STRONG BUY') ? 'strong-buy' :
    d.signal.includes('BUY') ? 'buy' :
    d.signal.includes('STRONG SELL') ? 'strong-sell' :
    d.signal.includes('SELL') ? 'sell' : 'hold';
  const sigClean = d.signal.replace(/[^\x00-\x7F]/g,'').trim();
  $('mod-signal').innerHTML =
    `<span class="sig ${sigCls}">${sigClean}</span>
     <span style="color:var(--muted);font-size:12px;font-family:var(--mono)">Score ${d.score}/100 \u00b7 Conf ${d.confluence}/12</span>`;

  // Price info
  const pc = pctClass(d.price_chg_pct);
  $('mod-price-info').innerHTML =
    `<div style="font-size:22px;font-weight:800;font-family:var(--mono)">Rp ${fmtNum(d.price,0)}</div>
     <div class="${pc}" style="font-size:13px;margin-top:4px">${pctSign(d.price_chg_pct)}${fmtNum(d.price_chg_pct,2)}% (${pctSign(d.price_chg)}Rp ${fmtNum(d.price_chg,0)})</div>`;

  // SL/TP — Entry zone dari swing_setup kalau ada, fallback ke harga saat ini
  const sw0 = d.swing_setup;
  const entryLo = sw0 && sw0.entry_zone_lo > 0 ? sw0.entry_zone_lo : d.price;
  const entryHi = sw0 && sw0.entry_zone_hi > 0 ? sw0.entry_zone_hi : entryLo;
  const entryLabel = sw0 ? sw0.name : 'Harga saat ini';
  const entryStr = entryLo === entryHi
    ? `Rp ${fmtNum(entryLo,0)}`
    : `Rp ${fmtNum(entryLo,0)} \u2013 ${fmtNum(entryHi,0)}`;
  $('mod-sltp').innerHTML =
    `<div class="ind-item"><span class="ind-label">Entry Zone</span><span class="ind-val">${entryStr}</span></div>
     <div class="ind-item"><span class="ind-label">Setup</span><span class="ind-val" style="font-size:11px">${entryLabel}</span></div>
     <div class="ind-item"><span class="ind-label">Stop Loss</span><span class="ind-val down">Rp ${fmtNum(d.sl,0)} <span style="font-size:10px;color:var(--muted)">(${d.sl_method||''})</span></span></div>
     <div class="ind-item"><span class="ind-label">TP1</span><span class="ind-val up">Rp ${fmtNum(d.tp1,0)}</span></div>
     <div class="ind-item"><span class="ind-label">TP2</span><span class="ind-val up">Rp ${fmtNum(d.tp2,0)}</span></div>
     <div class="ind-item"><span class="ind-label">R:R</span><span class="ind-val">1:${fmtNum(d.rr,2)}</span></div>`;

  // Risk
  const riskCol = d.risk_score <= 25 ? 'up' : d.risk_score <= 50 ? 'flat' : 'down';
  $('mod-risk').innerHTML =
    `<div style="font-size:16px;font-weight:700" class="${riskCol}">${d.risk_level||'--'} (${d.risk_score}/100)</div>
     <div style="margin-top:6px;font-size:11px;color:var(--muted);line-height:1.6">${(d.risk_factors||[]).join('<br>')}</div>`;

  // Flow
  $('mod-flow').innerHTML =
    `<div class="ind-item"><span class="ind-label">Foreign Flow</span><span class="ind-val">${d.foreign_flow_label||'--'}</span></div>
     <div class="ind-item"><span class="ind-label">Likuiditas</span><span class="ind-val">${d.liquidity_grade||'--'}</span></div>
     <div class="ind-item"><span class="ind-label">Vol Regime</span><span class="ind-val">${d.vol_regime||'--'}</span></div>`;

  // Indicators
  const inds = [
    ['RSI(14)', fmtNum(d.rsi,1), d.rsi<30?'up':d.rsi>70?'down':'flat'],
    ['MACD Hist', (d.macd_hist>0?'+':'')+fmtNum(d.macd_hist,4), d.macd_hist>0?'up':'down'],
    ['ADX', fmtNum(d.adx,1), d.adx>25?'up':'flat'],
    ['EMA20', fmtNum(d.ema20,0), d.price>d.ema20?'up':'down'],
    ['EMA50', fmtNum(d.ema50,0), d.price>d.ema50?'up':'down'],
    ['EMA200', fmtNum(d.ema200,0), d.price>d.ema200?'up':'down'],
    ['BB Upper', fmtNum(d.bb_upper,0), 'flat'],
    ['BB Lower', fmtNum(d.bb_lower,0), 'flat'],
    ['Supertrend', d.st_bull?'BULL \u25B2':'BEAR \u25BC', d.st_bull?'up':'down'],
    ['PSAR', fmtNum(d.psar,0), d.psar_bull?'up':'down'],
    ['MFI', fmtNum(d.mfi,1), d.mfi<20?'up':d.mfi>80?'down':'flat'],
    ['CMF', fmtNum(d.cmf,3), d.cmf>0?'up':'down'],
    ['ATR', fmtNum(d.atr,0), 'flat'],
    ['Vol Ratio', fmtNum(d.vol_ratio,2)+'x', d.vol_ratio>=1.5?'up':'flat'],
    ['S/R', `R:${(d.resist||[]).map(v=>fmtNum(v,0)).join('  ')} | S:${(d.support||[]).map(v=>fmtNum(v,0)).join('  ')}`, 'flat'],
  ];
  $('mod-indicators').innerHTML = inds.map(([l,v,c]) =>
    `<div class="ind-item"><span class="ind-label">${l}</span><span class="ind-val ${c}">${v}</span></div>`
  ).join('');

  // Confluence
  const cb = d.confluence_breakdown || [];
  $('mod-confluence').innerHTML = cb.map(c =>
    `<div class="${c.passed?'chk-pass':'chk-fail'}">${c.passed?'\u2705':'\u274C'} ${c.label}</div>`
  ).join('');

  // Swing Setup
  const sw = d.swing_setup;
  const swSec = $('mod-swing-section');
  if (sw) {
    swSec.style.display = 'block';
    $('mod-swing').innerHTML =
      `<div style="font-size:14px;font-weight:700;color:var(--cyan);margin-bottom:6px">${sw.name} (Q=${sw.quality})</div>
       <div style="font-size:11px;margin-bottom:6px;">Entry zone: Rp ${fmtNum(sw.entry_zone_lo,0)} \u2013 ${fmtNum(sw.entry_zone_hi,0)}</div>
       ${(sw.checklist||[]).map(c => `<div class="${c.passed?'chk-pass':'chk-fail'}">${c.passed?'\u2705':'\u274C'} ${c.label}</div>`).join('')}`;
  } else { swSec.style.display = 'none'; }

  // Warnings
  const warns = d.warnings || [];
  const wSec = $('mod-warnings-section');
  if (warns.length) {
    wSec.style.display = 'block';
    $('mod-warnings').innerHTML = warns.map(w =>
      `<div style="color:var(--yellow);font-size:12px;margin-bottom:3px;">\u26A0 ${w}</div>`
    ).join('');
  } else { wSec.style.display = 'none'; }
}

// ══════════════════════════════════════════════════════════════════════════════
// CHART (matplotlib full chart — PNG from server)
// ══════════════════════════════════════════════════════════════════════════════
async function loadChart(code, period='6mo', btn=null) {
  if (btn) {
    document.querySelectorAll('.chart-period').forEach(b => b.classList.remove('active'));
    btn.classList.add('active');
  }
  const container = $('chart-container');
  container.innerHTML = '<div style="display:flex;align-items:center;justify-content:center;height:300px;color:var(--dim)"><span class="spinner"></span>&nbsp; Generating chart...</div>';

  try {
    const url = `/api/chart-image/${code}?period=${period}&_t=${Date.now()}`;
    const resp = await fetch(url);
    if (!resp.ok) {
      container.innerHTML = '<div style="text-align:center;padding:40px;color:var(--dim)">Chart data tidak tersedia.</div>';
      return;
    }
    const blob = await resp.blob();
    const imgUrl = URL.createObjectURL(blob);
    container.innerHTML = `<img src="${imgUrl}" style="width:100%;border-radius:8px;display:block;" alt="Chart ${code}" onload="URL.revokeObjectURL(this.src.split('?')[0])" />`;
  } catch(e) {
    console.error('chart:', e);
    container.innerHTML = '<div style="text-align:center;padding:40px;color:var(--dim)">Error loading chart.</div>';
  }
}

// ══════════════════════════════════════════════════════════════════════════════
// FUNDAMENTAL
// ══════════════════════════════════════════════════════════════════════════════
async function loadFA(code) {
  const el = $('mod-fa-content');
  el.innerHTML = '<span class="spinner"></span> Memuat data fundamental...';
  try {
    const d = await fetch(`/api/fundamental/${code}`).then(r => r.json());
    if (d.error) { el.innerHTML = `<span style="color:var(--dim)">${d.error}</span>`; return; }

    const scCol = d.fa_score >= 70 ? 'up' : d.fa_score >= 50 ? 'flat' : 'down';
    const gCol = d.graham && d.price < d.graham ? 'up' : 'down';
    const gLabel = d.graham ? `Rp ${fmtNum(d.graham,0)} (${d.price < d.graham ? 'UNDERVALUE' : 'OVERVALUE'})` : '--';

    el.innerHTML = `
      <div style="font-size:20px;font-weight:800;margin-bottom:14px;" class="${scCol}">FA Score: ${d.fa_score}/100</div>
      <div class="fa-grid">
        <div class="fa-card">
          <div class="fa-title">Valuasi</div>
          ${faRow('P/E Ratio', d.pe ? fmtNum(d.pe,1) : '--')}
          ${faRow('P/B Ratio', d.pb ? fmtNum(d.pb,2) : '--')}
          ${faRow('PEG Ratio', d.peg ? fmtNum(d.peg,2) : '--')}
          ${faRow('EV/EBITDA', d.ev_ebitda ? fmtNum(d.ev_ebitda,1) : '--')}
          ${faRow('Graham Number', gLabel, gCol)}
        </div>
        <div class="fa-card">
          <div class="fa-title">Profitabilitas</div>
          ${faRow('ROE', fmtPct(d.roe))}
          ${faRow('ROA', fmtPct(d.roa))}
          ${faRow('Net Margin', fmtPct(d.net_margin))}
          ${faRow('Gross Margin', fmtPct(d.gross_margin))}
        </div>
        <div class="fa-card">
          <div class="fa-title">Kesehatan</div>
          ${faRow('D/E Ratio', d.de_ratio ? fmtNum(d.de_ratio,1) : '--')}
          ${faRow('Current Ratio', d.current_ratio ? fmtNum(d.current_ratio,2) : '--')}
          ${faRow('Quick Ratio', d.quick_ratio ? fmtNum(d.quick_ratio,2) : '--')}
        </div>
        <div class="fa-card">
          <div class="fa-title">Growth & Dividen</div>
          ${faRow('Rev Growth', fmtPct(d.rev_growth))}
          ${faRow('EPS Growth', fmtPct(d.eps_growth))}
          ${faRow('Div Yield', fmtPct(d.div_yield))}
          ${faRow('Payout Ratio', fmtPct(d.payout_ratio))}
          ${faRow('52W Range', d.low52 && d.high52 ? `${fmtNum(d.low52,0)} \u2013 ${fmtNum(d.high52,0)}` : '--')}
        </div>
      </div>`;
  } catch(e) { el.innerHTML = 'Error memuat data fundamental.'; console.error(e); }
}
function faRow(label, val, cls='') {
  return `<div class="fa-row"><span class="fa-label">${label}</span><span class="fa-val ${cls}">${val}</span></div>`;
}


// ══════════════════════════════════════════════════════════════════════════════
// REFRESH & INIT
// ══════════════════════════════════════════════════════════════════════════════
function manualRefresh() {
  const btn = document.querySelector('.refresh-btn');
  if (btn) btn.classList.add('spinning');
  loadAll().finally(() => { if (btn) btn.classList.remove('spinning'); });
}

async function loadAll() {
  await Promise.all([loadMacro(), loadRegime(), loadNews()]);
  await loadSignals(currentSektor);
}

// Keyboard shortcut: Escape closes panel
document.addEventListener('keydown', e => {
  if (e.key === 'Escape') closePanel();
});

// ══════════════════════════════════════════════════════════════════════════════
// BACKTEST
// ══════════════════════════════════════════════════════════════════════════════
let btPeriod = '2y';
let btEquityChart = null;
let btTradeChart  = null;

const SETUP_COLORS = {
  'Donchian-Break':    '#ff9800',
  'Weakness-Recovery': '#e91e63',
  'Pullback-Uptrend':  '#4caf50',
  'Breakout-Volume':   '#3b82f6',
  'Golden-Cross':      '#a855f7',
  'Ichimoku-Break':    '#06b6d4',
  'Cup-Handle':        '#ff5722',
  'Flag-Continuation': '#8bc34a',
};

function setBtPeriod(p, btn) {
  btPeriod = p;
  document.querySelectorAll('.bt-period').forEach(b => b.classList.remove('active'));
  if (btn) btn.classList.add('active');
}

async function runBacktest() {
  const code = $('bt-code').value.trim().toUpperCase();
  if (!code) return;

  const btn = $('bt-run-btn');
  btn.disabled = true;
  btn.innerHTML = '<span class="spinner"></span> Running...';

  $('bt-results').style.display = 'none';
  $('bt-error').style.display = 'none';
  $('bt-loading').style.display = 'flex';
  $('bt-loading-text').textContent = `Menjalankan backtest ${code} (${btPeriod})... ~15-30 detik`;

  try {
    const resp = await fetch(`/api/backtest/${code}?period=${btPeriod}`);
    const data = await resp.json();

    if (!resp.ok || data.error) {
      $('bt-error').textContent = data.error || 'Backtest gagal.';
      $('bt-error').style.display = 'block';
      $('bt-loading').style.display = 'none';
      btn.disabled = false;
      btn.innerHTML = '<svg viewBox="0 0 24 24" width="16" height="16" fill="none" stroke="currentColor" stroke-width="2.5"><polygon points="5 3 19 12 5 21 5 3"></polygon></svg> Run Backtest';
      return;
    }

    $('bt-loading').style.display = 'none';
    renderBacktestResults(data);
    $('bt-results').style.display = 'block';

  } catch(e) {
    console.error('backtest:', e);
    $('bt-error').textContent = 'Terjadi kesalahan saat menjalankan backtest.';
    $('bt-error').style.display = 'block';
    $('bt-loading').style.display = 'none';
  }

  btn.disabled = false;
  btn.innerHTML = '<svg viewBox="0 0 24 24" width="16" height="16" fill="none" stroke="currentColor" stroke-width="2.5"><polygon points="5 3 19 12 5 21 5 3"></polygon></svg> Run Backtest';
}

function renderBacktestResults(d) {
  // ── Stats Cards ──
  const trCls = d.total_return >= 0 ? 'up' : 'down';
  $('bt-total-return').innerHTML = `<span class="${trCls}">${d.total_return >= 0 ? '+' : ''}${fmtNum(d.total_return, 2)}%</span>`;

  const wrCls = d.win_rate >= 55 ? 'up' : d.win_rate >= 45 ? 'flat' : 'down';
  $('bt-win-rate').innerHTML = `<span class="${wrCls}">${fmtNum(d.win_rate, 1)}%</span>`;

  const pfCls = d.profit_factor >= 1.5 ? 'up' : d.profit_factor >= 1 ? 'flat' : 'down';
  $('bt-profit-factor').innerHTML = `<span class="${pfCls}">${fmtNum(d.profit_factor, 2)}x</span>`;

  const expCls = d.expectancy >= 0 ? 'up' : 'down';
  $('bt-expectancy').innerHTML = `<span class="${expCls}">${d.expectancy >= 0 ? '+' : ''}${fmtNum(d.expectancy, 2)}%</span>`;

  $('bt-max-dd').innerHTML = `<span class="down">${fmtNum(d.max_drawdown, 2)}%</span>`;
  $('bt-total-trades').textContent = `${d.total_trades}`;

  // Secondary stats
  $('bt-avg-gain').innerHTML = `Avg Gain: <strong class="up">+${fmtNum(d.avg_gain, 2)}%</strong>`;
  $('bt-avg-loss').innerHTML = `Avg Loss: <strong class="down">${fmtNum(d.avg_loss, 2)}%</strong>`;
  $('bt-avg-hold').innerHTML = `Avg Hold: <strong>${fmtNum(d.avg_hold, 1)}d</strong>`;
  $('bt-win-streak').innerHTML = `Win Streak: <strong class="up">${d.max_win_streak}</strong>`;
  $('bt-loss-streak').innerHTML = `Loss Streak: <strong class="down">${d.max_loss_streak}</strong>`;

  // ── Equity Chart ──
  renderEquityChart(d.equity);

  // ── Per-Trade Bar Chart ──
  renderTradeBarChart(d.trades);

  // ── Setup Breakdown ──
  renderSetupBreakdown(d.setup_breakdown);

  // ── Trade History Table ──
  renderTradeTable(d.trades);
}

function renderEquityChart(equity) {
  const container = $('bt-equity-chart');
  container.innerHTML = '';
  if (btEquityChart) { btEquityChart.remove(); btEquityChart = null; }

  const chart = LightweightCharts.createChart(container, {
    width: container.clientWidth,
    height: 320,
    layout: { background: { color: '#12151f' }, textColor: '#7b869c', fontFamily: 'Inter, sans-serif' },
    grid: { vertLines: { color: '#1e2336' }, horzLines: { color: '#1e2336' } },
    rightPriceScale: { borderColor: '#1e2336' },
    timeScale: { visible: false },
    crosshair: { mode: LightweightCharts.CrosshairMode.Normal },
  });
  btEquityChart = chart;

  // Use line series for equity curve
  const baseTime = Math.floor(Date.now() / 1000) - equity.length * 86400;
  const data = equity.map((val, i) => ({
    time: baseTime + i * 86400,
    value: val,
  }));

  const areaSeries = chart.addAreaSeries({
    lineColor: '#3b82f6',
    topColor: 'rgba(59, 130, 246, 0.25)',
    bottomColor: 'rgba(59, 130, 246, 0.02)',
    lineWidth: 2,
    priceLineVisible: false,
  });
  areaSeries.setData(data);

  // Baseline at 100
  const baseLine = chart.addLineSeries({
    color: '#4e576a',
    lineWidth: 1,
    lineStyle: LightweightCharts.LineStyle.Dashed,
    priceLineVisible: false,
  });
  baseLine.setData([
    { time: data[0].time, value: 100 },
    { time: data[data.length - 1].time, value: 100 },
  ]);

  chart.timeScale().fitContent();
  new ResizeObserver(() => chart.applyOptions({ width: container.clientWidth })).observe(container);
}

function renderTradeBarChart(trades) {
  const container = $('bt-trade-chart');
  container.innerHTML = '';
  if (btTradeChart) { btTradeChart.remove(); btTradeChart = null; }

  const chart = LightweightCharts.createChart(container, {
    width: container.clientWidth,
    height: 240,
    layout: { background: { color: '#12151f' }, textColor: '#7b869c', fontFamily: 'Inter, sans-serif' },
    grid: { vertLines: { color: '#1e2336' }, horzLines: { color: '#1e2336' } },
    rightPriceScale: { borderColor: '#1e2336' },
    timeScale: { visible: false },
    crosshair: { mode: LightweightCharts.CrosshairMode.Normal },
  });
  btTradeChart = chart;

  const baseTime = Math.floor(Date.now() / 1000) - trades.length * 86400;
  const data = trades.map((t, i) => ({
    time: baseTime + i * 86400,
    value: t.gain,
    color: t.outcome === 'win'
      ? (SETUP_COLORS[t.setup] || '#22c55e')
      : 'rgba(239, 68, 68, 0.7)',
  }));

  const histSeries = chart.addHistogramSeries({
    priceFormat: { type: 'price', precision: 2 },
    priceLineVisible: false,
  });
  histSeries.setData(data);

  // Zero line
  const zeroLine = chart.addLineSeries({
    color: '#4e576a',
    lineWidth: 1,
    lineStyle: LightweightCharts.LineStyle.Dashed,
    priceLineVisible: false,
  });
  if (data.length >= 2) {
    zeroLine.setData([
      { time: data[0].time, value: 0 },
      { time: data[data.length - 1].time, value: 0 },
    ]);
  }

  chart.timeScale().fitContent();
  new ResizeObserver(() => chart.applyOptions({ width: container.clientWidth })).observe(container);
}

function renderSetupBreakdown(breakdown) {
  $('bt-setup-breakdown').innerHTML = breakdown.map(s => {
    const wrCls = s.wr >= 55 ? 'up' : s.wr >= 45 ? 'flat' : 'down';
    const color = SETUP_COLORS[s.name] || 'var(--cyan)';
    return `<div class="bt-setup-item">
      <div class="bt-setup-name" style="color:${color}">${s.name}</div>
      <div class="bt-setup-stats">
        <div class="stat-row"><span class="stat-label">Trades</span><span class="stat-val">${s.total}</span></div>
        <div class="stat-row"><span class="stat-label">Win Rate</span><span class="stat-val ${wrCls}">${s.wr}%</span></div>
        <div class="stat-row"><span class="stat-label">W / L</span><span class="stat-val"><span class="up">${s.wins}</span> / <span class="down">${s.losses}</span></span></div>
        <div class="stat-row"><span class="stat-label">Avg Gain</span><span class="stat-val up">+${fmtNum(s.avg_gain, 1)}%</span></div>
        <div class="stat-row"><span class="stat-label">Avg Loss</span><span class="stat-val down">${fmtNum(s.avg_loss, 1)}%</span></div>
      </div>
    </div>`;
  }).join('') || '<div style="color:var(--dim);padding:12px">Tidak ada data setup.</div>';
}

function renderTradeTable(trades) {
  $('bt-trade-count').textContent = `${trades.length} trades`;
  $('bt-trades-tbody').innerHTML = trades.map((t, i) => {
    const gainCls = t.gain >= 0 ? 'up' : 'down';
    const outBadge = t.outcome === 'win'
      ? '<span class="outcome-badge win">WIN</span>'
      : '<span class="outcome-badge loss">LOSS</span>';
    const setupColor = SETUP_COLORS[t.setup] || 'var(--text)';
    return `<tr>
      <td class="num" style="color:var(--dim)">${i + 1}</td>
      <td style="color:${setupColor};font-weight:600;font-size:12px">${t.setup}</td>
      <td style="font-family:var(--mono);font-size:12px;color:var(--muted)">${t.date_in}</td>
      <td style="font-family:var(--mono);font-size:12px;color:var(--muted)">${t.date_out}</td>
      <td class="num">${fmtNum(t.entry, 0)}</td>
      <td class="num">${fmtNum(t.exit, 0)}</td>
      <td class="${gainCls}"><span class="num">${t.gain >= 0 ? '+' : ''}${fmtNum(t.gain, 2)}%</span></td>
      <td class="num" style="color:var(--muted)">${t.hold}d</td>
      <td style="font-size:11px;color:var(--dim)">${t.exit_reason}</td>
      <td>${outBadge}</td>
    </tr>`;
  }).join('');
}

// Allow Enter key in backtest input
document.addEventListener('DOMContentLoaded', () => {
  const btInput = $('bt-code');
  if (btInput) {
    btInput.addEventListener('keydown', e => {
      if (e.key === 'Enter') runBacktest();
    });
  }
});

// Init
setInterval(updateClock, 1000);
setInterval(updateMarketStatus, 30000);
updateClock();
updateMarketStatus();
loadAll();

// ══════════════════════════════════════════════════════════════════════════════
// ORION AI CHAT
// ══════════════════════════════════════════════════════════════════════════════

let aiPanelOpen = false;

function toggleAIPanel() {
  aiPanelOpen = !aiPanelOpen;
  document.getElementById('ai-panel').classList.toggle('open', aiPanelOpen);
  document.getElementById('ai-fab').classList.toggle('open', aiPanelOpen);
  if (aiPanelOpen) document.getElementById('ai-input').focus();
}

function aiQuick(msg) {
  document.getElementById('ai-input').value = msg;
  sendAIMessage();
}

function appendAIMessage(text, role) {
  const container = document.getElementById('ai-messages');
  const wrap = document.createElement('div');
  wrap.className = `ai-msg ai-msg-${role}`;
  const bubble = document.createElement('div');
  bubble.className = 'ai-msg-bubble';

  if (role === 'bot') {
    // Render basic HTML tags from AI response
    bubble.innerHTML = text
      .replace(/&/g, '&amp;').replace(/</g, '&lt;').replace(/>/g, '&gt;')
      .replace(/&lt;b&gt;(.*?)&lt;\/b&gt;/g, '<b>$1</b>')
      .replace(/&lt;i&gt;(.*?)&lt;\/i&gt;/g, '<i>$1</i>')
      .replace(/&lt;code&gt;(.*?)&lt;\/code&gt;/g, '<code>$1</code>')
      .replace(/\n/g, '<br>');
  } else {
    bubble.textContent = text;
  }

  wrap.appendChild(bubble);
  container.appendChild(wrap);
  container.scrollTop = container.scrollHeight;
  return wrap;
}

async function sendAIMessage() {
  const input = document.getElementById('ai-input');
  const sendBtn = document.getElementById('ai-send-btn');
  const msg = input.value.trim();
  if (!msg) return;

  input.value = '';
  input.style.height = 'auto';
  appendAIMessage(msg, 'user');

  // Typing indicator
  const typing = appendAIMessage('Sedang berpikir...', 'bot');
  typing.classList.add('ai-typing');
  sendBtn.disabled = true;

  try {
    const res = await fetch('/api/ai/chat', {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({ message: msg, uid: 0 }),
    });
    const data = await res.json();
    typing.remove();
    appendAIMessage(data.response || data.error || 'Tidak ada respons.', 'bot');
  } catch (e) {
    typing.remove();
    appendAIMessage('❌ Gagal menghubungi AI. Coba lagi.', 'bot');
  } finally {
    sendBtn.disabled = false;
    input.focus();
  }
}

async function clearAIHistory() {
  try {
    await fetch('/api/ai/chat', {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({ message: '/reset', uid: 0 }),
    });
  } catch (_) {}
  const container = document.getElementById('ai-messages');
  container.innerHTML = '<div class="ai-msg ai-msg-bot"><div class="ai-msg-bubble">Chat direset. Tanya apa aja soal saham IDX!</div></div>';
}
