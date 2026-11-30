import assert from 'node:assert/strict';
import { readFile } from 'node:fs/promises';
import vm from 'node:vm';

const source = await readFile(new URL('../plugin/sidecars/panel/app.js', import.meta.url), 'utf8');
const parts = [
  ['  function workspacePaths(', '  function renderDock('],
  ['  async function bootstrap(', '  if (document.readyState'],
].map(([start, end]) => {
  assert(source.includes(start) && source.includes(end));
  return source.slice(source.indexOf(start), source.indexOf(end));
}).join('\n');

const docs = 'C:\\FakeHome\\Documents';
const manual = 'D:\\ManuallySelected';
const current = 'D:\\Projects\\中文 Project';
let remembered = '';
const requests = [];
const searches = new Map();
const failures = [];
const state = { view: 'home', currentRoot: '', presets: [], searchQuery: '', allFilesBase: [], filesList: [] };
let workspaceChange;
const sandbox = {
  STATE: state, workspaceRequest: 0, hostWorkspaceObserved: false, searchRequest: 0, URL,
  window: { sidecar: { onWorkspaceChange(listener) { workspaceChange = listener; } } },
  localStorage: { getItem() { return null; } },
  initTheme() {}, wireStaticEvents() {}, render() {}, renderTopBar() {}, renderHomeListDom() {},
  showToast: (message) => failures.push(message),
  async apiCall(path, method, body) {
    if (path === '/api/presets') return { presets: [{ path: docs, id: 'default_docs' }], manualRoot: remembered };
    if (path === '/api/remember-workspace') {
      remembered = body.path;
      return { path: remembered };
    }
    requests.push(body.root);
    assert.equal(typeof body.root, 'string');
    if (body.query) return new Promise((resolve) => searches.set(body.query, resolve));
    if (body.root.endsWith('invalid')) throw new Error('Folder does not exist');
    return { items: [], root: body.root };
  },
};
const context = vm.createContext(sandbox);
vm.runInContext(parts, context);
await vm.runInContext('bootstrap()', context);
workspaceChange([]);
await new Promise((resolve) => setImmediate(resolve));
assert.equal(state.currentRoot, '');
assert.equal(requests.length, 0);

workspaceChange(['file:///D:/Projects/%E4%B8%AD%E6%96%87%20Project', 'file://server/share/Other', 'https://example.invalid/unsupported']);
await new Promise((resolve) => setImmediate(resolve));
assert.equal(state.currentRoot, current);
assert.deepEqual(Array.from(state.hostRoots), [current, '\\\\server\\share\\Other']);
assert.equal(requests.filter((root) => root === docs).length, 0);

await vm.runInContext(`loadWorkspace(${JSON.stringify(manual)}, { remember: true })`, context);
assert.equal(remembered, manual);
workspaceChange(['file:///D:/Projects/New']);
await new Promise((resolve) => setImmediate(resolve));
assert.equal(state.currentRoot, 'D:\\Projects\\New');
assert.equal(remembered, manual);
workspaceChange([]);
await new Promise((resolve) => setImmediate(resolve));
assert.equal(state.currentRoot, manual);
await assert.rejects(vm.runInContext('loadWorkspace("invalid", { remember: true })', context));
assert.equal(state.currentRoot, manual);
assert.equal(remembered, manual);

state.searchQuery = 'old';
const old = vm.runInContext('searchBody()', context);
state.searchQuery = 'new';
vm.runInContext('resetBodySearch()', context);
const recent = vm.runInContext('searchBody()', context);
searches.get('new')({ items: [{ name: 'correct' }] });
await recent;
searches.get('old')({ items: [{ name: 'wrong' }] });
await old;
assert.equal(state.bodySearch, 'new');
assert.equal(state.filesList[0].name, 'correct');
assert.deepEqual(failures, []);
console.log('PASS: no implicit Documents scan, Windows/UNC project selection, valid manual-folder persistence, failed switch preservation, stale search rejection');
