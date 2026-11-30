#!/usr/bin/env node
/**
 * Standalone localhost HTTP server for Capacity Control Panel (used for browser E2E verification & fallback preview).
 */

import http from 'node:http';
import { API_ROUTES, NO_STORE_HEADERS, readAsset, runPanelApi } from './server-core.mjs';

function parsePort(argv) {
  for (let i = 0; i < argv.length; i += 1) {
    if (argv[i] === '--port' && argv[i + 1]) return Number(argv[i + 1]) || 18766;
    if (argv[i].startsWith('--port=')) return Number(argv[i].split('=')[1]) || 18766;
  }
  return 18766;
}

function readJsonBody(req) {
  return new Promise((resolve) => {
    let raw = '';
    req.setEncoding('utf8');
    req.on('data', (c) => { raw += c; });
    req.on('end', () => {
      if (!raw.trim()) return resolve({});
      try {
        resolve(JSON.parse(raw));
      } catch {
        resolve({});
      }
    });
  });
}

const routeMap = new Map(API_ROUTES.map((r) => [`${r.method}:${r.path}`, r]));
const port = parsePort(process.argv.slice(2));

const server = http.createServer(async (req, res) => {
  const url = new URL(req.url || '/', `http://127.0.0.1:${port}`);
  const method = (req.method || 'GET').toUpperCase();

  if (method === 'GET' && url.pathname === '/') {
    const html = await readAsset('index.html');
    res.writeHead(200, { 'Content-Type': 'text/html; charset=utf-8', ...NO_STORE_HEADERS });
    res.end(html);
    return;
  }
  if (method === 'GET' && url.pathname === '/app.js') {
    const js = await readAsset('app.js');
    res.writeHead(200, { 'Content-Type': 'application/javascript; charset=utf-8', ...NO_STORE_HEADERS });
    res.end(js);
    return;
  }
  if (method === 'GET' && url.pathname === '/styles.css') {
    const css = await readAsset('styles.css');
    res.writeHead(200, { 'Content-Type': 'text/css; charset=utf-8', ...NO_STORE_HEADERS });
    res.end(css);
    return;
  }
  if (method === 'GET' && url.pathname === '/preload.js') {
    res.writeHead(200, { 'Content-Type': 'application/javascript; charset=utf-8', ...NO_STORE_HEADERS });
    res.end('/* standalone noop preload */');
    return;
  }

  const route = routeMap.get(`${method}:${url.pathname}`);
  if (route) {
    const payload = method === 'GET' ? {} : await readJsonBody(req);
    const out = await runPanelApi(route.action, payload);
    res.writeHead(out.status, { 'Content-Type': 'application/json; charset=utf-8', ...NO_STORE_HEADERS });
    res.end(JSON.stringify(out.data));
    return;
  }

  res.writeHead(404, { 'Content-Type': 'application/json; charset=utf-8', ...NO_STORE_HEADERS });
  res.end(JSON.stringify({ ok: false, error: 'Not Found' }));
});

server.listen(port, '127.0.0.1', () => {
  console.log(`[capacity-panel] standalone listening on http://127.0.0.1:${port}`);
});

const shutdown = () => {
  server.close(() => process.exit(0));
  setTimeout(() => process.exit(0), 1000).unref();
};
process.on('SIGINT', shutdown);
process.on('SIGTERM', shutdown);
