// Real-browser E2E for the panel-compatible variant: Base64 paste path + demo buttons.
const fs = require('fs');
const path = require('path');
const ROOT = path.resolve(__dirname, '..', '..');
const SHOTS = path.join(__dirname, 'shots');
fs.mkdirSync(SHOTS, { recursive: true });
const sleep = (ms) => new Promise((r) => setTimeout(r, ms));

async function main() {
  const targets = await (await fetch('http://127.0.0.1:9222/json/list')).json();
  let page = targets.find((t) => t.type === 'page' && t.url.includes('sif_viewer_panel.html'));
  if (!page) {
    await (await fetch('http://127.0.0.1:9222/json/new?file:///C:/Users/Administrator/WorkBuddy/2026-12-10-02-54-44/semantic-image-format/viewer/sif_viewer_panel.html', { method: 'PUT' })).json();
    await sleep(900);
    const list = await (await fetch('http://127.0.0.1:9222/json/list')).json();
    page = list.find((t) => t.type === 'page' && t.url.includes('sif_viewer_panel.html'));
  }
  if (!page) throw new Error('panel page not found');

  const ws = new WebSocket(page.webSocketDebuggerUrl);
  await new Promise((res, rej) => { ws.onopen = res; ws.onerror = rej; });
  let seq = 0; const pending = new Map();
  ws.onmessage = (ev) => {
    const m = JSON.parse(ev.data);
    if (m.id && pending.has(m.id)) {
      const { resolve, reject } = pending.get(m.id); pending.delete(m.id);
      m.error ? reject(new Error(JSON.stringify(m.error))) : resolve(m.result);
    }
  };
  const send = (method, params = {}) => new Promise((resolve, reject) => {
    const id = ++seq; pending.set(id, { resolve, reject });
    ws.send(JSON.stringify({ id, method, params }));
  });
  const evaluate = async (expression) => {
    const r = await send('Runtime.evaluate', { expression, returnByValue: true, awaitPromise: true });
    if (r.exceptionDetails) throw new Error('JS exception: ' + JSON.stringify(r.exceptionDetails));
    return r.result.value;
  };
  const shot = async (name) => {
    const r = await send('Page.captureScreenshot', { format: 'png', captureBeyondViewport: false });
    const out = path.join(SHOTS, name);
    fs.writeFileSync(out, Buffer.from(r.data, 'base64'));
    console.log('SHOT', out, fs.statSync(out).size, 'bytes');
  };

  await send('Page.enable'); await send('Runtime.enable'); await send('DOM.enable');
  await send('Emulation.setDeviceMetricsOverride', { width: 1440, height: 1500, deviceScaleFactor: 1, mobile: false });
  await sleep(500);

  const initial = await evaluate(`JSON.stringify({
    title: document.title,
    b64Panel: !!document.getElementById('b64Panel'),
    b64Input: !!document.getElementById('b64Input'),
    b64LoadBtn: !!document.getElementById('b64LoadBtn'),
    b64DemoBtn: !!document.getElementById('b64DemoBtn'),
    status: document.getElementById('status').textContent
  })`);
  console.log('PANEL_INITIAL', initial);
  await shot('06_panel_variant_initial.png');

  // Simulate user pasting a real .sif base64 into the textarea.
  const b64 = fs.readFileSync(path.join(ROOT, 'demo', 'sample_ai.sif')).toString('base64');
  await evaluate(`document.getElementById('b64Input').value = ${JSON.stringify(b64)}`);
  await evaluate(`document.getElementById('b64LoadBtn').click()`);
  await sleep(600);
  const loaded = await evaluate(`JSON.stringify({
    status: document.getElementById('status').textContent,
    resultsDisplay: document.getElementById('results').style.display,
    imgOk: (()=>{var i=document.querySelector('#results img');return i?{complete:i.complete,w:i.naturalWidth,h:i.naturalHeight}:null})(),
    bboxCount: document.getElementById('bboxCount') ? document.getElementById('bboxCount').textContent : null,
    errorVisible: document.getElementById('errorBox').style.display,
    caption: (document.getElementById('capShort')||{}).textContent ? document.getElementById('capShort').textContent.slice(0,40) : null
  })`);
  console.log('BASE64_PASTE', loaded);
  await shot('07_panel_base64_pasted.png');

  // One-click demo fill button
  await evaluate(`document.getElementById('b64DemoBtn').click()`);
  await sleep(500);
  const demo = await evaluate(`JSON.stringify({
    status: document.getElementById('status').textContent,
    resultsDisplay: document.getElementById('results').style.display,
    errorVisible: document.getElementById('errorBox').style.display
  })`);
  console.log('DEMO_FILL', demo);
  await shot('08_panel_demo_fill.png');

  console.log('PANEL_TEST_DONE');
  ws.close();
}
main().catch((e) => { console.error('PANEL_TEST_FAIL', e); process.exit(1); });
