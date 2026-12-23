/* ODS Journal — Card 8A: Write Studio + Sidebar + Date Picker */
(function () {
  'use strict';

  // ── Shared state ──────────────────────────────────────────────────────────
  const journalApp = {
    vault: 'personal',
    currentDate: null,
    loadEntry: null,
    loadEntries: null,
    refreshEcho: null,
    switchTab: null
  };
  window.journalApp = journalApp;

  // ── Helpers ───────────────────────────────────────────────────────────────
  function todayStr() {
    const d = new Date();
    const y = d.getFullYear();
    const m = String(d.getMonth() + 1).padStart(2, '0');
    const day = String(d.getDate()).padStart(2, '0');
    return `${y}-${m}-${day}`;
  }

  function formatDate(dateStr) {
    if (!dateStr) return '';
    const d = new Date(dateStr + 'T00:00:00');
    if (isNaN(d.getTime())) return dateStr;
    const months = ['Jan','Feb','Mar','Apr','May','Jun','Jul','Aug','Sep','Oct','Nov','Dec'];
    return `${months[d.getMonth()]} ${d.getDate()}, ${d.getFullYear()}`;
  }

  function debounce(fn, ms) {
    let timer = null;
    const debounced = function (...args) {
      clearTimeout(timer);
      timer = setTimeout(() => fn.apply(this, args), ms);
    };
    debounced.cancel = () => clearTimeout(timer);
    return debounced;
  }

  function qs(sel) { return document.querySelector(sel); }
  function qsa(sel) { return document.querySelectorAll(sel); }

  // ── Fireworks helper ──────────────────────────────────────────────────────────────
  let fireworksCanvas = null;
  let fireworksInterval = null;
  let fireworksAnimId = null;
  let fireworksParticles = [];
  const fireworksColors = ['#ff6b6b', '#4ecdc4', '#ffe66d', '#95e1d3', '#a8e6cf', '#ffd93d', '#6bcf7f', '#4d96ff'];

  function spawnFireworkBurst() {
    if (!fireworksCanvas) return;
    const x = Math.random() * fireworksCanvas.width;
    const y = Math.random() * fireworksCanvas.height * 0.6;
    const count = 30;
    for (let j = 0; j < count; j++) {
      const angle = (Math.PI * 2 * j) / count;
      const speed = 2 + Math.random() * 3;
      fireworksParticles.push({
        x, y,
        vx: Math.cos(angle) * speed,
        vy: Math.sin(angle) * speed,
        color: fireworksColors[Math.floor(Math.random() * fireworksColors.length)],
        life: 1,
        decay: 0.015 + Math.random() * 0.01
      });
    }
  }

  function animateFireworks() {
    if (!fireworksCanvas) return;
    const ctx = fireworksCanvas.getContext('2d');
    ctx.clearRect(0, 0, fireworksCanvas.width, fireworksCanvas.height);

    fireworksParticles = fireworksParticles.filter(p => {
      p.x += p.vx;
      p.y += p.vy;
      p.vy += 0.1;
      p.life -= p.decay;

      if (p.life > 0) {
        // Short fading trail line from previous position
        if (p.prevX !== undefined && p.prevY !== undefined) {
          ctx.globalAlpha = p.life * 0.5;
          ctx.strokeStyle = p.color;
          ctx.lineWidth = 2;
          ctx.beginPath();
          ctx.moveTo(p.prevX, p.prevY);
          ctx.lineTo(p.x, p.y);
          ctx.stroke();
        }

        // Crisp 3px dot
        ctx.globalAlpha = p.life;
        ctx.fillStyle = p.color;
        ctx.beginPath();
        ctx.arc(p.x, p.y, 3, 0, Math.PI * 2);
        ctx.fill();

        // Update previous position for next frame
        p.prevX = p.x;
        p.prevY = p.y;
        return true;
      }
      return false;
    });

    // Reset alpha for next frame
    ctx.globalAlpha = 1;

    fireworksAnimId = requestAnimationFrame(animateFireworks);
  }

  function startFireworks() {
    if (fireworksCanvas) return; // already running
    
    fireworksCanvas = document.createElement('canvas');
    fireworksCanvas.style.cssText = 'position:fixed;inset:0;z-index:10001;pointer-events:none;';
    fireworksCanvas.width = window.innerWidth;
    fireworksCanvas.height = window.innerHeight;
    document.body.appendChild(fireworksCanvas);
    
    fireworksParticles = [];
    
    // Initial 3 bursts
    for (let i = 0; i < 3; i++) {
      spawnFireworkBurst();
    }
    
    // Continuous bursts every ~650ms
    fireworksInterval = setInterval(() => {
      const burstCount = 1 + Math.floor(Math.random() * 2); // 1-2 bursts
      for (let i = 0; i < burstCount; i++) {
        spawnFireworkBurst();
      }
    }, 650);
    
    animateFireworks();
  }

  function stopFireworks() {
    if (fireworksInterval) {
      clearInterval(fireworksInterval);
      fireworksInterval = null;
    }
    if (fireworksAnimId) {
      cancelAnimationFrame(fireworksAnimId);
      fireworksAnimId = null;
    }
    if (fireworksCanvas) {
      fireworksCanvas.remove();
      fireworksCanvas = null;
    }
    fireworksParticles = [];
  }

  // ── Dialog Modal helpers ──────────────────────────────────────────────────
  const dialogModal = qs('#dialogModal');
  const dialogTitle = qs('#dialogTitle');
  const dialogMessage = qs('#dialogMessage');
  const dialogDateInput = qs('#dialogDateInput');
  const dialogCancelBtn = qs('#dialogCancelBtn');
  const dialogConfirmBtn = qs('#dialogConfirmBtn');

  function showConfirmModal(title, message, confirmText = 'Delete') {
    return new Promise((resolve) => {
      dialogTitle.textContent = title;
      dialogMessage.textContent = message;
      dialogDateInput.classList.add('hidden');
      dialogConfirmBtn.textContent = confirmText;
      dialogModal.classList.remove('hidden');

      function cleanup() {
        dialogModal.classList.add('hidden');
        dialogCancelBtn.removeEventListener('click', onCancel);
        dialogConfirmBtn.removeEventListener('click', onConfirm);
        document.removeEventListener('keydown', onEscape);
        dialogModal.removeEventListener('click', onBackdrop);
      }

      function onCancel() {
        cleanup();
        resolve(false);
      }

      function onConfirm() {
        cleanup();
        resolve(true);
      }

      function onEscape(e) {
        if (e.key === 'Escape') {
          cleanup();
          resolve(false);
        }
      }

      function onBackdrop(e) {
        if (e.target === dialogModal) {
          cleanup();
          resolve(false);
        }
      }

      dialogCancelBtn.addEventListener('click', onCancel);
      dialogConfirmBtn.addEventListener('click', onConfirm);
      document.addEventListener('keydown', onEscape);
      dialogModal.addEventListener('click', onBackdrop);
    });
  }

  function showDatePromptModal(title, message, defaultDate) {
    return new Promise((resolve) => {
      dialogTitle.textContent = title;
      dialogMessage.textContent = message;
      dialogDateInput.value = defaultDate;
      dialogDateInput.classList.remove('hidden');
      dialogConfirmBtn.textContent = 'Confirm';
      dialogModal.classList.remove('hidden');

      function cleanup() {
        dialogModal.classList.add('hidden');
        dialogCancelBtn.removeEventListener('click', onCancel);
        dialogConfirmBtn.removeEventListener('click', onConfirm);
        document.removeEventListener('keydown', onEscape);
        dialogModal.removeEventListener('click', onBackdrop);
      }

      function onCancel() {
        cleanup();
        resolve(null);
      }

      function onConfirm() {
        const value = dialogDateInput.value;
        cleanup();
        resolve(value);
      }

      function onEscape(e) {
        if (e.key === 'Escape') {
          cleanup();
          resolve(null);
        }
      }

      function onBackdrop(e) {
        if (e.target === dialogModal) {
          cleanup();
          resolve(null);
        }
      }

      dialogCancelBtn.addEventListener('click', onCancel);
      dialogConfirmBtn.addEventListener('click', onConfirm);
      document.addEventListener('keydown', onEscape);
      dialogModal.addEventListener('click', onBackdrop);
    });
  }

  // ── DOM refs ──────────────────────────────────────────────────────────────
  const datePicker = qs('#entryDatePicker');
  const saveStatus = qs('#saveStatus');
  const writingArea = qs('.writing-area');
  const moodSelect = qs('#moodSelect');
  const entryList = qs('.entry-list');
  const searchInput = qs('.search-box');
  const sparkBtn = qs('.spark-btn');
  const echoText = qs('.memory-echo .echo-text');
  const writeH1 = qs('#view-write h1');
  const themeBtn = qs('#themeBtn');

  // ── Theme persistence ─────────────────────────────────────────────────────
  const themes = ['forest', 'dawn', 'aurora', 'alpine', 'christmas'];
  const themeLabels = {
    forest: '🌲 Forest',
    dawn: '🌅 Dawn',
    aurora: '🌌 Aurora',
    alpine: '🏔️ Alpine',
    christmas: '❄️ Christmas'
  };

  // ── Snow animation for Christmas theme ─────────────────────────────────
  let snowCanvas = null;
  let snowCtx = null;
  let snowflakes = [];
  let snowAnimId = null;

  function startSnow() {
    if (snowAnimId) return; // already running
    snowCanvas = qs('#snowCanvas');
    if (!snowCanvas) return;
    snowCtx = snowCanvas.getContext('2d');
    snowCanvas.width = window.innerWidth;
    snowCanvas.height = window.innerHeight;

    // Create ~70 snowflakes
    snowflakes = [];
    for (let i = 0; i < 70; i++) {
      snowflakes.push({
        x: Math.random() * snowCanvas.width,
        y: Math.random() * snowCanvas.height,
        r: 1 + Math.random() * 2.5,
        speed: 0.3 + Math.random() * 0.8,
        sway: Math.random() * 0.4 - 0.2,
        opacity: 0.3 + Math.random() * 0.5
      });
    }

    function animate() {
      snowCtx.clearRect(0, 0, snowCanvas.width, snowCanvas.height);
      snowflakes.forEach(f => {
        f.y += f.speed;
        f.x += f.sway;
        if (f.y > snowCanvas.height) {
          f.y = -f.r;
          f.x = Math.random() * snowCanvas.width;
        }
        if (f.x > snowCanvas.width) f.x = 0;
        if (f.x < 0) f.x = snowCanvas.width;

        snowCtx.beginPath();
        snowCtx.arc(f.x, f.y, f.r, 0, Math.PI * 2);
        snowCtx.fillStyle = `rgba(255, 255, 255, ${f.opacity})`;
        snowCtx.fill();
      });
      snowAnimId = requestAnimationFrame(animate);
    }
    animate();
  }

  function stopSnow() {
    if (snowAnimId) {
      cancelAnimationFrame(snowAnimId);
      snowAnimId = null;
    }
    if (snowCanvas && snowCtx) {
      snowCtx.clearRect(0, 0, snowCanvas.width, snowCanvas.height);
    }
    snowflakes = [];
  }

  function applyTheme(name) {
    document.documentElement.setAttribute('data-theme', name);
    qsa('.backdrop-scene').forEach(s => {
      s.classList.toggle('active', s.dataset.scene === name);
    });
    if (themeBtn) themeBtn.textContent = themeLabels[name] || name;
    if (name === 'christmas') {
      startSnow();
    } else {
      stopSnow();
    }
    try { localStorage.setItem('journal-theme', name); } catch (e) { /* noop */ }
  }

  function loadTheme() {
    let saved = null;
    try { saved = localStorage.getItem('journal-theme'); } catch (e) { /* noop */ }
    const name = themes.includes(saved) ? saved : 'forest';
    applyTheme(name);
  }

  // Override the inline theme cycling to use persistence
  if (themeBtn) {
    let themeIndex = themes.indexOf(
      (() => { try { return localStorage.getItem('journal-theme'); } catch (e) { return null; } })()
    );
    if (themeIndex < 0) themeIndex = 0;

    themeBtn.addEventListener('click', () => {
      themeIndex = (themeIndex + 1) % themes.length;
      applyTheme(themes[themeIndex]);
    });
  }

  // ── Tab switching (exposed for Cards 8B–8D) ───────────────────────────────
  journalApp.switchTab = function (target) {
    qsa('.tab').forEach(t => t.classList.remove('active'));
    const tab = qs(`.tab[data-view="${target}"]`);
    if (tab) tab.classList.add('active');
    qsa('.view').forEach(v => {
      v.classList.remove('view-active');
      if (v.id === 'view-' + target) v.classList.add('view-active');
    });
  };

  // ── Save status ───────────────────────────────────────────────────────────
  function setSaveStatus(text) {
    if (saveStatus) saveStatus.textContent = text;
  }

  // ── Load entry ────────────────────────────────────────────────────────────
  let loadEntrySeq = 0;
  journalApp.loadEntry = async function (date) {
    autoSave.cancel();
    const reqId = ++loadEntrySeq;
    if (writingArea) writingArea.value = '';
    if (moodSelect) moodSelect.value = '';
    journalApp.currentDate = date;
    if (datePicker) datePicker.value = date;

    // Update header
    if (writeH1) {
      writeH1.textContent = date === todayStr() ? "Today's Entry" : formatDate(date);
    }

    try {
      const res = await fetch(`/api/entries/${date}?vault=${journalApp.vault}`);
      if (reqId !== loadEntrySeq) return;
      if (res.ok) {
        const data = await res.json();
        const entry = data.entry || data;
        if (writingArea) writingArea.value = entry.body || entry.text || '';
        if (moodSelect) moodSelect.value = entry.mood || '';

        // Lock closed entries
        const isClosed = Boolean(entry && entry.closed);
        const closeBtnEl = qs('#view-write .close-btn');
        if (isClosed) {
          if (writingArea) writingArea.readOnly = true;
          if (moodSelect) moodSelect.disabled = true;
          if (closeBtnEl) {
            closeBtnEl.disabled = true;
            closeBtnEl.textContent = 'Closed ✓';
            closeBtnEl.classList.add('is-closed');
          }
        } else {
          if (writingArea) writingArea.readOnly = false;
          if (moodSelect) moodSelect.disabled = false;
          if (closeBtnEl) {
            closeBtnEl.disabled = false;
            closeBtnEl.textContent = 'Close Today';
            closeBtnEl.classList.remove('is-closed');
          }
        }
      } else {
        // 404 — clean blank editor
        if (writingArea) writingArea.value = '';
        if (moodSelect) moodSelect.value = '';
        if (writingArea) writingArea.readOnly = false;
        if (moodSelect) moodSelect.disabled = false;
        const closeBtnEl = qs('#view-write .close-btn');
        if (closeBtnEl) {
          closeBtnEl.disabled = false;
          closeBtnEl.textContent = 'Close Today';
          closeBtnEl.classList.remove('is-closed');
        }
      }
    } catch (e) {
      // Network error — blank editor
      if (writingArea) writingArea.value = '';
      if (writingArea) writingArea.readOnly = false;
      if (moodSelect) moodSelect.disabled = false;
      const closeBtnEl = qs('#view-write .close-btn');
      if (closeBtnEl) {
        closeBtnEl.disabled = false;
        closeBtnEl.textContent = 'Close Today';
        closeBtnEl.classList.remove('is-closed');
      }
    }

    setSaveStatus('');
    journalApp.refreshEcho();
    journalApp.loadEntries();
  };

  // ── Load entries list ─────────────────────────────────────────────────────
  journalApp.loadEntries = async function (query) {
    if (!entryList) return;
    let url = `/api/entries?vault=${journalApp.vault}`;
    if (query) url += `&q=${encodeURIComponent(query)}`;

    try {
      const res = await fetch(url);
      if (!res.ok) return;
      const data = await res.json();
      const entries = data.entries || [];

      entryList.innerHTML = '';
      if (entries.length === 0) {
        entryList.innerHTML = query
          ? '<div class="empty-state">No matching entries</div>'
          : '<div class="empty-state">No entries yet</div>';
        return;
      }

      entries.forEach(entry => {
        const item = document.createElement('div');
        item.className = 'entry-item';
        if (entry.date === journalApp.currentDate) item.classList.add('active');

        const dateLabel = document.createElement('div');
        dateLabel.className = 'entry-date';
        dateLabel.textContent = formatDate(entry.date);

        const preview = document.createElement('div');
        preview.className = 'entry-preview';

        if (query) {
          const fullText = entry.body || entry.headline || entry.text || '';
          const tokens = query.toLowerCase().split(/\s+/).filter(Boolean);
          const firstToken = tokens[0] || '';
          const lowerFull = fullText.toLowerCase();
          const matchIdx = lowerFull.indexOf(firstToken);

          let snippet, start, end;
          if (matchIdx >= 0) {
            start = Math.max(0, matchIdx - 25);
            end = Math.min(fullText.length, matchIdx + 55);
            snippet = fullText.slice(start, end);
          } else {
            snippet = fullText.slice(0, 80);
            start = 0;
            end = snippet.length;
          }

          if (start > 0) snippet = '…' + snippet;
          if (end < fullText.length) snippet += '…';

          // Build highlighted snippet using safe DOM nodes
          let remaining = snippet;
          const sortedTokens = tokens.slice().sort((a, b) => b.length - a.length);
          while (remaining.length > 0) {
            let bestIdx = -1, bestTok = '';
            const lowerRem = remaining.toLowerCase();
            for (const tok of sortedTokens) {
              const idx = lowerRem.indexOf(tok);
              if (idx >= 0 && (bestIdx < 0 || idx < bestIdx)) {
                bestIdx = idx;
                bestTok = tok;
              }
            }
            if (bestIdx < 0) {
              preview.appendChild(document.createTextNode(remaining));
              break;
            }
            if (bestIdx > 0) preview.appendChild(document.createTextNode(remaining.slice(0, bestIdx)));
            const mark = document.createElement('mark');
            mark.textContent = remaining.slice(bestIdx, bestIdx + bestTok.length);
            preview.appendChild(mark);
            remaining = remaining.slice(bestIdx + bestTok.length);
          }
        } else {
          const text = (entry.body || entry.headline || entry.text || '').slice(0, 80);
          preview.textContent = text + (text.length >= 80 ? '…' : '');
        }

        item.appendChild(dateLabel);
        item.appendChild(preview);
        item.addEventListener('click', () => {
          if (searchInput && searchInput.value) searchInput.value = '';
          journalApp.switchTab('write');
          journalApp.loadEntry(entry.date);
        });
        entryList.appendChild(item);
      });
    } catch (e) {
      // silent
    }
  };

  // ── Memory Echo ───────────────────────────────────────────────────────────
  journalApp.refreshEcho = async function () {
    if (!echoText) return;
    const draft = writingArea ? writingArea.value.trim() : '';
    if (!draft) {
      echoText.textContent = 'Write something and echoes from your past will appear here.';
      return;
    }

    try {
      const res = await fetch(`/api/echo?vault=${journalApp.vault}`, {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ draft_text: draft, exclude_date: journalApp.currentDate })
      });
      if (!res.ok) return;
      const data = await res.json();
      const e = Array.isArray(data.echoes) ? data.echoes[0] : data.echoes;
      if (e && e.quote) {
        echoText.textContent = `"${e.quote}" — ${formatDate(e.date)}`;
      } else {
        echoText.textContent = 'No echoes yet. Keep writing — your past self will speak.';
      }
    } catch (e) {
      // silent
    }
  };

  // ── Auto-save (debounced 800ms) ───────────────────────────────────────────
  const autoSave = debounce(async function () {
    const text = writingArea ? writingArea.value.trim() : '';
    if (!text) return;

    setSaveStatus('Saving…');

    try {
      const res = await fetch(`/api/entries?vault=${journalApp.vault}`, {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({
          date: journalApp.currentDate,
          text: text,
          mood: moodSelect ? moodSelect.value : '',
          energy: '',
          tags: []
        })
      });
      if (res.ok) {
        setSaveStatus('Saved ✓');
        journalApp.loadEntries();
        journalApp.refreshEcho();
        journalApp.loadVault();
      } else {
        setSaveStatus('Save failed');
      }
    } catch (e) {
      setSaveStatus('Save failed');
    }
  }, 800);

  // ── Wire events ───────────────────────────────────────────────────────────
  if (datePicker) {
    datePicker.addEventListener('change', () => {
      if (!/^\d{4}-\d{2}-\d{2}$/.test(datePicker.value)) return;
      journalApp.loadEntry(datePicker.value);
    });
  }

  if (writingArea) writingArea.addEventListener('input', autoSave);
  if (moodSelect) moodSelect.addEventListener('change', autoSave);

  // ── Search (debounced 120ms) ──────────────────────────────────────────────
  if (searchInput) {
    const debouncedSearch = debounce(() => {
      journalApp.loadEntries(searchInput.value.trim());
    }, 120);
    searchInput.addEventListener('input', debouncedSearch);
  }

  // ── Quick Spark ───────────────────────────────────────────────────────────
  // ── Quick Sparks modal ────────────────────────────────────────────────────
  const sparksModal = qs('#sparksModal');
  const sparkInput = qs('#sparkInput');
  const sparkAddBtn = qs('#sparkAddBtn');
  const sparksList = qs('#sparksList');
  const sparksCloseBtn = qs('#sparksCloseBtn');

  async function loadSparks() {
    if (!sparksList) return;
    try {
      const res = await fetch(`/api/sparks?vault=${journalApp.vault}`);
      if (!res.ok) throw new Error('Sparks fetch failed');
      const data = await res.json();
      const sparks = data.sparks || [];
      sparksList.innerHTML = '';
      if (sparks.length === 0) {
        sparksList.innerHTML = '<div class="spark-item" style="opacity:0.5">No sparks yet — jot your first thought!</div>';
        return;
      }
      // Newest first, with delete buttons
      const sorted = sparks.map((s, idx) => ({ text: s.text || s, idx })).reverse();
      sorted.forEach(item => {
        const div = document.createElement('div');
        div.className = 'spark-item';

        const span = document.createElement('span');
        span.textContent = item.text;
        div.appendChild(span);

        const delBtn = document.createElement('button');
        delBtn.className = 'fact-delete-btn';
        delBtn.textContent = '✕';
        delBtn.addEventListener('click', async () => {
          try {
            await fetch(`/api/sparks/${item.idx}?vault=${journalApp.vault}`, { method: 'DELETE' });
            await loadSparks();
          } catch (e) { /* silent */ }
        });
        div.appendChild(delBtn);

        sparksList.appendChild(div);
      });
    } catch (e) {
      sparksList.innerHTML = '<div class="spark-item" style="opacity:0.5">Could not load sparks.</div>';
    }
  }

  async function addSpark() {
    if (!sparkInput) return;
    const text = sparkInput.value.trim();
    if (!text) return;
    sparkInput.value = '';
    const now = new Date();
    const pad = n => String(n).padStart(2, '0');
    const timestamp = `${now.getFullYear()}-${pad(now.getMonth() + 1)}-${pad(now.getDate())} ${pad(now.getHours())}:${pad(now.getMinutes())}:${pad(now.getSeconds())}`;
    try {
      const res = await fetch(`/api/sparks?vault=${journalApp.vault}`, {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ text, timestamp })
      });
      if (res.ok) await loadSparks();
    } catch (e) { /* silent */ }
  }

  if (sparkBtn && sparksModal) {
    sparkBtn.addEventListener('click', () => {
      sparksModal.classList.remove('hidden');
      loadSparks();
      if (sparkInput) sparkInput.focus();
    });
  }

  if (sparkAddBtn) {
    sparkAddBtn.addEventListener('click', addSpark);
  }

  if (sparkInput) {
    sparkInput.addEventListener('keydown', (e) => {
      if (e.key === 'Enter') {
        e.preventDefault();
        addSpark();
      }
    });
  }

  if (sparksCloseBtn && sparksModal) {
    sparksCloseBtn.addEventListener('click', () => {
      sparksModal.classList.add('hidden');
    });
  }

  if (sparksModal) {
    sparksModal.addEventListener('click', (e) => {
      if (e.target === sparksModal) {
        sparksModal.classList.add('hidden');
      }
    });

    // Close sparks modal with Escape key
    document.addEventListener('keydown', (e) => {
      if (e.key === 'Escape' && !sparksModal.classList.contains('hidden')) {
        sparksModal.classList.add('hidden');
      }
    });
  }

  // ── Navbar Tab Clicks ─────────────────────────────────────────────────────
  qsa('.tab').forEach(tab => {
    tab.addEventListener('click', () => {
      journalApp.switchTab(tab.dataset.view);
    });
  });

  // ── Close Today ───────────────────────────────────────────────────────────
  const closeBtn = qs('#view-write .close-btn');
  if (closeBtn) {
    closeBtn.addEventListener('click', async () => {
      // Save current text immediately if non-empty
      const text = writingArea ? writingArea.value.trim() : '';
      
      // If writing area is empty, show error and return
      if (!text) {
        setSaveStatus('Write something before closing today.');
        return;
      }
      
      if (text) {
        try {
          await fetch(`/api/entries?vault=${journalApp.vault}`, {
            method: 'POST',
            headers: { 'Content-Type': 'application/json' },
            body: JSON.stringify({
              date: journalApp.currentDate,
              text: text,
              mood: moodSelect ? moodSelect.value : '',
              energy: '',
              tags: []
            })
          });
        } catch (e) { /* silent */ }
      }

      // Show loading state
      const originalText = closeBtn.textContent;
      closeBtn.disabled = true;
      closeBtn.textContent = 'Closing…';
      setSaveStatus('Closing…');

      try {
        const res = await fetch(`/api/close-today?vault=${journalApp.vault}`, {
          method: 'POST',
          headers: { 'Content-Type': 'application/json' },
          body: JSON.stringify({ date: journalApp.currentDate, background: true })
        });
        if (res.ok) {
          const data = await res.json();

          // Lock editor after successful close
          if (writingArea) writingArea.readOnly = true;
          if (moodSelect) moodSelect.disabled = true;
          closeBtn.disabled = true;
          closeBtn.textContent = 'Closed ✓';
          closeBtn.classList.add('is-closed');

          setSaveStatus('Saved & Closed ✓');
          journalApp.loadEntries();
          journalApp.loadVault();
          [5000, 12000, 22000, 35000].forEach(ms => setTimeout(() => journalApp.loadMindModel && journalApp.loadMindModel(), ms));

          // Skip celebration modal if already closed
          if (data.already_closed) return;

          // Open celebration modal
          const celebrationModal = qs('#celebrationModal');
          const celebrationTitle = qs('#celebrationTitle');
          const celebrationMessage = qs('#celebrationMessage');
          const celebrationSubnote = qs('#celebrationSubnote');
          const celebrationClose = qs('#celebrationClose');

          if (celebrationModal) {
            celebrationModal.classList.remove('hidden');

            // Set title based on streak
            const streak = (data.stats && data.stats.current_streak) || 1;
            if (celebrationTitle) {
              celebrationTitle.textContent = streak > 1 ? `🔥 Congrats! ${streak}-Day Streak!` : '✨ Day Closed!';
            }

            // Rotate through motivational quotes
            const MOTIVATION_QUOTES = [
              'Every day is a fresh start. Embrace the possibilities.',
              'Small steps lead to big changes. Keep moving forward.',
              'You are the author of your own story. Write it well.',
              'Progress, not perfection. Celebrate every win.',
              'Your future self will thank you for the work you do today.',
              'Challenges are opportunities in disguise. Face them with courage.',
              'Consistency is the bridge between goals and accomplishment.',
              'Believe in yourself and all that you are.',
              'The best time to start was yesterday. The next best time is now.',
              'Every expert was once a beginner. Keep learning.',
              'Your potential is endless. Unlock it one day at a time.',
              'Success is the sum of small efforts, repeated daily.',
              'Don\'t watch the clock; do what it does. Keep going.',
              'You don\'t have to be great to start, but you have to start to be great.',
              'The only way to do great work is to love what you do.',
              'It always seems impossible until it\'s done.',
              'Your limitation is only your imagination.',
              'Great things never come from comfort zones.',
              'Dream bigger. Do bigger.',
              'Push yourself, because no one else is going to do it for you.',
              'Sometimes later becomes never. Do it now.',
              'Don\'t stop until you\'re proud.',
              'Start where you are. Use what you have. Do what you can.',
              'The harder you work for something, the greater you\'ll feel when you achieve it.',
              'Dream it. Wish it. Do it.',
              'Success isn\'t always about greatness. It\'s about consistency.',
              'Don\'t limit your challenges. Challenge your limits.',
              'Wake up with determination. Go to bed with satisfaction.',
              'Do something today that your future self will thank you for.',
              'Little by little, one travels far.',
              'Be so busy improving yourself that you have no time to criticize others.',
              'The secret of getting ahead is getting started.',
              'It\'s going to be hard. If it wasn\'t hard, everyone would do it. The hard is what makes it great.',
              'Don\'t watch the ocean and wait for the waves. Go make some.',
              'You are never too old to set another goal or to dream a new dream.'
            ];

            let quoteIdx = 0;
            try {
              const saved = localStorage.getItem('journal-quote-idx');
              if (saved !== null) quoteIdx = parseInt(saved, 10) || 0;
            } catch (e) { /* storage unavailable */ }

            if (celebrationMessage) {
              celebrationMessage.textContent = MOTIVATION_QUOTES[quoteIdx % MOTIVATION_QUOTES.length];
            }

            try {
              localStorage.setItem('journal-quote-idx', String((quoteIdx + 1) % MOTIVATION_QUOTES.length));
            } catch (e) { /* storage unavailable */ }

            // Set subnote
            if (celebrationSubnote) {
              celebrationSubnote.textContent = 'Your Mind Model is quietly updating in the background.';
            }
          }
        } else {
          closeBtn.disabled = false;
          closeBtn.textContent = originalText;
          setSaveStatus('Could not close today');
        }
      } catch (e) {
        closeBtn.disabled = false;
        closeBtn.textContent = originalText;
        setSaveStatus('Network error — try again');
      }
    });
  }

  // ── Delete Entry ──────────────────────────────────────────────────────────
  const deleteBtn = qs('#deleteEntryBtn');
  if (deleteBtn) {
    deleteBtn.addEventListener('click', async () => {
      const confirmed = await showConfirmModal('Delete Entry', 'Delete this entry and any Mind Model items from this date? This cannot be undone.', 'Delete');
      if (!confirmed) return;
      try {
        const res = await fetch(`/api/entries/${journalApp.currentDate}?vault=${journalApp.vault}`, { method: 'DELETE' });
        if (res.ok) {
          if (writingArea) writingArea.value = '';
          if (moodSelect) moodSelect.value = '';
          // Unlock editor
          if (writingArea) writingArea.readOnly = false;
          if (moodSelect) moodSelect.disabled = false;
          const closeBtn = qs('#view-write .close-btn');
          if (closeBtn) {
            closeBtn.disabled = false;
            closeBtn.textContent = 'Close Today';
            closeBtn.classList.remove('is-closed');
          }
          setSaveStatus('Deleted');
          journalApp.loadEntries();
          journalApp.loadVault();
          if (journalApp.loadMindModel) journalApp.loadMindModel();
          journalApp.refreshEcho();
        } else {
          setSaveStatus('Delete failed');
        }
      } catch (e) {
        setSaveStatus('Network error');
      }
    });
  }

  // ── Import Entry ──────────────────────────────────────────────────────────
  const importBtn = qs('#importEntryBtn');
  const importFile = qs('#importFileInput');
  if (importBtn && importFile) {
    importBtn.addEventListener('click', () => importFile.click());
    importFile.addEventListener('change', async () => {
      const file = importFile.files[0];
      if (!file) return;
      const text = await file.text();
      const dateMatch = file.name.match(/(\d{4}-\d{2}-\d{2})/);
      const suggested = dateMatch ? dateMatch[1] : journalApp.currentDate;
      const chosenDate = await showDatePromptModal('Import Journal Entry', 'Choose the date for this journal entry:', suggested);
      if (!chosenDate || !/^\d{4}-\d{2}-\d{2}$/.test(chosenDate)) {
        importFile.value = '';
        return;
      }
      try {
        const res = await fetch(`/api/entries?vault=${journalApp.vault}`, {
          method: 'POST',
          headers: { 'Content-Type': 'application/json' },
          body: JSON.stringify({ date: chosenDate, text: text, mood: '', energy: '', tags: [] })
        });
        if (res.ok) {
          journalApp.currentDate = chosenDate;
          if (datePicker) datePicker.value = chosenDate;
          journalApp.loadEntry(chosenDate);
          journalApp.loadEntries();
          journalApp.loadVault();
          setSaveStatus('Imported ✓');
        } else {
          setSaveStatus('Import failed');
        }
      } catch (e) {
        setSaveStatus('Network error');
      }
      importFile.value = '';
    });
  }

  // ── Mind Model ────────────────────────────────────────────────────────────
  journalApp.loadMindModel = async function () {
    const view = qs('#view-mindmodel');
    if (!view) return;

    const grid = qs('.mind-model-grid');
    if (!grid) return;

    try {
      const res = await fetch(`/api/mind-model?vault=${journalApp.vault}`);
      if (!res.ok) return;
      const data = await res.json();
      const facts = (data.facts || []).filter(f => f.status !== 'dismissed');

      grid.innerHTML = '';

      // 1. Goals (category === "goal" and status !== "achieved")
      const goals = facts.filter(f => (f.category === 'goal' || f.category === 'project') && f.status !== 'achieved');
      const goalCard = document.createElement('div');
      goalCard.className = 'mind-card';
      goalCard.innerHTML = '<h3>🎯 Goals</h3>';
      if (goals.length === 0) {
        goalCard.innerHTML += '<p class="muted">No active goals yet.</p>';
      } else {
        const ul = document.createElement('ul');
        ul.className = 'mind-list';
        goals.forEach(fact => {
          const li = document.createElement('li');
          const span = document.createElement('span');
          span.textContent = fact.content;
          li.appendChild(span);

          const checkBtn = document.createElement('button');
          checkBtn.className = 'goal-check-btn';
          checkBtn.textContent = '✓';
          checkBtn.title = 'Mark as achieved';
          checkBtn.addEventListener('click', async () => {
            await fetch(`/api/mind-model?vault=${journalApp.vault}`, {
              method: 'PATCH',
              headers: { 'Content-Type': 'application/json' },
              body: JSON.stringify({ id: fact.id, action: 'achieve' })
            });
            startFireworks();
            const modal = qs('#celebrationModal');
            if (modal) {
              qs('#celebrationTitle').textContent = '🎉 Goal Achieved!';
              qs('#celebrationMessage').textContent = `Congrats! Your goal "${fact.content}" is achieved!`;
              qs('#celebrationSubnote').textContent = 'Keep the momentum going.';
              modal.classList.remove('hidden');
            }
            journalApp.loadMindModel();
          });
          li.appendChild(checkBtn);

          const delBtn = document.createElement('button');
          delBtn.className = 'fact-delete-btn';
          delBtn.textContent = '✕';
          delBtn.title = 'Delete goal';
          delBtn.addEventListener('click', async () => {
            await fetch(`/api/mind-model?vault=${journalApp.vault}`, {
              method: 'PATCH',
              headers: { 'Content-Type': 'application/json' },
              body: JSON.stringify({ id: fact.id, action: 'delete' })
            });
            journalApp.loadMindModel();
          });
          li.appendChild(delBtn);

          ul.appendChild(li);
        });
        goalCard.appendChild(ul);
      }
      grid.appendChild(goalCard);

      // 2. Achieved Goals (status === "achieved")
      const achieved = facts.filter(f => f.status === 'achieved');
      const achievedCard = document.createElement('div');
      achievedCard.className = 'mind-card achieved-card';
      achievedCard.innerHTML = '<h3>🏆 Achieved Goals</h3>';
      if (achieved.length === 0) {
        achievedCard.innerHTML += '<p class="muted">Complete a goal to celebrate it here.</p>';
      } else {
        const ul = document.createElement('ul');
        ul.className = 'mind-list';
        achieved.forEach(fact => {
          const li = document.createElement('li');
          const span = document.createElement('span');
          span.textContent = '✓ ' + fact.content;
          li.appendChild(span);

          const delBtn = document.createElement('button');
          delBtn.className = 'fact-delete-btn';
          delBtn.textContent = '✕';
          delBtn.title = 'Remove from achieved';
          delBtn.addEventListener('click', async () => {
            await fetch(`/api/mind-model?vault=${journalApp.vault}`, {
              method: 'PATCH',
              headers: { 'Content-Type': 'application/json' },
              body: JSON.stringify({ id: fact.id, action: 'delete' })
            });
            journalApp.loadMindModel();
          });
          li.appendChild(delBtn);

          ul.appendChild(li);
        });
        achievedCard.appendChild(ul);
      }
      grid.appendChild(achievedCard);

      // 3. Principles
      const principles = facts.filter(f => f.category === 'principle');
      const principleCard = document.createElement('div');
      principleCard.className = 'mind-card';
      principleCard.innerHTML = '<h3>🧭 Principles</h3>';
      if (principles.length === 0) {
        principleCard.innerHTML += '<p class="muted">No principles yet.</p>';
      } else {
        const ul = document.createElement('ul');
        ul.className = 'mind-list';
        principles.forEach(fact => {
          const li = document.createElement('li');
          const span = document.createElement('span');
          span.textContent = fact.content;
          li.appendChild(span);

          const delBtn = document.createElement('button');
          delBtn.className = 'fact-delete-btn';
          delBtn.textContent = '✕';
          delBtn.title = 'Delete principle';
          delBtn.addEventListener('click', async () => {
            await fetch(`/api/mind-model?vault=${journalApp.vault}`, {
              method: 'PATCH',
              headers: { 'Content-Type': 'application/json' },
              body: JSON.stringify({ id: fact.id, action: 'delete' })
            });
            journalApp.loadMindModel();
          });
          li.appendChild(delBtn);

          ul.appendChild(li);
        });
        principleCard.appendChild(ul);
      }
      grid.appendChild(principleCard);

      // 4. Habits
      const habits = facts.filter(f => f.category === 'habit');
      const habitCard = document.createElement('div');
      habitCard.className = 'mind-card';
      habitCard.innerHTML = '<h3>🔁 Habits</h3>';
      if (habits.length === 0) {
        habitCard.innerHTML += '<p class="muted">No habits yet.</p>';
      } else {
        const ul = document.createElement('ul');
        ul.className = 'mind-list';
        habits.forEach(fact => {
          const li = document.createElement('li');
          const span = document.createElement('span');
          span.textContent = fact.content;
          li.appendChild(span);

          const delBtn = document.createElement('button');
          delBtn.className = 'fact-delete-btn';
          delBtn.textContent = '✕';
          delBtn.title = 'Delete habit';
          delBtn.addEventListener('click', async () => {
            await fetch(`/api/mind-model?vault=${journalApp.vault}`, {
              method: 'PATCH',
              headers: { 'Content-Type': 'application/json' },
              body: JSON.stringify({ id: fact.id, action: 'delete' })
            });
            journalApp.loadMindModel();
          });
          li.appendChild(delBtn);

          ul.appendChild(li);
        });
        habitCard.appendChild(ul);
      }
      grid.appendChild(habitCard);


      // 5. Blockers
      const blockers = facts.filter(f => f.category === 'blocker');
      const blockerCard = document.createElement('div');
      blockerCard.className = 'mind-card';
      blockerCard.innerHTML = '<h3>🚧 Blockers</h3>';
      if (blockers.length === 0) {
        blockerCard.innerHTML += '<p class="muted">No blockers yet.</p>';
      } else {
        const ul = document.createElement('ul');
        ul.className = 'mind-list';
        blockers.forEach(fact => {
          const li = document.createElement('li');
          const span = document.createElement('span');
          span.textContent = fact.content;
          li.appendChild(span);

          const delBtn = document.createElement('button');
          delBtn.className = 'fact-delete-btn';
          delBtn.textContent = '✕';
          delBtn.title = 'Delete blocker';
          delBtn.addEventListener('click', async () => {
            await fetch(`/api/mind-model?vault=${journalApp.vault}`, {
              method: 'PATCH',
              headers: { 'Content-Type': 'application/json' },
              body: JSON.stringify({ id: fact.id, action: 'delete' })
            });
            journalApp.loadMindModel();
          });
          li.appendChild(delBtn);

          ul.appendChild(li);
        });
        blockerCard.appendChild(ul);
      }
      grid.appendChild(blockerCard);

    } catch (e) {
      // silent
    }
  };

  // ── Mirror view ──────────────────────────────────────────────────────────
  const mirrorAnswerText = qs('#view-mirror .answer-text');
  const mirrorCitationPills = qs('#view-mirror .citation-pills');
  const mirrorAskInput = qs('#view-mirror .ask-input');
  const mirrorAskBtn = qs('#view-mirror .ask-btn');
  const lensCards = qsa('#view-mirror .lens-card');
  const mirrorHistoryList = qs('#mirrorHistoryList');
  let isMirrorGenerating = false;
