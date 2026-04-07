/* ==========================================
   TRACE-PRO LITE v1.1.0 — Industrial Operator Console
   ========================================== */

const API = '';  // Same origin

// ==========================================
// Router
// ==========================================
class Router {
  constructor() {
    this.routes = {};
    window.addEventListener('hashchange', () => this.navigate());
  }

  register(hash, renderer) {
    this.routes[hash] = renderer;
  }

  navigate() {
    const hash = location.hash || '#/camera';
    const renderer = this.routes[hash] || this.routes['#/camera'];
    const el = document.getElementById('page-content');
    if (el && renderer) {
      el.innerHTML = '';
      renderer(el);
      this.updateNav(hash);
    }
  }

  updateNav(hash) {
    document.querySelectorAll('.nav-item').forEach(item => {
      item.classList.toggle('active', item.getAttribute('href') === hash);
    });
  }
}

// ==========================================
// Toast Notifications
// ==========================================
function showToast(message, type = 'info') {
  const container = document.getElementById('toast-container');
  const toast = document.createElement('div');
  toast.className = `toast ${type}`;
  toast.textContent = message;
  container.appendChild(toast);
  setTimeout(() => toast.remove(), 4000);
}

// ==========================================
// NG Alert — Audio Warning System
// ==========================================
const ngAlert = (() => {
  let _ctx = null;
  let _enabled = localStorage.getItem('ng_alert_sound') !== 'off';
  const _seenNgIds = new Set();

  function _getCtx() {
    if (!_ctx) _ctx = new (window.AudioContext || window.webkitAudioContext)();
    return _ctx;
  }

  function playBeep() {
    if (!_enabled) return;
    try {
      const ctx = _getCtx();
      // Triple beep pattern
      [0, 0.18, 0.36].forEach(offset => {
        const osc = ctx.createOscillator();
        const gain = ctx.createGain();
        osc.type = 'triangle';
        osc.frequency.value = 800;
        gain.gain.setValueAtTime(0.3, ctx.currentTime + offset);
        gain.gain.exponentialRampToValueAtTime(0.01, ctx.currentTime + offset + 0.12);
        osc.connect(gain).connect(ctx.destination);
        osc.start(ctx.currentTime + offset);
        osc.stop(ctx.currentTime + offset + 0.14);
      });
    } catch (e) { /* Audio not supported */ }
  }

  function checkNewNGs(records) {
    let hasNew = false;
    records.forEach(r => {
      if (r.decision === 'NG' && !_seenNgIds.has(r.sample_id)) {
        _seenNgIds.add(r.sample_id);
        hasNew = true;
      }
    });
    // Cap memory at 500 entries
    if (_seenNgIds.size > 500) {
      const arr = Array.from(_seenNgIds);
      arr.splice(0, arr.length - 200).forEach(id => _seenNgIds.delete(id));
    }
    if (hasNew) {
      playBeep();
      showToast('NG detected!', 'error');
    }
  }

  return {
    get enabled() { return _enabled; },
    set enabled(v) { _enabled = v; localStorage.setItem('ng_alert_sound', v ? 'on' : 'off'); },
    checkNewNGs,
    playBeep,
    /** Show full-screen red flash on NG detection */
    flashNG() {
      let overlay = document.getElementById('ng-flash-overlay');
      if (!overlay) {
        overlay = document.createElement('div');
        overlay.id = 'ng-flash-overlay';
        overlay.style.cssText = 'position:fixed;inset:0;z-index:9999;pointer-events:none;opacity:0;transition:opacity 0.3s;background:radial-gradient(ellipse at center,rgba(255,0,0,0.15) 0%,rgba(255,0,0,0.35) 100%);border:4px solid #ff1744;';
        document.body.appendChild(overlay);
      }
      overlay.style.opacity = '1';
      setTimeout(() => { overlay.style.opacity = '0'; }, 1500);
    },
  };
})();

// ==========================================
// Andon Banner — Factory floor OK/NG display
// ==========================================
function updateAndonBanner(record) {
  const banner = document.getElementById('andon-banner');
  const status = document.getElementById('andon-status');
  const code = document.getElementById('andon-code');
  const time = document.getElementById('andon-time');
  if (!banner || !status) return;

  const decision = record.decision || 'UNDETERMINED';
  const isNG = decision === 'NG';
  const isOK = decision === 'OK';

  // Update banner class
  banner.className = 'andon-banner ' + (isNG ? 'andon-ng' : isOK ? 'andon-ok' : 'andon-idle');

  // Update status text
  status.textContent = isNG ? '✖ NG' : isOK ? '✓ OK' : '— ' + decision;

  // Update decoded value
  if (code) {
    code.textContent = record.predicted_code || record.sample_id || '—';
  }

  // Update timestamp
  if (time && record.timestamp) {
    time.textContent = new Date(record.timestamp).toLocaleTimeString();
  }

  // Re-trigger NG pulse animation
  if (isNG) {
    banner.style.animation = 'none';
    banner.offsetHeight; // force reflow
    banner.style.animation = '';
  }
}

// ==========================================
// Heartbeat — System alive indicator
// ==========================================
function updateHeartbeat(online) {
  const dot = document.querySelector('.kpi-dot');
  const label = document.querySelector('.kpi-label');
  if (dot) {
    dot.className = 'kpi-dot ' + (online ? 'online' : 'offline');
  }
  if (label && label.textContent.match(/ONLINE|OFFLINE/)) {
    label.textContent = online ? 'ONLINE' : 'OFFLINE';
    label.style.color = online ? '' : 'var(--accent-red)';
  }
}

// ==========================================
// WebSocket Real-Time Manager
// ==========================================
const wsManager = (() => {
  let _ws = null;
  let _reconnectTimer = null;
  let _reconnectDelay = 1000;
  const MAX_RECONNECT_DELAY = 10000;

  function connect() {
    if (_ws && (_ws.readyState === WebSocket.OPEN || _ws.readyState === WebSocket.CONNECTING)) return;
    const protocol = location.protocol === 'https:' ? 'wss:' : 'ws:';
    const url = `${protocol}//${location.host}/ws`;
    try {
      _ws = new WebSocket(url);
    } catch (e) {
      _scheduleReconnect();
      return;
    }
    _ws.onopen = () => {
      console.log('[WS] Connected');
      _reconnectDelay = 1000;
      updateHeartbeat(true);
      const ind = document.getElementById('ws-indicator');
      if (ind) { ind.style.background = '#00e676'; ind.title = 'Real-time: Connected'; }
    };
    _ws.onmessage = (event) => {
      try {
        const msg = JSON.parse(event.data);
        if (msg.type === 'inspection_result') {
          _onInspectionResult(msg.data);
        }
      } catch (e) { /* ignore parse errors */ }
    };
    _ws.onclose = () => {
      console.log('[WS] Disconnected');
      updateHeartbeat(false);
      const ind = document.getElementById('ws-indicator');
      if (ind) { ind.style.background = '#ff5252'; ind.title = 'Real-time: Disconnected (polling fallback)'; }
      _scheduleReconnect();
    };
    _ws.onerror = () => { /* onclose will fire */ };
    // Ping keep-alive every 25s
    const pingInterval = setInterval(() => {
      if (_ws && _ws.readyState === WebSocket.OPEN) _ws.send('ping');
      else clearInterval(pingInterval);
    }, 25000);
  }

  function _scheduleReconnect() {
    if (_reconnectTimer) return;
    _reconnectTimer = setTimeout(() => {
      _reconnectTimer = null;
      _reconnectDelay = Math.min(_reconnectDelay * 1.5, MAX_RECONNECT_DELAY);
      connect();
    }, _reconnectDelay);
  }

  function _onInspectionResult(record) {
    // 1. NG Alert with flash
    if (record.decision === 'NG') {
      ngAlert.playBeep();
      ngAlert.flashNG();
      showToast('NG detected — ' + (record.sample_id || '').substring(0, 20), 'error');
    }
    // 2. Update Andon Banner (large OK/NG for factory floor)
    updateAndonBanner(record);
    // 3. Update Live Monitor feed (prepend to existing)
    if (typeof liveMonitor !== 'undefined' && liveMonitor._prependResult) {
      liveMonitor._prependResult(record);
    }
    // 4. Refresh KPIs (debounced)
    if (typeof liveMonitor !== 'undefined') {
      if (wsManager._kpiDebounce) clearTimeout(wsManager._kpiDebounce);
      wsManager._kpiDebounce = setTimeout(() => liveMonitor.refreshKPIs(), 300);
    }
    // 5. Update status bar last scan time
    const lastScan = document.getElementById('status-last-scan');
    if (lastScan && record.timestamp) {
      lastScan.textContent = new Date(record.timestamp).toLocaleTimeString();
    }
  }

  return {
    connect,
    _kpiDebounce: null,
    get connected() { return _ws && _ws.readyState === WebSocket.OPEN; },
  };
})();

// ==========================================
// Camera Auto-Reconnect Manager
// ==========================================
const camAutoReconnect = (() => {
  let _wasConnected = false;
  let _reconnecting = false;
  let _retries = 0;
  const MAX_RETRIES = 10;
  const RETRY_INTERVAL = 3000;
  let _autoScanWasEnabled = false;

  async function check() {
    try {
      const status = await apiGet('/api/camera/status');
      const isConnected = status.status === 'ONLINE';

      if (_wasConnected && !isConnected && !_reconnecting) {
        // Camera dropped — start auto-reconnect
        _autoScanWasEnabled = status.auto_scan || false;
        _startReconnect();
      } else if (isConnected) {
        _wasConnected = true;
        _reconnecting = false;
        _retries = 0;
        _hideReconnectOverlay();
      }
    } catch (e) { /* server down */ }
  }

  async function _startReconnect() {
    _reconnecting = true;
    _retries = 0;
    _showReconnectOverlay();
    _tryReconnect();
  }

  async function _tryReconnect() {
    if (_retries >= MAX_RETRIES) {
      _reconnecting = false;
      _showReconnectOverlay('Connection failed. Click to retry.');
      return;
    }
    _retries++;
    _showReconnectOverlay(`Reconnecting... (${_retries}/${MAX_RETRIES})`);
    try {
      // Try to detect and connect to first camera
      const devices = await apiGet('/api/camera/devices');
      if (devices.devices && devices.devices.length > 0) {
        await fetch(`${API}/api/camera/connect`, {
          method: 'POST',
          headers: { 'Content-Type': 'application/json' },
          body: JSON.stringify({ device_index: 0 }),
        });
        // Check if it worked
        const status = await apiGet('/api/camera/status');
        if (status.status === 'ONLINE') {
          _wasConnected = true;
          _reconnecting = false;
          _retries = 0;
          _hideReconnectOverlay();
          showToast('— Camera reconnected', 'success');
          // Resume auto-scan if was enabled
          if (_autoScanWasEnabled) {
            await fetch(`${API}/api/camera/auto-scan/start`, { method: 'POST' });
          }
          // Refresh camera page if currently viewing it
          if (location.hash === '#/camera' || !location.hash) {
            const el = document.getElementById('page-content');
            if (el) router.navigate();
          }
          return;
        }
      }
    } catch (e) { /* retry */ }
    setTimeout(_tryReconnect, RETRY_INTERVAL);
  }

  function _showReconnectOverlay(msg) {
    let overlay = document.getElementById('cam-reconnect-overlay');
    if (!overlay) {
      overlay = document.createElement('div');
      overlay.id = 'cam-reconnect-overlay';
      overlay.style.cssText = 'position:fixed;top:12px;right:12px;z-index:9998;background:rgba(255,152,0,0.95);color:#fff;padding:10px 18px;border-radius:10px;font-size:0.85rem;font-weight:600;box-shadow:0 4px 20px rgba(0,0,0,0.3);cursor:pointer;';
      overlay.onclick = () => { _retries = 0; _tryReconnect(); };
      document.body.appendChild(overlay);
    }
    overlay.textContent = msg || '— Reconnecting camera...';
    overlay.style.display = 'block';
  }

  function _hideReconnectOverlay() {
    const overlay = document.getElementById('cam-reconnect-overlay');
    if (overlay) overlay.style.display = 'none';
  }

  return { check, get reconnecting() { return _reconnecting; } };
})();

// ==========================================
// Image URL resolver (standalone)
// ==========================================
function resolveImgUrl(r) {
  // Use the smart backend endpoint that searches multiple artifact directories
  return `/api/results/${encodeURIComponent(r.sample_id)}/image`;
}

// ==========================================
// API Helpers
// ==========================================
async function apiGet(path) {
  const res = await fetch(`${API}${path}`);
  return res.json();
}

async function apiPost(path, body) {
  const res = await fetch(`${API}${path}`, { method: 'POST', body });
  return res.json();
}

async function apiPostJson(path, data) {
  const res = await fetch(`${API}${path}`, {
    method: 'POST',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify(data),
  });
  return res.json();
}

async function apiPatch(path, data) {
  const res = await fetch(`${API}${path}`, {
    method: 'PATCH',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify(data),
  });
  return res.json();
}

// ==========================================
// Helpers
// ==========================================
function badgeHtml(decision) {
  const cls = decision === 'OK' ? 'badge-ok' : decision === 'NG' ? 'badge-ng' : 'badge-undetermined';
  const icon = decision === 'OK' ? '✓' : decision === 'NG' ? '✗' : '?';
  return `<span class="badge ${cls}">${icon} ${decision}</span>`;
}

function statusBadgeHtml(status) {
  const cls = status === 'SUCCESS' ? 'badge-success' : 'badge-failure';
  return `<span class="badge ${cls}">${status}</span>`;
}

function truncate(str, len = 30) {
  if (!str) return '—';
  return str.length > len ? str.substring(0, len) + '…' : str;
}

function kpiTier(value, goodThreshold, warnThreshold) {
  if (value >= goodThreshold) return 'kpi-good';
  if (value >= warnThreshold) return 'kpi-warn';
  return 'kpi-bad';
}

function latencyStr(ms) {
  if (ms === null || ms === undefined) return '—';
  return `${ms.toFixed(1)}ms`;
}

function gradeBadgeHtml(grade) {
  if (!grade) return '—';
  const colors = {
    'A': '#00c853', 'B': '#66bb6a', 'C': '#ffa726',
    'D': '#ff7043', 'F': '#ff1744'
  };
  const color = colors[grade] || '#64748b';
  return `<span class="badge" style="background:${color}22;color:${color};font-weight:700;padding:2px 10px;border-radius:6px">${grade}</span>`;
}

// ==========================================
// Live Monitor — Real-time Polling Engine
// ==========================================
class LiveMonitor {
  constructor() {
    this.feedInterval = null;
    this.kpiInterval = null;
    this.lastResultCount = 0;
    this.running = false;
  }

  start() {
    if (this.running) return;
    this.running = true;
    // Initial fetch
    this.refreshFeed();
    this.refreshKPIs();
    // Polling intervals
    this.feedInterval = setInterval(() => this.refreshFeed(), 3000);
    this.kpiInterval = setInterval(() => this.refreshKPIs(), 5000);
  }

