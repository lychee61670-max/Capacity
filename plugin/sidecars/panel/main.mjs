/**
 * Antigravity Sidecar entry point for Capacity Control Panel.
 */

import { Response, SidecarApp } from 'sidecar_sdk';
import { API_ROUTES, NO_STORE_HEADERS, readAsset, runPanelApi } from './server-core.mjs';

const app = new SidecarApp();

app.page('/', async () => new Response(await readAsset('index.html'), {
  contentType: 'text/html; charset=utf-8',
  headers: NO_STORE_HEADERS,
}));

app.page('/app.js', async () => new Response(await readAsset('app.js'), {
  contentType: 'application/javascript; charset=utf-8',
  headers: NO_STORE_HEADERS,
}));

app.page('/styles.css', async () => new Response(await readAsset('styles.css'), {
  contentType: 'text/css; charset=utf-8',
  headers: NO_STORE_HEADERS,
}));

for (const route of API_ROUTES) {
  app.api(route.path, async (data) => {
    const out = await runPanelApi(route.action, route.method === 'GET' ? {} : (data || {}));
    return new Response(JSON.stringify(out.data), {
      status: out.status,
      contentType: 'application/json; charset=utf-8',
      headers: NO_STORE_HEADERS,
    });
  }, route.method);
}

app.run();