let mirrorReqSeq = 0;

  function renderSimpleMarkdown(text) {
    if (!text) return '';
    let html = text
      .replace(/&/g, '&amp;')
      .replace(/</g, '&lt;')
      .replace(/>/g, '&gt;')
      .replace(/\$\s*\\rightarrow\s*\$/g, '→')
      .replace(/^### (.+)$/gm, '<h4>$1</h4>')
      .replace(/^## (.+)$/gm, '<h4>$1</h4>')
      .replace(/\*\*(.+?)\*\*/g, '<strong>$1</strong>')
      .replace(/\*(.+?)\*/g, '<em>$1</em>');

    const lines = html.split('\n');
    let result = '';
    let inList = false;
    let paragraph = [];

    for (const line of lines) {
      const trimmed = line.trim();
      if (/^[-•]\s/.test(trimmed)) {
        if (paragraph.length) {
          result += '<p>' + paragraph.join(' ') + '</p>';
          paragraph = [];
        }
        if (!inList) {
          result += '<ul>';
          inList = true;
        }
        result += '<li>' + trimmed.replace(/^[-•]\s+/, '') + '</li>';
      } else {
        if (inList) {
          result += '</ul>';
          inList = false;
        }
        if (trimmed === '') {
          if (paragraph.length) {
            result += '<p>' + paragraph.join(' ') + '</p>';
            paragraph = [];
          }
        } else if (/^<h4>/.test(trimmed)) {
          if (paragraph.length) {
            result += '<p>' + paragraph.join(' ') + '</p>';
            paragraph = [];
          }
          result += trimmed;
        } else {
          paragraph.push(trimmed);
        }
      }
    }
    if (inList) result += '</ul>';
    if (paragraph.length) result += '<p>' + paragraph.join(' ') + '</p>';
    return result;
  }

  function renderMirrorAnswer(answer, citations) {
    if (mirrorAnswerText) {
      mirrorAnswerText.innerHTML = renderSimpleMarkdown(answer || '');
    }
    if (mirrorCitationPills) {
      mirrorCitationPills.innerHTML = '';
      if (citations && citations.length > 0) {
        citations.forEach(cit => {
          const btn = document.createElement('button');
          btn.className = 'citation-pill';
          if (typeof cit === 'string') {
            btn.textContent = `[${cit}]`;
            btn.title = cit;
          } else {
            btn.textContent = `[${cit.date}]`;
            btn.title = [cit.headline, cit.excerpt].filter(Boolean).join(' — ');
          }
          btn.addEventListener('click', () => {
            const date = typeof cit === 'string' ? cit : cit.date;
            journalApp.switchTab('write');
            journalApp.loadEntry(date);
          });
          mirrorCitationPills.appendChild(btn);
        });
      }
    }
  }

  journalApp.loadMirrorHistory = async function () {
    try {
      const res = await fetch(`/api/mirror/history?vault=${journalApp.vault}`);
      if (!res.ok) throw new Error('Failed to load history');
      const data = await res.json();
      const chats = data.chats || [];

      if (mirrorHistoryList) {
        mirrorHistoryList.innerHTML = '';
        if (chats.length === 0) {
          mirrorHistoryList.innerHTML = '<div class="history-empty">No past conversations yet.</div>';
        } else {
          chats.forEach(chat => {
            const item = document.createElement('div');
            item.className = 'history-item';
            const q = document.createElement('div');
            q.className = 'history-question';
            q.textContent = chat.question || '(no question)';
            const meta = document.createElement('div');
            meta.className = 'history-meta';
            const dateSpan = document.createElement('span');
            dateSpan.className = 'history-date';
            dateSpan.textContent = (chat.created_at || chat.date || '').slice(0, 10);
            meta.appendChild(dateSpan);
            if (chat.lens) {
              const lensSpan = document.createElement('span');
              lensSpan.className = 'history-lens';
              lensSpan.textContent = chat.lens;
              meta.appendChild(lensSpan);
            }
            item.appendChild(q);
            item.appendChild(meta);
            const delBtn = document.createElement('button');
            delBtn.className = 'fact-delete-btn history-delete-btn';
            delBtn.textContent = '✕';
            delBtn.title = 'Delete conversation';
            delBtn.addEventListener('click', async (e) => {
              e.stopPropagation();
              const confirmed = await showConfirmModal('Delete Conversation', 'Delete this past conversation from Mirror history?', 'Delete');
              if (!confirmed) return;
              try {
                await fetch(`/api/mirror/history/${chat.id}?vault=${journalApp.vault}`, { method: 'DELETE' });
                journalApp.loadMirrorHistory();
              } catch (err) {
                // Silently fail
              }
            });
            item.appendChild(delBtn);
            item.addEventListener('click', () => {
              ++mirrorReqSeq;
              renderMirrorAnswer(chat.answer, chat.citations);
              if (mirrorAnswerText) {
                mirrorAnswerText.closest('.sample-answer').scrollIntoView({ behavior: 'smooth', block: 'start' });
              }
            });
            item.addEventListener('contextmenu', (e) => {
              e.preventDefault();
              const menu = qs('#historyContextMenu');
              if (menu) {
                menu.dataset.chatId = chat.id;
                const x = Math.min(e.clientX, window.innerWidth - 200);
                const y = Math.min(e.clientY, window.innerHeight - 60);
                menu.style.left = `${x}px`;
                menu.style.top = `${y}px`;
                menu.classList.remove('hidden');
              }
            });
            mirrorHistoryList.appendChild(item);
          });
        }
      }
    } catch (e) {
      // Silently fail — history is non-critical
    }
  };

  if (mirrorAskBtn && mirrorAskInput) {
    const askMirror = async () => {
      const question = mirrorAskInput.value.trim();
      if (!question) return;

      const reqId = ++mirrorReqSeq;
      mirrorAskBtn.disabled = true;
      isMirrorGenerating = true;
      renderMirrorAnswer('Reflecting…', []);

      try {
        const res = await fetch(`/api/mirror/ask?vault=${journalApp.vault}`, {
          method: 'POST',
          headers: { 'Content-Type': 'application/json' },
          body: JSON.stringify({ question })
        });
        if (!res.ok) throw new Error('Ask failed');
        const data = await res.json();
        if (data.ok && data.result) {
          if (reqId === mirrorReqSeq) renderMirrorAnswer(data.result.answer, data.result.citations);
          mirrorAskInput.value = '';
          journalApp.loadMirrorHistory();
        } else {
          if (reqId === mirrorReqSeq) renderMirrorAnswer('Sorry, I could not reflect on that.', []);
        }
      } catch (e) {
        if (reqId === mirrorReqSeq) renderMirrorAnswer('Sorry, something went wrong.', []);
      } finally {
        mirrorAskBtn.disabled = false;
        isMirrorGenerating = false;
      }
    };

    mirrorAskBtn.addEventListener('click', askMirror);
    mirrorAskInput.addEventListener('keydown', (e) => {
      if (e.key === 'Enter' && !e.shiftKey) {
        e.preventDefault();
        askMirror();
      }
    });
  }

  const lensIds = ['emotional_patterns', 'behavioral_loops', 'goal_alignment', 'energy_trends'];
  lensCards.forEach((card, idx) => {
    if (idx >= lensIds.length) return;
    const lensId = lensIds[idx];
    card.addEventListener('click', async () => {
      const reqId = ++mirrorReqSeq;
      isMirrorGenerating = true;
      renderMirrorAnswer('Running lens…', []);
      try {
        const res = await fetch(`/api/mirror/lens/${lensId}?vault=${journalApp.vault}`, {
          method: 'POST',
          headers: { 'Content-Type': 'application/json' },
          body: JSON.stringify({})
        });
        if (!res.ok) throw new Error('Lens failed');
        const data = await res.json();
        if (data.ok && data.result) {
          if (reqId === mirrorReqSeq) renderMirrorAnswer(data.result.answer, data.result.citations);
          journalApp.loadMirrorHistory();
        } else {
          if (reqId === mirrorReqSeq) renderMirrorAnswer('Sorry, the lens could not run.', []);
        }
      } catch (e) {
        if (reqId === mirrorReqSeq) renderMirrorAnswer('Sorry, something went wrong.', []);
      } finally {
        isMirrorGenerating = false;
      }
    });
  });

  // ── Vault view ───────────────────────────────────────────────────────────
  const vaultStatNumbers = qsa('#view-vault .quick-stats .stat-card .stat-number');
  const vaultStorageSize = qs('#view-vault .storage-size');
  const vaultHeatmapGrid = qs('#view-vault .heatmap-grid');
  const vaultHeatmapMonths = qs('#view-vault .heatmap-months');
  const vaultToggleBtns = qsa('#view-vault .segmented-toggle .toggle-btn');
  const vaultBackupBtn = qs('#view-vault .vault-buttons .pill-btn.backup');
  const vaultExportBtn = qs('#view-vault .vault-buttons .pill-btn.export');
  const vaultClearBtn = qs('#view-vault .vault-buttons .pill-btn.clear');

  journalApp.loadVault = async function () {
    try {
      const res = await fetch(`/api/vault/stats?vault=${journalApp.vault}`);
      if (!res.ok) throw new Error('Vault stats failed');
      const data = await res.json();
      const stats = data.stats || {};
      const heatmap = data.heatmap || [];

      // Update stat cards: total_entries, current_streak, total_words
      if (vaultStatNumbers.length >= 3) {
        vaultStatNumbers[0].textContent = stats.total_entries || 0;
        vaultStatNumbers[1].textContent = stats.current_streak || 0;
        vaultStatNumbers[2].textContent = (stats.total_words || 0).toLocaleString();
      }

      // Update storage size
      if (vaultStorageSize) {
        vaultStorageSize.textContent = `${stats.total_entries || 0} entries • Vault: ${journalApp.vault}`;
      }

      // Rebuild heatmap grid: 52 full Mon→Sun columns = 364 cells
      if (vaultHeatmapGrid) {
        vaultHeatmapGrid.innerHTML = '';
        const heatmapMap = {};
        heatmap.forEach(h => { heatmapMap[h.date] = h; });

        const today = new Date();
        today.setHours(0, 0, 0, 0);
        const dow = (today.getDay() + 6) % 7; // 0=Mon, 6=Sun
        const thisMonday = new Date(today);
        thisMonday.setDate(thisMonday.getDate() - dow);
        const startMonday = new Date(thisMonday);
        startMonday.setDate(startMonday.getDate() - 51 * 7);

        const monthNames = ['Jan','Feb','Mar','Apr','May','Jun','Jul','Aug','Sep','Oct','Nov','Dec'];
        const monthLabels = [];

        for (let w = 0; w < 52; w++) {
          for (let d = 0; d < 7; d++) {
            const cellDate = new Date(startMonday);
            cellDate.setDate(cellDate.getDate() + w * 7 + d);
            const yyyy = cellDate.getFullYear();
            const mm = String(cellDate.getMonth() + 1).padStart(2, '0');
            const dd = String(cellDate.getDate()).padStart(2, '0');
            const dateStr = `${yyyy}-${mm}-${dd}`;
            const entry = heatmapMap[dateStr];

            // Track month label placement
            if (d === 0) {
              const monthIdx = cellDate.getMonth();
              const monthName = monthNames[monthIdx];
              if (monthLabels.length === 0 || monthLabels[monthLabels.length - 1].name !== monthName) {
                monthLabels.push({ name: monthName, col: w + 1 });
              }
            }

            const cell = document.createElement('div');
            cell.className = 'heat-cell';

            if (entry && entry.word_count > 0) {
              let level = 1;
              if (entry.word_count >= 300) level = 3;
              else if (entry.word_count >= 100) level = 2;
              cell.classList.add(`level-${level}`);

              let title = `${dateStr}: ${entry.word_count} words`;
              if (entry.mood) title += ` • ${entry.mood}`;
              cell.title = title;

              cell.addEventListener('click', () => {
                journalApp.switchTab('write');
                journalApp.loadEntry(dateStr);
              });
            } else {
              cell.classList.add('level-0');
              cell.title = dateStr;
            }

            vaultHeatmapGrid.appendChild(cell);
          }
        }

        // Rebuild month labels
        if (vaultHeatmapMonths) {
          vaultHeatmapMonths.innerHTML = '';
          monthLabels.forEach(ml => {
            const span = document.createElement('span');
            span.textContent = ml.name;
            span.style.gridColumn = ml.col;
            vaultHeatmapMonths.appendChild(span);
          });
        }
      }

      // Update streak label with best streak
      const streakLabel = qs('#view-vault .quick-stats .stat-card:nth-child(2) .stat-label');
      if (streakLabel && stats.longest_streak > stats.current_streak) {
        streakLabel.textContent = `Day Streak (Best: ${stats.longest_streak})`;
      } else if (streakLabel) {
        streakLabel.textContent = 'Day Streak';
      }
    } catch (e) {
      // Silently fail — vault stats are non-critical
    }
  };

  // Vault switcher: Personal / Demo toggle
  function setVault(vaultName) {
    autoSave.cancel();
    journalApp.vault = vaultName;
    try { localStorage.setItem('journal-vault', vaultName); } catch (e) { /* storage unavailable */ }

    vaultToggleBtns.forEach(btn => {
      btn.classList.toggle('active', (btn.dataset.vault || btn.textContent.trim().toLowerCase()) === vaultName);
    });

    // Refresh all views
    journalApp.loadEntries();
    journalApp.loadEntry(journalApp.currentDate);
    journalApp.loadMindModel();
    journalApp.loadMirrorHistory();
    journalApp.loadVault();
    journalApp.loadProfile();
  }

  vaultToggleBtns.forEach(btn => {
    btn.addEventListener('click', () => {
      const vaultName = btn.dataset.vault || btn.textContent.trim().toLowerCase();
      if (vaultName && vaultName !== journalApp.vault) {
        setVault(vaultName);
      }
    });
  });

  // Restore vault from localStorage on startup
  (function restoreVault() {
    let saved = 'personal';
    try { saved = localStorage.getItem('journal-vault') || 'personal'; } catch (e) { /* storage unavailable */ }
    if (saved !== 'personal' && saved !== 'demo') saved = 'personal';
    journalApp.vault = saved;
    vaultToggleBtns.forEach(btn => {
      btn.classList.toggle('active', (btn.dataset.vault || btn.textContent.trim().toLowerCase()) === saved);
    });
  })();

  // Vault action buttons
  if (vaultBackupBtn) {
    vaultBackupBtn.addEventListener('click', () => {
      window.location.assign(`/api/vault/backup?vault=${journalApp.vault}`);
    });
  }

  if (vaultExportBtn) {
    vaultExportBtn.addEventListener('click', async () => {
      try {
        const res = await fetch(`/api/vault/export-jsonl?vault=${journalApp.vault}`);
        if (!res.ok) throw new Error('Export failed');
        const text = await res.text();
        const blob = new Blob([text], { type: 'application/x-ndjson' });
        const url = URL.createObjectURL(blob);
        const a = document.createElement('a');
        a.href = url;
        a.download = `${journalApp.vault}-continual-learning.jsonl`;
        document.body.appendChild(a);
        a.click();
        document.body.removeChild(a);
        URL.revokeObjectURL(url);
      } catch (e) {
        // Silently fail
      }
    });
  }

  if (vaultClearBtn) {
    vaultClearBtn.addEventListener('click', async () => {
      const confirmed = await showConfirmModal('Clear Demo Vault', 'Clear all entries and mind facts in the Demo vault? Your Personal vault will stay untouched.', 'Clear Demo');
      if (!confirmed) return;

      try {
        const res = await fetch('/api/vault/clear-demo?vault=demo', { method: 'POST' });
        if (!res.ok) throw new Error('Clear failed');

        if (journalApp.vault === 'demo') {
          // Refresh all views
          journalApp.loadEntries();
          journalApp.loadEntry(journalApp.currentDate);
          journalApp.loadMindModel();
          journalApp.loadMirrorHistory();
          journalApp.loadVault();
        } else {
          // Just refresh vault stats
          journalApp.loadVault();
        }

        // Brief feedback
        vaultClearBtn.textContent = '✓ Cleared';
        setTimeout(() => { vaultClearBtn.textContent = 'Clear Demo Data'; }, 2000);
      } catch (e) {
        vaultClearBtn.textContent = '✗ Failed';
        setTimeout(() => { vaultClearBtn.textContent = 'Clear Demo Data'; }, 2000);
      }
    });
  }

  // ── Profile ──────────────────────────────────────────────────────────────
  const profileNameInput = qs('#profileNameInput');
  const saveProfileBtn = qs('#saveProfileBtn');
  const profileStatus = qs('#profileStatus');

  journalApp.loadProfile = async function () {
    try {
      const res = await fetch(`/api/profile?vault=${journalApp.vault}`);
      if (!res.ok) throw new Error('Failed to load profile');
      const data = await res.json();
      const name = (data.profile && data.profile.name) || data.name || '';
      if (profileNameInput) {
        profileNameInput.value = name;
        if (name) {
          profileNameInput.readOnly = true;
          profileNameInput.classList.add('locked');
          if (saveProfileBtn) saveProfileBtn.textContent = 'Edit';
        } else {
          profileNameInput.readOnly = false;
          if (saveProfileBtn) saveProfileBtn.textContent = 'Save';
        }
      }
    } catch (e) {
      // Silently fail — profile is non-critical
    }
  };

  if (saveProfileBtn && profileNameInput) {
    const handleProfileSave = async () => {
      if (profileNameInput.readOnly) {
        // Unlock for editing
        profileNameInput.readOnly = false;
        profileNameInput.classList.remove('locked');
        saveProfileBtn.textContent = 'Save';
        profileNameInput.focus();
        profileNameInput.select();
        return;
      }

      const name = profileNameInput.value.trim();
      if (!name) return;

      saveProfileBtn.disabled = true;
      if (profileStatus) profileStatus.textContent = 'Saving…';

      try {
        const res = await fetch(`/api/profile?vault=${journalApp.vault}`, {
          method: 'POST',
          headers: { 'Content-Type': 'application/json' },
          body: JSON.stringify({ name })
        });
        if (!res.ok) throw new Error('Save failed');
        
        // Lock after successful save
        profileNameInput.readOnly = true;
        profileNameInput.classList.add('locked');
        saveProfileBtn.textContent = 'Edit';
        
        if (profileStatus) {
          profileStatus.textContent = 'Saved ✓';
          setTimeout(() => { profileStatus.textContent = ''; }, 2000);
        }
      } catch (e) {
        if (profileStatus) {
          profileStatus.textContent = '✗ Failed';
          setTimeout(() => { profileStatus.textContent = ''; }, 2000);
        }
      } finally {
        saveProfileBtn.disabled = false;
      }
    };

    saveProfileBtn.addEventListener('click', handleProfileSave);
    profileNameInput.addEventListener('keydown', (e) => {
      if (e.key === 'Enter') {
        e.preventDefault();
        handleProfileSave();
      }
    });
  }

  // ── Smart tab-switch behavior ─────────────────────────────────────────────
  const originalSwitchTab = journalApp.switchTab;
  journalApp.switchTab = function (tabName) {
    if (tabName === 'mirror' && !isMirrorGenerating) {
      // Clear the sample-answer box back to placeholder when switching to Mirror
      // unless a generation is in progress
      if (mirrorAnswerText) {
        mirrorAnswerText.innerHTML = 'Ask your past self anything, pick a Reflection Lens, or open a past conversation below.';
      }
      if (mirrorCitationPills) {
        mirrorCitationPills.innerHTML = '';
      }
    }
    if (tabName === 'mind' && journalApp.loadMindModel) journalApp.loadMindModel();
    if (tabName === 'vault' && journalApp.loadVault) journalApp.loadVault();
    originalSwitchTab(tabName);
  };

  // ── Celebration modal close listeners ────────────────────────────────────
  const celebrationModal = qs('#celebrationModal');
  const celebrationClose = qs('#celebrationClose');

  if (celebrationClose) {
    celebrationClose.addEventListener('click', () => {
      celebrationModal.classList.add('hidden');
      stopFireworks();
    });
  }

  if (celebrationModal) {
    celebrationModal.addEventListener('click', (e) => {
      if (e.target === celebrationModal) {
        celebrationModal.classList.add('hidden');
        stopFireworks();
      }
    });

    document.addEventListener('keydown', (e) => {
      if (e.key === 'Escape' && !celebrationModal.classList.contains('hidden')) {
        celebrationModal.classList.add('hidden');
        stopFireworks();
      }
    });
  }

  // ── Init ──────────────────────────────────────────────────────────────────
  loadTheme();
  journalApp.currentDate = todayStr();
  if (datePicker) datePicker.value = journalApp.currentDate;
  journalApp.loadEntry(journalApp.currentDate);
  journalApp.loadEntries();
  journalApp.loadMindModel();
  journalApp.loadMirrorHistory();
  journalApp.loadVault();
  journalApp.loadProfile();

  // Context menu: delete button + hide on outside click/scroll/Escape
  const ctxMenu = qs('#historyContextMenu');
  const ctxDeleteBtn = qs('#ctxDeleteChatBtn');
  if (ctxDeleteBtn) {
    ctxDeleteBtn.addEventListener('click', async () => {
      const targetId = ctxMenu?.dataset.chatId;
      if (!targetId) return;
      ctxMenu?.classList.add('hidden');
      const confirmed = await showConfirmModal('Delete Conversation', 'Delete this past conversation from Mirror history?', 'Delete');
      if (!confirmed) return;
      try {
        await fetch(`/api/mirror/history/${targetId}?vault=${journalApp.vault}`, { method: 'DELETE' });
        journalApp.loadMirrorHistory();
      } catch (e) {
        // Silently fail
      }
    });
  }
  document.addEventListener('click', (e) => {
    if (ctxMenu && !ctxMenu.contains(e.target)) ctxMenu.classList.add('hidden');
  });
  document.addEventListener('keydown', (e) => {
    if (e.key === 'Escape' && ctxMenu) ctxMenu.classList.add('hidden');
  });
})();