  /** Resolve an image path from the inspection record to a browser URL. */
  _resolveImgUrl(record) {
    // 1. Try raw_image_path first (e.g. output\default\artifacts\img_xxx_raw.png)
    if (record.raw_image_path) {
      let p = record.raw_image_path.replace(/\\/g, '/');
      // Extract relative path from absolute paths
      const outIdx = p.indexOf('output/');
      if (outIdx >= 0) return '/' + p.substring(outIdx);
      if (p.startsWith('output/')) p = '/' + p;
      if (!p.startsWith('/')) p = '/' + p;
      return p;
    }
    // 2. Try source_image_path via /api/images/ (works for datasets/ and output/ paths)
    if (record.source_image_path) {
      let sp = record.source_image_path.replace(/\\/g, '/');
      const dsIdx = sp.indexOf('datasets/');
      if (dsIdx >= 0) return '/api/images/' + sp.substring(dsIdx);
      const outIdx = sp.indexOf('output/');
      if (outIdx >= 0) return '/' + sp.substring(outIdx);
    }
    // 3. Fallback: construct from sample_id
    return `/output/artifacts/${record.sample_id}_raw.png`;
  }

  stop() {
    this.running = false;
    if (this.feedInterval) { clearInterval(this.feedInterval); this.feedInterval = null; }
    if (this.kpiInterval) { clearInterval(this.kpiInterval); this.kpiInterval = null; }
  }

  async refreshFeed() {
    try {
      const data = await apiGet('/api/results');
      const records = (data.results || []).slice(0, 20);
      this._renderFeed(records);
      // NG Alert — check for new NG detections
      ngAlert.checkNewNGs(records);
      // Update status bar last scan time
      if (records.length > 0) {
        const lastScan = document.getElementById('status-last-scan');
        if (lastScan) {
          const t = new Date(records[0].timestamp);
          lastScan.textContent = t.toLocaleTimeString();
        }
      }
    } catch (e) { /* silent */ }
  }

  async refreshKPIs() {
    try {
      const [resultsData, ngData, profileData] = await Promise.allSettled([
        apiGet('/api/results'),
        apiGet('/api/results/ng'),
        apiGet('/api/config/profiles'),
      ]);

      const results = resultsData.status === 'fulfilled' ? resultsData.value : { count: 0, results: [] };
      const ngResults = ngData.status === 'fulfilled' ? ngData.value : { count: 0, results: [] };
      const allRecords = results.results || [];
      const ngRecords = ngResults.results || [];
      const totalCount = results.count || allRecords.length;
      const okCount = allRecords.filter(r => r.decision === 'OK').length;
      const ngCount = allRecords.filter(r => r.decision === 'NG').length;
      const successCount = allRecords.filter(r => r.decode_status === 'SUCCESS').length;
      const readRate = totalCount > 0 ? successCount / totalCount : 0;
      const latencies = allRecords.map(r => r.latency_ms).filter(l => l != null);
      const avgLatency = latencies.length > 0 ? latencies.reduce((a, b) => a + b, 0) / latencies.length : null;

      // Update KPI top bar
      this._updateKpiBar('kpi-read-rate', `${(readRate * 100).toFixed(0)}%`, readRate >= 0.9 ? 'kpi-good' : readRate >= 0.7 ? 'kpi-warn' : 'kpi-bad');
      this._updateKpiBar('kpi-total', totalCount, '');
      this._updateKpiBar('kpi-ok', okCount, 'kpi-good');
      this._updateKpiBar('kpi-ng', ngCount, ngCount > 0 ? 'kpi-bad' : '');
      
      // NG highlight
      const ngKpi = document.getElementById('kpi-ng');
      if (ngKpi) ngKpi.classList.toggle('has-ng', ngCount > 0);

      // Sidebar NG badge — show count from ng dir (what NG Review page shows)
      const sidebarNgCount = ngRecords.length;
      const ngBadge = document.getElementById('nav-ng-count');
      if (ngBadge) {
        if (sidebarNgCount > 0) { ngBadge.textContent = sidebarNgCount; ngBadge.style.display = 'inline-block'; }
        else { ngBadge.style.display = 'none'; }
      }

      // NG queue panel
      this._renderNGQueue(ngRecords);

      // Status bar profile
      if (profileData.status === 'fulfilled') {
        const pd = profileData.value;
        const sp = document.getElementById('status-profile');
        const sd = document.getElementById('status-decoder');
        if (sp) sp.textContent = pd.active;
        if (sd) sd.textContent = pd.profiles[pd.active]?.decoder_strategy || 'enhanced';
        // Sidebar badges
        const sbp = document.getElementById('sidebar-profile-badge');
        const sdb = document.getElementById('sidebar-decoder-badge');
        if (sbp) sbp.textContent = pd.active;
        if (sdb) sdb.textContent = pd.profiles[pd.active]?.decoder_strategy || 'enhanced';
      }
    } catch (e) { /* silent */ }
  }

  _updateKpiBar(id, value, tierClass) {
    const el = document.getElementById(id);
    if (!el) return;
    const valEl = el.querySelector('.kpi-value');
    if (valEl && valEl.textContent !== String(value)) {
      valEl.textContent = value;
    }
    // Remove old tier classes, add new
    el.classList.remove('kpi-good', 'kpi-warn', 'kpi-bad');
    if (tierClass) el.classList.add(tierClass);
  }

  _renderFeed(records) {
    const container = document.getElementById('live-feed-list');
    if (!container) return;

    if (records.length === 0) {
      container.innerHTML = `
        <div class="ng-queue-clear">
          
          <div class="title">Waiting for inspections</div>
          
        </div>`;
      return;
    }

    container.innerHTML = records.map(r => {
      const isNG = r.decision === 'NG';
      const cls = isNG ? 'feed-ng' : 'feed-ok';
      const imgUrl = this._resolveImgUrl(r);
      const thumbCls = isNG ? 'feed-thumb feed-thumb-ng' : 'feed-thumb';
      const thumbHtml = `<img class="${thumbCls}" src="${imgUrl}" alt="${r.sample_id}" loading="lazy" onerror="this.outerHTML='<div class=\\'feed-thumb-placeholder ${isNG ? 'feed-thumb-ng' : ''}\\'>${isNG ? '✗' : '—'}</div>'">`;
      const time = new Date(r.timestamp);
      const timeStr = time.toLocaleTimeString([], { hour: '2-digit', minute: '2-digit', second: '2-digit' });

      return `
        <div class="feed-row ${cls}">
          ${thumbHtml}
          <div class="feed-info">
            <div class="feed-sample-id">${truncate(r.sample_id, 24)}</div>
            <div class="feed-decoded">${truncate(r.predicted_code, 28) || '(no decode)'}</div>
          </div>
          <div class="feed-badge">${badgeHtml(r.decision)}${r.validation_warning ? '<span class="badge" style="background:var(--accent-yellow);color:#000;margin-left:4px;font-size:0.65rem">VAL</span>' : ''}${r.duplicate_of ? '<span class="badge" style="background:#f97316;color:#fff;margin-left:4px;font-size:0.65rem">DUP</span>' : ''}</div>
          <div class="feed-latency">${latencyStr(r.latency_ms)}</div>
          <div class="feed-time">${timeStr}</div>
        </div>`;
    }).join('');

  }

  /** Prepend a single new result to the live feed (called by WebSocket manager) */
  _prependResult(record) {
    const container = document.getElementById('live-feed-list');
    if (!container) return;
    // Build the row HTML for this single record
    const r = record;
    const isNG = r.decision === 'NG';
    const cls = isNG ? 'feed-ng' : 'feed-ok';
    const imgUrl = this._resolveImgUrl(r);
    const thumbCls = isNG ? 'feed-thumb feed-thumb-ng' : 'feed-thumb';
    const thumbHtml = `<img class="${thumbCls}" src="${imgUrl}" alt="${r.sample_id}" loading="lazy" onerror="this.outerHTML='<div class=\\'feed-thumb-placeholder ${isNG ? 'feed-thumb-ng' : ''}\\'>${isNG ? '✗' : '—'}</div>'">`;
    const time = new Date(r.timestamp);
    const timeStr = time.toLocaleTimeString([], { hour: '2-digit', minute: '2-digit', second: '2-digit' });
    const rowHtml = `
      <div class="feed-row ${cls}" style="animation:fadeInDown 0.3s ease">
        ${thumbHtml}
        <div class="feed-info">
          <div class="feed-sample-id">${truncate(r.sample_id, 24)}</div>
          <div class="feed-decoded">${truncate(r.predicted_code, 28) || '(no decode)'}</div>
        </div>
        <div class="feed-badge">${badgeHtml(r.decision)}</div>
        <div class="feed-latency">${latencyStr(r.latency_ms)}</div>
        <div class="feed-time">${timeStr}</div>
      </div>`;
    // Remove "Waiting for inspections" placeholder if present
    const placeholder = container.querySelector('.ng-queue-clear');
    if (placeholder) container.innerHTML = '';
    // Prepend and cap at 20 items
    container.insertAdjacentHTML('afterbegin', rowHtml);
    while (container.children.length > 20) {
      container.removeChild(container.lastChild);
    }
  }

  _renderNGQueue(ngRecords) {
    const header = document.getElementById('ng-queue-header');
    const body = document.getElementById('ng-queue-body');
    const footer = document.getElementById('ng-queue-footer');
    if (!header || !body) return;

    const count = ngRecords.length;

    // Header with clear-all button
    header.className = `ng-queue-header ${count > 0 ? 'has-items' : ''}`;
    header.innerHTML = `
      <span class="ng-title">NG Queue</span>
      <span style="display:flex;align-items:center;gap:6px">
        ${count > 0 ? `<span class="ng-count-badge">${count}</span>` : ''}
        ${count > 0 ? `<button class="cam2-btn-icon" title="Clear all NG" onclick="clearAllNG()">×</button>` : ''}
      </span>`;

    // Body
    if (count === 0) {
      body.innerHTML = `
        <div class="ng-queue-clear">
          
          <div class="title">All Clear</div>
          
        </div>`;
      if (footer) footer.style.display = 'none';
    } else {
      body.innerHTML = ngRecords.slice(0, 8).map(r => {
        const time = new Date(r.timestamp);
        const timeStr = time.toLocaleTimeString([], { hour: '2-digit', minute: '2-digit' });
        const imgUrl = this._resolveImgUrl(r);
        return `
          <div class="ng-queue-item" id="ng-item-${r.sample_id}">
            <img class="ng-queue-thumb" src="${imgUrl}" alt="${r.sample_id}" loading="lazy"
                 onerror="this.outerHTML='<div class=\\'ng-queue-thumb-placeholder\\'>⚠</div>'">
            <div class="ng-queue-info">
              <div class="ng-queue-sample">${truncate(r.sample_id, 18)}<button class="cam2-btn-icon" title="Delete" onclick="deleteNGItem('${r.sample_id}')">✕</button></div>
              <div class="ng-queue-reason">${r.failure_reason || 'Decode failed: FAILURE'}</div>
              <div class="ng-queue-time">${timeStr} • ${r.customer_id || 'default'}</div>
            </div>
          </div>`;
      }).join('');
      if (footer) {
        footer.style.display = 'block';
        footer.innerHTML = count > 8
          ? `<a href="#/ng-review" class="btn btn-sm btn-secondary" style="width:100%;justify-content:center;display:flex">Review all ${count} NG cases →</a>`
          : `<a href="#/ng-review" class="btn btn-sm btn-secondary" style="width:100%;justify-content:center;display:flex">Open NG Queue →</a>`;
      }
    }
  }
}

const liveMonitor = new LiveMonitor();

// ==========================================
// Operations Cockpit (Dashboard) — Live Monitor
// ==========================================
async function renderDashboard(el) {
  el.innerHTML = `
    <div class="live-monitor-layout">
      <!-- Live Feed Panel -->
      <div class="live-feed-panel">
        <div class="panel-title">
          <span class="pulse-dot"></span> Live Inspection Feed
        </div>
        <div id="live-feed-list">
          <div class="ng-queue-clear">
            
            <div class="title">Connecting...</div>
            
          </div>
        </div>
      </div>

      <!-- NG Queue Panel -->
      <div class="ng-queue-panel">
        <div class="ng-queue-header" id="ng-queue-header">
          <span class="ng-title">NG Queue</span>
        </div>
        <div class="ng-queue-body" id="ng-queue-body">
          <div class="ng-queue-clear">
            
            <div class="title">Loading...</div>
          </div>
        </div>
        <div class="ng-queue-footer" id="ng-queue-footer" style="display:none"></div>
      </div>
    </div>`;

  // Start live polling
  liveMonitor.start();
}

function _updateKpi(id, value, tierClass, color) {
  // Legacy helper — kept for compatibility with non-dashboard pages
  const el = document.getElementById(id);
  if (!el) return;
  const valueEl = el.querySelector('.stat-value');
  if (valueEl) valueEl.textContent = value;
  if (tierClass) el.className = `stat-card ${tierClass}`;
  if (color) el.style.setProperty('--stat-color', color);
}


// ==========================================
// Single Inspect Page
// ==========================================
function renderInspect(el) {
  el.innerHTML = `
    <div class="page">
      <div class="page-header">
        <h2>Single Image Inspect</h2>
        
      </div>
      <div class="page-body">
        <div class="card" id="inspect-upload-card">
          <div class="upload-zone" id="inspect-dropzone">
            <div class="upload-icon">—</div>
            <div class="upload-text">Drop an image here or click to browse</div>
            <div class="upload-hint">Supports PNG, JPG, BMP, TIFF • Max 10MB</div>
            <input type="file" id="inspect-file-input" accept="image/*">
          </div>
        </div>
        <div id="inspect-result" style="display:none; margin-top:20px;"></div>
      </div>
    </div>`;

  const dropzone = document.getElementById('inspect-dropzone');
  const fileInput = document.getElementById('inspect-file-input');

  dropzone.addEventListener('dragover', (e) => { e.preventDefault(); dropzone.classList.add('dragover'); });
  dropzone.addEventListener('dragleave', () => dropzone.classList.remove('dragover'));
  dropzone.addEventListener('drop', (e) => {
    e.preventDefault();
    dropzone.classList.remove('dragover');
    if (e.dataTransfer.files.length) handleInspectFile(e.dataTransfer.files[0]);
  });
  fileInput.addEventListener('change', () => {
    if (fileInput.files.length) handleInspectFile(fileInput.files[0]);
  });
}

