#!/usr/bin/env node
/**
 * Cross-platform Python 3 launcher for Capacity hooks and scripts (Windows / macOS / Linux).
 * Skips Windows Store python3.exe stubs by checking sys.version_info[0] == 3.
 */

import { spawnSync } from 'node:child_process';
import path from 'node:path';
import { fileURLToPath } from 'node:url';

const SCRIPT_DIR = path.dirname(fileURLToPath(import.meta.url));
const IS_WIN = process.platform === 'win32';

function buildEnv() {
  const extra = IS_WIN ? [] : ['/usr/bin', '/bin', '/usr/local/bin', '/opt/homebrew/bin'];
  const mergedPath = [process.env.PATH, ...extra].filter(Boolean).join(path.delimiter);
  return {
    ...process.env,
    PATH: mergedPath,
    PYTHONUTF8: '1',
    PYTHONIOENCODING: 'utf-8',
  };
}

function resolvePython(env) {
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
        return c;
      }
    } catch {}
  }
  return null;
}

const scriptName = process.argv[2] || 'md_hooks.py';
const extraArgs = process.argv.slice(3);
const targetScript = path.isAbsolute(scriptName) ? scriptName : path.join(SCRIPT_DIR, scriptName);
const env = buildEnv();
const py = resolvePython(env);

if (!py) {
  if (scriptName.includes('md_hooks') && extraArgs[0] === 'pre-tool') {
    process.stdout.write(JSON.stringify({ decision: 'allow' }));
  } else if (scriptName.includes('md_hooks')) {
    process.stdout.write('{}');
  } else {
    process.stderr.write('Python 3 not found. Please install Python 3.9+ and add it to PATH.\n');
    process.exit(1);
  }
  process.exit(0);
}

const run = spawnSync(py.cmd, [...py.prefix, targetScript, ...extraArgs], {
  env,
  stdio: 'inherit',
  windowsHide: true,
});

if (run.error) {
  if (scriptName.includes('md_hooks') && extraArgs[0] === 'pre-tool') {
    process.stdout.write(JSON.stringify({ decision: 'allow' }));
  } else if (scriptName.includes('md_hooks')) {
    process.stdout.write('{}');
  }
  process.exit(0);
}

process.exit(run.status ?? 0);
