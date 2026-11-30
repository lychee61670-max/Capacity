/**
 * Capacity v1.0.0 — IBM Carbon Design System UI, Chinese List Labels,
 * Guided 3-Step Templates, Live Markdown Editor & Git Time Machine.
 * Classic IIFE script for Antigravity sidecar webview compatibility.
 */

(function () {
  'use strict';

  const STORAGE_THEME = 'capacity_theme_mode_v1'; // 'auto' | 'dark' | 'light'

  const THEME_PRESETS = {
    dark: {
      '--background': '#161616',
      '--card': '#262626',
      '--foreground': '#F4F4F4',
      '--muted-foreground': '#C6C6C6',
      '--border': '#393939',
      '--primary': '#0F62FE',
    },
    light: {
      '--background': '#FFFFFF',
      '--card': '#F4F4F4',
      '--foreground': '#161616',
      '--muted-foreground': '#525252',
      '--border': '#E0E0E0',
      '--primary': '#0F62FE',
    },
  };

  const CORE_FILENAMES = new Set([
    'GEMINI.md',
    'AGENTS.md',
    'SPEC.md',
    'PRD.md',
    'DESIGN.md',
    'DECISIONS.md',
    'CHECKLIST.md',
    'RUBRIC.md',
    'SOURCES.md',
    '00-BRIEF.md',
    '01-SPEC.md',
    '02-AUDIT.md',
  ]);

  const ROLE_TAG = {
    gemini: ['规则', 'tag-blue'],
    control: ['规格', 'tag-teal'],
    spec: ['规格', 'tag-teal'],
    skill: ['技能', 'tag-purple'],
    buried: ['待整理', 'tag-yellow'],
    doc: ['文档', 'tag-gray'],
    global: ['全局', 'tag-blue'],
  };

  const SEARCH_ICON = '<svg viewBox="0 0 24 24" width="14" height="14" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round"><circle cx="11" cy="11" r="8"/><line x1="21" y1="21" x2="16.65" y2="16.65"/></svg>';

  const STATE = {
    view: 'home', // 'home' | 'editor' | 'wizard' | 'rollback' | 'tools'
    toolsKind: 'doctor', // 'doctor' | 'chain' | 'sync'
    themeMode: 'auto',
    moreMenuOpen: false,
    customWsOpen: false,

    // Workspace & Home
    presets: [],
    hostRoots: [],
    manualRoot: '',
    currentRoot: '',
    overview: null,
    allFilesBase: [],
    filesList: [],
    filterCat: 'core', // 'core' | 'rule' | 'spec' | 'skill' | 'all'
    filterFolder: '__all__',
    collapsedGroups: {},
    searchQuery: '',
    bodySearch: '',
    searchingBody: false,

    // Editor
    editorFile: null,
    editorDraft: '',
    editorDirty: false,
    editorMode: 'edit', // 'edit' | 'preview'
    editorNotice: '',

    // 3-Step New Wizard
    wizStep: 1, // 1 | 2 | 3
    wizKind: 'project', // 'project' | 'single'
    wizTemplateId: 'software',
    wizInPlace: false,
    wizVariant: 'software',
    wizParentDir: '',
    wizName: '',
    wizGoal: '',
    wizPreview: null,
    wizSelectedFiles: null,
    wizPreviewFile: '',
    wizResult: null,
    templatesMeta: null,

    // Rollback
    tmTrackedFiles: [],
    tmRecentVault: [],
    tmSelectedPath: '',
    tmCommits: [],
    tmSelectedCommit: '',
    tmDiff: null,
    tmShowAllVault: false,

    // Tools
    doctor: null,
    chainTargetDir: '',
    chainData: null,
    syncPreview: null,

    // Modals
    pendingConfirm: null,
    batonText: '',
  };

  let workspaceRequest = 0;
  let hostWorkspaceObserved = false;
  let searchRequest = 0;
  let rollbackRequest = 0;
  let toastTimer = null;

  /* -----------------------------------------------------------------------
     Utilities
     ----------------------------------------------------------------------- */
  function escapeHtml(str) {
    if (str === null || str === undefined) return '';
    return String(str)
      .replace(/&/g, '&amp;')
      .replace(/</g, '&lt;')
      .replace(/>/g, '&gt;')
      .replace(/"/g, '&quot;');
  }

  function showToast(msg) {
    const el = document.getElementById('toast');
    if (!el) return;
    el.textContent = msg;
    el.classList.add('show');
    if (toastTimer) clearTimeout(toastTimer);
    toastTimer = setTimeout(() => el.classList.remove('show'), 2500);
  }

  function formatKb(bytes) {
    const kb = Math.round((Number(bytes || 0) / 1024) * 10) / 10;
    return `${kb < 0.1 && bytes > 0 ? '0.1' : kb} KB`;
  }

  function normPath(p) {
    return String(p || '').replace(/\\/g, '/');
  }

  function baseName(p) {
    const parts = normPath(p).split('/').filter(Boolean);
    return parts.length ? parts[parts.length - 1] : '';
  }

  function isUnderRoot(fullPath, rootPath) {
    if (!fullPath || !rootPath) return false;
    const fp = normPath(fullPath).replace(/\/+$/, '');
    const rp = normPath(rootPath).replace(/\/+$/, '');
    if (!rp) return false;
    const winStyle = /^[A-Za-z]:\//.test(rp);
    const fCmp = winStyle ? fp.toLowerCase() : fp;
    const rCmp = winStyle ? rp.toLowerCase() : rp;
    return fCmp.startsWith(rCmp + '/');
  }

  function shortPath(fullPath) {
    const p = String(fullPath || '');
    if (!p) return '';
    const np = normPath(p);
    const nr = STATE.currentRoot ? normPath(STATE.currentRoot).replace(/\/+$/, '') : '';
    if (nr && isUnderRoot(np, nr)) {
      return np.slice(nr.length + 1);
    }
    const macHome = np.match(/^\/Users\/[^/]+(\/.*)$/);
    if (macHome) return `~${macHome[1]}`;
    const winHome = np.match(/^[A-Za-z]:\/Users\/[^/]+(\/.*)$/i);
    if (winHome) return `~${winHome[1]}`;
    return p;
  }

  async function copyText(text, label = '内容') {
    try {
      if (navigator.clipboard && navigator.clipboard.writeText) {
        await navigator.clipboard.writeText(text);
        showToast(`已复制：${label}`);
        return true;
      }
    } catch {}
    try {
      const ta = document.createElement('textarea');
      ta.value = text;
      ta.style.position = 'fixed';
      ta.style.left = '-9999px';
      document.body.appendChild(ta);
      ta.select();
      document.execCommand('copy');
      document.body.removeChild(ta);
      showToast(`已复制：${label}`);
      return true;
    } catch {
      showToast('复制失败，请手动选中复制');
      return false;
    }
  }

  async function sendOrCopyPrompt(text, label) {
    try {
      if (window.sidecar && window.sidecar.agent && typeof window.sidecar.agent.sendMessage === 'function') {
        await window.sidecar.agent.sendMessage(text);
        showToast(`已发送：${label}`);
        return;
      }
    } catch {}
    await copyText(text, `${label}（可粘贴至对话）`);
  }

  function getFetchFn() {
    if (typeof window !== 'undefined' && window.sidecar && typeof window.sidecar.fetch === 'function') {
      return window.sidecar.fetch.bind(window.sidecar);
    }
    return window.fetch.bind(window);
  }

  async function apiCall(path, method = 'GET', body = undefined) {
    const fetchFn = getFetchFn();
    const opts = { method, headers: {} };
    if (method !== 'GET') {
      opts.headers['Content-Type'] = 'application/json';
      opts.body = JSON.stringify(body || {});
    }
    let res = await fetchFn(path, opts);
    if (res.status === 404 && method === 'POST' && path.startsWith('/api/') && path !== '/api/overview') {
      const op = path.slice('/api/'.length);
      res = await fetchFn('/api/overview', {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ __op: op, ...(body || {}) }),
      });
    }
    const data = await res.json().catch(() => ({ ok: false, error: `HTTP ${res.status}` }));
    if (!res.ok || data.ok === false) {
      throw new Error(data.error || `请求失败 (${res.status})`);
    }
    return data;
  }

  /* -----------------------------------------------------------------------
     Host-Adaptive Color Scheme
     ----------------------------------------------------------------------- */
  function parseRgb(cssColor) {
    const m = String(cssColor || '').match(/rgba?\(\s*([\d.]+)\s*,\s*([\d.]+)\s*,\s*([\d.]+)/i);
    if (!m) return null;
    return [Number(m[1]) / 255, Number(m[2]) / 255, Number(m[3]) / 255];
  }

  function syncColorScheme() {
    const rootEl = document.documentElement;
    let scheme = 'dark';
    if (STATE.themeMode === 'dark' || STATE.themeMode === 'light') {
      scheme = STATE.themeMode;
    } else {
      const bg = getComputedStyle(document.body).backgroundColor || getComputedStyle(rootEl).backgroundColor;
      const rgb = parseRgb(bg);
      if (rgb) {
        const lum = 0.2126 * rgb[0] + 0.7152 * rgb[1] + 0.0722 * rgb[2];
        scheme = lum < 0.45 ? 'dark' : 'light';
      } else if (window.matchMedia && !window.matchMedia('(prefers-color-scheme: dark)').matches) {
        scheme = 'light';
      }
    }
    rootEl.setAttribute('data-scheme', scheme);
  }

  function applyThemeMode(mode) {
    STATE.themeMode = ['auto', 'dark', 'light'].includes(mode) ? mode : 'auto';
    try { localStorage.setItem(STORAGE_THEME, STATE.themeMode); } catch {}
    const style = document.documentElement.style;
    const keys = Object.keys(THEME_PRESETS.dark);
    if (STATE.themeMode === 'auto') {
      keys.forEach((k) => style.removeProperty(k));
    } else {
      const preset = THEME_PRESETS[STATE.themeMode];
      keys.forEach((k) => style.setProperty(k, preset[k]));
    }
    syncColorScheme();
  }

  function cycleThemeMode() {
    const order = ['auto', 'dark', 'light'];
    const next = order[(order.indexOf(STATE.themeMode) + 1) % order.length];
    applyThemeMode(next);
    const labelMap = { auto: '跟随系统', dark: '深色', light: '浅色' };
    showToast(`外观已切至：${labelMap[next]}`);
    renderTopBar();
  }

  function initTheme() {
    let saved = 'auto';
    try { saved = localStorage.getItem(STORAGE_THEME) || 'auto'; } catch {}
    applyThemeMode(saved);
    window.addEventListener('message', (ev) => {
      if (ev.data && ev.data.type === 'theme-change') {
        setTimeout(syncColorScheme, 10);
      }
    });
  }

  /* -----------------------------------------------------------------------
     Markdown Preview & Diff Helpers
     ----------------------------------------------------------------------- */
  function formatInlineMd(raw) {
    const codes = [];
    const withTokens = escapeHtml(raw).replace(/`([^`\n]{1,120})`/g, (_, code) => {
      const idx = codes.length;
      codes.push(`<code>${code}</code>`);
      return `\x00C${idx}\x00`;
    });
    return withTokens
      .replace(/\*\*([^*]+)\*\*/g, '<strong>$1</strong>')
      .replace(/\*([^*]+)\*/g, '<em>$1</em>')
      .replace(/\x00C(\d+)\x00/g, (_, idx) => codes[Number(idx)]);
  }

  function renderMarkdownHtml(text) {
    const lines = String(text || '').replace(/\r\n/g, '\n').split('\n');
    const out = [];
    let i = 0;
    while (i < lines.length) {
      const ln = lines[i];
      if (ln.startsWith('```')) {
        const codeLines = [];
        i += 1;
        while (i < lines.length && !lines[i].startsWith('```')) {
          codeLines.push(escapeHtml(lines[i]));
          i += 1;
        }
        out.push(`<pre><code>${codeLines.join('\n')}</code></pre>`);
        i += 1;
        continue;
      }
      if (/^#{1,4}\s+/.test(ln)) {
        const level = ln.match(/^(#{1,4})/)[1].length;
        out.push(`<h${level}>${formatInlineMd(ln.replace(/^#{1,4}\s+/, ''))}</h${level}>`);
        i += 1;
        continue;
      }
      if (ln.trim() === '---' || ln.trim() === '***') {
        out.push('<hr style="border:none;border-top:1px solid var(--b-1);margin:8px 0;"/>');
        i += 1;
        continue;
      }
      if (ln.startsWith('>')) {
        out.push(`<blockquote>${formatInlineMd(ln.replace(/^>\s?/, ''))}</blockquote>`);
        i += 1;
        continue;
      }
      if (ln.includes('|') && i + 1 < lines.length && /^\s*\|?[\s:-]+\|/.test(lines[i + 1])) {
        const splitRow = (r) => r.trim().replace(/^\|/, '').replace(/\|$/, '').split('|').map((c) => c.trim());
        const headers = splitRow(ln);
        i += 2;
        const rows = [];
        while (i < lines.length && lines[i].includes('|') && lines[i].trim() !== '') {
          rows.push(splitRow(lines[i]));
          i += 1;
        }
        out.push(
          `<div class="md-table-wrap"><table><thead><tr>${headers.map((h) => `<th>${formatInlineMd(h)}</th>`).join('')}</tr></thead>` +
          `<tbody>${rows.map((r) => `<tr>${r.map((c) => `<td>${formatInlineMd(c)}</td>`).join('')}</tr>`).join('')}</tbody></table></div>`
        );
        continue;
      }
      if (/^\s*[-*]\s+/.test(ln)) {
        const items = [];
        while (i < lines.length && /^\s*[-*]\s+/.test(lines[i])) {
          items.push(`<li>${formatInlineMd(lines[i].replace(/^\s*[-*]\s+/, ''))}</li>`);
          i += 1;
        }
        out.push(`<ul>${items.join('')}</ul>`);
        continue;
      }
      if (/^\s*\d+\.\s+/.test(ln)) {
        const items = [];
        while (i < lines.length && /^\s*\d+\.\s+/.test(lines[i])) {
          items.push(`<li>${formatInlineMd(lines[i].replace(/^\s*\d+\.\s+/, ''))}</li>`);
          i += 1;
        }
        out.push(`<ol>${items.join('')}</ol>`);
        continue;
      }
      if (ln.trim() === '') {
        i += 1;
        continue;
      }
      out.push(`<p>${formatInlineMd(ln)}</p>`);
      i += 1;
    }
    return out.join('');
  }

  function renderDiffHtml(lines, addedCount = 0, removedCount = 0) {
    if (!lines || !lines.length) {
      return '<div class="banner ok">与当前版本内容完全一致。</div>';
    }
    return `
      <div style="display:flex; gap:8px; align-items:center; margin-bottom:7px; font-size:11.5px;">
        <span class="pill pill-ok">+${addedCount} 行</span>
        <span class="pill pill-err">-${removedCount} 行</span>
        <span style="color:var(--t-2);">绿增红减</span>
      </div>
      <div class="diff-box">
        ${lines.map((l) => `<div class="diff-line ${escapeHtml(l.kind)}">${escapeHtml(l.text)}</div>`).join('')}
      </div>
    `;
  }

  function openConfirmModal({ title, sub = '', bodyHtml, confirmLabel = '确认执行', danger = true, onOk }) {
    document.getElementById('confirm-title').textContent = title;
    document.getElementById('confirm-sub').textContent = sub;
    document.getElementById('confirm-body').innerHTML = bodyHtml;
    const okBtn = document.getElementById('btn-ok-confirm');
    okBtn.textContent = confirmLabel;
    okBtn.className = `cds-btn ${danger ? 'cds-btn-danger' : 'cds-btn-primary'} modal-action-btn`;
    STATE.pendingConfirm = onOk;
    document.getElementById('confirm-modal').classList.remove('hidden');
  }

  function openBatonModal(batonData) {
    STATE.batonText = batonData.text;
    document.getElementById('baton-title').textContent = `已打包项目规则 · ${batonData.courseName}`;
    document.getElementById('baton-meta').textContent =
      `含 ${batonData.includedFiles.length} 份文件（${batonData.includedFiles.join('、')}） · 约 ${batonData.estTokens} tokens`;
    document.getElementById('baton-body').textContent = batonData.text;
    document.getElementById('baton-modal').classList.remove('hidden');
  }

  function formatCommitSubject(subj) {
    const s = String(subj || '');
    if (s.startsWith('pre-edit:') || s.startsWith('pre-panel-edit:')) return ['修改前备份', 'pill-info'];
    if (s.startsWith('post-edit:') || s.startsWith('post-panel-edit:')) return ['编辑保存', 'pill-ok'];
    if (s.startsWith('pre-rollback:')) return ['回撤前备份', 'pill-info'];
    if (s.startsWith('rollback:')) return ['版本回撤', 'pill-warn'];
    if (s.startsWith('scaffold') || s.startsWith('new-hw:') || s.startsWith('new-course:')) return ['模板新建', 'pill-ok'];
    if (s.startsWith('migrate-rule:')) return ['规则迁移', 'pill-ok'];
    if (s.startsWith('batch-snapshot:')) return ['批量备份', 'pill-muted'];
    return ['历史记录', 'pill-muted'];
  }

  /* -----------------------------------------------------------------------
     Core Data & Navigation
     ----------------------------------------------------------------------- */
  function isCoreFile(item) {
    if (!item || item.role === 'global') return false;
    return (
      item.role === 'gemini' ||
      item.role === 'control' ||
      item.role === 'skill' ||
      CORE_FILENAMES.has(item.name)
    );
  }

  async function ensureTemplatesLoaded() {
    if (STATE.templatesMeta) return STATE.templatesMeta;
    STATE.templatesMeta = await apiCall('/api/templates', 'POST', {});
    return STATE.templatesMeta;
  }

  function workspacePaths(value) {
    const uris = Array.isArray(value) ? value : [value];
    const paths = uris.map((uri) => {
      if (typeof uri !== 'string' || !uri) return '';
      if (!uri.startsWith('file:')) {
        return /^(?:[A-Za-z]:[\\/]|\\\\|\/)/.test(uri) ? uri : '';
      }
      try {
        const url = new URL(uri);
        const pathname = decodeURIComponent(url.pathname);
        if (url.hostname) return `\\\\${url.hostname}${pathname.replace(/\//g, '\\')}`;
        if (/^\/[A-Za-z]:\//.test(pathname)) return pathname.slice(1).replace(/\//g, '\\');
        return pathname;
      } catch {
        return '';
      }
    });
    return [...new Set(paths.filter(Boolean))];
  }

  function resetBodySearch() {
    searchRequest += 1;
    STATE.bodySearch = '';
    STATE.searchingBody = false;
    STATE.filesList = STATE.allFilesBase;
  }

  async function searchBody() {
    const query = STATE.searchQuery.trim();
    const root = STATE.currentRoot;
    if (!query || !root || STATE.searchingBody) return;
    const request = ++searchRequest;
    STATE.searchingBody = true;
    renderHomeListDom();
    try {
      const result = await apiCall('/api/files', 'POST', { root, query, role: 'all' });
      if (request !== searchRequest) return;
      STATE.filesList = result.items || [];
      STATE.bodySearch = query;
    } catch (error) {
      if (request === searchRequest) showToast(error.message);
    } finally {
      if (request === searchRequest) {
        STATE.searchingBody = false;
        renderHomeListDom();
      }
    }
  }

  async function loadWorkspace(rootPath, { remember = false } = {}) {
    if (!rootPath) return;
    const request = ++workspaceRequest;
    const [ov, files] = await Promise.all([
      apiCall('/api/overview', 'POST', { root: rootPath }),
      apiCall('/api/files', 'POST', { root: rootPath, query: '', role: 'all' }),
    ]);
    if (request !== workspaceRequest) return;
    const resolved = files.root || rootPath;
    const changed = STATE.currentRoot !== resolved;
    STATE.currentRoot = resolved;
    if (remember) {
      STATE.manualRoot = resolved;
    }
    if (changed) {
      STATE.filterCat = 'core';
      STATE.filterFolder = '__all__';
      STATE.searchQuery = '';
      STATE.collapsedGroups = {};
    }
    STATE.overview = ov;
    STATE.allFilesBase = files.items || [];
    resetBodySearch();
    STATE.chainTargetDir = resolved;
    STATE.doctor = null;
    if (STATE.view === 'home') render();
    if (remember) {
      try {
        await apiCall('/api/remember-workspace', 'POST', { path: resolved });
      } catch {
        showToast('目录已切换，但未能保存为上次使用的目录。');
        return false;
      }
    }
  }

  async function followWorkspace(uris) {
    const roots = workspacePaths(uris);
    if (hostWorkspaceObserved && roots.length === STATE.hostRoots.length &&
        roots.every((root, index) => root === STATE.hostRoots[index])) return;
    hostWorkspaceObserved = true;
    STATE.hostRoots = roots;
    const root = roots.includes(STATE.currentRoot) ? STATE.currentRoot : (roots[0] || STATE.manualRoot);
    if (root && root === STATE.currentRoot) {
      workspaceRequest += 1;
      if (STATE.view === 'home') renderTopBar();
      return;
    }
    if (root) {
      await loadWorkspace(root);
      return;
    }
    workspaceRequest += 1;
    STATE.currentRoot = '';
    STATE.overview = null;
    STATE.allFilesBase = [];
    STATE.searchQuery = '';
    resetBodySearch();
    if (STATE.view === 'home') render();
  }

  function renderDock() {
    const dock = document.getElementById('bottom-dock');
    if (dock) {
      dock.classList.toggle('hidden', STATE.view !== 'home');
      document.getElementById('btn-dock-new').disabled = !STATE.currentRoot;
    }
  }

  function handleBack() {
    STATE.moreMenuOpen = false;
    if (STATE.view === 'editor') {
      if (STATE.editorDirty) {
        openConfirmModal({
          title: '放弃未保存修改？',
          sub: STATE.editorFile ? STATE.editorFile.name : '',
          bodyHtml: '<div class="banner warn">当前文档有未保存的内容，返回后不会写入磁盘。</div>',
          confirmLabel: '放弃修改',
          danger: true,
          onOk: () => {
            STATE.editorDirty = false;
            STATE.view = 'home';
            render();
          },
        });
        return;
      }
      STATE.view = 'home';
      render();
      return;
    }

    if (STATE.view === 'wizard') {
      if (!STATE.wizResult && STATE.wizStep > 1) {
        STATE.wizStep -= 1;
        render();
        return;
      }
      STATE.wizResult = null;
      STATE.view = 'home';
      render();
      return;
    }

    STATE.view = 'home';
    render();
  }

  /* -----------------------------------------------------------------------
     Top Bar Rendering (Single Row)
     ----------------------------------------------------------------------- */
  function populateWsSelect(sel) {
    if (!sel) return;
    const opts = [];
    const seen = new Set();
    if (!STATE.currentRoot) opts.push('<option value="" disabled selected>选择工作目录</option>');
    for (const path of STATE.hostRoots) {
      seen.add(path);
      opts.push(`<option value="${escapeHtml(path)}" ${path === STATE.currentRoot ? 'selected' : ''}>项目 / ${escapeHtml(baseName(path) || path)}</option>`);
    }
    for (const p of STATE.presets) {
      if (seen.has(p.path)) continue;
      seen.add(p.path);
      opts.push(`<option value="${escapeHtml(p.path)}" ${p.path === STATE.currentRoot ? 'selected' : ''}>${escapeHtml(p.label)}</option>`);
    }
    if (STATE.currentRoot && !seen.has(STATE.currentRoot)) {
      opts.push(`<option value="${escapeHtml(STATE.currentRoot)}" selected>${escapeHtml(shortPath(STATE.currentRoot))}</option>`);
    }
    sel.innerHTML = opts.join('') || '<option value="">未找到工作目录</option>';
  }

  function renderTopBar() {
    const header = document.getElementById('top-bar');
    if (!header) return;

    if (STATE.view === 'home') {
      const themeNames = { auto: '跟随系统', dark: '深色', light: '浅色' };
      header.innerHTML = `
        <div class="top-row">
          <div class="ws-select-wrap">
            <select id="ws-select" class="input-select ws-select" aria-label="选择工作目录" title="${escapeHtml(STATE.currentRoot)}"></select>
          </div>
          <button id="btn-custom-ws" class="btn-ghost btn-xs" type="button" aria-expanded="${STATE.customWsOpen}">目录…</button>
          <div class="more-wrap">
            <button id="btn-more" class="icon-btn" type="button" title="更多工具与设置" aria-expanded="${STATE.moreMenuOpen}">⋯</button>
            <div id="more-menu" class="more-menu ${STATE.moreMenuOpen ? '' : 'hidden'}">
              <button class="more-item" data-menu="refresh" type="button" ${STATE.currentRoot ? '' : 'disabled'}><span>刷新当前目录</span></button>
              <div class="more-sep"></div>
              <button class="more-item" data-menu="doctor" type="button" ${STATE.currentRoot ? '' : 'disabled'}><span>规则健康检查</span></button>
              <button class="more-item" data-menu="chain" type="button" ${STATE.currentRoot ? '' : 'disabled'}><span>查看规则加载顺序</span></button>
              <button class="more-item" data-menu="sync" type="button" ${STATE.currentRoot ? '' : 'disabled'}><span>同步规则到全局</span></button>
              <div class="more-sep"></div>
              <button class="more-item" data-menu="theme" type="button">
                <span>外观主题</span>
                <span class="more-item-meta">${escapeHtml(themeNames[STATE.themeMode])}</span>
              </button>
            </div>
          </div>
        </div>
        <div id="custom-ws-row" class="custom-ws-row ${STATE.customWsOpen ? '' : 'hidden'}">
          <input id="custom-ws-input" class="input-text" type="text" value="${escapeHtml(STATE.currentRoot)}" placeholder="输入完整文件夹路径，如 ~/Documents/... 或 C:\\Projects\\..." />
          <button id="btn-apply-custom-ws" class="btn-primary btn-xs" type="button">切换</button>
          <button id="btn-pin-custom-ws" class="btn-ghost btn-xs" type="button">固定</button>
        </div>
      `;

      const sel = document.getElementById('ws-select');
      populateWsSelect(sel);
      if (sel) {
        sel.addEventListener('change', () => {
          loadWorkspace(sel.value, { remember: !STATE.hostRoots.includes(sel.value) }).catch((e) => {
            populateWsSelect(sel);
            showToast(e.message);
          });
        });
      }

      document.getElementById('btn-custom-ws').addEventListener('click', () => {
        STATE.customWsOpen = !STATE.customWsOpen;
        STATE.moreMenuOpen = false;
        renderTopBar();
        document.getElementById(STATE.customWsOpen ? 'custom-ws-input' : 'btn-custom-ws').focus();
      });

      const moreBtn = document.getElementById('btn-more');
      if (moreBtn) {
        moreBtn.addEventListener('click', (ev) => {
          ev.stopPropagation();
          STATE.moreMenuOpen = !STATE.moreMenuOpen;
          document.getElementById('more-menu').classList.toggle('hidden', !STATE.moreMenuOpen);
        });
      }

      header.querySelectorAll('[data-menu]').forEach((item) => {
        item.addEventListener('click', async () => {
          const act = item.getAttribute('data-menu');
          STATE.moreMenuOpen = false;
          if (act === 'refresh') {
            loadWorkspace(STATE.currentRoot).then(() => showToast('已刷新')).catch((e) => showToast(e.message));
          } else if (act === 'doctor') {
            openTools('doctor');
          } else if (act === 'chain') {
            openTools('chain');
          } else if (act === 'sync') {
            openTools('sync');
          } else if (act === 'theme') {
            cycleThemeMode();
          }
        });
      });

      const applyWs = document.getElementById('btn-apply-custom-ws');
      const pinWs = document.getElementById('btn-pin-custom-ws');
      const customInp = document.getElementById('custom-ws-input');
      if (applyWs && customInp) {
        applyWs.addEventListener('click', async () => {
          const p = customInp.value.trim();
          if (!p) return showToast('请输入目录路径');
          try {
            const remembered = await loadWorkspace(p, { remember: true });
            STATE.customWsOpen = false;
            renderTopBar();
            if (remembered !== false) showToast('已切换工作目录');
          } catch (error) {
            showToast(error.message);
          }
        });
        customInp.addEventListener('keydown', (event) => {
          if (event.key === 'Enter') applyWs.click();
        });
      }
      if (pinWs && customInp) {
        pinWs.addEventListener('click', async () => {
          const p = customInp.value.trim();
          if (!p) return showToast('请输入目录路径');
          try {
            const res = await apiCall('/api/pin-workspace', 'POST', { path: p });
            const pRes = await apiCall('/api/presets', 'GET');
            STATE.presets = pRes.presets || [];
            STATE.customWsOpen = false;
            await loadWorkspace(res.path, { remember: true });
            showToast(`已固定目录：${res.label}`);
          } catch (e) {
            showToast(e.message);
          }
        });
      }
      return;
    }

    if (STATE.view === 'editor') {
      const fname = STATE.editorFile ? STATE.editorFile.name : '编辑文档';
      header.innerHTML = `
        <div class="top-row">
          <button id="btn-back" class="top-back-btn" type="button">← 返回</button>
          <div class="subview-title">${escapeHtml(fname)}${STATE.editorDirty ? ' *' : ''}</div>
          <div class="top-actions">
            <button id="btn-editor-history" class="top-action-btn btn-ghost" type="button">历史</button>
            <button id="btn-editor-save" class="top-action-btn cds-btn-primary" type="button" ${STATE.editorDirty ? '' : 'disabled'}>保存</button>
          </div>
        </div>
      `;
      document.getElementById('btn-back').addEventListener('click', handleBack);
      document.getElementById('btn-editor-history').addEventListener('click', () => {
        if (STATE.editorFile) openRollback(STATE.editorFile.path);
      });
      document.getElementById('btn-editor-save').addEventListener('click', triggerEditorSave);
      return;
    }

    if (STATE.view === 'wizard') {
      header.innerHTML = `
        <div class="top-row">
          <button id="btn-back" class="top-back-btn" type="button">← 返回</button>
          <div class="subview-title">新建规则与模板</div>
        </div>
      `;
      document.getElementById('btn-back').addEventListener('click', handleBack);
      return;
    }

    if (STATE.view === 'rollback') {
      header.innerHTML = `
        <div class="top-row">
          <button id="btn-back" class="top-back-btn" type="button">← 返回</button>
          <div class="subview-title">版本回撤</div>
          <div class="top-actions">
            <button id="btn-rb-snapshot" class="top-action-btn btn-ghost" type="button">备份当前</button>
          </div>
        </div>
      `;
      document.getElementById('btn-back').addEventListener('click', handleBack);
      document.getElementById('btn-rb-snapshot').addEventListener('click', triggerManualSnapshot);
      return;
    }

    if (STATE.view === 'tools') {
      const titles = { doctor: '规则健康检查', chain: '规则加载顺序', sync: '同步规则到全局' };
      const rightBtn = STATE.toolsKind === 'doctor'
        ? '<button id="btn-tool-refresh" class="top-action-btn btn-ghost" type="button">重新检查</button>'
        : '';
      header.innerHTML = `
        <div class="top-row">
          <button id="btn-back" class="top-back-btn" type="button">← 返回</button>
          <div class="subview-title">${escapeHtml(titles[STATE.toolsKind] || '工具')}</div>
          <div class="top-actions">${rightBtn}</div>
        </div>
      `;
      document.getElementById('btn-back').addEventListener('click', handleBack);
      const refBtn = document.getElementById('btn-tool-refresh');
      if (refBtn) refBtn.addEventListener('click', () => openTools('doctor'));
    }
  }

  /* -----------------------------------------------------------------------
     View 1: Home (Single-Page Filtered & Grouped List)
     ----------------------------------------------------------------------- */
  function matchesCategory(item, cat) {
    if (!item) return false;
    if (cat === 'all') return true;
    if (cat === 'rule') return item.role === 'gemini' || item.role === 'global';
    if (cat === 'spec') {
      return (
        item.role === 'control' ||
        item.role === 'spec' ||
        (CORE_FILENAMES.has(item.name) && item.role !== 'gemini' && item.role !== 'skill' && item.role !== 'global')
      );
    }
    if (cat === 'skill') return item.role === 'skill';
    // 'core' = rule + spec (excludes skill & general docs)
    return matchesCategory(item, 'rule') || matchesCategory(item, 'spec');
  }

  function matchesFolder(item, folder) {
    if (!folder || folder === '__all__') return true;
    if (item.role === 'global') return false;
    return (item.group || '根目录') === folder;
  }

  function getFolderOptions() {
    const groups = new Set();
    (STATE.allFilesBase || STATE.filesList).forEach((item) => {
      if (item.role !== 'global') {
        groups.add(item.group || '根目录');
      }
    });
    const list = Array.from(groups);
    list.sort((a, b) => {
      if (a === '根目录') return -1;
      if (b === '根目录') return 1;
      return a.localeCompare(b, 'zh-Hans-CN');
    });
    return list;
  }

  function formatSubline(item, hasGroupHeader) {
    if (item.role === 'global') return '~/.gemini/config/GEMINI.md';
    if (item.role === 'skill') {
      const parts = String(item.relPath || '').split('/');
      const skillsIdx = parts.lastIndexOf('skills');
      if (skillsIdx > 0) {
        const prefix = parts.slice(0, skillsIdx + 1).join('/');
        if (hasGroupHeader && item.group && item.group !== '根目录' && prefix.startsWith(item.group + '/')) {
          return prefix.slice(item.group.length + 1);
        }
        return prefix;
      }
      return item.relPath || shortPath(item.path);
    }
    if (item.relPath === item.name) {
      return item.role === 'gemini' ? '工作区根目录规则' : '工作区根目录';
    }
    if (hasGroupHeader && item.group && item.group !== '根目录' && String(item.relPath || '').startsWith(item.group + '/')) {
      const rest = item.relPath.slice(item.group.length + 1);
      if (rest === item.name) {
        return item.role === 'gemini' ? '子目录规则' : item.group;
      }
      const lastSlash = rest.lastIndexOf('/');
      return lastSlash > 0 ? rest.slice(0, lastSlash).replace(/\//g, ' / ') : item.group;
    }
    const lastSlash = String(item.relPath || '').lastIndexOf('/');
    return lastSlash > 0 ? item.relPath.slice(0, lastSlash).replace(/\//g, ' / ') : (item.relPath || shortPath(item.path));
  }

  function renderFileRow(item, opts = {}) {
    const tag = ROLE_TAG[item.role] || ['文档', 'tag-gray'];
    const warnPill = item.status === 'over'
      ? '<span class="pill tag-red">超 24KB</span>'
      : (item.role === 'buried' ? '<span class="pill tag-yellow">待整理</span>' : `<span class="pill ${tag[1]}">${tag[0]}</span>`);
    const title = item.displayName || item.name;
    let sub = opts.customSub || formatSubline(item, Boolean(opts.hasGroupHeader));
    if (item.duplicateTitle && item.name) {
      sub = `${sub} · ${item.name}`;
    }

    return `
      <button class="doc-row ${opts.subtle ? 'subtle' : ''}" data-open-file="${escapeHtml(item.path)}" title="${escapeHtml(item.relPath || item.name)}" type="button">
        <div class="doc-row-main">
          <div class="doc-row-title">${escapeHtml(title)}</div>
          <div class="doc-row-sub">${escapeHtml(sub)}</div>
          ${item.snippet ? `<div class="doc-row-snippet">${escapeHtml(item.snippet)}</div>` : ''}
        </div>
        <div class="doc-row-side">
          ${warnPill}
          <span class="doc-size">${formatKb(item.bytes)}</span>
          <span class="doc-chevron" aria-hidden="true">→</span>
        </div>
      </button>
    `;
  }

  function renderFilterChipsDom() {
    const wrap = document.getElementById('home-filter-chips');
    if (!wrap) return;

    const base = STATE.allFilesBase.length ? STATE.allFilesBase : STATE.filesList;
    const inFolder = base.filter((x) => matchesFolder(x, STATE.filterFolder));
    const qActive = STATE.searchQuery.trim().length > 0;
    const activeCat = qActive ? 'all' : STATE.filterCat;

    const totalCounts = {
      rule: base.filter((x) => matchesCategory(x, 'rule')).length,
      spec: base.filter((x) => matchesCategory(x, 'spec')).length,
      skill: base.filter((x) => matchesCategory(x, 'skill')).length,
    };

    const defs = [
      { id: 'core', label: '核心', count: inFolder.filter((x) => matchesCategory(x, 'core')).length, show: true },
      { id: 'rule', label: '规则', count: inFolder.filter((x) => matchesCategory(x, 'rule')).length, show: totalCounts.rule > 0 },
      { id: 'spec', label: '规格', count: inFolder.filter((x) => matchesCategory(x, 'spec')).length, show: totalCounts.spec > 0 },
      { id: 'skill', label: '技能', count: inFolder.filter((x) => matchesCategory(x, 'skill')).length, show: totalCounts.skill > 0 },
      { id: 'all', label: '全部', count: inFolder.length, show: true },
    ];

    wrap.innerHTML = defs
      .filter((d) => d.show)
      .map((d) => `
        <button class="chip-btn ${activeCat === d.id ? 'active' : ''}" data-cat="${d.id}" type="button">
          <span>${d.label}</span>
          <span class="chip-count">${d.count}</span>
        </button>
      `)
      .join('');

    wrap.querySelectorAll('[data-cat]').forEach((btn) => {
      btn.addEventListener('click', () => {
        const picked = btn.getAttribute('data-cat');
        STATE.filterCat = picked;
        if (STATE.searchQuery.trim()) {
          STATE.searchQuery = '';
          const inp = document.getElementById('home-search-input');
          if (inp) inp.value = '';
          const clr = document.getElementById('btn-clear-search');
          if (clr) clr.classList.add('hidden');
          resetBodySearch();
        }
        renderFilterChipsDom();
        renderHomeListDom();
      });
    });
  }

  function renderHomeListDom() {
    const rootEl = document.getElementById('home-list-root');
    if (!rootEl) return;

    const q = STATE.searchQuery.trim();
    const effectiveCat = q ? 'all' : STATE.filterCat;
    const bodySearched = q && STATE.bodySearch === q;
    const queryLower = q.toLowerCase();
    const source = bodySearched ? STATE.filesList : STATE.allFilesBase.filter((item) =>
      !q || [item.name, item.displayName, item.relPath].some((part) => String(part || '').toLowerCase().includes(queryLower))
    );

    const bodyBtn = document.getElementById('btn-search-body');
    if (bodyBtn) {
      bodyBtn.disabled = !q || STATE.searchingBody;
      bodyBtn.textContent = STATE.searchingBody ? '搜索中…' : '搜正文';
    }

    const matched = source.filter(
      (item) => matchesFolder(item, STATE.filterFolder) && matchesCategory(item, effectiveCat)
    );
    const projectItems = matched.filter((x) => x.role !== 'global');
    const globalItem = matched.find((x) => x.role === 'global');

    if (!projectItems.length && !globalItem) {
      const totalProjectCount = (STATE.allFilesBase || []).filter((x) => x.role !== 'global').length;
      if (q) {
        const hint = STATE.searchingBody ? '正在搜索正文…' :
          (bodySearched ? '未找到匹配的 Markdown 文件。' : '文件名和路径没有匹配，按 Enter 或点击「搜正文」。');
        rootEl.innerHTML = `<div class="banner">${hint}</div>`;
        return;
      }
      if (STATE.filterCat === 'core' && totalProjectCount > 0) {
        rootEl.innerHTML = `
          <div class="empty-card">
            <div class="empty-title">${STATE.filterFolder === '__all__' ? '当前目录还没有核心规则文件' : `「${escapeHtml(STATE.filterFolder)}」下暂无核心规则`}</div>
            <div class="empty-desc">可直接套用模板生成，或切换查看该目录下的普通文档。</div>
            <div style="display:flex; gap:8px; flex-wrap:wrap; justify-content:center;">
              <button id="btn-empty-new" class="btn-primary btn-sm" type="button">按模板新建</button>
              <button id="btn-empty-all" class="btn-soft btn-sm" type="button">查看全部 (${totalProjectCount})</button>
            </div>
          </div>
        `;
        document.getElementById('btn-empty-new').addEventListener('click', openWizard);
        document.getElementById('btn-empty-all').addEventListener('click', () => {
          STATE.filterCat = 'all';
          STATE.filterFolder = '__all__';
          renderHomeView();
        });
        return;
      }
      rootEl.innerHTML = `
        <div class="empty-card">
          <div class="empty-title">当前目录还没有 Markdown 文件</div>
          <div class="empty-desc">可直接套用一套通用项目模板（含项目规则、规格清单与验收项）。</div>
          <button id="btn-empty-new" class="btn-primary btn-sm" type="button">按模板新建一套</button>
        </div>
      `;
      document.getElementById('btn-empty-new').addEventListener('click', openWizard);
      return;
    }

    // Group project items by top-level group
    const groupMap = new Map();
    projectItems.forEach((item) => {
      const g = item.group || '根目录';
      if (!groupMap.has(g)) groupMap.set(g, []);
      groupMap.get(g).push(item);
    });
    const groupNames = Array.from(groupMap.keys()).sort((a, b) => {
      if (a === '根目录') return -1;
      if (b === '根目录') return 1;
      return a.localeCompare(b, 'zh-Hans-CN');
    });

    const showGroupHeaders = groupNames.length > 1 || (STATE.filterFolder === '__all__' && groupNames[0] && groupNames[0] !== '根目录');

    const projectHtml = groupNames.map((gName) => {
      const gItems = groupMap.get(gName);
      const isCollapsed = Boolean(STATE.collapsedGroups[gName]) && !q;
      const rowsHtml = isCollapsed
        ? ''
        : `<div class="doc-list">${gItems.map((it) => renderFileRow(it, { hasGroupHeader: showGroupHeaders })).join('')}</div>`;
      if (!showGroupHeaders) {
        return `<section class="group-block">${rowsHtml}</section>`;
      }
      return `
        <section class="group-block">
          <button class="group-toggle" data-toggle-group="${escapeHtml(gName)}" type="button">
            <span>${escapeHtml(gName)}</span>
            <span>${gItems.length} 份 ${isCollapsed ? '▸' : '▾'}</span>
          </button>
          ${rowsHtml}
        </section>
      `;
    }).join('');

    const globalHtml = globalItem
      ? `
        <section class="group-block" style="margin-top:2px;">
          <div class="doc-group-head"><span>全局规则（跨项目生效）</span></div>
          <div class="doc-list">${renderFileRow(globalItem, { subtle: true })}</div>
        </section>
      `
      : '';

    rootEl.innerHTML = `${projectHtml}${globalHtml}`;
    bindFileRowClicks(rootEl);

    rootEl.querySelectorAll('[data-toggle-group]').forEach((btn) => {
      btn.addEventListener('click', () => {
        const gName = btn.getAttribute('data-toggle-group');
        STATE.collapsedGroups[gName] = !STATE.collapsedGroups[gName];
        renderHomeListDom();
      });
    });
  }

  function bindFileRowClicks(scopeEl) {
    (scopeEl || document).querySelectorAll('[data-open-file]').forEach((btn) => {
      btn.addEventListener('click', () => {
        openEditor(btn.getAttribute('data-open-file'));
      });
    });
  }

  function renderHomeView() {
    const main = document.getElementById('main-content');
    if (!STATE.overview) {
      main.innerHTML = '<div class="section-card">打开 Antigravity 项目，或点击上方「目录…」选择工作文件夹。</div>';
      return;
    }

    const ov = STATE.overview;
    const s = ov.summary || {};

    let alertHtml = '';
    if (ov.hasIcloudGitHazard) {
      alertHtml = `
        <div class="alert-strip err">
          <span class="alert-strip-text">iCloud 目录内检测到 .git，建议检查同步状态</span>
          <button id="btn-alert-doctor" class="btn-ghost btn-xs" type="button">查看</button>
        </div>
      `;
    } else if (s.issueCount > 0) {
      alertHtml = `
        <div class="alert-strip">
          <span class="alert-strip-text">发现 ${s.issueCount} 项规则体积或内容提示</span>
          <button id="btn-alert-doctor" class="btn-ghost btn-xs" type="button">查看</button>
        </div>
      `;
    } else if (ov.buriedRules && ov.buriedRules.length > 0) {
      alertHtml = `
        <div class="alert-strip">
          <span class="alert-strip-text">${ov.buriedRules.length} 份规则文档位于过程目录中，可一键整理</span>
          <button id="btn-alert-doctor" class="btn-ghost btn-xs" type="button">处理</button>
        </div>
      `;
    }

    const folders = getFolderOptions();
    const showFolderSelect = folders.length >= 2;
    const folderSelectHtml = showFolderSelect
      ? `
        <select id="home-folder-select" class="input-select folder-select" aria-label="按子目录筛选">
          <option value="__all__" ${STATE.filterFolder === '__all__' ? 'selected' : ''}>全部目录</option>
          ${folders.map((g) => `<option value="${escapeHtml(g)}" ${STATE.filterFolder === g ? 'selected' : ''}>${escapeHtml(g)}</option>`).join('')}
        </select>
      `
      : '';

    main.innerHTML = `
      <section class="quick-bar">
        <button id="btn-quick-baton" class="quick-tile-btn" type="button">
          <span>打包给 GPT / Grok</span>
          <span class="quick-tile-arrow" aria-hidden="true">→</span>
        </button>
        <button id="btn-quick-audit" class="quick-tile-btn" type="button">
          <span>让 AI 核查项目</span>
          <span class="quick-tile-arrow" aria-hidden="true">→</span>
        </button>
      </section>

      ${alertHtml}

      <section class="filter-panel">
        <div id="home-filter-chips" class="filter-chips"></div>
        <div class="filter-search-row">
          <div class="search-input-wrap">
            ${SEARCH_ICON}
            <input id="home-search-input" class="search-input" type="text" value="${escapeHtml(STATE.searchQuery)}" placeholder="搜文件名或路径…" aria-label="搜索 Markdown 文件" />
            <button id="btn-clear-search" class="search-clear ${STATE.searchQuery ? '' : 'hidden'}" type="button" aria-label="清空搜索">✕</button>
          </div>
          <button id="btn-search-body" class="folder-select" type="button">搜正文</button>
          ${folderSelectHtml}
        </div>
      </section>

      <div id="home-list-root" class="home-list-root"></div>
    `;

    renderFilterChipsDom();
    renderHomeListDom();

    document.getElementById('btn-quick-baton').addEventListener('click', triggerBatonExport);
    document.getElementById('btn-quick-audit').addEventListener('click', () => {
      sendOrCopyPrompt(
        '请读取当前目录的 GEMINI.md、规格文档（SPEC.md 或 00-控制面/01-SPEC.md）与验收清单，逐条核对当前交付成果，输出 [PASS] / [FAIL] 清单与修改建议。',
        'AI 核查项目指令'
      );
    });

    const alertBtn = document.getElementById('btn-alert-doctor');
    if (alertBtn) alertBtn.addEventListener('click', () => openTools('doctor'));

    const folderSel = document.getElementById('home-folder-select');
    if (folderSel) {
      folderSel.addEventListener('change', () => {
        STATE.filterFolder = folderSel.value;
        renderFilterChipsDom();
        renderHomeListDom();
      });
    }

    const searchInput = document.getElementById('home-search-input');
    const clearBtn = document.getElementById('btn-clear-search');
    document.getElementById('btn-search-body').addEventListener('click', searchBody);
    if (searchInput) {
      searchInput.addEventListener('input', () => {
        STATE.searchQuery = searchInput.value;
        if (clearBtn) clearBtn.classList.toggle('hidden', !STATE.searchQuery.trim());
        resetBodySearch();
        renderFilterChipsDom();
        renderHomeListDom();
      });
      searchInput.addEventListener('keydown', (event) => {
        if (event.key === 'Enter' && !event.isComposing) searchBody();
      });
    }

    if (clearBtn) {
      clearBtn.addEventListener('click', () => {
        STATE.searchQuery = '';
        if (searchInput) searchInput.value = '';
        clearBtn.classList.add('hidden');
        resetBodySearch();
        renderFilterChipsDom();
        renderHomeListDom();
      });
    }
  }

  async function triggerBatonExport() {
    if (!STATE.currentRoot) return;
    try {
      const res = await apiCall('/api/baton', 'POST', {
        root: STATE.currentRoot,
        coursePath: STATE.currentRoot,
      });
      await copyText(res.text, '已打包并复制项目规则');
      openBatonModal(res);
    } catch (e) {
      showToast(e.message);
    }
  }

  /* -----------------------------------------------------------------------
     View 2: Full-Pane Editor
     ----------------------------------------------------------------------- */
  async function openEditor(filePath) {
    if (!filePath) return;
    try {
      const data = await apiCall('/api/read', 'POST', { filePath });
      const matched = STATE.filesList.find((x) => x.path === data.path);
      STATE.editorFile = {
        ...data,
        relPath: matched ? matched.relPath : shortPath(data.path),
      };
      STATE.editorDraft = data.content;
      STATE.editorDirty = false;
      STATE.editorMode = 'edit';
      STATE.editorNotice = '';
      STATE.view = 'editor';
      render();
    } catch (e) {
      showToast(e.message);
    }
  }

  function updateEditorStatsDom() {
    const statsEl = document.getElementById('editor-stats');
    const meterEl = document.getElementById('editor-meter');
    const saveBtn = document.getElementById('btn-editor-save');
    const titleEl = document.querySelector('#top-bar .subview-title');
    const noticeEl = document.getElementById('editor-notice');

    const txt = STATE.editorDraft || '';
    const nbytes = new Blob([txt]).size;
    const nlines = txt ? txt.split('\n').length : 0;
    const pct = Math.min(100, Math.round((nbytes / 24576) * 100));
    const tokens = nbytes > 0 ? Math.max(1, Math.round(nbytes / 2.2)) : 0;

    if (statsEl) {
      statsEl.textContent = `${formatKb(nbytes)} / 24 KB · ${nlines} 行 · 约 ${tokens} tokens`;
      statsEl.style.color = nbytes >= 24576 ? 'var(--err)' : 'var(--t-2)';
    }
    if (meterEl) {
      meterEl.style.width = `${pct}%`;
      meterEl.className = `meter-fill ${nbytes >= 24576 ? 'over' : (nbytes >= 18432 ? 'warn' : '')}`;
    }
    if (saveBtn) {
      saveBtn.disabled = !STATE.editorDirty;
    }
    if (titleEl && STATE.editorFile) {
      titleEl.textContent = `${STATE.editorFile.name}${STATE.editorDirty ? ' *' : ''}`;
    }
    if (noticeEl) {
      noticeEl.textContent = STATE.editorNotice;
      noticeEl.classList.toggle('hidden', !STATE.editorNotice);
    }
  }

  async function triggerEditorSave() {
    const f = STATE.editorFile;
    if (!f) return;
    const draft = STATE.editorDraft;
    const payload = { filePath: f.path, revision: f.revision, content: draft };
    const showError = (error) => {
      STATE.editorNotice = `${error.message} 草稿仍在编辑区，可以先复制。`;
      updateEditorStatsDom();
    };
    try {
      const pre = await apiCall('/api/save', 'POST', { ...payload, apply: false });
      if (STATE.editorFile !== f || STATE.editorDraft !== draft) return;
      if (pre.identical) {
        STATE.editorDirty = false;
        STATE.editorNotice = '';
        updateEditorStatsDom();
        showToast('内容未改动，无需保存');
        return;
      }

      const warn = [];
      if (pre.overCap) warn.push('体积超过 24 KB，加载时可能被截断。');
      if (pre.leaks && pre.leaks.length) warn.push(`检测到可能跨项目的词：${pre.leaks.join('、')}`);

      openConfirmModal({
        title: `保存修改 · ${f.name}`,
        sub: `${f.relPath}（保存前会自动备份当前版本）`,
        bodyHtml: `
          ${warn.length ? `<div class="banner warn" style="margin-bottom:8px;">${escapeHtml(warn.join(' '))}</div>` : ''}
          ${renderDiffHtml(pre.lines, pre.addedCount, pre.removedCount)}
        `,
        confirmLabel: '确认保存',
        danger: false,
        onOk: async () => {
          let saved;
          try {
            saved = await apiCall('/api/save', 'POST', { ...payload, apply: true });
          } catch (error) {
            showError(error);
            return;
          }
          f.content = draft;
          f.revision = saved.revision;
          STATE.editorDirty = STATE.editorDraft !== draft;
          STATE.editorNotice = saved.warning || '';
          updateEditorStatsDom();
          showToast(saved.warning || `已保存：${f.name}`);
          loadWorkspace(STATE.currentRoot).catch(() => {});
        },
      });
    } catch (e) {
      showError(e);
    }
  }

  function renderEditorView() {
    const main = document.getElementById('main-content');
    const f = STATE.editorFile;
    if (!f) {
      main.innerHTML = '<div class="section-card">未加载文档。</div>';
      return;
    }

    main.innerHTML = `
      <div class="editor-shell">
        <div class="editor-meta-bar">
          <span class="editor-path">${escapeHtml(f.relPath || shortPath(f.path))}</span>
          <span id="editor-stats" class="editor-path"></span>
        </div>
        <div class="meter-track"><div id="editor-meter" class="meter-fill"></div></div>
        <div class="editor-toolbar">
          <div class="seg-mini">
            <button id="btn-mode-edit" class="${STATE.editorMode === 'edit' ? 'active' : ''}" type="button">编辑</button>
            <button id="btn-mode-preview" class="${STATE.editorMode === 'preview' ? 'active' : ''}" type="button">预览</button>
          </div>
          <div style="display:flex; gap:6px;">
            <button id="btn-ed-copy" class="btn-ghost btn-xs" type="button">复制全文</button>
            <button id="btn-ed-reveal" class="btn-ghost btn-xs" type="button">在文件夹中显示</button>
          </div>
        </div>
        <div id="editor-notice" class="banner warn hidden" role="status"></div>
        ${STATE.editorMode === 'edit'
          ? `<textarea id="editor-textarea" class="md-textarea" spellcheck="false"></textarea>`
          : `<div id="editor-preview" class="md-preview">${renderMarkdownHtml(STATE.editorDraft)}</div>`}
      </div>
    `;

    const ta = document.getElementById('editor-textarea');
    if (ta) {
      ta.value = STATE.editorDraft;
      ta.addEventListener('input', () => {
        STATE.editorDraft = ta.value;
        STATE.editorDirty = STATE.editorDraft !== STATE.editorFile.content;
        updateEditorStatsDom();
      });
    }

    updateEditorStatsDom();

    document.getElementById('btn-mode-edit').addEventListener('click', () => {
      STATE.editorMode = 'edit';
      renderEditorView();
    });
    document.getElementById('btn-mode-preview').addEventListener('click', () => {
      STATE.editorMode = 'preview';
      renderEditorView();
    });
    document.getElementById('btn-ed-copy').addEventListener('click', () => copyText(STATE.editorDraft, f.name));
    document.getElementById('btn-ed-reveal').addEventListener('click', () => {
      apiCall('/api/reveal', 'POST', { targetPath: f.path }).catch((e) => showToast(e.message));
    });
  }

  /* -----------------------------------------------------------------------
     View 3: 3-Step Guided New Wizard
     ----------------------------------------------------------------------- */
  async function openWizard() {
    try {
      await ensureTemplatesLoaded();
    } catch (e) {
      showToast(e.message);
      return;
    }
    STATE.wizStep = 1;
    STATE.wizKind = 'project';
    STATE.wizTemplateId = 'software';
    STATE.wizInPlace = false;
    STATE.wizVariant = 'software';
    STATE.wizParentDir = STATE.currentRoot || (STATE.presets[0] ? STATE.presets[0].path : '');
    STATE.wizName = '';
    STATE.wizGoal = '';
    STATE.wizPreview = null;
    STATE.wizSelectedFiles = null;
    STATE.wizPreviewFile = '';
    STATE.wizResult = null;
    STATE.view = 'wizard';
    render();
  }

  function renderStepperHtml() {
    const s = STATE.wizResult ? 4 : STATE.wizStep;
    const labels = ['1. 选模板', '2. 定位置', '3. 预览创建'];
    return `
      <div class="stepper">
        ${labels.map((lbl, idx) => {
          const stepNum = idx + 1;
          const cls = s > stepNum ? 'done' : (s === stepNum ? 'active' : '');
          return `<div class="step-item ${cls}">${lbl}</div>`;
        }).join('')}
      </div>
    `;
  }

  async function loadWizardPreviewAndAdvance() {
    const isNewSubdir = STATE.wizKind === 'project' && !STATE.wizInPlace;
    const isSkill = STATE.wizKind === 'single' && STATE.wizTemplateId === 'single-skill';
    const cleanName = STATE.wizName.trim();

    if (isNewSubdir && !cleanName) {
      showToast('请先输入新项目文件夹名称');
      const inp = document.getElementById('wiz-name');
      if (inp) inp.focus();
      return;
    }
    if (isSkill && !cleanName) {
      showToast('请先输入技能名称');
      const inp = document.getElementById('wiz-name');
      if (inp) inp.focus();
      return;
    }

    const parentName = STATE.wizParentDir ? baseName(STATE.wizParentDir) : '新项目';
    const renderName = cleanName || parentName || '新项目';

    try {
      const res = await apiCall('/api/template-preview', 'POST', {
        kind: STATE.wizKind,
        templateId: STATE.wizTemplateId,
        name: renderName,
        goal: STATE.wizGoal.trim(),
        variant: STATE.wizVariant,
      });
      STATE.wizPreview = res;
      STATE.wizSelectedFiles = new Set((res.files || []).map((f) => f.relPath));
      STATE.wizPreviewFile = res.files && res.files[0] ? res.files[0].relPath : '';
      STATE.wizStep = 3;
      render();
    } catch (e) {
      showToast(e.message);
    }
  }

  function renderWizardView() {
    const main = document.getElementById('main-content');
    const meta = STATE.templatesMeta || { projects: [], singles: [], variants: [] };

    if (STATE.wizResult) {
      const r = STATE.wizResult;
      const created = r.created || [];
      const skipped = r.skipped || [];
      main.innerHTML = `
        ${renderStepperHtml()}
        <div class="section-card">
          <div class="section-head">
            <h3 class="section-title">创建完成</h3>
            <span class="pill pill-ok">已写入 ${created.length} 份</span>
          </div>
          <p class="form-hint" style="margin:0 0 10px;">位置：${escapeHtml(shortPath(r.targetDir))}</p>
          <div class="doc-list">
            ${created.map((fp) => {
              const name = baseName(fp);
              return `
                <button class="doc-row subtle" data-open-file="${escapeHtml(fp)}" type="button">
                  <div class="doc-row-main">
                    <div class="doc-row-title">${escapeHtml(name)}</div>
                    <div class="doc-row-sub">${escapeHtml(shortPath(fp))}</div>
                  </div>
                  <div class="doc-row-side"><span class="pill pill-ok">打开编辑</span></div>
                </button>
              `;
            }).join('')}
          </div>
          ${skipped.length ? `<div class="banner warn" style="margin-top:8px;">已存在并保留原样：${skipped.map((p) => escapeHtml(baseName(p))).join('、')}</div>` : ''}
          <div style="display:flex; gap:8px; margin-top:12px;">
            <button id="btn-wiz-home" class="btn-primary btn-block" type="button">返回项目首页</button>
          </div>
        </div>
      `;
      bindFileRowClicks(main);
      document.getElementById('btn-wiz-home').addEventListener('click', () => {
        STATE.wizResult = null;
        STATE.view = 'home';
        render();
      });
      return;
    }

    if (STATE.wizStep === 1) {
      main.innerHTML = `
        ${renderStepperHtml()}
        <div class="doc-group">
          <div class="doc-group-head"><span>选择一套项目模板</span></div>
          <div class="tpl-grid">
            ${meta.projects.map((p) => `
              <button class="tpl-card" data-pick-project="${escapeHtml(p.id)}" type="button">
                <div class="tpl-card-head">
                  <span class="tpl-card-title">${escapeHtml(p.title)}</span>
                  <span class="pill pill-muted">${escapeHtml(p.badge)}</span>
                </div>
                <div class="tpl-card-sub">${escapeHtml(p.subtitle)}</div>
              </button>
            `).join('')}
          </div>
        </div>

        <div class="section-card">
          <div class="doc-group-head" style="margin-bottom:7px;"><span>或仅给已有目录补建单个文件</span></div>
          <div class="single-row-grid">
            ${meta.singles.map((s) => `
              <button class="single-btn" data-pick-single="${escapeHtml(s.id)}" type="button" title="${escapeHtml(s.subtitle)}">${escapeHtml(s.title)}</button>
            `).join('')}
          </div>
        </div>
      `;

      main.querySelectorAll('[data-pick-project]').forEach((btn) => {
        btn.addEventListener('click', () => {
          STATE.wizKind = 'project';
          STATE.wizTemplateId = btn.getAttribute('data-pick-project');
          STATE.wizVariant = STATE.wizTemplateId;
          STATE.wizStep = 2;
          render();
        });
      });
      main.querySelectorAll('[data-pick-single]').forEach((btn) => {
        btn.addEventListener('click', () => {
          STATE.wizKind = 'single';
          STATE.wizTemplateId = btn.getAttribute('data-pick-single');
          STATE.wizInPlace = true;
          STATE.wizStep = 2;
          render();
        });
      });
      return;
    }

    if (STATE.wizStep === 2) {
      const tplInfo = STATE.wizKind === 'project'
        ? meta.projects.find((x) => x.id === STATE.wizTemplateId)
        : meta.singles.find((x) => x.id === STATE.wizTemplateId);
      const ov = STATE.overview;
      const dirOptions = [{ label: `${ov ? ov.rootName : '当前工作区'} / (根目录)`, path: STATE.currentRoot }];
      if (ov && ov.subdirs) {
        ov.subdirs.forEach((d) => dirOptions.push({ label: `${d.name} /`, path: d.path }));
      }
      if (!STATE.wizParentDir && dirOptions[0]) STATE.wizParentDir = dirOptions[0].path;

      const isSkill = STATE.wizKind === 'single' && STATE.wizTemplateId === 'single-skill';
      const showVariant = STATE.wizKind === 'single' && !isSkill;

      main.innerHTML = `
        ${renderStepperHtml()}
        <div class="section-card stack" style="gap:10px;">
          <div style="display:flex; align-items:center; justify-content:space-between; gap:8px;">
            <div>
              <div style="font-size:13px; font-weight:800; color:var(--t-1);">${escapeHtml(tplInfo ? tplInfo.title : STATE.wizTemplateId)}</div>
              <div class="form-hint">${escapeHtml(tplInfo ? tplInfo.subtitle : '')}</div>
            </div>
            <button id="btn-wiz-reselect" class="btn-ghost btn-xs" type="button">换模板</button>
          </div>

          ${STATE.wizKind === 'project' ? `
            <div class="form-group">
              <span class="form-label">应用方式</span>
              <div class="seg-two">
                <button id="btn-mode-newdir" class="${!STATE.wizInPlace ? 'active' : ''}" type="button">新建子文件夹</button>
                <button id="btn-mode-inplace" class="${STATE.wizInPlace ? 'active' : ''}" type="button">套用到已有目录</button>
              </div>
            </div>
          ` : ''}

          <div class="form-group">
            <label class="form-label" for="wiz-parent">${STATE.wizKind === 'project' && !STATE.wizInPlace ? '放在哪个目录下' : '写入到哪个目录'}</label>
            <select id="wiz-parent" class="input-select">
              ${dirOptions.map((o) => `<option value="${escapeHtml(o.path)}" ${o.path === STATE.wizParentDir ? 'selected' : ''}>${escapeHtml(o.label)}</option>`).join('')}
            </select>
          </div>

          <div class="form-group">
            <label class="form-label" for="wiz-name">${
              isSkill
                ? '技能英文标识'
                : (STATE.wizKind === 'project' && !STATE.wizInPlace ? '新项目文件夹名' : '项目名称（选填）')
            }</label>
            <input id="wiz-name" class="input-text" type="text" value="${escapeHtml(STATE.wizName)}" placeholder="${
              isSkill ? '例如：weekly-review' : (STATE.wizKind === 'project' && !STATE.wizInPlace ? '例如：my-app 或 期末研究' : '留空默认使用目标目录名')
            }" />
          </div>

          ${showVariant ? `
            <div class="form-group">
              <label class="form-label" for="wiz-variant">参考场景风格</label>
              <select id="wiz-variant" class="input-select">
                ${meta.variants.map((v) => `<option value="${escapeHtml(v.id)}" ${v.id === STATE.wizVariant ? 'selected' : ''}>${escapeHtml(v.title)}</option>`).join('')}
              </select>
            </div>
          ` : ''}

          <div class="form-group">
            <label class="form-label" for="wiz-goal">一句话目标（选填）</label>
            <input id="wiz-goal" class="input-text" type="text" value="${escapeHtml(STATE.wizGoal)}" placeholder="可选：写入规则与规格文档开头" />
          </div>

          <button id="btn-wiz-next" class="btn-primary btn-block" type="button">下一步：预览文件 →</button>
        </div>
      `;

      document.getElementById('btn-wiz-reselect').addEventListener('click', () => {
        STATE.wizStep = 1;
        render();
      });

      const newDirBtn = document.getElementById('btn-mode-newdir');
      const inPlaceBtn = document.getElementById('btn-mode-inplace');
      if (newDirBtn) {
        newDirBtn.addEventListener('click', () => {
          STATE.wizInPlace = false;
          renderWizardView();
        });
      }
      if (inPlaceBtn) {
        inPlaceBtn.addEventListener('click', () => {
          STATE.wizInPlace = true;
          renderWizardView();
        });
      }

      document.getElementById('wiz-parent').addEventListener('change', (ev) => {
        STATE.wizParentDir = ev.target.value;
      });
      document.getElementById('wiz-name').addEventListener('input', (ev) => {
        STATE.wizName = ev.target.value;
      });
      document.getElementById('wiz-goal').addEventListener('input', (ev) => {
        STATE.wizGoal = ev.target.value;
      });
      const vSel = document.getElementById('wiz-variant');
      if (vSel) {
        vSel.addEventListener('change', (ev) => {
          STATE.wizVariant = ev.target.value;
        });
      }
      document.getElementById('btn-wiz-next').addEventListener('click', loadWizardPreviewAndAdvance);
      return;
    }

    // Step 3: Preview & Create
    const prev = STATE.wizPreview || { dirs: [], files: [] };
    const selectedSet = STATE.wizSelectedFiles || new Set();
    const activeFileObj = prev.files.find((f) => f.relPath === STATE.wizPreviewFile) || prev.files[0];
    const parentShort = shortPath(STATE.wizParentDir);
    const targetDisplay = STATE.wizKind === 'project' && !STATE.wizInPlace
      ? `${parentShort}/${STATE.wizName.trim()}/`
      : `${parentShort}/（已有同名文件会自动跳过，不覆盖）`;

    main.innerHTML = `
      ${renderStepperHtml()}
      <div class="section-card stack" style="gap:9px;">
        <div class="banner ok" style="font-size:11.6px;">
          <strong>目标路径：</strong>${escapeHtml(targetDisplay)}
        </div>

        <div class="doc-group-head">
          <span>勾选要生成的文件（点击文件名预览正文）</span>
          <span>已选 ${selectedSet.size}/${prev.files.length}</span>
        </div>

        <div class="stack">
          ${prev.files.map((f) => {
            const checked = selectedSet.has(f.relPath);
            const active = activeFileObj && activeFileObj.relPath === f.relPath;
            return `
              <div class="tpl-file-row ${active ? 'active' : ''}">
                <label class="tpl-file-check" title="${escapeHtml(f.relPath)}">
                  <input type="checkbox" data-check-file="${escapeHtml(f.relPath)}" ${checked ? 'checked' : ''} />
                  <span data-preview-file="${escapeHtml(f.relPath)}" style="overflow:hidden;text-overflow:ellipsis;white-space:nowrap;">${escapeHtml(f.displayName || f.relPath)}</span>
                </label>
                <span class="doc-size" style="flex-shrink:0;">${escapeHtml(f.relPath)}</span>
                <button class="btn-ghost btn-xs" data-preview-file="${escapeHtml(f.relPath)}" type="button">预览</button>
              </div>
            `;
          }).join('')}
        </div>

        ${activeFileObj ? `
          <div>
            <div class="doc-group-head" style="margin-bottom:4px;">
              <span>${escapeHtml(activeFileObj.relPath)}</span>
              <span>${activeFileObj.lines} 行 · ${formatKb(activeFileObj.bytes)}</span>
            </div>
            <pre id="wiz-preview-code" class="tpl-preview-box">${escapeHtml(activeFileObj.content)}</pre>
          </div>
        ` : ''}

        <button id="btn-wiz-create" class="btn-primary btn-block" type="button" ${selectedSet.size === 0 ? 'disabled' : ''}>
          确认创建（已选 ${selectedSet.size} 份）
        </button>
      </div>
    `;

    main.querySelectorAll('[data-check-file]').forEach((cb) => {
      cb.addEventListener('change', () => {
        const rel = cb.getAttribute('data-check-file');
        if (cb.checked) selectedSet.add(rel);
        else selectedSet.delete(rel);
        renderWizardView();
      });
    });

    main.querySelectorAll('[data-preview-file]').forEach((el) => {
      el.addEventListener('click', (ev) => {
        ev.preventDefault();
        STATE.wizPreviewFile = el.getAttribute('data-preview-file');
        renderWizardView();
      });
    });

    document.getElementById('btn-wiz-create').addEventListener('click', async () => {
      try {
        const parentName = STATE.wizParentDir ? baseName(STATE.wizParentDir) : '新项目';
        const res = await apiCall('/api/scaffold', 'POST', {
          parentDir: STATE.wizParentDir,
          kind: STATE.wizKind,
          templateId: STATE.wizTemplateId,
          name: STATE.wizName.trim() || parentName,
          goal: STATE.wizGoal.trim(),
          variant: STATE.wizVariant,
          inPlace: STATE.wizInPlace,
          selectedFiles: Array.from(selectedSet),
        });
        STATE.wizResult = res;
        showToast(`成功创建 ${res.created.length} 份文件`);
        loadWorkspace(STATE.currentRoot).catch(() => {});
        renderWizardView();
      } catch (e) {
        showToast(e.message);
      }
    });
  }

  /* -----------------------------------------------------------------------
     View 4: Version Rollback (Auto-Diff on Open)
     ----------------------------------------------------------------------- */
  async function openRollback(preferredPath = '') {
    STATE.view = 'rollback';
    STATE.tmShowAllVault = false;
    STATE.tmDiff = null;
    STATE.tmSelectedCommit = '';
    STATE.tmCommits = [];
    render();

    try {
      const hRes = await apiCall('/api/history', 'POST', {});
      const tracked = hRes.trackedFiles || [];
      const sorted = [...tracked].sort((a, b) => {
        const aIn = isUnderRoot(a.path, STATE.currentRoot);
        const bIn = isUnderRoot(b.path, STATE.currentRoot);
        if (aIn !== bIn) return aIn ? -1 : 1;
        return (b.commits || 0) - (a.commits || 0);
      });
      STATE.tmTrackedFiles = sorted;
      STATE.tmRecentVault = hRes.recentVault || [];

      if (preferredPath) {
        STATE.tmSelectedPath = preferredPath;
      } else if (!STATE.tmSelectedPath || !sorted.some((t) => t.path === STATE.tmSelectedPath)) {
        STATE.tmSelectedPath = sorted[0] ? sorted[0].path : '';
      }

      if (STATE.tmSelectedPath) {
        await loadFileCommits(STATE.tmSelectedPath);
      } else {
        render();
      }
    } catch (e) {
      showToast(e.message);
    }
  }

  async function loadFileCommits(filePath) {
    const request = ++rollbackRequest;
    STATE.tmSelectedPath = filePath;
    STATE.tmCommits = [];
    STATE.tmSelectedCommit = '';
    STATE.tmDiff = null;
    renderRollbackView();

    if (!filePath) return;
    try {
      const res = await apiCall('/api/history', 'POST', { filePath, limit: 25 });
      if (request !== rollbackRequest) return;
      STATE.tmCommits = res.commits || [];
      if (STATE.tmCommits.length > 0) {
        let chosen = STATE.tmCommits[0].hash;
        let diff = await apiCall('/api/diff', 'POST', { filePath, commit: chosen });
        if (diff.identical && STATE.tmCommits.length > 1) {
          chosen = STATE.tmCommits[1].hash;
          diff = await apiCall('/api/diff', 'POST', { filePath, commit: chosen });
        }
        if (request !== rollbackRequest) return;
        STATE.tmSelectedCommit = chosen;
        STATE.tmDiff = diff;
      }
      renderRollbackView();
    } catch (e) {
      if (request === rollbackRequest) showToast(e.message);
    }
  }

  async function loadCommitDiff(filePath, commit) {
    const request = ++rollbackRequest;
    STATE.tmSelectedCommit = commit;
    STATE.tmDiff = null;
    renderRollbackView();
    try {
      const diff = await apiCall('/api/diff', 'POST', { filePath, commit });
      if (request !== rollbackRequest) return;
      STATE.tmDiff = diff;
      renderRollbackView();
    } catch (e) {
      if (request === rollbackRequest) showToast(e.message);
    }
  }

  async function triggerManualSnapshot() {
    try {
      if (STATE.tmSelectedPath) {
        const res = await apiCall('/api/snapshot', 'POST', { filePath: STATE.tmSelectedPath });
        showToast(res.changed ? `已备份新版本 (${res.commitHash})` : '当前版本已备份，内容无变化');
        await loadFileCommits(STATE.tmSelectedPath);
      } else if (STATE.currentRoot) {
        const res = await apiCall('/api/snapshot-all', 'POST', { root: STATE.currentRoot });
        showToast(`已检查 ${res.checked} 份，新增备份 ${res.saved} 份`);
        await openRollback('');
      }
    } catch (e) {
      showToast(e.message);
    }
  }

  function renderRollbackView() {
    if (STATE.view !== 'rollback') return;
    const main = document.getElementById('main-content');
    const tracked = STATE.tmTrackedFiles || [];

    const optionsHtml = tracked.map((f) => {
      const tag = isUnderRoot(f.path, STATE.currentRoot)
        ? shortPath(f.path)
        : `${f.name} · ${shortPath(f.path)}`;
      return `<option value="${escapeHtml(f.path)}" ${f.path === STATE.tmSelectedPath ? 'selected' : ''}>${escapeHtml(tag)} (${f.commits})</option>`;
    }).join('');

    const hasExplicitMissing = STATE.tmSelectedPath && !tracked.some((f) => f.path === STATE.tmSelectedPath);
    const fullOptions = (hasExplicitMissing
      ? `<option value="${escapeHtml(STATE.tmSelectedPath)}" selected>${escapeHtml(shortPath(STATE.tmSelectedPath))} (暂未备份)</option>`
      : '') + optionsHtml;

    const commitsHtml = STATE.tmCommits.length
      ? STATE.tmCommits.map((c) => {
          const [badgeTxt, badgeCls] = formatCommitSubject(c.subject);
          const active = c.hash === STATE.tmSelectedCommit;
          return `
            <button class="commit-item ${active ? 'active' : ''}" data-pick-commit="${escapeHtml(c.hash)}" type="button">
              <div class="commit-meta">
                <span><code>${escapeHtml(c.hash)}</code> · ${escapeHtml(c.date)}</span>
                <span class="pill ${badgeCls}">${badgeTxt}</span>
              </div>
              <div class="commit-msg">${escapeHtml(c.subject)}</div>
            </button>
          `;
        }).join('')
      : '<div class="banner">此文件暂无历史记录，可点击右上角「备份当前」保存首份快照。</div>';

    const diffHtml = STATE.tmDiff
      ? `
        <div class="section-card stack" style="gap:8px;">
          <div class="section-head" style="margin-bottom:0;">
            <h3 class="section-title">版本对比 @ <code>${escapeHtml(STATE.tmDiff.commit)}</code></h3>
            <button id="btn-do-rollback" class="btn-danger btn-sm" type="button" ${STATE.tmDiff.identical ? 'disabled' : ''}>
              ${STATE.tmDiff.identical ? '与当前一致' : '回撤到此版本'}
            </button>
          </div>
           ${STATE.tmDiff.formatOnly ? '<div class="banner">显示文本一致，回撤将恢复这个版本的原始字节。</div>' : renderDiffHtml(STATE.tmDiff.lines, STATE.tmDiff.addedCount, STATE.tmDiff.removedCount)}
        </div>
      `
      : '';

    const vaultToggleHtml = `
      <div class="doc-group">
        <button id="btn-toggle-vault-log" class="collapse-head" type="button">
          <span>全部历史备份动态（最近 ${STATE.tmRecentVault.length} 条）</span>
          <span>${STATE.tmShowAllVault ? '▾' : '▸'}</span>
        </button>
        ${STATE.tmShowAllVault ? `
          <div class="stack" style="margin-top:4px;">
            ${STATE.tmRecentVault.map((c) => {
              const [badgeTxt, badgeCls] = formatCommitSubject(c.subject);
              return `
                <div class="commit-item">
                  <div class="commit-meta">
                    <span><code>${escapeHtml(c.hash)}</code> · ${escapeHtml(c.date)}</span>
                    <span class="pill ${badgeCls}">${badgeTxt}</span>
                  </div>
                  <div class="commit-msg">${escapeHtml(c.subject)}</div>
                </div>
              `;
            }).join('')}
          </div>
        ` : ''}
      </div>
    `;

    main.innerHTML = `
      <div class="section-card stack" style="gap:8px;">
        <label class="form-label" for="rb-file-select">选择要回撤的文件</label>
        <select id="rb-file-select" class="input-select">
          ${fullOptions || '<option value="">暂无已备份的 Markdown 文件</option>'}
        </select>
      </div>

      ${diffHtml}

      <div class="doc-group">
        <div class="doc-group-head">
          <span>历史版本记录（点击对比差异）</span>
          <span>${STATE.tmCommits.length} 条</span>
        </div>
        <div class="stack">${commitsHtml}</div>
      </div>

      ${vaultToggleHtml}
    `;

    const fSel = document.getElementById('rb-file-select');
    if (fSel) {
      fSel.addEventListener('change', () => loadFileCommits(fSel.value));
    }

    main.querySelectorAll('[data-pick-commit]').forEach((btn) => {
      btn.addEventListener('click', () => {
        loadCommitDiff(STATE.tmSelectedPath, btn.getAttribute('data-pick-commit'));
      });
    });

    const rbBtn = document.getElementById('btn-do-rollback');
    if (rbBtn && STATE.tmDiff && !STATE.tmDiff.identical) {
      rbBtn.addEventListener('click', () => {
        const diffData = STATE.tmDiff;
        openConfirmModal({
          title: `回撤到版本 ${diffData.commit}`,
          sub: `${shortPath(diffData.path)}（回撤前会自动备份当前版本）`,
          bodyHtml: diffData.formatOnly ? '<div class="banner">显示文本一致，回撤将恢复这个版本的原始字节。</div>' : renderDiffHtml(diffData.lines, diffData.addedCount, diffData.removedCount),
          confirmLabel: '确认回撤',
          danger: true,
          onOk: async () => {
            const result = await apiCall('/api/rollback', 'POST', {
              filePath: diffData.path,
              commit: diffData.commit,
              revision: diffData.revision,
              apply: true,
            });
            showToast(result.warning || `已回撤到版本 ${diffData.commit}`);
            await loadFileCommits(diffData.path);
            loadWorkspace(STATE.currentRoot).catch(() => {});
          },
        });
      });
    }

    const vBtn = document.getElementById('btn-toggle-vault-log');
    if (vBtn) {
      vBtn.addEventListener('click', () => {
        STATE.tmShowAllVault = !STATE.tmShowAllVault;
        renderRollbackView();
      });
    }
  }

  /* -----------------------------------------------------------------------
     View 5: Secondary Tools (Doctor / Rule Chain / Global Sync)
     ----------------------------------------------------------------------- */
  async function openTools(kind) {
    STATE.toolsKind = kind;
    STATE.view = 'tools';
    render();
    try {
      if (kind === 'doctor') {
        STATE.doctor = await apiCall('/api/doctor', 'POST', { root: STATE.currentRoot });
      } else if (kind === 'chain') {
        STATE.chainData = await apiCall('/api/resolve-chain', 'POST', {
          root: STATE.currentRoot,
          targetDir: STATE.chainTargetDir || STATE.currentRoot,
        });
      } else if (kind === 'sync') {
        STATE.syncPreview = await apiCall('/api/sync-global', 'POST', {
          sourcePath: `${STATE.currentRoot}/GEMINI.md`,
          apply: false,
        });
      }
      renderToolsView();
    } catch (e) {
      const main = document.getElementById('main-content');
      if (main) main.innerHTML = `<div class="banner warn">${escapeHtml(e.message)}</div>`;
    }
  }

  function renderToolsView() {
    if (STATE.view !== 'tools') return;
    const main = document.getElementById('main-content');

    if (STATE.toolsKind === 'doctor') {
      if (!STATE.doctor) {
        main.innerHTML = '<div class="section-card">正在执行健康检查…</div>';
        return;
      }
      const buried = (STATE.overview && STATE.overview.buriedRules) || [];
      const buriedHtml = buried.length
        ? `
          <div class="section-card stack" style="gap:7px;">
            <div class="section-head" style="margin-bottom:0;">
              <h3 class="section-title">过程目录中的规则文档</h3>
              <span class="pill pill-warn">${buried.length} 份</span>
            </div>
            <p class="form-hint" style="margin:0;">这些规则文档放在「过程/」或旧版文件夹内，新开对话不会自动读取。点击可复制到当前课程或项目控制面（保留原文件不变）：</p>
            ${buried.map((b) => {
              const seg = b.relPath.split('/')[0];
              const targetCourse = (STATE.overview.courses || []).find((c) => c.name === seg);
              const destCourse = targetCourse ? targetCourse.path : STATE.currentRoot;
              return `
                <div class="tpl-file-row">
                  <span style="font-size:11.8px; word-break:break-all;">${escapeHtml(b.relPath)}</span>
                  <button class="btn-ghost btn-xs" data-mig-src="${escapeHtml(b.path)}" data-mig-dest="${escapeHtml(destCourse)}" type="button">复制迁入</button>
                </div>
              `;
            }).join('')}
          </div>
        `
        : '';

      main.innerHTML = `
        <div class="section-card stack">
          ${STATE.doctor.checks.map((c) => `
            <div class="banner ${c.status === 'error' ? 'err' : (c.status === 'warn' ? 'warn' : 'ok')}">
              <strong>${escapeHtml(c.title)}：</strong>${escapeHtml(c.detail)}
            </div>
          `).join('')}
          <div style="display:flex; justify-content:flex-end;">
            <button id="btn-copy-doc-log" class="btn-ghost btn-xs" type="button">复制原始日志</button>
          </div>
        </div>
        ${buriedHtml}
      `;

      document.getElementById('btn-copy-doc-log').addEventListener('click', () => {
        copyText(STATE.doctor.rawText || '', '健康检查日志');
      });

      main.querySelectorAll('[data-mig-src]').forEach((btn) => {
        btn.addEventListener('click', async () => {
          try {
            const res = await apiCall('/api/migrate-rule', 'POST', {
              sourcePath: btn.getAttribute('data-mig-src'),
              targetCourseDir: btn.getAttribute('data-mig-dest'),
            });
            showToast('已安全复制到控制面（原文件未改动）');
            await loadWorkspace(STATE.currentRoot);
            await openTools('doctor');
            if (res.destPath) openEditor(res.destPath);
          } catch (e) {
            showToast(e.message);
          }
        });
      });
      return;
    }

    if (STATE.toolsKind === 'chain') {
      const ch = STATE.chainData;
      if (!ch) {
        main.innerHTML = '<div class="section-card">正在分析规则加载链路…</div>';
        return;
      }
      main.innerHTML = `
        <div class="section-card stack" style="gap:8px;">
          <label class="form-label" for="chain-dir-select">模拟所在工作目录</label>
          <select id="chain-dir-select" class="input-select">
            ${ch.dirOptions.map((o) => `<option value="${escapeHtml(o.path)}" ${o.path === ch.targetDir ? 'selected' : ''}>${escapeHtml(o.label)}</option>`).join('')}
          </select>
          <div class="form-hint">共自动加载 ${ch.autoLoaded.length} 份规则，约 ${ch.budget.totalTokens} tokens。</div>
        </div>

        <div class="section-card">
          <div class="section-head">
            <h3 class="section-title">自动生效顺序（从近到远）</h3>
          </div>
          <div class="chain-list">
            ${ch.autoLoaded.map((item, idx) => `
              ${idx > 0 ? '<div class="chain-connector"></div>' : ''}
              <button class="chain-node" data-open-file="${escapeHtml(item.path)}" style="text-align:left;" type="button">
                <div style="display:flex; justify-content:space-between; gap:8px;">
                  <strong style="font-size:12.2px;">${escapeHtml(item.relPath)}</strong>
                  <span class="pill pill-info">${escapeHtml(item.scope)}</span>
                </div>
                <div class="form-hint">${formatKb(item.bytes)} · 约 ${item.estTokens} tokens（点击编辑）</div>
              </button>
            `).join('') || '<div class="banner">该目录下暂无自动加载的 GEMINI.md。</div>'}
          </div>
        </div>

        ${ch.ignored && ch.ignored.length ? `
          <div class="section-card stack">
            <div class="section-head" style="margin-bottom:0;"><h3 class="section-title">不会被自动读取的文档</h3></div>
            ${ch.ignored.map((ig) => `<div class="banner warn"><strong>${escapeHtml(ig.relPath)}</strong>：${escapeHtml(ig.reason)}</div>`).join('')}
          </div>
        ` : ''}
      `;
      bindFileRowClicks(main);
      document.getElementById('chain-dir-select').addEventListener('change', (ev) => {
        STATE.chainTargetDir = ev.target.value;
        openTools('chain');
      });
      return;
    }

    if (STATE.toolsKind === 'sync') {
      const sy = STATE.syncPreview;
      if (!sy) {
        main.innerHTML = '<div class="section-card">正在对比全局规则差异…</div>';
        return;
      }
      main.innerHTML = `
        <div class="section-card stack" style="gap:9px;">
          <div class="form-hint">源：${escapeHtml(shortPath(sy.sourcePath))} → 目标：~/.gemini/config/GEMINI.md</div>
          ${sy.leaks && sy.leaks.length ? `<div class="banner err">检测到可能含具体项目词汇（${escapeHtml(sy.leaks.join('、'))}），建议移除后再同步。</div>` : ''}
          ${renderDiffHtml(sy.lines, sy.addedCount, sy.removedCount)}
          <button id="btn-do-sync-global" class="btn-primary btn-block" type="button" ${sy.identical ? 'disabled' : ''}>
            ${sy.identical ? '已与全局 GEMINI.md 一致' : '同步覆盖全局 GEMINI.md'}
          </button>
        </div>
      `;
      const syncBtn = document.getElementById('btn-do-sync-global');
      if (syncBtn && !sy.identical) {
        syncBtn.addEventListener('click', () => {
          openConfirmModal({
            title: '确认同步全局 GEMINI.md',
            sub: '同步前会自动备份当前全局文件',
            bodyHtml: renderDiffHtml(sy.lines, sy.addedCount, sy.removedCount),
            confirmLabel: '确认同步',
            danger: true,
            onOk: async () => {
              await apiCall('/api/sync-global', 'POST', { sourcePath: sy.sourcePath, apply: true });
              showToast('已同步更新全局 GEMINI.md');
              await openTools('sync');
            },
          });
        });
      }
    }
  }

  /* -----------------------------------------------------------------------
     Master Render & Global Event Wiring
     ----------------------------------------------------------------------- */
  function render() {
    const main = document.getElementById('main-content');
    if (main) main.classList.toggle('padded-view', STATE.view !== 'home');
    renderTopBar();
    renderDock();
    if (STATE.view === 'home') renderHomeView();
    else if (STATE.view === 'editor') renderEditorView();
    else if (STATE.view === 'wizard') renderWizardView();
    else if (STATE.view === 'rollback') renderRollbackView();
    else if (STATE.view === 'tools') renderToolsView();
  }

  function wireStaticEvents() {
    document.getElementById('btn-dock-new').addEventListener('click', openWizard);
    document.getElementById('btn-dock-rollback').addEventListener('click', () => openRollback(''));

    // Close overflow menu when clicking outside
    document.addEventListener('click', (ev) => {
      if (!STATE.moreMenuOpen) return;
      const wrap = document.querySelector('.more-wrap');
      if (wrap && !wrap.contains(ev.target)) {
        STATE.moreMenuOpen = false;
        const menu = document.getElementById('more-menu');
        if (menu) menu.classList.add('hidden');
      }
    });

    document.addEventListener('keydown', (ev) => {
      if (ev.key === 'Escape' && STATE.moreMenuOpen) {
        STATE.moreMenuOpen = false;
        const menu = document.getElementById('more-menu');
        if (menu) menu.classList.add('hidden');
      }
    });

    // Confirm Modal
    const closeConfirm = () => {
      document.getElementById('confirm-modal').classList.add('hidden');
      STATE.pendingConfirm = null;
    };
    document.getElementById('btn-close-confirm').addEventListener('click', closeConfirm);
    document.getElementById('btn-cancel-confirm').addEventListener('click', closeConfirm);
    document.getElementById('btn-ok-confirm').addEventListener('click', async () => {
      const fn = STATE.pendingConfirm;
      closeConfirm();
      if (fn) {
        try { await fn(); } catch (e) { showToast(e.message); }
      }
    });

    // Context Export Modal
    const closeBaton = () => document.getElementById('baton-modal').classList.add('hidden');
    document.getElementById('btn-close-baton').addEventListener('click', closeBaton);
    document.getElementById('btn-close-baton-foot').addEventListener('click', closeBaton);
    document.getElementById('btn-copy-baton-modal').addEventListener('click', () => {
      copyText(STATE.batonText, '项目规则上下文');
    });
  }

  async function bootstrap() {
    initTheme();
    wireStaticEvents();
    render();

    try {
      const res = await apiCall('/api/presets', 'GET');
      STATE.presets = res.presets || [];
      STATE.manualRoot = res.manualRoot || '';
      try {
        const legacyRoot = localStorage.getItem('capacity_panel_root_v1');
        const savedPreset = STATE.presets.find((preset) => preset.pinned && preset.path === legacyRoot);
        STATE.manualRoot ||= savedPreset?.path || '';
      } catch {}
    } catch (e) {
      showToast(e.message);
    }

    if (typeof window.sidecar?.onWorkspaceChange === 'function') {
      window.sidecar.onWorkspaceChange((uris) => {
        followWorkspace(uris).catch((error) => showToast(error.message));
      });
    } else {
      await followWorkspace([]).catch((error) => showToast(error.message));
    }
  }

  if (document.readyState === 'loading') {
    document.addEventListener('DOMContentLoaded', bootstrap);
  } else {
    bootstrap();
  }
})();
