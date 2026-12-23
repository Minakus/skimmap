// Author: Minakus
// Record docs/demo.gif from the real program: node tools/make_gif.mjs <chrome> <demo folder> <empty work folder>
import { execFileSync, execSync, spawn } from 'node:child_process';
import { mkdirSync, readFileSync, writeFileSync } from 'node:fs';
import { join, resolve } from 'node:path';
import { pathToFileURL } from 'node:url';

const [chrome, demo, work] = process.argv.slice(2).map(p => resolve(p));
const root = resolve(import.meta.dirname, '..');
const size = { width: 960, height: 600 };
const env = { ...process.env, PYTHONPATH: root };
mkdirSync(work, { recursive: true });
const run = command => execSync(command, { cwd: demo, env, encoding: 'utf8' }).trimEnd();
const page = join(work, 'map.html');
const stat = run('git diff main --shortstat');
const said = run(`git diff main | python -m skimmap -o "${page}"`).replace(/Map: .*/, 'Map: skimmap.html');

const browser = spawn(chrome, ['--headless', '--remote-debugging-port=9333', '--hide-scrollbars', `--user-data-dir=${join(work, 'profile')}`, 'about:blank']);
let target;
for (let tries = 0; !target && tries < 50; tries++) {
  await new Promise(done => setTimeout(done, 200));
  target = await fetch('http://127.0.0.1:9333/json').then(r => r.json()).then(all => all.find(t => t.type === 'page')).catch(() => null);
}
const socket = new WebSocket(target.webSocketDebuggerUrl);
await new Promise(done => socket.addEventListener('open', done));
let count = 0;
const send = (method, params = {}) => new Promise((done, fail) => {
  const id = ++count;
  const hear = e => {
    const reply = JSON.parse(e.data);
    if (reply.id !== id) return;
    socket.removeEventListener('message', hear);
    reply.error ? fail(new Error(reply.error.message)) : done(reply.result);
  };
  socket.addEventListener('message', hear);
  socket.send(JSON.stringify({ id, method, params }));
});
const js = async text => (await send('Runtime.evaluate', { expression: text, awaitPromise: true, returnByValue: true })).result.value;
await send('Emulation.setDeviceMetricsOverride', { ...size, deviceScaleFactor: 1, mobile: false });
await send('Emulation.setEmulatedMedia', { features: [{ name: 'prefers-color-scheme', value: 'light' }] });

const list = [];
async function shot(seconds) {
  const name = `f${String(list.length).padStart(3, '0')}.png`;
  writeFileSync(join(work, name), Buffer.from((await send('Page.captureScreenshot')).data, 'base64'));
  list.push(`file '${name}'\nduration ${seconds}`);
}
async function open(url) {
  await send('Page.navigate', { url });
  await new Promise(done => setTimeout(done, 500));
}

// The terminal: typed commands, real output.
writeFileSync(join(work, 'term.html'), `<!doctype html><meta charset="utf-8"><style>
  body { margin: 0; background: #16203c; color: #dfe5f5; font: 15px/1.5 "Cascadia Code", Menlo, Consolas, monospace; padding: 24px 28px; font-variant-ligatures: none; }
  pre { margin: 0; font: inherit; white-space: pre-wrap; } b { color: #ffc61a; font-weight: 400; } h1 { font: 700 30px/1.5 inherit; font-family: inherit; margin: 0; color: #fff; }
</style><pre id="t"></pre>`);
await open(pathToFileURL(join(work, 'term.html')).href);
const safe = text => text.replace(/&/g, '&amp;').replace(/</g, '&lt;');
const show = html => js(`document.getElementById('t').innerHTML = ${JSON.stringify(html)}; scrollTo(0, 1e6)`);
let before = '';
async function type(command, output, wait) {
  for (let n = 0; n <= command.length; n += 3) {
    await show(`${before}<b>$</b> ${safe(command.slice(0, n))}█`);
    await shot(0.06);
  }
  before += `<b>$</b> ${safe(command)}\n${output}\n\n`;
  await show(before + '<b>$</b> █');
  await shot(wait);
}
await type('git diff main --shortstat', safe(stat), 1.4);
const [head, total, , ...rest] = said.split('\n');
await type('git diff main | python -m skimmap', `<h1>${safe(head)}</h1>${safe(total)}\n\n${safe(rest.slice(0, 8).join('\n')).replace(/^!/gm, '<b>!</b>')}\n   ...`, 3.2);

// The page: the same keys and clicks a reader would use.
await open(pathToFileURL(page).href);
await shot(2.4);
async function glide(action, wait) {
  const from = await js('scrollY');
  await js(action);
  await new Promise(done => setTimeout(done, 200));
  const to = await js('scrollY');
  for (let n = 1; n < 6; n++) {
    await js(`scrollTo(0, ${from + (to - from) * (1 - (1 - n / 6) ** 3)})`);
    await shot(0.04);
  }
  await js(`scrollTo(0, ${to})`);
  await shot(wait);
}
const press = key => `dispatchEvent(new KeyboardEvent('keydown', { key: '${key}' })); document.activeElement.blur()`;
await glide(press('j'), 2.4);
await glide(press('j'), 2.2);
await glide(press('j'), 2.0);
await glide(`location.hash = 'glance'`, 3.0);
await glide(`document.querySelector('#glance details').open = true; document.querySelector('#glance details').scrollIntoView()`, 3.0);
list.push(list.at(-1).split('\n')[0]);
writeFileSync(join(work, 'list.txt'), list.join('\n'));
socket.close();
browser.kill();
execFileSync('ffmpeg', ['-y', '-v', 'error', '-f', 'concat', '-i', 'list.txt', '-vf',
  'fps=25,split[a][b];[a]palettegen=max_colors=96:stats_mode=diff[p];[b][p]paletteuse=dither=none:diff_mode=rectangle', '-loop', '0', join(root, 'docs', 'demo.gif')], { cwd: work });
console.log(`docs/demo.gif, ${(readFileSync(join(root, 'docs', 'demo.gif')).length / 1024).toFixed(0)} KB, ${list.length} frames`);