async function handleInspectFile(file) {
  const resultDiv = document.getElementById('inspect-result');
  resultDiv.style.display = 'block';
  resultDiv.innerHTML = '<div class="loading-spinner"><div class="spinner"></div> Inspecting...</div>';

  const form = new FormData();
  form.append('file', file);

  try {
    const result = await apiPost('/api/inspect', form);
    const imgUrl = URL.createObjectURL(file);
    resultDiv.innerHTML = `
      <div class="card">
        <div class="card-title">Inspection Result ${badgeHtml(result.decision)}</div>
        <div class="result-detail">
          <div class="result-image-panel">
            <img src="${imgUrl}" alt="Inspected image">
          </div>
          <div class="result-info-panel">
            <div class="info-row"><span class="label">Sample ID</span><span class="value">${result.sample_id}</span></div>
            <div class="info-row"><span class="label">Code Type</span><span class="value">${result.code_type}</span></div>
            <div class="info-row"><span class="label">Decoded Value</span><span class="value">${result.predicted_code || '(none)'}</span></div>
            <div class="info-row"><span class="label">Decode Status</span><span class="value">${statusBadgeHtml(result.decode_status)}</span></div>
            <div class="info-row"><span class="label">Decision</span><span class="value">${badgeHtml(result.decision)}</span></div>
            <div class="info-row"><span class="label">Latency</span><span class="value">${latencyStr(result.latency_ms)}</span></div>
            <div class="info-row"><span class="label">Failure Reason</span><span class="value">${result.failure_reason || '—'}</span></div>
            <div class="info-row"><span class="label">Decoder</span><span class="value">${result.metadata?.decoder_strategy || '—'}</span></div>
            <div class="info-row"><span class="label">Backend</span><span class="value" style="color:var(--accent-cyan);font-family:'JetBrains Mono',monospace;font-size:0.8rem">${result.decoder_backend || result.metadata?.decoder_strategy || '—'}</span></div>
            <div class="info-row"><span class="label">Timestamp</span><span class="value">${new Date(result.timestamp).toLocaleString()}</span></div>
            <div class="info-row" style="border:none"><span class="label">Customer</span><span class="value">${result.customer_id}</span></div>
          </div>
        </div>
      </div>`;
    showToast(result.decision === 'OK' ? '✓ Decode successful' : '✗ Decode failed', result.decision === 'OK' ? 'success' : 'error');
  } catch (e) {
    resultDiv.innerHTML = `<div class="card"><p style="color:var(--accent-red)">Error: ${e.message}</p></div>`;
    showToast('Inspection failed', 'error');
  }
}

// ==========================================
// Batch Inspect Page
// ==========================================
function renderBatch(el) {
  el.innerHTML = `
    <div class="page">
      <div class="page-header">
        <h2>Batch Inspect</h2>
        
      </div>
      <div class="page-body">
        <div class="card">
          <div class="upload-zone" id="batch-dropzone">
            <div class="upload-icon"></div>
            <div class="upload-text">Drop a ZIP archive here or click to browse</div>
            <div class="upload-hint">ZIP containing PNG/JPG images</div>
            <input type="file" id="batch-file-input" accept=".zip">
          </div>
        </div>
        <div id="batch-result" style="display:none; margin-top:20px;"></div>
      </div>
    </div>`;

  const dropzone = document.getElementById('batch-dropzone');
  const fileInput = document.getElementById('batch-file-input');

  dropzone.addEventListener('dragover', (e) => { e.preventDefault(); dropzone.classList.add('dragover'); });
  dropzone.addEventListener('dragleave', () => dropzone.classList.remove('dragover'));
  dropzone.addEventListener('drop', (e) => {
    e.preventDefault();
    dropzone.classList.remove('dragover');
    if (e.dataTransfer.files.length) handleBatchFile(e.dataTransfer.files[0]);
  });
  fileInput.addEventListener('change', () => {
    if (fileInput.files.length) handleBatchFile(fileInput.files[0]);
  });
}

async function handleBatchFile(file) {
  const resultDiv = document.getElementById('batch-result');
  resultDiv.style.display = 'block';
  resultDiv.innerHTML = '<div class="loading-spinner"><div class="spinner"></div> Processing batch...</div>';

  const form = new FormData();
  form.append('file', file);

  try {
    const result = await apiPost('/api/batch', form);
    const s = result.summary || {};
    resultDiv.innerHTML = `
      <div class="stats-grid">
        <div class="stat-card" style="--stat-color: var(--accent-blue)">
          <div class="stat-label">Total</div><div class="stat-value">${s.total || 0}</div>
        </div>
        <div class="stat-card" style="--stat-color: var(--accent-green)">
          <div class="stat-label">OK</div><div class="stat-value">${s.ok || 0}</div>
        </div>
        <div class="stat-card" style="--stat-color: var(--accent-red)">
          <div class="stat-label">NG</div><div class="stat-value">${s.ng || 0}</div>
        </div>
        <div class="stat-card" style="--stat-color: var(--accent-amber)">
          <div class="stat-label">Undetermined</div><div class="stat-value">${s.undetermined || 0}</div>
        </div>
      </div>
      <div class="card">
        <div class="card-title">Per-Image Results</div>
        <div style="overflow-x:auto">
          <table class="results-table">
            <thead><tr><th>Sample ID</th><th>Code Type</th><th>Decoded</th><th>Status</th><th>Decision</th><th>Latency</th></tr></thead>
            <tbody>${(result.results || []).map(r => `
              <tr>
                <td style="font-family:'JetBrains Mono',monospace;font-size:0.78rem">${r.sample_id}</td>
                <td>${r.code_type}</td>
                <td>${truncate(r.predicted_code)}</td>
                <td>${statusBadgeHtml(r.decode_status)}</td>
                <td>${badgeHtml(r.decision)}</td>
                <td style="font-size:0.72rem;color:var(--text-muted)">${latencyStr(r.latency_ms)}</td>
              </tr>`).join('')}
            </tbody>
          </table>
        </div>
      </div>`;
    showToast(`Batch complete: ${s.ok} OK, ${s.ng} NG`, 'success');
  } catch (e) {
    resultDiv.innerHTML = `<div class="card"><p style="color:var(--accent-red)">Error: ${e.message}</p></div>`;
    showToast('Batch processing failed', 'error');
  }
}

// ==========================================
// Results Page
// ==========================================
async function renderResults(el) {
  el.innerHTML = `
    <div class="page">
      <div class="page-header" style="display:flex;justify-content:space-between;align-items:flex-start">
        <div>
          <h2>Inspection Log</h2>
          
        </div>
        <div style="display:flex;gap:8px;margin-top:4px">
          <button class="btn btn-sm btn-secondary" onclick="downloadCSV()" title="Export all results">Export CSV</button>
          <button class="btn btn-sm btn-secondary" onclick="downloadCSV(true)" title="Export NG only">Export NG CSV</button>
          <button class="btn btn-sm btn-secondary" onclick="downloadPDF()" title="Open printable report"> Report</button>
        </div>
      </div>
      <div class="page-body">
        <div class="loading-spinner" id="results-loading"><div class="spinner"></div> Loading results...</div>
        <div id="results-content" style="display:none"></div>
      </div>
    </div>`;

  try {
    const data = await apiGet('/api/results');
    document.getElementById('results-loading').style.display = 'none';
    const container = document.getElementById('results-content');
    container.style.display = 'block';

    if (!data.results || data.results.length === 0) {
      container.innerHTML = `<div class="empty-state"><div class="title">No Results Yet</div></div>`;
      return;
    }

    container.innerHTML = `
      <div class="card">
        <div class="card-title">▤ ${data.count} Records</div>
        <div style="overflow-x:auto;max-height:600px;overflow-y:auto">
          <table class="results-table">
            <thead><tr><th>Sample ID</th><th>Customer</th><th>Code</th><th>Decoded</th><th>Status</th><th>Decision</th><th>Grade</th><th>Decoder</th><th>Latency</th><th>Time</th></tr></thead>
            <tbody>${data.results.map(r => `
              <tr>
                <td style="font-family:'JetBrains Mono',monospace;font-size:0.78rem"><a href="#" class="result-link" onclick="event.preventDefault();showResultDetail('${r.sample_id}')">${r.sample_id}</a></td>
                <td>${r.customer_id}</td>
                <td>${r.code_type}</td>
                <td style="max-width:320px;word-break:break-all;font-size:0.78rem" title="${(r.predicted_code||'').replace(/"/g,'&quot;')}">${r.predicted_code || '—'}</td>
                <td>${statusBadgeHtml(r.decode_status)}</td>
                <td>${badgeHtml(r.decision)}</td>
                <td>${gradeBadgeHtml(r.quality_grade)}</td>
                <td style="font-size:0.75rem;color:var(--text-muted)">${r.decoder_backend || '—'}</td>
                <td class="mono">${latencyStr(r.latency_ms)}</td>
                <td style="font-size:0.72rem;color:var(--text-muted)">${new Date(r.timestamp).toLocaleString()}</td>
              </tr>`).join('')}
            </tbody>
          </table>
        </div>
      </div>`;
  } catch (e) {
    document.getElementById('results-loading').innerHTML = `<p style="color:var(--accent-red)">Error loading results</p>`;
  }
}

