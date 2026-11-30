/**
 * Shared Node.js route dispatcher for Capacity Sidecar Panel (both main.mjs & standalone.mjs).
 * Cross-platform (Windows / macOS / Linux).
 */

import { spawn, spawnSync } from 'node:child_process';
import { readFile } from 'node:fs/promises';
import path from 'node:path';
import { fileURLToPath } from 'node:url';

const PANEL_DIR = path.dirname(fileURLToPath(import.meta.url));
const PANEL_API_PY = path.resolve(PANEL_DIR, '../../scripts/panel_api.py');
const IS_WIN = process.platform === 'win32';

export const NO_STORE_HEADERS = { 'Cache-Control': 'no-store, no-cache, must-revalidate' };

export const API_ROUTES = Object.freeze([
  { path: '/api/presets', method: 'GET', action: 'presets' },
  { path: '/api/pin-workspace', method: 'POST', action: 'pin-workspace' },
  { path: '/api/remember-workspace', method: 'POST', action: 'remember-workspace' },
  { path: '/api/overview', method: 'POST', action: 'overview' },
  { path: '/api/doctor', method: 'POST', action: 'doctor' },
  { path: '/api/files', method: 'POST', action: 'files' },
  { path: '/api/read', method: 'POST', action: 'read' },
  { path: '/api/save', method: 'POST', action: 'save' },
  { path: '/api/resolve-chain', method: 'POST', action: 'resolve-chain' },
  { path: '/api/baton', method: 'POST', action: 'baton' },
  { path: '/api/templates', method: 'POST', action: 'templates' },
  { path: '/api/template-preview', method: 'POST', action: 'template-preview' },
  { path: '/api/scaffold', method: 'POST', action: 'scaffold' },
  { path: '/api/migrate-rule', method: 'POST', action: 'migrate-rule' },
  { path: '/api/snapshot-all', method: 'POST', action: 'snapshot-all' },
  { path: '/api/history', method: 'POST', action: 'history' },
  { path: '/api/diff', method: 'POST', action: 'diff' },
  { path: '/api/snapshot', method: 'POST', action: 'snapshot' },
  { path: '/api/rollback', method: 'POST', action: 'rollback' },
  { path: '/api/new-hw', method: 'POST', action: 'new-hw' },
  { path: '/api/new-course', method: 'POST', action: 'new-course' },
  { path: '/api/sync-global', method: 'POST', action: 'sync-global' },
  { path: '/api/reveal', method: 'POST', action: 'reveal' },
]);

let cachedPythonSpec = null;

function buildPythonEnv() {
  const extra = IS_WIN ? [] : ['/usr/bin', '/bin', '/usr/local/bin', '/opt/homebrew/bin'];
  const mergedPath = [process.env.PATH, ...extra].filter(Boolean).join(path.delimiter);
  return {
    ...process.env,
    PATH: mergedPath,
    PYTHONUTF8: '1',
    PYTHONIOENCODING: 'utf-8',
  };
}

function resolvePythonSpec(env) {
  if (cachedPythonSpec) return cachedPythonSpec;
  const candidates = IS_WIN
    ? [
        { cmd: 'python', prefix: [] },
        { cmd: 'py', prefix: ['-3'] },
        { cmd: 'python3', prefix: [] },
      ]
    : [
        { cmd: 'python3', prefix: [] },
        { cmd: 'python', prefix: [] },
      ];

  for (const c of candidates) {
    try {
      const res = spawnSync(c.cmd, [...c.prefix, '-c', 'import sys; print(sys.version_info[0])'], {
        env,
        encoding: 'utf8',
        timeout: 3000,
        windowsHide: true,
      });
      if (res.status === 0 && String(res.stdout || '').trim() === '3') {
        cachedPythonSpec = c;
        return c;
      }
    } catch {}
  }
  return null;
}

export async function readAsset(filename) {
  return readFile(path.join(PANEL_DIR, filename), 'utf8');
}

export function runPanelApi(action, payload = {}, timeoutMs = 20000) {
  return new Promise((resolve) => {
    const env = buildPythonEnv();
    const py = resolvePythonSpec(env);
    if (!py) {
      resolve({
        status: 500,
        data: { ok: false, error: '未检测到 Python 3：请先安装 Python 3.9+ 并勾选 "Add Python to PATH" 后重试。' },
      });
      return;
    }

    const child = spawn(py.cmd, [...py.prefix, PANEL_API_PY], {
      cwd: path.dirname(PANEL_API_PY),
      env,
      stdio: ['pipe', 'pipe', 'pipe'],
      windowsHide: true,
    });

    let stdout = '';
    let stderr = '';
    let finished = false;

    const timer = setTimeout(() => {
      if (finished) return;
      finished = true;
      try {
        child.kill('SIGTERM');
      } catch {}
      resolve({ status: 504, data: { ok: false, error: '请求超时，请检查目标目录是否过大或云同步正在下载。' } });
    }, timeoutMs);

    child.stdout.setEncoding('utf8');
    child.stderr.setEncoding('utf8');
    child.stdout.on('data', (chunk) => {
      stdout += chunk;
    });
    child.stderr.on('data', (chunk) => {
      stderr += chunk;
    });

    child.on('error', (err) => {
      if (finished) return;
      finished = true;
      clearTimeout(timer);
      cachedPythonSpec = null;
      resolve({ status: 500, data: { ok: false, error: `无法启动 Python 桥接：${err.message}` } });
    });

    child.on('close', () => {
      if (finished) return;
      finished = true;
      clearTimeout(timer);
      try {
        const parsed = JSON.parse(stdout || '{}');
        const status = Number(parsed.status) || (parsed.ok ? 200 : 400);
        resolve({ status, data: parsed });
      } catch {
        resolve({
          status: 500,
          data: { ok: false, error: stderr.trim() || 'Python 桥接返回非 JSON 内容。' },
        });
      }
    });

    try {
      child.stdin.write(JSON.stringify({ action, payload: payload || {} }));
      child.stdin.end();
    } catch (err) {
      if (!finished) {
        finished = true;
        clearTimeout(timer);
        resolve({ status: 500, data: { ok: false, error: err.message } });
      }
    }
  });
}