// ==========================================
// NG Attention Queue
// ==========================================
async function renderNGReview(el) {
  el.innerHTML = `
    <div class="page">
      <div class="page-header" style="display:flex;justify-content:space-between;align-items:flex-start">
        <div>
          <h2>NG Attention Queue</h2>
          
        </div>
        <div style="display:flex;gap:8px;margin-top:4px">
          <button class="btn btn-sm btn-secondary" id="ng-view-toggle" title="Switch view">Table View</button>
          <button class="btn btn-sm btn-secondary" onclick="downloadCSV(true)">Export NG</button>
          <button class="btn btn-sm" style="background:var(--accent-red);color:white" onclick="clearAllNG().then(()=>{location.hash='#/ng-review';renderNGReview(document.getElementById('page-content'))})">Clear All</button>
        </div>
      </div>
      <div class="page-body">
        <div class="loading-spinner" id="ng-loading"><div class="spinner"></div> Loading NG cases...</div>
        <div id="ng-content" style="display:none"></div>
      </div>
    </div>`;

  try {
    const data = await apiGet('/api/results/ng');
    document.getElementById('ng-loading').style.display = 'none';
    const container = document.getElementById('ng-content');
    container.style.display = 'block';

    if (!data.results || data.results.length === 0) {
      container.innerHTML = `<div class="empty-state"><div class="title">No NG Cases</div></div>`;
      return;
    }

    // Sort newest first
    const results = data.results.sort((a, b) => new Date(b.timestamp) - new Date(a.timestamp));

    // ── Compute failure category stats ──
    const failureStats = {};
    results.forEach(r => {
      const reason = r.failure_reason || r.decode_status || 'Unknown';
      failureStats[reason] = (failureStats[reason] || 0) + 1;
    });
    const avgLatency = (results.reduce((s, r) => s + (r.latency_ms || 0), 0) / results.length).toFixed(1);

    // ── Summary stats bar ──
    const statsHtml = `
      <div class="card" style="margin-bottom:16px">
        <div style="display:flex;gap:20px;flex-wrap:wrap;align-items:center;padding:8px 0">
          <div style="display:flex;align-items:center;gap:6px">
            <span class="badge badge-ng" style="font-size:0.85rem;padding:6px 16px">⚠ ${data.count} Failed</span>
          </div>
          <div style="font-size:0.82rem;color:var(--text-muted)">Avg Latency: <strong style="color:var(--text-primary)">${avgLatency}ms</strong></div>
          <div style="flex:1"></div>
          <div style="display:flex;gap:6px;flex-wrap:wrap">
            ${Object.entries(failureStats).map(([reason, count]) =>
              `<span style="background:rgba(255,23,68,.1);color:#ff5252;border:1px solid rgba(255,23,68,.2);padding:3px 10px;border-radius:12px;font-size:0.72rem;cursor:pointer" class="ng-filter-chip" data-reason="${reason}">${reason}: ${count}</span>`
            ).join('')}
          </div>
        </div>
      </div>`;

    // ── Gallery view (default) ──
    function buildGalleryCard(r) {
      const imgUrl = '/api/results/' + encodeURIComponent(r.sample_id) + '/image';
      const gradeHtml = r.quality_grade ? gradeBadgeHtml(r.quality_grade) : '';
      const timeStr = new Date(r.timestamp).toLocaleString();
      const reason = r.failure_reason || 'Decode failed: ' + r.decode_status;
      const dataReason = (r.failure_reason || r.decode_status || 'Unknown').replace(/"/g, '&quot;');
      return '<div class="ng-card" data-reason="' + dataReason + '" style="cursor:pointer;transition:transform .2s,box-shadow .2s" onmouseenter="this.style.transform=\'translateY(-4px)\';this.style.boxShadow=\'0 8px 24px rgba(0,0,0,.3)\'" onmouseleave="this.style.transform=\'\';this.style.boxShadow=\'\'">'
        + '<div class="ng-card-image" onclick="showResultDetail(\'' + r.sample_id + '\')">'
        + '<img src="' + imgUrl + '" alt="' + r.sample_id + '" style="width:100%;height:100%;object-fit:contain;border-radius:8px 8px 0 0;background:var(--bg-input)" onerror="this.outerHTML=\'<div style=\\\'text-align:center;color:var(--accent-red);font-size:0.8rem;padding:20px\\\'><div style=\\\'font-size:2rem;margin-bottom:8px\\\'>⚠</div>Image unavailable</div>\'" />'
        + '</div>'
        + '<div class="ng-card-body">'
        + '<div style="display:flex;justify-content:space-between;align-items:center;margin-bottom:6px">'
        + '<div class="sample-id" style="cursor:pointer;color:var(--accent-cyan)" onclick="showResultDetail(\'' + r.sample_id + '\')">' + r.sample_id + '</div>'
        + gradeHtml
        + '</div>'
        + '<div class="failure-reason">' + reason + '</div>'
        + '<div style="margin-top:6px;font-size:0.7rem;color:var(--text-muted)">' + r.customer_id + ' • ' + latencyStr(r.latency_ms) + ' • ' + timeStr + '</div>'
        + '<div style="display:flex;gap:6px;margin-top:10px;border-top:1px solid rgba(148,163,184,.1);padding-top:10px">'
        + '<button class="btn btn-sm btn-secondary" style="flex:1;font-size:0.72rem;justify-content:center" onclick="event.stopPropagation();showResultDetail(\'' + r.sample_id + '\')" title="View details">Detail</button>'
        + '<button class="btn btn-sm btn-secondary" style="flex:1;font-size:0.72rem;justify-content:center" onclick="event.stopPropagation();reInspectNG(\'' + r.sample_id + '\',this)" title="Re-run inspection">⟳ Re-Inspect</button>'
        + '<button class="btn btn-sm" style="font-size:0.72rem;color:var(--accent-red)" onclick="event.stopPropagation();deleteNGItem(\'' + r.sample_id + '\');this.closest(\'.ng-card\').style.opacity=\'0\';setTimeout(()=>this.closest(\'.ng-card\').remove(),300)" title="Delete">✕</button>'
        + '</div></div></div>';
    }

    const galleryHtml = '<div id="ng-gallery-view" class="ng-gallery">' + results.map(buildGalleryCard).join('') + '</div>';

    // ── Table view ──
    function buildTableRow(r) {
      const imgUrl = '/api/results/' + encodeURIComponent(r.sample_id) + '/image';
      const dataReason = (r.failure_reason || r.decode_status || 'Unknown').replace(/"/g, '&quot;');
      return '<tr data-reason="' + dataReason + '">'
        + '<td style="font-family:\'JetBrains Mono\',monospace;font-size:0.78rem"><a href="#" class="result-link" onclick="event.preventDefault();showResultDetail(\'' + r.sample_id + '\')">' + r.sample_id + '</a></td>'
        + '<td><img src="' + imgUrl + '" style="width:48px;height:48px;object-fit:cover;border-radius:6px;background:var(--bg-input)" onerror="this.style.display=\'none\'"/></td>'
        + '<td>' + r.code_type + '</td>'
        + '<td style="font-size:0.78rem;color:var(--accent-red)">' + (r.failure_reason || 'Decode: ' + r.decode_status) + '</td>'
        + '<td>' + gradeBadgeHtml(r.quality_grade) + '</td>'
        + '<td class="mono">' + latencyStr(r.latency_ms) + '</td>'
        + '<td style="font-size:0.72rem;color:var(--text-muted)">' + new Date(r.timestamp).toLocaleString() + '</td>'
        + '<td style="text-align:center"><div style="display:flex;gap:4px;justify-content:center">'
        + '<button class="btn btn-sm btn-secondary" style="font-size:0.7rem" onclick="showResultDetail(\'' + r.sample_id + '\')" title="View">⊕</button>'
        + '<button class="btn btn-sm btn-secondary" style="font-size:0.7rem" onclick="reInspectNG(\'' + r.sample_id + '\',this)" title="Re-Inspect">⟳</button>'
        + '<button class="btn btn-sm" style="font-size:0.7rem;color:var(--accent-red)" onclick="deleteNGItem(\'' + r.sample_id + '\');this.closest(\'tr\').remove()" title="Delete">✕</button>'
        + '</div></td></tr>';
    }

    const tableHtml = '<div id="ng-table-view" style="display:none"><div class="card"><div style="overflow-x:auto;max-height:600px;overflow-y:auto">'
      + '<table class="results-table"><thead><tr><th>Sample ID</th><th>Image</th><th>Code</th><th>Failure Reason</th><th>Grade</th><th>Latency</th><th>Time</th><th style="text-align:center">Actions</th></tr></thead>'
      + '<tbody>' + results.map(buildTableRow).join('') + '</tbody></table></div></div></div>';

    container.innerHTML = statsHtml + galleryHtml + tableHtml;

    // ── View toggle ──
    let isTableView = false;
    document.getElementById('ng-view-toggle').addEventListener('click', () => {
      isTableView = !isTableView;
      document.getElementById('ng-gallery-view').style.display = isTableView ? 'none' : '';
      document.getElementById('ng-table-view').style.display = isTableView ? 'block' : 'none';
      document.getElementById('ng-view-toggle').textContent = isTableView ? 'Gallery View' : 'Table View';
    });

    // ── Filter chips ──
    document.querySelectorAll('.ng-filter-chip').forEach(chip => {
      chip.addEventListener('click', () => {
        const reason = chip.getAttribute('data-reason');
        const isActive = chip.classList.toggle('ng-chip-active');
        if (isActive) {
          chip.style.background = 'rgba(255,23,68,.35)';
          chip.style.borderColor = '#ff1744';
          // Hide non-matching cards & rows
          document.querySelectorAll('.ng-card, #ng-table-view tbody tr').forEach(el => {
            const elReason = el.getAttribute('data-reason');
            el.style.display = elReason === reason ? '' : 'none';
          });
        } else {
          chip.style.background = 'rgba(255,23,68,.1)';
          chip.style.borderColor = 'rgba(255,23,68,.2)';
          // Show all
          document.querySelectorAll('.ng-card, #ng-table-view tbody tr').forEach(el => {
            el.style.display = '';
          });
        }
        // Deactivate other chips
        document.querySelectorAll('.ng-filter-chip').forEach(c => {
          if (c !== chip) {
            c.classList.remove('ng-chip-active');
            c.style.background = 'rgba(255,23,68,.1)';
            c.style.borderColor = 'rgba(255,23,68,.2)';
          }
        });
      });
    });

  } catch (e) {
    document.getElementById('ng-loading').innerHTML = `<p style="color:var(--accent-red)">Error loading NG cases</p>`;
  }
}

// Re-inspect a NG item using its stored image
async function reInspectNG(sampleId, btn) {
  const origText = btn.textContent;
  btn.textContent = '⏳...';
  btn.disabled = true;
  try {
    // Get the image URL and pass it to the single inspect endpoint
    const imgRes = await fetch('/api/results/' + encodeURIComponent(sampleId) + '/image');
    if (!imgRes.ok) { showToast('Image not found for re-inspect', 'error'); return; }
    const blob = await imgRes.blob();
    const fd = new FormData();
    fd.append('file', blob, sampleId + '.png');
    const result = await apiPost('/api/inspect', fd);
    if (result.decision === 'OK') {
      showToast('✓ Re-inspect: ' + sampleId + ' → OK!', 'success');
      btn.textContent = '✓ OK';
      btn.style.color = '#00c853';
    } else {
      showToast('Re-inspect: ' + sampleId + ' → still NG', 'error');
      btn.textContent = '✗ NG';
      btn.style.color = '#ff1744';
    }
  } catch (e) {
    showToast('Re-inspect failed: ' + e.message, 'error');
    btn.textContent = origText;
  }
  btn.disabled = false;
}

// ==========================================
// Benchmark Page
// ==========================================
async function renderBenchmark(el) {
  el.innerHTML = `
    <div class="page">
      <div class="page-header">
        <h2>Benchmark Report</h2>
        
      </div>
      <div class="page-body">
        <div class="loading-spinner" id="bench-loading"><div class="spinner"></div> Loading benchmark...</div>
        <div id="bench-content" style="display:none"></div>
      </div>
    </div>`;

  try {
    const data = await apiGet('/api/benchmark/summary');
    document.getElementById('bench-loading').style.display = 'none';
    const container = document.getElementById('bench-content');
    container.style.display = 'block';

    if (data.status === 'no_benchmark') {
      container.innerHTML = `<div class="empty-state"><div class="title">No Benchmark Yet</div></div>`;
      return;
    }

    const s = data.summary || {};
    const total = s.total_samples || 0;
    const okCount = s.decision_ok || 0;
    const ngCount = s.decision_ng || 0;
    const undCount = s.decision_undetermined || 0;
    const decodeRate = ((s.decode_rate || 0) * 100).toFixed(1);
    const okRate = ((s.ok_rate || 0) * 100).toFixed(1);
    const accuracy = ((s.accuracy || 0) * 100).toFixed(1);
    const avgLat = (s.avg_latency_ms || 0).toFixed(1);
    const p95Lat = (s.p95_latency_ms || 0).toFixed(1);
    const cats = s.category_breakdown || [];
    const perSample = data.per_sample || [];

    // ── Compute latency buckets from per_sample ──
    const buckets = [
      { label: '0–2ms', min: 0, max: 2, count: 0 },
      { label: '2–5ms', min: 2, max: 5, count: 0 },
      { label: '5–10ms', min: 5, max: 10, count: 0 },
      { label: '10ms+', min: 10, max: Infinity, count: 0 },
    ];
    let hasLatency = false;
    perSample.forEach(r => {
      if (r.latency_ms != null) {
        hasLatency = true;
        const ms = r.latency_ms;
        for (const b of buckets) {
          if (ms >= b.min && ms < b.max) { b.count++; break; }
        }
      }
    });
    const maxBucket = Math.max(...buckets.map(b => b.count), 1);

    // ── Find worst category ──
    let worstCat = '—';
    if (cats.length > 0) {
      const worst = cats.reduce((a, b) => (a.decode_rate < b.decode_rate ? a : b));
      worstCat = `${worst.category} (${(worst.decode_rate * 100).toFixed(0)}%)`;
    }

    // ── SVG Donut for OK/NG ──
    const donutSize = 160;
    const strokeW = 22;
    const radius = (donutSize - strokeW) / 2;
    const circ = 2 * Math.PI * radius;
    const okPct = total > 0 ? okCount / total : 0;
    const ngPct = total > 0 ? ngCount / total : 0;
    const okArc = circ * okPct;
    const ngArc = circ * ngPct;
    const undArc = circ - okArc - ngArc;

    const donutSvg = `
      <svg width="${donutSize}" height="${donutSize}" viewBox="0 0 ${donutSize} ${donutSize}" style="transform:rotate(-90deg)">
        <circle cx="${donutSize/2}" cy="${donutSize/2}" r="${radius}" fill="none" stroke="rgba(255,255,255,0.06)" stroke-width="${strokeW}"/>
        <circle cx="${donutSize/2}" cy="${donutSize/2}" r="${radius}" fill="none" stroke="var(--accent-green)" stroke-width="${strokeW}"
          stroke-dasharray="${okArc} ${circ - okArc}" stroke-dashoffset="0" stroke-linecap="round"/>
        <circle cx="${donutSize/2}" cy="${donutSize/2}" r="${radius}" fill="none" stroke="var(--accent-red)" stroke-width="${strokeW}"
          stroke-dasharray="${ngArc} ${circ - ngArc}" stroke-dashoffset="${-okArc}" stroke-linecap="round"/>
        ${undCount > 0 ? `<circle cx="${donutSize/2}" cy="${donutSize/2}" r="${radius}" fill="none" stroke="var(--accent-amber)" stroke-width="${strokeW}"
          stroke-dasharray="${undArc} ${circ - undArc}" stroke-dashoffset="${-(okArc + ngArc)}" stroke-linecap="round"/>` : ''}
      </svg>`;

    // ── Category bars HTML ──
    const catBarsHtml = cats.length > 0 ? cats.map(c => {
      const pct = (c.decode_rate * 100).toFixed(0);
      const color = c.decode_rate >= 0.9 ? 'var(--accent-green)' : c.decode_rate >= 0.6 ? 'var(--accent-amber)' : 'var(--accent-red)';
      return `
        <div style="display:flex;align-items:center;gap:10px;margin-bottom:8px">
          <span style="width:90px;font-size:0.8rem;color:var(--text-secondary);text-align:right;font-family:'JetBrains Mono',monospace">${c.category}</span>
          <div style="flex:1;height:24px;background:rgba(255,255,255,0.04);border-radius:4px;overflow:hidden;position:relative">
            <div style="height:100%;width:${pct}%;background:${color};border-radius:4px;transition:width 0.8s ease;display:flex;align-items:center;justify-content:flex-end;padding-right:8px">
              <span style="font-size:0.7rem;font-weight:600;color:#fff;text-shadow:0 1px 2px rgba(0,0,0,0.5)">${pct}%</span>
            </div>
          </div>
          <span style="width:60px;font-size:0.7rem;color:var(--text-secondary)">${c.decode_success}/${c.total}</span>
        </div>`;
    }).join('') : '<div style="color:var(--text-secondary);font-size:0.85rem;text-align:center;padding:20px">No category data in this benchmark</div>';

    // ── Latency histogram HTML ──
    const latHistHtml = hasLatency ? buckets.map(b => {
      const pct = maxBucket > 0 ? (b.count / maxBucket * 100) : 0;
      const avgMs = parseFloat(avgLat);
      const isAvgBucket = avgMs >= b.min && avgMs < b.max;
      const barColor = isAvgBucket ? 'var(--accent-cyan)' : 'rgba(255,255,255,0.15)';
      return `
        <div style="display:flex;flex-direction:column;align-items:center;flex:1;gap:4px">
          <div style="width:100%;height:120px;display:flex;align-items:flex-end;justify-content:center">
            <div style="width:70%;height:${Math.max(pct, 3)}%;background:${barColor};border-radius:4px 4px 0 0;transition:height 0.6s ease;position:relative;min-height:4px">
              ${b.count > 0 ? `<span style="position:absolute;top:-18px;left:50%;transform:translateX(-50%);font-size:0.7rem;font-weight:600;color:var(--text-primary)">${b.count}</span>` : ''}
            </div>
          </div>
          <span style="font-size:0.65rem;color:var(--text-secondary);white-space:nowrap">${b.label}</span>
          ${isAvgBucket ? '<span style="font-size:0.55rem;color:var(--accent-cyan)">▲ avg</span>' : ''}
        </div>`;
    }).join('') : '<div style="color:var(--text-secondary);font-size:0.85rem;text-align:center;padding:30px">No latency data available</div>';

    container.innerHTML = `
      <!-- Summary stat cards -->
      <div class="stats-grid">
        <div class="stat-card" style="--stat-color: var(--accent-blue)">
          <div class="stat-label">Total Images</div><div class="stat-value">${total}</div>
        </div>
        <div class="stat-card ${kpiTier(s.decode_rate, 0.9, 0.7)}" style="--stat-color: var(--accent-cyan)">
          <div class="stat-label">Read Rate</div><div class="stat-value">${decodeRate}%</div>
          <div class="stat-detail">${s.decode_success} / ${total}</div>
        </div>
        <div class="stat-card" style="--stat-color: var(--accent-green)">
          <div class="stat-label">Avg Latency</div><div class="stat-value">${avgLat}ms</div>
          <div class="stat-detail">P95: ${p95Lat}ms</div>
        </div>
        <div class="stat-card ${kpiTier(s.accuracy, 0.9, 0.7)}" style="--stat-color: var(--accent-purple)">
          <div class="stat-label">Worst Category</div><div class="stat-value" style="font-size:1rem">${worstCat}</div>
        </div>
      </div>

      <!-- Charts row: Donut + Latency Histogram -->
      <div style="display:grid;grid-template-columns:1fr 1fr;gap:16px;margin-bottom:16px">
        <div class="card">
          <div class="card-title">Decode Rate</div>
          <div style="display:flex;align-items:center;justify-content:center;gap:24px;padding:16px 0">
            <div style="position:relative;width:${donutSize}px;height:${donutSize}px">
              ${donutSvg}
              <div style="position:absolute;top:50%;left:50%;transform:translate(-50%,-50%);text-align:center">
                <div style="font-size:1.5rem;font-weight:700;color:var(--text-primary)">${decodeRate}%</div>
                <div style="font-size:0.65rem;color:var(--text-secondary)">Read Rate</div>
              </div>
            </div>
            <div style="display:flex;flex-direction:column;gap:8px">
              <div style="display:flex;align-items:center;gap:6px">
                <span style="width:10px;height:10px;border-radius:50%;background:var(--accent-green)"></span>
                <span style="font-size:0.8rem;color:var(--text-secondary)">OK: ${okCount}</span>
              </div>
              <div style="display:flex;align-items:center;gap:6px">
                <span style="width:10px;height:10px;border-radius:50%;background:var(--accent-red)"></span>
                <span style="font-size:0.8rem;color:var(--text-secondary)">NG: ${ngCount}</span>
              </div>
              ${undCount > 0 ? `<div style="display:flex;align-items:center;gap:6px">
                <span style="width:10px;height:10px;border-radius:50%;background:var(--accent-amber)"></span>
                <span style="font-size:0.8rem;color:var(--text-secondary)">Undet: ${undCount}</span>
              </div>` : ''}
            </div>
          </div>
        </div>

        <div class="card">
          <div class="card-title">Latency Distribution</div>
          <div style="display:flex;align-items:flex-end;gap:4px;padding:16px 12px">
            ${latHistHtml}
          </div>
        </div>
      </div>

      <!-- Category breakdown chart -->
      <div class="card" style="margin-bottom:16px">
        <div class="card-title">Per-Category Decode Rate</div>
        <div style="padding:12px 16px">
          ${catBarsHtml}
        </div>
      </div>

      <!-- Per-sample results table -->
      <div class="card">
        <div class="card-title">Per-Sample Results</div>
        <div style="overflow-x:auto;max-height:400px;overflow-y:auto">
          <table class="results-table">
            <thead><tr><th>Sample ID</th><th>Code</th><th>Decoded</th><th>GT</th><th>Match</th><th>Decision</th><th>Latency</th><th>Backend</th><th>Category</th></tr></thead>
            <tbody>${perSample.map(r => `
              <tr>
                <td style="font-family:'JetBrains Mono',monospace;font-size:0.75rem">${r.sample_id}</td>
                <td>${r.code_type}</td>
                <td>${truncate(r.predicted_code, 25)}</td>
                <td>${truncate(r.gt_code, 25)}</td>
                <td>${r.predicted_code && r.gt_code ? (r.predicted_code === r.gt_code ? '<span class="badge badge-ok">✓</span>' : '<span class="badge badge-ng">✗</span>') : '—'}</td>
                <td>${badgeHtml(r.decision)}</td>
                <td class="mono">${latencyStr(r.latency_ms)}</td>
                <td style="font-family:'JetBrains Mono',monospace;font-size:0.7rem;color:var(--accent-cyan)">${r.decoder_backend || r.metadata?.decoder_strategy || '—'}</td>
                <td>${r.category || '—'}</td>
              </tr>`).join('')}
            </tbody>
          </table>
        </div>
      </div>`;
  } catch (e) {
    document.getElementById('bench-loading').innerHTML = `<p style="color:var(--accent-red)">Error loading benchmark: ${e.message}</p>`;
  }
}

// ==========================================
// Settings Page
// ==========================================
async function renderSettings(el) {
  el.innerHTML = `
    <div class="page">
      <div class="page-header">
        <h2>Configuration</h2>
        
      </div>
      <div class="page-body">
        <div class="card">
          <div class="card-title">Customer Profiles</div>
          <div id="settings-profiles">Loading...</div>
        </div>
        <div class="card" style="margin-top:20px">
          <div class="card-title">OCR Settings</div>
          
          <div style="display:grid;grid-template-columns:repeat(auto-fill,minmax(200px,1fr));gap:12px">
            <label style="display:flex;align-items:center;gap:8px;font-size:0.85rem;cursor:pointer">
              <input type="checkbox" id="cfg-ocr-enabled" style="width:18px;height:18px;accent-color:#22d3ee"> Enable OCR
            </label>
            <div>
              <label style="font-size:0.75rem;color:var(--text-muted);display:block;margin-bottom:4px">Language</label>
              <select id="cfg-ocr-lang" style="background:var(--bg-card-inner);color:var(--text-primary);border:1px solid var(--border-card);border-radius:8px;padding:6px 10px;width:100%;font-size:0.85rem">
                <option value="eng">English</option>
                <option value="vie">Vietnamese</option>
                <option value="chi_sim">Chinese Simplified</option>
                <option value="jpn">Japanese</option>
              </select>
            </div>
            <div>
              <label style="font-size:0.75rem;color:var(--text-muted);display:block;margin-bottom:4px">PSM Mode</label>
              <select id="cfg-ocr-psm" style="background:var(--bg-card-inner);color:var(--text-primary);border:1px solid var(--border-card);border-radius:8px;padding:6px 10px;width:100%;font-size:0.85rem">
                <option value="3">3 — Auto segmentation</option>
                <option value="6" selected>6 — Block of text</option>
                <option value="7">7 — Single line</option>
                <option value="8">8 — Single word</option>
                <option value="13">13 — Raw line</option>
              </select>
            </div>
          </div>
        </div>
        <div class="card" style="margin-top:20px">
          <div class="card-title">Code Grading (ISO/IEC)</div>
          
          <div style="display:grid;grid-template-columns:repeat(auto-fill,minmax(200px,1fr));gap:12px">
            <label style="display:flex;align-items:center;gap:8px;font-size:0.85rem;cursor:pointer">
              <input type="checkbox" id="cfg-grading-enabled" style="width:18px;height:18px;accent-color:#22d3ee"> Enable Grading
            </label>
            <div>
              <label style="font-size:0.75rem;color:var(--text-muted);display:block;margin-bottom:4px">Standard</label>
              <select id="cfg-grading-standard" style="background:var(--bg-card-inner);color:var(--text-primary);border:1px solid var(--border-card);border-radius:8px;padding:6px 10px;width:100%;font-size:0.85rem">
                <option value="iso_15415">ISO 15415 (2D: QR/DataMatrix)</option>
                <option value="iso_15416">ISO 15416 (1D: Barcode)</option>
              </select>
            </div>
            <div>
              <label style="font-size:0.75rem;color:var(--text-muted);display:block;margin-bottom:4px">Min Acceptable Grade</label>
              <select id="cfg-grading-min" style="background:var(--bg-card-inner);color:var(--text-primary);border:1px solid var(--border-card);border-radius:8px;padding:6px 10px;width:100%;font-size:0.85rem">
                <option value="A">A (Excellent)</option>
                <option value="B">B (Good)</option>
                <option value="C" selected>C (Acceptable)</option>
                <option value="D">D (Poor)</option>
                <option value="F">F (Fail)</option>
              </select>
            </div>
          </div>
        </div>
        <div class="card" style="margin-top:20px">
          <div class="card-title">Advanced Preprocessing</div>
          
          <div style="display:grid;grid-template-columns:repeat(auto-fill,minmax(180px,1fr));gap:10px">
            <label style="display:flex;align-items:center;gap:8px;font-size:0.85rem;cursor:pointer">
              <input type="checkbox" id="cfg-pp-adaptive" style="width:18px;height:18px;accent-color:#22d3ee"> Adaptive Threshold
            </label>
            <label style="display:flex;align-items:center;gap:8px;font-size:0.85rem;cursor:pointer">
              <input type="checkbox" id="cfg-pp-sharpen" style="width:18px;height:18px;accent-color:#22d3ee"> Sharpen
            </label>
            <label style="display:flex;align-items:center;gap:8px;font-size:0.85rem;cursor:pointer">
              <input type="checkbox" id="cfg-pp-deskew" style="width:18px;height:18px;accent-color:#22d3ee"> Auto Deskew
            </label>
            <label style="display:flex;align-items:center;gap:8px;font-size:0.85rem;cursor:pointer">
              <input type="checkbox" id="cfg-pp-contrast" style="width:18px;height:18px;accent-color:#22d3ee"> Contrast Stretch
            </label>
          </div>
        </div>
        <div class="card" style="margin-top:20px">
          <div class="card-title"> MES/ERP Export</div>
          
          <button class="btn btn-primary" id="btn-mes-export">Export to File</button>
          <div id="mes-export-result" style="margin-top:12px"></div>
        </div>
      </div>
    </div>`;

  // Load profiles
  try {
    const data = await apiGet('/api/config/profiles');
    const container = document.getElementById('settings-profiles');
    const profiles = Object.entries(data.profiles || {});
    container.innerHTML = profiles.map(([id, p]) => `
      <div style="display:flex;align-items:center;justify-content:space-between;padding:12px 0;border-bottom:1px solid var(--border-card)">
        <div>
          <div style="font-weight:600;font-size:0.9rem">${p.customer_id} ${id === data.active ? '<span class="badge badge-ok">Active</span>' : ''}</div>
          
        </div>
        ${id !== data.active ? `<button class="btn btn-secondary btn-sm" onclick="activateProfile('${id}')">Activate</button>` : ''}
      </div>
    `).join('');
  } catch (e) {
    document.getElementById('settings-profiles').textContent = 'Error loading profiles';
  }

  // MES export
  document.getElementById('btn-mes-export').addEventListener('click', async () => {
    try {
      const result = await apiPostJson('/api/mes/export', {});
      document.getElementById('mes-export-result').innerHTML = `<div class="toast success" style="position:static;animation:none">✓ Exported ${result.records_count || 0} records to ${result.path || 'file'}</div>`;
      showToast('MES export complete', 'success');
    } catch (e) {
      showToast('Export failed', 'error');
    }
  });

  // ── Load & wire OCR / Grading / Preprocessing settings ──
  try {
    const cfg = await apiGet('/api/config/settings');

    // Populate OCR controls
    document.getElementById('cfg-ocr-enabled').checked = cfg.ocr.enabled;
    document.getElementById('cfg-ocr-lang').value = cfg.ocr.language;
    document.getElementById('cfg-ocr-psm').value = String(cfg.ocr.psm);

    // Populate Grading controls
    document.getElementById('cfg-grading-enabled').checked = cfg.grading.enabled;
    document.getElementById('cfg-grading-standard').value = cfg.grading.standard;
    document.getElementById('cfg-grading-min').value = cfg.grading.min_acceptable_grade;

    // Populate Preprocessing controls
    document.getElementById('cfg-pp-adaptive').checked = cfg.preprocessing.adaptive_threshold;
    document.getElementById('cfg-pp-sharpen').checked = cfg.preprocessing.sharpen;
    document.getElementById('cfg-pp-deskew').checked = cfg.preprocessing.deskew;
    document.getElementById('cfg-pp-contrast').checked = cfg.preprocessing.contrast_stretch;
  } catch (e) {
    console.warn('Failed to load settings:', e);
  }

  // Helper: send partial update
  async function patchSettings(payload) {
    try {
      await apiPatch('/api/config/settings', payload);
      showToast('Settings saved', 'success');
    } catch (e) {
      showToast('Failed to save settings', 'error');
    }
  }

  // OCR change handlers
  document.getElementById('cfg-ocr-enabled').addEventListener('change', (e) => {
    patchSettings({ ocr: { enabled: e.target.checked } });
  });
  document.getElementById('cfg-ocr-lang').addEventListener('change', (e) => {
    patchSettings({ ocr: { language: e.target.value } });
  });
  document.getElementById('cfg-ocr-psm').addEventListener('change', (e) => {
    patchSettings({ ocr: { psm: parseInt(e.target.value) } });
  });

  // Grading change handlers
  document.getElementById('cfg-grading-enabled').addEventListener('change', (e) => {
    patchSettings({ grading: { enabled: e.target.checked } });
  });
  document.getElementById('cfg-grading-standard').addEventListener('change', (e) => {
    patchSettings({ grading: { standard: e.target.value } });
  });
  document.getElementById('cfg-grading-min').addEventListener('change', (e) => {
    patchSettings({ grading: { min_acceptable_grade: e.target.value } });
  });

  // Preprocessing change handlers
  document.getElementById('cfg-pp-adaptive').addEventListener('change', (e) => {
    patchSettings({ preprocessing: { adaptive_threshold: e.target.checked } });
  });
  document.getElementById('cfg-pp-sharpen').addEventListener('change', (e) => {
    patchSettings({ preprocessing: { sharpen: e.target.checked } });
  });
  document.getElementById('cfg-pp-deskew').addEventListener('change', (e) => {
    patchSettings({ preprocessing: { deskew: e.target.checked } });
  });
  document.getElementById('cfg-pp-contrast').addEventListener('change', (e) => {
    patchSettings({ preprocessing: { contrast_stretch: e.target.checked } });
  });
}

async function activateProfile(profileId) {
  try {
    await apiPostJson(`/api/config/profiles/${profileId}/activate`, {});
    showToast(`Profile switched to: ${profileId}`, 'success');
    updateProfileBadge();
    renderSettings(document.getElementById('page-content'));
  } catch (e) {
    showToast('Failed to switch profile', 'error');
  }
}

async function updateProfileBadge() {
  try {
    const data = await apiGet('/api/config/profiles');
    const badge = document.getElementById('sidebar-profile-badge');
    if (badge) badge.textContent = data.active;
  } catch (e) {}
}

// ==========================================
// Adaptation Page
// ==========================================
async function renderAdaptation(el) {
  el.innerHTML = `
    <div class="page">
      <div class="page-header">
        <h2>⟳ Customer Adaptation</h2>
        
      </div>
      <div class="page-body">
        <div class="cockpit-grid">

          <!-- Upload & Configure -->
          <div class="card">
            <div class="card-title"> Upload Customer Dataset</div>
            <div id="adapt-upload-zone" style="border:2px dashed var(--border-card);border-radius:12px;padding:30px;text-align:center;cursor:pointer;transition:all .2s;margin-bottom:16px" ondragover="event.preventDefault();this.style.borderColor='var(--accent-blue)';this.style.background='rgba(56,189,248,.05)'" ondragleave="this.style.borderColor='var(--border-card)';this.style.background=''" ondrop="event.preventDefault();this.style.borderColor='var(--border-card)';this.style.background='';handleAdaptUpload(event.dataTransfer.files[0])">
              <div style="font-size:2rem;margin-bottom:8px"></div>
              <div style="font-size:.88rem;color:var(--text-primary);font-weight:600">Drop ZIP here or click to browse</div>
              
              <input type="file" id="adapt-file-input" accept=".zip" style="display:none" onchange="handleAdaptUpload(this.files[0])">
            </div>
            <div style="display:flex;gap:10px;flex-wrap:wrap">
              <div style="flex:1;min-width:150px">
                <label style="font-size:.72rem;color:var(--text-muted);display:block;margin-bottom:4px">Customer ID</label>
                <input type="text" id="adapt-customer-id" value="customer" placeholder="e.g. acme-corp" style="width:100%;padding:8px 12px;background:var(--bg-input);border:1px solid var(--border-card);border-radius:8px;color:var(--text-primary);font-size:.82rem">
              </div>
              <div style="flex:1;min-width:150px">
                <label style="font-size:.72rem;color:var(--text-muted);display:block;margin-bottom:4px">Branch</label>
                <select id="adapt-branch" style="width:100%;padding:8px 12px;background:var(--bg-input);border:1px solid var(--border-card);border-radius:8px;color:var(--text-primary);font-size:.82rem">
                  <option value="barcode_core">barcode_core (Active)</option>
                  <option value="text_ocr">text_ocr (Stub)</option>
                  <option value="localization">localization (Stub)</option>
                </select>
              </div>
            </div>
            <div id="adapt-validation-result" style="margin-top:16px"></div>
          </div>

          <!-- Actions & Progress -->
          <div class="card">
            <div class="card-title"> Adaptation Workflow</div>
            <div id="adapt-actions" style="display:flex;flex-direction:column;gap:10px">
              <button id="btn-adapt-validate" class="btn btn-secondary" disabled onclick="runAdaptValidate()" style="width:100%;justify-content:center;padding:10px">
                1. Validate Dataset
              </button>
              <button id="btn-adapt-run" class="btn btn-primary" disabled onclick="runAdaptation()" style="width:100%;justify-content:center;padding:10px">
                2. Run Adaptation
              </button>
              <div id="adapt-progress" style="display:none">
                <div style="display:flex;align-items:center;gap:8px;padding:12px;background:var(--bg-input);border-radius:8px">
                  <div class="spinner" style="width:18px;height:18px"></div>
                  <span id="adapt-progress-text" style="font-size:.82rem;color:var(--text-secondary)">Processing...</span>
                </div>
              </div>
            </div>
            <div id="adapt-result" style="margin-top:16px"></div>
          </div>

          <!-- Model Registry -->
          <div class="card cockpit-full">
            <div class="card-title">Model Registry</div>
            <div id="adapt-models">
              <div class="loading-spinner"><div class="spinner"></div> Loading models...</div>
            </div>
          </div>
        </div>
      </div>
    </div>`;

  // Click-to-upload handler
  document.getElementById('adapt-upload-zone').addEventListener('click', () => {
    document.getElementById('adapt-file-input').click();
  });

  // Load models
  _loadAdaptModels();
}

// -- Adaptation state --
let _adaptFile = null;
let _adaptManifestPath = null;

function handleAdaptUpload(file) {
  if (!file) return;
  _adaptFile = file;
  const zone = document.getElementById('adapt-upload-zone');
  zone.innerHTML = `
    <div style="font-size:1.5rem;margin-bottom:6px">✅</div>
    <div style="font-size:.88rem;color:var(--accent-green);font-weight:600">${file.name}</div>
    <div style="font-size:.72rem;color:var(--text-muted);margin-top:4px">${(file.size/1024/1024).toFixed(1)} MB — Ready to validate</div>`;
  document.getElementById('btn-adapt-validate').disabled = false;
  document.getElementById('adapt-validation-result').innerHTML = '';
  document.getElementById('adapt-result').innerHTML = '';
  showToast('Dataset uploaded: ' + file.name, 'success');
}

async function runAdaptValidate() {
  if (!_adaptFile) return;
  const btn = document.getElementById('btn-adapt-validate');
  btn.disabled = true;
  btn.textContent = 'Validating...';

  const formData = new FormData();
  formData.append('file', _adaptFile);

  try {
    const res = await fetch('/api/adaptation/validate', { method: 'POST', body: formData });
    const data = await res.json();

    const container = document.getElementById('adapt-validation-result');
    if (data.valid !== undefined) {
      _adaptManifestPath = data.manifest_path;
      const statusBadge = data.valid
        ? '<span class="badge badge-ok">VALID</span>'
        : '<span class="badge badge-ng">HAS WARNINGS</span>';

      container.innerHTML = `
        <div style="background:var(--bg-input);border-radius:8px;padding:14px;margin-top:8px">
          <div style="display:flex;justify-content:space-between;align-items:center;margin-bottom:10px">
            <span style="font-weight:600;font-size:.88rem;color:var(--text-primary)">Validation Result</span>
            ${statusBadge}
          </div>
          <div style="display:grid;grid-template-columns:repeat(3,1fr);gap:8px;font-size:.78rem">
            <div><span style="color:var(--text-muted)">Images:</span> <b>${data.count}</b></div>
            <div><span style="color:var(--text-muted)">GT:</span> <b>${((data.stats?.gt_coverage||0)*100).toFixed(0)}%</b></div>
            <div><span style="color:var(--text-muted)">Split:</span> <b>${data.stats?.train||0}/${data.stats?.val||0}/${data.stats?.test||0}</b></div>
          </div>
          ${data.issues && data.issues.length > 0 ? `
            <div style="margin-top:10px;max-height:80px;overflow-y:auto;font-size:.7rem;color:var(--accent-amber)">
              ${data.issues.map(i => '<div>' + i + '</div>').join('')}
            </div>` : ''}
        </div>`;

      document.getElementById('btn-adapt-run').disabled = false;
      showToast('Dataset validated: ' + data.count + ' images', 'success');
    } else {
      container.innerHTML = `<div style="color:var(--accent-red);font-size:.82rem;margin-top:8px">${data.error || 'Validation failed'}</div>`;
    }
  } catch (e) {
    document.getElementById('adapt-validation-result').innerHTML = `<div style="color:var(--accent-red);font-size:.82rem;margin-top:8px">Error: ${e.message}</div>`;
  }
  btn.disabled = false;
  btn.textContent = '1. Validate Dataset';
}

async function runAdaptation() {
  const btn = document.getElementById('btn-adapt-run');
  btn.disabled = true;
  btn.textContent = 'Running...';

  const progress = document.getElementById('adapt-progress');
  progress.style.display = 'block';
  document.getElementById('adapt-progress-text').textContent = 'Running 7-step adaptation workflow... This may take 10-30s.';

  const customerId = document.getElementById('adapt-customer-id').value || 'customer';
  const branch = document.getElementById('adapt-branch').value;

  const formData = new FormData();
  formData.append('customer_id', customerId);
  formData.append('branch', branch);
  if (_adaptManifestPath) formData.append('manifest_path', _adaptManifestPath);

  try {
    const res = await fetch('/api/adaptation/run', { method: 'POST', body: formData });
    const data = await res.json();
    progress.style.display = 'none';

    const container = document.getElementById('adapt-result');
    if (data.status === 'completed' && data.result) {
      const r = data.result;
      const delta = ((r.improvement || 0) * 100).toFixed(1);
      const deltaColor = r.improvement > 0 ? 'var(--accent-green)' : r.improvement < 0 ? 'var(--accent-red)' : 'var(--text-muted)';
      const deltaSign = r.improvement > 0 ? '+' : '';

      container.innerHTML = `
        <div style="background:var(--bg-input);border-radius:10px;padding:16px;border-left:3px solid var(--accent-green)">
          <div style="display:flex;justify-content:space-between;align-items:center;margin-bottom:12px">
            <span style="font-weight:700;font-size:.95rem;color:var(--accent-green)">Adaptation Complete</span>
            <span class="badge badge-ok">${r.model_id}</span>
          </div>
          <div style="display:grid;grid-template-columns:1fr 1fr 1fr;gap:10px;margin-bottom:14px">
            <div style="text-align:center;padding:10px;background:var(--bg-card);border-radius:8px">
              <div style="font-size:.68rem;color:var(--text-muted);margin-bottom:4px">Baseline</div>
              <div style="font-size:1.3rem;font-weight:700;color:var(--text-primary)">${((r.baseline_decode_rate||0)*100).toFixed(1)}%</div>
            </div>
            <div style="text-align:center;padding:10px;background:var(--bg-card);border-radius:8px">
              <div style="font-size:.68rem;color:var(--text-muted);margin-bottom:4px">Tuned</div>
              <div style="font-size:1.3rem;font-weight:700;color:var(--accent-green)">${((r.tuned_decode_rate||0)*100).toFixed(1)}%</div>
            </div>
            <div style="text-align:center;padding:10px;background:var(--bg-card);border-radius:8px">
              <div style="font-size:.68rem;color:var(--text-muted);margin-bottom:4px">Delta</div>
              <div style="font-size:1.3rem;font-weight:700;color:${deltaColor}">${deltaSign}${delta}%</div>
            </div>
          </div>
          <div style="display:flex;gap:8px;flex-wrap:wrap">
            ${r.report_path ? `<a href="/api/adaptation/report/${r.report_path}" target="_blank" class="btn btn-sm btn-primary" style="font-size:.76rem"> View Report</a>` : ''}
            ${r.model_id ? `<a href="/api/adaptation/export/${r.model_id}" class="btn btn-sm btn-secondary" style="font-size:.76rem"> Export Bundle</a>` : ''}
          </div>
        </div>`;

      // Refresh models
      _loadAdaptModels();
      showToast('Adaptation complete! Model: ' + r.model_id, 'success');
    } else {
      container.innerHTML = `<div style="color:var(--accent-red);font-size:.82rem">${data.error || 'Adaptation failed'}</div>`;
      showToast('Adaptation failed', 'error');
    }
  } catch (e) {
    progress.style.display = 'none';
    document.getElementById('adapt-result').innerHTML = `<div style="color:var(--accent-red);font-size:.82rem">Error: ${e.message}</div>`;
    showToast('Adaptation error', 'error');
  }
  btn.disabled = false;
  btn.textContent = '2. Run Adaptation';
}

async function _loadAdaptModels() {
  try {
    const data = await apiGet('/api/adaptation/models');
    const container = document.getElementById('adapt-models');
    if (!container) return;
    if (data.models && data.models.length > 0) {
      container.innerHTML = `
        <table class="results-table">
          <thead><tr><th>Model ID</th><th>Branch</th><th>Customer</th><th>Decode Rate</th><th>Accuracy</th><th>Actions</th></tr></thead>
          <tbody>${data.models.map(m => `
            <tr>
              <td class="mono">${m.model_id}</td>
              <td>${m.branch}</td>
              <td>${m.customer_id}</td>
              <td><span class="badge ${m.metrics?.decode_rate >= 0.9 ? 'badge-ok' : 'badge-ng'}">${((m.metrics?.decode_rate || 0)*100).toFixed(0)}%</span></td>
              <td>${((m.metrics?.accuracy || 0)*100).toFixed(0)}%</td>
              <td><a href="/api/adaptation/export/${m.model_id}" class="btn btn-sm btn-secondary" style="font-size:.68rem;padding:3px 8px"> Export</a></td>
            </tr>`).join('')}
          </tbody>
        </table>`;
    } else {
      container.innerHTML = '<div class="empty-state" style="padding:20px"><div class="title">No Models Yet</div></div>';
    }
  } catch (e) {
    const c = document.getElementById('adapt-models');
    if (c) c.innerHTML = '<div class="empty-state" style="padding:20px"><div class="title">Registry Not Available</div></div>';
  }
}

// ==========================================
// Camera Page — Premium Redesign
// ==========================================
let _cameraAutoScanPoll = null;

function renderCamera(container) {
  container.innerHTML = `
    <div class="page-header">
      <h2>Camera Inspect</h2>
      
    </div>

    <div class="cam2-layout">
      <!-- LEFT: Live Preview -->
      <div class="cam2-preview-col">
        <div class="cam2-preview-card">
          <div class="cam2-preview-header">
            <div class="cam2-header-left">
              <span class="cam2-live-dot" id="cam2-live-dot"></span>
              <span class="cam2-header-title" id="cam2-preview-title">Camera Preview</span>
            </div>
            <div class="cam2-header-right">
              <span class="cam2-resolution" id="cam2-resolution"></span>
            </div>
          </div>
          <div class="cam2-preview-area" id="cam2-preview-area">
            <div class="cam2-no-signal" id="cam2-no-signal">
              <div class="cam2-no-signal-icon">—</div>
              <div class="cam2-no-signal-title">No Camera Connected</div>
              
              <button class="cam2-btn cam2-btn-scan-devices" onclick="camDetectDevices()">Detect Cameras</button>
            </div>
            <div class="cam2-scan-overlay" id="cam2-scan-overlay" style="display:none">
              <div class="cam2-scan-line"></div>
            </div>
          </div>
        </div>
      </div>

      <!-- RIGHT: Controls -->
      <div class="cam2-controls-col">
        <!-- Devices -->
        <div class="cam2-card">
          <div class="cam2-card-header">
            <span>— Devices</span>
            <button class="cam2-btn-icon" onclick="camDetectDevices()" title="Refresh">⟳</button>
          </div>
          <div class="cam2-card-body" id="cam2-device-list">
            <div class="cam2-hint">Click "Detect Cameras" to find devices</div>
          </div>
        </div>

        <!-- Connection + Controls (combined) -->
        <div class="cam2-card" id="cam2-status-card">
          <div class="cam2-card-header">
            <span>Connection</span>
            <span id="cam2-status-badge" class="cam2-badge cam2-badge-off">Offline</span>
          </div>
          <div class="cam2-card-body" style="padding:8px 14px">
            <div class="cam2-status-grid" id="cam2-status-grid" style="gap:4px">
              <div class="cam2-stat"><span class="cam2-stat-label">Status</span><span class="cam2-stat-value" id="cam2-stat-status">—</span></div>
              <div class="cam2-stat"><span class="cam2-stat-label">Device</span><span class="cam2-stat-value" id="cam2-stat-device">—</span></div>
              <div class="cam2-stat"><span class="cam2-stat-label">Resolution</span><span class="cam2-stat-value" id="cam2-stat-res">—</span></div>
            </div>
            <button class="cam2-btn cam2-btn-disconnect" id="cam2-disconnect-btn" onclick="camDisconnect()" style="display:none;margin-top:6px">⏹ Disconnect</button>
          </div>
        </div>

        <!-- Scan Mode -->
        <div class="cam2-card">
          <div class="cam2-card-header"><span>Scan Mode</span></div>
          <div class="cam2-card-body" style="padding:8px 14px">
            <div class="cam2-scan-toggle-row" style="margin-bottom:4px">
              <div>
                <div class="cam2-toggle-label">Auto-Scan</div>
                
              </div>
              <label class="cam2-switch">
                <input type="checkbox" id="cam2-autoscan-toggle" onchange="camToggleAutoScan(this.checked)" disabled>
                <span class="cam2-slider"></span>
              </label>
            </div>
            <div class="cam2-autoscan-stats" id="cam2-autoscan-stats" style="display:none">
              <div class="cam2-stat"><span class="cam2-stat-label">Detections</span><span class="cam2-stat-value" id="cam2-scan-count">0</span></div>
            </div>
            <button class="cam2-btn cam2-btn-capture" id="cam2-capture-btn" onclick="camCapture()" disabled style="margin-top:6px">Capture & Inspect</button>
          </div>
        </div>

        <!-- Scan History -->
        <div class="cam2-card" style="flex:1;min-height:0">
          <div class="cam2-card-header">
            <span>History</span>
            <span class="cam2-hist-count" id="cam2-hist-count">0</span>
          </div>
          <div class="cam2-card-body cam2-history-body" style="max-height:280px;overflow-y:auto;padding:6px">
            <div id="cam2-history-list" class="cam2-history-list"></div>
          </div>
        </div>
      </div>
    </div>
  `;

  // Inject RTSP form into device card
  const deviceCard = document.querySelector('#cam2-device-list')?.closest('.cam2-card');
  if (deviceCard) {
    // Add IP camera button to header
    const hdr = deviceCard.querySelector('.cam2-card-header');
    if (hdr) {
      hdr.innerHTML = `<span>— Devices</span>
        <span style="display:flex;gap:4px">
          <button class="cam2-btn-icon" onclick="camShowRtspForm()" title="Add IP Camera"></button>
          <button class="cam2-btn-icon" onclick="camDetectDevices()" title="Refresh">⟳</button>
        </span>`;
    }
    // Append RTSP form
    const formDiv = document.createElement('div');
    formDiv.id = 'cam2-rtsp-form';
    formDiv.style.cssText = 'display:none;padding:10px 14px;border-top:1px solid rgba(255,255,255,0.05)';
    formDiv.innerHTML = `
      <div style="font-size:0.8rem;font-weight:600;margin-bottom:8px;color:rgba(255,255,255,0.7)"> Add IP Camera</div>
      <input id="cam2-rtsp-url" type="text" placeholder="rtsp://user:pass@192.168.1.100:554/stream"
             style="width:100%;padding:8px;border-radius:6px;border:1px solid rgba(255,255,255,0.12);background:rgba(0,0,0,0.3);color:white;font-size:0.82rem;margin-bottom:6px">
      <input id="cam2-rtsp-name" type="text" placeholder="Camera name (optional)"
             style="width:100%;padding:6px 8px;border-radius:6px;border:1px solid rgba(255,255,255,0.08);background:rgba(0,0,0,0.2);color:white;font-size:0.78rem;margin-bottom:8px">
      <div style="display:flex;gap:6px">
        <button class="cam2-btn-sm" onclick="camConnectRtsp()" style="flex:1;text-align:center">Connect</button>
        <button class="cam2-btn-sm" onclick="document.getElementById('cam2-rtsp-form').style.display='none'" style="opacity:0.6">Cancel</button>
      </div>`;
    deviceCard.appendChild(formDiv);
  }

  // Inject sound toggle into scan mode card
  const scanToggle = document.querySelector('#cam2-autoscan-toggle');
  if (scanToggle) {
    const scanBody = scanToggle.closest('.cam2-card-body');
    if (scanBody) {
      const soundRow = document.createElement('div');
      soundRow.className = 'cam2-scan-toggle-row';
      soundRow.style.marginBottom = '0';
      soundRow.innerHTML = `
        <div>
          <div class="cam2-toggle-label"> Alert Sound</div>
          
        </div>
        <label class="cam2-switch">
          <input type="checkbox" id="cam2-sound-toggle" ${ngAlert.enabled ? 'checked' : ''} onchange="ngAlert.enabled=this.checked">
          <span class="cam2-slider"></span>
        </label>`;
      // Insert after the auto-scan toggle row
      const firstToggleRow = scanBody.querySelector('.cam2-scan-toggle-row');
      if (firstToggleRow && firstToggleRow.nextSibling) {
        scanBody.insertBefore(soundRow, firstToggleRow.nextSibling);
      }
    }
  }

  // Auto-detect cameras on page load
  camDetectDevices();
  camCheckStatus();

  // Reparent persistent camera stream into preview area ONLY if it has a valid src
  const persistStream = document.getElementById('persistent-cam-stream');
  const previewArea = document.getElementById('cam2-preview-area');
  if (persistStream && previewArea && persistStream.src && persistStream.src.includes('/api/camera/stream')) {
    // Stream is active — move it into the preview area
    const overlay = document.getElementById('cam2-scan-overlay');
    if (overlay) previewArea.insertBefore(persistStream, overlay);
    else previewArea.appendChild(persistStream);
    // Refresh MJPEG stream URL to restart the connection (browser stalls MJPEG when img is hidden)
    persistStream.src = '/api/camera/stream?t=' + Date.now();
    persistStream.style.display = 'block';
    const noSignal = document.getElementById('cam2-no-signal');
    if (noSignal) noSignal.style.display = 'none';
  }
}

// ---- Device Detection ----

async function camDetectDevices() {
  const list = document.getElementById('cam2-device-list');
  if (list) list.innerHTML = '<div class="cam2-hint cam2-loading">⏳ Scanning for cameras...</div>';

  try {
    const res = await fetch('/api/camera/devices');
    const data = await res.json();

    if (!list) return;

    if (data.count === 0) {
      list.innerHTML = `
        <div class="cam2-no-devices">
          <span class="cam2-no-dev-icon"></span>
          <span>No cameras detected</span>
          <button class="cam2-btn cam2-btn-sm" onclick="camDetectDevices()">Retry</button>
        </div>`;
      return;
    }

    list.innerHTML = data.devices.map(d => `
      <div class="cam2-device-row" id="cam2-dev-${d.device_id}" onclick="camConnect(${d.device_id})">
        <div class="cam2-dev-info">
          <span class="cam2-dev-icon">—</span>
          <div>
            <div class="cam2-dev-name">${d.name}</div>
            <div class="cam2-dev-res">${d.resolution}</div>
          </div>
        </div>
        <span class="cam2-dev-action">Connect →</span>
      </div>
    `).join('');

  } catch (e) {
    if (list) list.innerHTML = '<div class="cam2-hint cam2-error">❌ Failed to detect cameras</div>';
  }
}

// ---- Connect / Disconnect ----

async function camConnect(deviceId) {
  // Visual feedback
  const row = document.getElementById(`cam2-dev-${deviceId}`);
  if (row) row.classList.add('cam2-dev-connecting');

  try {
    const res = await fetch(`/api/camera/connect?device_id=${deviceId}`, { method: 'POST' });
    const data = await res.json();

    if (data.status === 'connected') {
      _camUpdateConnected(data);
      showToast(`Camera connected (${data.resolution})`, 'success');
    } else {
      showToast(data.message || 'Connection failed', 'error');
      if (row) row.classList.remove('cam2-dev-connecting');
    }
  } catch (e) {
    showToast('Connection error: ' + e.message, 'error');
    if (row) row.classList.remove('cam2-dev-connecting');
  }
}

async function camDisconnect() {
  _camStopAutoScanPoll();
  try {
    await fetch('/api/camera/disconnect', { method: 'POST' });
  } catch(e) {}
  _camUpdateDisconnected();
  showToast('Camera disconnected', 'info');
}

function camShowRtspForm() {
  const form = document.getElementById('cam2-rtsp-form');
  if (form) form.style.display = form.style.display === 'none' ? 'block' : 'none';
}

async function camConnectRtsp() {
  const urlInput = document.getElementById('cam2-rtsp-url');
  const nameInput = document.getElementById('cam2-rtsp-name');
  if (!urlInput || !urlInput.value.trim()) {
    showToast('Enter an RTSP/HTTP URL', 'error');
    return;
  }
  const url = urlInput.value.trim();
  const name = nameInput ? nameInput.value.trim() : '';
  showToast('Connecting to IP camera...', 'info');

  try {
    const params = new URLSearchParams({ url });
    if (name) params.set('name', name);
    const res = await fetch(`/api/camera/connect-rtsp?${params}`, { method: 'POST' });
    const data = await res.json();

    if (data.status === 'connected') {
      _camUpdateConnected(data);
      showToast(`IP Camera connected (${data.resolution})`, 'success');
      // Add to device list display
      const list = document.getElementById('cam2-device-list');
      if (list) {
        const row = document.createElement('div');
        row.className = 'cam2-device-row cam2-dev-active';
        row.innerHTML = `
          <div class="cam2-dev-info">
            <span class="cam2-dev-icon"></span>
            <div>
              <div class="cam2-dev-name">${data.name || 'IP Camera'}</div>
              <div class="cam2-dev-res">${data.resolution}</div>
            </div>
          </div>
          <span class="cam2-dev-action" style="opacity:1;color:var(--color-green)">● Connected</span>`;
        list.prepend(row);
      }
      // Hide form
      const form = document.getElementById('cam2-rtsp-form');
      if (form) form.style.display = 'none';
    } else {
      showToast(data.message || 'Connection failed', 'error');
    }
  } catch (e) {
    showToast('Connection error: ' + e.message, 'error');
  }
}

function _camUpdateConnected(data) {
  // Use persistent stream element
  const stream = document.getElementById('persistent-cam-stream');
  const noSignal = document.getElementById('cam2-no-signal');
  const overlay = document.getElementById('cam2-scan-overlay');
  
  if (stream) {
    // Always set a fresh stream URL with cache-buster
    stream.src = '/api/camera/stream?t=' + Date.now();
    stream.style.display = 'block';
    // Auto-reconnect on MJPEG stream drop
    stream._reconnectAttempts = 0;
    stream.onerror = function() {
      if (stream._reconnectAttempts < 5 && stream.src.includes('/api/camera/stream')) {
        stream._reconnectAttempts++;
        console.warn('[Camera] Stream error, reconnecting (attempt ' + stream._reconnectAttempts + '/5)...');
        setTimeout(() => {
          stream.src = '/api/camera/stream?t=' + Date.now();
        }, 1500);
      }
    };
    stream.onload = function() { stream._reconnectAttempts = 0; };
    // Make sure stream is inside preview area
    const previewArea = document.getElementById('cam2-preview-area');
    if (previewArea && stream.parentElement !== previewArea) {
      const scanOverlay = document.getElementById('cam2-scan-overlay');
      if (scanOverlay) previewArea.insertBefore(stream, scanOverlay);
      else previewArea.appendChild(stream);
    }
  }
  if (noSignal) noSignal.style.display = 'none';

  // Live dot
  const dot = document.getElementById('cam2-live-dot');
  if (dot) dot.classList.add('cam2-live-active');
  const title = document.getElementById('cam2-preview-title');
  if (title) title.textContent = 'LIVE';
  const resEl = document.getElementById('cam2-resolution');
  if (resEl) resEl.textContent = data.resolution || '';

  // Status card
  const badge = document.getElementById('cam2-status-badge');
  if (badge) { badge.textContent = 'Online'; badge.className = 'cam2-badge cam2-badge-on'; }
  const statStatus = document.getElementById('cam2-stat-status');
  if (statStatus) statStatus.innerHTML = '<span style="color:var(--color-green)">Connected</span>';
  const statDevice = document.getElementById('cam2-stat-device');
  if (statDevice) statDevice.textContent = `Camera ${data.device_id}`;
  const statRes = document.getElementById('cam2-stat-res');
  if (statRes) statRes.textContent = data.resolution || '—';
  const discBtn = document.getElementById('cam2-disconnect-btn');
  if (discBtn) discBtn.style.display = 'block';

  // Enable controls
  const captureBtn = document.getElementById('cam2-capture-btn');
  if (captureBtn) captureBtn.disabled = false;
  const toggle = document.getElementById('cam2-autoscan-toggle');
  if (toggle) toggle.disabled = false;

  // Nav badge
  const navBadge = document.getElementById('nav-camera-status');
  if (navBadge) { navBadge.style.display = 'inline'; navBadge.style.color = 'var(--color-green)'; }

  // Mark connected device in list
  document.querySelectorAll('.cam2-device-row').forEach(r => {
    r.classList.remove('cam2-dev-active', 'cam2-dev-connecting');
  });
  const activeRow = document.getElementById(`cam2-dev-${data.device_id}`);
  if (activeRow) activeRow.classList.add('cam2-dev-active');
}

function _camUpdateDisconnected() {
  const stream = document.getElementById('persistent-cam-stream');
  const noSignal = document.getElementById('cam2-no-signal');
  const overlay = document.getElementById('cam2-scan-overlay');
  if (stream) {
    stream.src = '';
    stream.style.display = 'none';
    // Move back to hidden container to prevent broken icon
    const persist = document.getElementById('cam-persist');
    if (persist && stream.parentElement !== persist) persist.appendChild(stream);
  }
  if (noSignal) noSignal.style.display = '';
  if (overlay) overlay.style.display = 'none';

  const dot = document.getElementById('cam2-live-dot');
  if (dot) dot.classList.remove('cam2-live-active');
  const title = document.getElementById('cam2-preview-title');
  if (title) title.textContent = 'Camera Preview';
  const resEl = document.getElementById('cam2-resolution');
  if (resEl) resEl.textContent = '';

  const badge = document.getElementById('cam2-status-badge');
  if (badge) { badge.textContent = 'Offline'; badge.className = 'cam2-badge cam2-badge-off'; }
  const statStatus = document.getElementById('cam2-stat-status');
  if (statStatus) statStatus.innerHTML = '<span style="color:var(--color-red)">Disconnected</span>';
  const statDevice = document.getElementById('cam2-stat-device');
  if (statDevice) statDevice.textContent = '—';
  const statRes = document.getElementById('cam2-stat-res');
  if (statRes) statRes.textContent = '—';
  const discBtn = document.getElementById('cam2-disconnect-btn');
  if (discBtn) discBtn.style.display = 'none';

  const captureBtn = document.getElementById('cam2-capture-btn');
  if (captureBtn) captureBtn.disabled = true;
  const toggle = document.getElementById('cam2-autoscan-toggle');
  if (toggle) { toggle.disabled = true; toggle.checked = false; }

  const navBadge = document.getElementById('nav-camera-status');
  if (navBadge) navBadge.style.display = 'none';

  document.querySelectorAll('.cam2-device-row').forEach(r => {
    r.classList.remove('cam2-dev-active', 'cam2-dev-connecting');
  });
}

// ---- Status Check ----

async function camCheckStatus() {
  try {
    const res = await fetch('/api/camera/status');
    const data = await res.json();
    if (data.connected) {
      _camUpdateConnected({ device_id: data.device_id, resolution: data.resolution });
      if (data.auto_scan?.running) {
        const toggle = document.getElementById('cam2-autoscan-toggle');
        if (toggle) toggle.checked = true;
        _camStartAutoScanPoll();
      }
    }
  } catch(e) {}
}

// ---- Auto-Scan ----

async function camToggleAutoScan(enabled) {
  const overlay = document.getElementById('cam2-scan-overlay');
  const stats = document.getElementById('cam2-autoscan-stats');

  if (enabled) {
    try {
      await fetch('/api/camera/auto-scan/start', { method: 'POST' });
      if (overlay) overlay.style.display = 'block';
      if (stats) stats.style.display = 'block';
      _camStartAutoScanPoll();
      showToast('Auto-scan started', 'success');
    } catch(e) {
      showToast('Failed to start auto-scan', 'error');
    }
  } else {
    try {
      await fetch('/api/camera/auto-scan/stop', { method: 'POST' });
    } catch(e) {}
    if (overlay) overlay.style.display = 'none';
    if (stats) stats.style.display = 'none';
    _camStopAutoScanPoll();
    showToast('Auto-scan stopped', 'info');
  }
}

async function _camStartAutoScanPoll() {
  _camStopAutoScanPoll();

  // Pre-seed: fetch current status so we don't treat existing old detection as new
  let _lastDetectionTs = null;
  try {
    const initRes = await fetch('/api/camera/auto-scan/status');
    const initData = await initRes.json();
    if (initData.last_detection) {
      _lastDetectionTs = initData.last_detection.timestamp;
    }
  } catch(e) {}

  _cameraAutoScanPoll = setInterval(async () => {
    try {
      const res = await fetch('/api/camera/auto-scan/status');
      const data = await res.json();

      const countEl = document.getElementById('cam2-scan-count');
      if (countEl) countEl.textContent = data.detection_count;

      // Show new detection (only truly new ones)
      if (data.last_detection && data.last_detection.timestamp !== _lastDetectionTs) {
        _lastDetectionTs = data.last_detection.timestamp;
        _camAddHistory(data.last_detection);
        // Sync data across all pages immediately
        liveMonitor.refreshKPIs();
        liveMonitor.refreshFeed();
      }
    } catch(e) {}
  }, 800);
}

function _camStopAutoScanPoll() {
  if (_cameraAutoScanPoll) {
    clearInterval(_cameraAutoScanPoll);
    _cameraAutoScanPoll = null;
  }
}

// ---- Manual Capture ----

async function camCapture() {
  const btn = document.getElementById('cam2-capture-btn');
  if (btn) { btn.disabled = true; btn.textContent = '⏳ Capturing...'; }

  try {
    const res = await fetch('/api/camera/capture', { method: 'POST' });
    const data = await res.json();

    if (data.status === 'ok') {
      _camShowResult(data);
      _camAddHistory(data);
      const isOK = data.decision === 'OK';
      showToast(`${data.decoded || 'No decode'} — ${data.decision}`, isOK ? 'success' : 'error');
    } else {
      showToast('Capture error: ' + (data.message || 'Unknown'), 'error');
    }
  } catch(e) {
    showToast('Capture failed: ' + e.message, 'error');
  }

  if (btn) { btn.disabled = false; btn.textContent = 'Capture & Inspect'; }
}

// ---- Result Display ----

function _camShowResult(data) {
  const card = document.getElementById('cam2-result-card');
  const body = document.getElementById('cam2-result-body');
  if (!card || !body) return;

  const isOK = data.decision === 'OK';
  card.style.display = 'block';
  card.className = `cam2-card cam2-result-card ${isOK ? 'cam2-result-ok' : 'cam2-result-ng'}`;

  body.innerHTML = `
    <div class="cam2-result-decision ${isOK ? 'cam2-res-ok' : 'cam2-res-ng'}">
      <span>${isOK ? '✓ OK' : '✗ NG'}</span>
      <span class="cam2-res-latency">${data.latency_ms}ms</span>
    </div>
    <div class="cam2-res-row"><span>Decoded</span><span class="cam2-res-val">${data.decoded || '—'}</span></div>
    <div class="cam2-res-row"><span>Type</span><span class="cam2-res-val">${data.code_type || '—'}</span></div>
    <div class="cam2-res-row"><span>Backend</span><span class="cam2-res-val">${data.decoder_backend || '—'}</span></div>
    <div class="cam2-res-row"><span>Confidence</span><span class="cam2-res-val">${data.confidence != null ? (data.confidence * 100).toFixed(0) + '%' : '—'}</span></div>
  `;

  // Animate slide in
  card.style.animation = 'none';
  card.offsetHeight; // reflow
  card.style.animation = 'cam2SlideIn 0.3s ease-out';
}

function _camAddHistory(data) {
  const list = document.getElementById('cam2-history-list');
  const countEl = document.getElementById('cam2-hist-count');
  if (!list) return;

  const isOK = data.decision === 'OK';
  const time = new Date().toLocaleTimeString([], { hour: '2-digit', minute: '2-digit', second: '2-digit' });
  const imgUrl = data.sample_id ? '/api/results/' + encodeURIComponent(data.sample_id) + '/image' : '';
  const row = document.createElement('div');
  row.className = 'cam2-hist-row' + (isOK ? '' : ' cam2-hist-ng');
  row.style.cssText = 'display:flex;align-items:center;gap:8px;padding:8px 10px;border-radius:8px;margin-bottom:4px;cursor:pointer;transition:background .2s;'
    + (isOK ? 'background:rgba(0,200,83,.06);border-left:3px solid #00c853' : 'background:rgba(255,23,68,.06);border-left:3px solid #ff1744');
  row.onmouseenter = function(){ this.style.background = isOK ? 'rgba(0,200,83,.15)' : 'rgba(255,23,68,.15)'; };
  row.onmouseleave = function(){ this.style.background = isOK ? 'rgba(0,200,83,.06)' : 'rgba(255,23,68,.06)'; };
  if (data.sample_id) row.onclick = function(){ showResultDetail(data.sample_id); };

  row.innerHTML = ''
    + (imgUrl ? '<img src="' + imgUrl + '" style="width:36px;height:36px;border-radius:5px;object-fit:cover;background:var(--bg-input);flex-shrink:0" onerror="this.style.display=\'none\'">' : '')
    + '<div style="flex:1;min-width:0">'
    + '<div style="font-size:0.78rem;font-weight:600;color:var(--text-primary);white-space:nowrap;overflow:hidden;text-overflow:ellipsis">' + (data.decoded || data.sample_id || '—') + '</div>'
    + '<div style="font-size:0.68rem;color:var(--text-muted);margin-top:1px">' + (data.code_type || '') + ' • ' + (data.decoder_backend || '') + '</div>'
    + '</div>'
    + '<div style="text-align:right;flex-shrink:0">'
    + '<span style="display:inline-block;padding:2px 8px;border-radius:6px;font-size:0.7rem;font-weight:700;'
    + (isOK ? 'background:rgba(0,200,83,.15);color:#00c853' : 'background:rgba(255,23,68,.15);color:#ff1744') + '">' + (isOK ? '✓ OK' : '✗ NG') + '</span>'
    + '<div style="font-size:0.65rem;color:var(--text-muted);margin-top:2px">' + (data.latency_ms || 0) + 'ms • ' + time + '</div>'
    + '</div>';
  list.insertBefore(row, list.firstChild);
  while (list.children.length > 30) list.removeChild(list.lastChild);

  if (countEl) countEl.textContent = list.children.length;
}

// Cleanup when leaving camera page — move stream to hidden container to keep it alive
function _stopCameraPreview() {
  _camStopAutoScanPoll();
  const stream = document.getElementById('persistent-cam-stream');
  const persist = document.getElementById('cam-persist');
  if (stream && persist && stream.parentElement !== persist) {
    persist.appendChild(stream);
  }
}


// ==========================================
// Initialize App
// ==========================================
document.addEventListener('DOMContentLoaded', () => {
  const router = new Router();

  // Override navigate to manage LiveMonitor lifecycle
  const originalNavigate = router.navigate.bind(router);
  router.navigate = function() {
    // Stop polling when leaving dashboard
    liveMonitor.stop();
    // Stop camera preview when leaving camera page
    _stopCameraPreview();
    originalNavigate();
  };

  router.register('#/camera', renderCamera);
  router.register('#/dashboard', renderDashboard);
  router.register('#/results', renderResults);
  router.register('#/ng-review', renderNGReview);
  router.register('#/benchmark', renderBenchmark);
  router.register('#/settings', renderSettings);
  router.register('#/adaptation', renderAdaptation);

  // Initial navigation
  router.navigate();
  updateProfileBadge();

  // Initial KPI refresh (always, even on non-dashboard pages)
  liveMonitor.refreshKPIs();

  
  // Connect WebSocket for real-time updates
  wsManager.connect();

  // Camera auto-reconnect polling (check every 5s)
  setInterval(() => camAutoReconnect.check(), 5000);

  // Keyboard shortcut: Ctrl+U → Camera page for quick upload
  document.addEventListener('keydown', (e) => {
    if (e.ctrlKey && e.key === 'u') {
      e.preventDefault();
      location.hash = '#/camera';
    }
  });

  // Add WS indicator to header
  const kpiBar = document.querySelector('.kpi-top-bar');
  if (kpiBar) {
    const ind = document.createElement('div');
    ind.id = 'ws-indicator';
    ind.title = 'Real-time: Connecting...';
    ind.style.cssText = 'width:8px;height:8px;border-radius:50%;background:#ffa726;margin-left:8px;flex-shrink:0;transition:background 0.3s;';
    kpiBar.appendChild(ind);
  }
});

// ==========================================
// Global: NG Queue Management
// ==========================================
async function clearAllNG() {
  if (!confirm('Clear all NG results?')) return;
  try {
    const res = await fetch('/api/results/ng', { method: 'DELETE' });
    if (res.ok) {
      showToast('NG Queue cleared', 'success');
      liveMonitor.refreshKPIs();
      liveMonitor.refreshFeed();
    } else { showToast('Failed to clear NG Queue', 'error'); }
  } catch (e) { showToast('Error: ' + e.message, 'error'); }
}

async function deleteNGItem(sampleId) {
  try {
    const res = await fetch(`/api/results/${encodeURIComponent(sampleId)}`, { method: 'DELETE' });
    if (res.ok) {
      const el = document.getElementById(`ng-item-${sampleId}`);
      if (el) { el.style.opacity = '0'; setTimeout(() => el.remove(), 300); }
      showToast(`Removed ${sampleId}`, 'success');
      liveMonitor.refreshKPIs();
    } else { showToast('Failed to delete', 'error'); }
  } catch (e) { showToast('Error: ' + e.message, 'error'); }
}

// ==========================================
// Global: Export Downloads
// ==========================================
function downloadCSV(filterNG = false) {
  const url = filterNG ? '/api/export/csv?filter=ng' : '/api/export/csv';
  window.open(url, '_blank');
}

function downloadPDF() {
  window.open('/api/export/pdf', '_blank');
}

// ==========================================
// Global: Result Detail Modal
// ==========================================
async function showResultDetail(sampleId) {
  // Remove any existing modal
  const old = document.getElementById('result-detail-modal');
  if (old) old.remove();

  // Fetch result data
  let r;
  try {
    const res = await fetch(`/api/results/${encodeURIComponent(sampleId)}`);
    if (!res.ok) { showToast('Result not found', 'error'); return; }
    r = await res.json();
  } catch (e) { showToast('Error loading result', 'error'); return; }

  const imgUrl = resolveImgUrl(r);
  const ts = r.timestamp ? new Date(r.timestamp).toLocaleString() : '—';
  const decBadge = r.decision === 'OK'
    ? '<span style="color:#00c853;font-weight:700">✓ OK</span>'
    : '<span style="color:#ff1744;font-weight:700">✗ NG</span>';
  const statusBadge = r.decode_status === 'SUCCESS'
    ? '<span style="color:#00c853">SUCCESS</span>'
    : '<span style="color:#ff1744">FAILURE</span>';

  const modal = document.createElement('div');
  modal.id = 'result-detail-modal';
  modal.className = 'rd-modal-overlay';
  modal.innerHTML = `
    <div class="rd-modal">
      <button class="rd-close" onclick="document.getElementById('result-detail-modal').remove()">&times;</button>
      <div class="rd-layout">
        <div class="rd-image-panel">
          <img src="${imgUrl}" alt="${r.sample_id}" class="rd-image"
               onerror="this.outerHTML='<div class=\\'rd-no-image\\'><div style=\\'font-size:3rem\\'>—</div><div>Image not available</div></div>'">
        </div>
        <div class="rd-info-panel">
          <h3 class="rd-title">${r.sample_id}</h3>
          <div class="rd-meta-grid">
            <div class="rd-meta-item">
              <div class="rd-meta-label">Decision</div>
              <div class="rd-meta-value" style="font-size:1.1rem">${decBadge}</div>
            </div>
            <div class="rd-meta-item">
              <div class="rd-meta-label">Decode Status</div>
              <div class="rd-meta-value">${statusBadge}</div>
            </div>
            <div class="rd-meta-item">
              <div class="rd-meta-label">Code Type</div>
              <div class="rd-meta-value">${r.code_type || '—'}</div>
            </div>
            <div class="rd-meta-item">
              <div class="rd-meta-label">Decoder Backend</div>
              <div class="rd-meta-value">${r.decoder_backend || '—'}</div>
            </div>
            <div class="rd-meta-item">
              <div class="rd-meta-label">Latency</div>
              <div class="rd-meta-value">${r.latency_ms ? r.latency_ms.toFixed(1) + 'ms' : '—'}</div>
            </div>
            <div class="rd-meta-item">
              <div class="rd-meta-label">Customer / Station</div>
              <div class="rd-meta-value">${r.customer_id || '—'} / ${r.station_id || '—'}</div>
            </div>
          </div>
          ${r.quality_grade ? `<div class="rd-meta-grid" style="margin-top:12px;border-top:1px solid rgba(148,163,184,.1);padding-top:12px">
            <div class="rd-meta-item">
              <div class="rd-meta-label">Quality Grade</div>
              <div class="rd-meta-value" style="font-size:1.3rem">${gradeBadgeHtml(r.quality_grade)}</div>
            </div>
            <div class="rd-meta-item">
              <div class="rd-meta-label">Numeric Grade</div>
              <div class="rd-meta-value">${r.quality_grade_numeric != null ? r.quality_grade_numeric.toFixed(1) : '—'}</div>
            </div>
            <div class="rd-meta-item">
              <div class="rd-meta-label">Standard</div>
              <div class="rd-meta-value" style="font-size:0.78rem">${r.grade_parameters?.standard || '—'}</div>
            </div>
          </div>` : ''}
          ${r.grade_parameters?.parameter_grades ? `<div class="rd-section">
            <div class="rd-meta-label">Grade Parameters</div>
            <div style="display:grid;grid-template-columns:repeat(auto-fill,minmax(140px,1fr));gap:6px;margin-top:6px">
              ${Object.entries(r.grade_parameters.parameter_grades).map(([k,v]) => 
                `<div style="background:rgba(148,163,184,.06);border-radius:8px;padding:6px 10px;font-size:0.78rem">
                  <span style="color:var(--text-muted)">${k.replace(/_/g,' ')}</span>
                  <span style="float:right;font-weight:600">${gradeBadgeHtml(v)}</span>
                </div>`
              ).join('')}
            </div>
          </div>` : ''}
          <div class="rd-section">
            <div class="rd-meta-label">Decoded Content</div>
            <div class="rd-decoded">${r.predicted_code || '—'}</div>
          </div>
          ${r.ocr_text ? `<div class="rd-section">
            <div class="rd-meta-label">OCR Text</div>
            <div class="rd-decoded" style="background:rgba(34,211,238,.06);border-left:3px solid #22d3ee;padding:10px 14px;font-size:0.85rem">${r.ocr_text}</div>
            ${r.ocr_confidence != null ? `<div style="font-size:0.72rem;color:var(--text-muted);margin-top:4px">Confidence: ${(r.ocr_confidence * 100).toFixed(1)}%</div>` : ''}
          </div>` : ''}
          ${r.failure_reason ? `<div class="rd-section">
            <div class="rd-meta-label">Failure Reason</div>
            <div class="rd-failure">${r.failure_reason}</div>
          </div>` : ''}
          ${r.validation_warning ? `<div class="rd-section">
            <div class="rd-meta-label">Validation Warning</div>
            <div class="rd-failure" style="color:#ffab00">${r.validation_warning}</div>
          </div>` : ''}
          <div class="rd-section">
            <div class="rd-meta-label">Timestamp</div>
            <div class="rd-meta-value">${ts}</div>
          </div>
          <div class="rd-actions">
            <button class="btn btn-sm btn-secondary" onclick="deleteNGItem('${r.sample_id}');document.getElementById('result-detail-modal').remove()">Delete</button>
          </div>
        </div>
      </div>
    </div>`;

  document.body.appendChild(modal);

  // Close on overlay click
  modal.addEventListener('click', (e) => {
    if (e.target === modal) modal.remove();
  });
  // Close on ESC
  const escHandler = (e) => {
    if (e.key === 'Escape') { modal.remove(); document.removeEventListener('keydown', escHandler); }
  };
  document.addEventListener('keydown', escHandler);
}

// ==========================================
// Shift Management
// ==========================================
async function shiftStart() {
  const operator = prompt('Enter operator name:', 'Operator');
  if (!operator) return;
  const batchId = prompt('Enter batch ID (optional):', '');
  try {
    const res = await fetch(`${API}/api/shift/start`, {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({ operator, batch_id: batchId || '' }),
    });
    if (res.ok) {
      showToast(`Shift started — ${operator}`, 'success');
      shiftRefresh();
    } else { showToast('Failed to start shift', 'error'); }
  } catch (e) { showToast('Error: ' + e.message, 'error'); }
}

async function shiftEnd() {
  if (!confirm('End current shift?')) return;
  try {
    const res = await fetch(`${API}/api/shift/end`, {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({ notes: '' }),
    });
    if (res.ok) {
      const data = await res.json();
      const stats = data.shift?.stats || {};
      showToast(`Shift ended — ${stats.total || 0} scans, ${stats.ng || 0} NG`, 'success');
      shiftRefresh();
    } else { showToast('Failed to end shift', 'error'); }
  } catch (e) { showToast('Error: ' + e.message, 'error'); }
}

async function shiftRefresh() {
  try {
    const data = await apiGet('/api/shift/current');
    const info = document.getElementById('shift-info');
    const dot = document.getElementById('shift-status-dot');
    const startBtn = document.getElementById('shift-start-btn');
    const endBtn = document.getElementById('shift-end-btn');
    if (!info) return;

    if (data.active) {
      const stats = data.stats || {};
      const started = new Date(data.started_at).toLocaleTimeString([], { hour: '2-digit', minute: '2-digit' });
      info.innerHTML = `<strong>${data.operator}</strong><br>` +
        `<span style="font-size:0.65rem;color:var(--text-muted)">Since ${started} • ${stats.total || 0} scans • ${stats.ng || 0} NG</span>`;
      dot.style.background = '#10b981';
      if (startBtn) startBtn.style.display = 'none';
      if (endBtn) endBtn.style.display = 'block';
    } else {
      info.textContent = 'No active shift';
      dot.style.background = '#64748b';
      if (startBtn) startBtn.style.display = 'block';
      if (endBtn) endBtn.style.display = 'none';
    }
  } catch (e) { /* silent */ }
}

// Auto-refresh shift status
setInterval(shiftRefresh, 10000);
document.addEventListener('DOMContentLoaded', () => setTimeout(shiftRefresh, 1000));
