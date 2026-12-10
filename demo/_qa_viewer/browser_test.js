// Real-browser E2E test via Chrome DevTools Protocol (Node 22 built-in WebSocket).
// Drives the already-running Edge on port 9222, tests both load paths, saves screenshots.
const fs = require('fs');
const path = require('path');

const ROOT = path.resolve(__dirname, '..', '..');
const SHOTS = path.join(__dirname, 'shots');
fs.mkdirSync(SHOTS, { recursive: true });

const sleep = (ms) => new Promise((r) => setTimeout(r, ms));

async function main() {
  const targets = await (await fetch('http://127.0.0.1:9222/json/list')).json();
  const page = targets.find((t) => t.type === 'page' && t.url.includes('sif_viewer.html'));
  if (!page) throw new Error('viewer page not found in CDP targets');

  const ws = new WebSocket(page.webSocketDebuggerUrl);
  await new Promise((res, rej) => { ws.onopen = res; ws.onerror = rej; });

  let seq = 0;
  const pending = new Map();
  ws.onmessage = (ev) => {
    const msg = JSON.parse(ev.data);
    if (msg.id && pending.has(msg.id)) {
      const { resolve, reject } = pending.get(msg.id);
      pending.delete(msg.id);
      msg.error ? reject(new Error(JSON.stringify(msg.error))) : resolve(msg.result);
    }
  };
  const send = (method, params = {}) => new Promise((resolve, reject) => {
    const id = ++seq;
    pending.set(id, { resolve, reject });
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

  await send('Page.enable');
  await send('Runtime.enable');
  await send('DOM.enable');
  await send('Emulation.setDeviceMetricsOverride', {
    width: 1440, height: 1600, deviceScaleFactor: 1, mobile: false,
  });
  await sleep(400);

  // 1) initial state
  const initial = await evaluate(`JSON.stringify({
    title: document.title,
    status: document.getElementById('status').textContent,
    resultsDisplay: document.getElementById('results').style.display,
    demoBtn: !!document.getElementById('demoAiBtn'),
    fileInput: !!document.getElementById('fileInput')
  })`);
  console.log('INITIAL', initial);
  await shot('01_initial.png');

  // 2) click built-in demo button (works inside sandboxed preview iframe)
  await evaluate(`document.getElementById('demoAiBtn').click()`);
  await sleep(500);
  const demoState = await evaluate(`JSON.stringify({
    status: document.getElementById('status').textContent,
    resultsDisplay: document.getElementById('results').style.display,
    imgCount: document.querySelectorAll('#results img').length,
    imgOk: (()=>{var i=document.querySelector('#results img');return i?{complete:i.complete,w:i.naturalWidth,h:i.naturalHeight,src:i.src.slice(0,30)}:null})(),
    bboxCount: document.getElementById('bboxCount') ? document.getElementById('bboxCount').textContent : null,
    errorVisible: document.getElementById('errorBox').style.display,
    aiText: (document.getElementById('aiSection')||{}).textContent ? document.getElementById('aiSection').textContent.slice(0,80) : null
  })`);
  console.log('DEMO_BUTTON', demoState);
  await shot('02_demo_button_loaded.png');

  // 3) run a FastRead question
  await evaluate(`runQuestion('写的什么文字')`);
  await sleep(250);
  const fastState = await evaluate(`JSON.stringify({
    question: document.getElementById('fastQuestion').value,
    resultText: document.getElementById('fastResult').textContent.slice(0,160)
  })`);
  console.log('FASTREAD', fastState);
  await shot('03_fastread_ocr.png');

  // 4) simulate USER SELECTING A LOCAL FILE via the file input (CDP setFileInputFiles)
  const { root } = await send('DOM.getDocument');
  const { nodeId } = await send('DOM.querySelector', {
    nodeId: root.nodeId, selector: '#fileInput',
  });
  const localSif = path.join(ROOT, 'demo', 'sample.sif').replace(/\\/g, '/');
  await send('DOM.setFileInputFiles', { nodeId, files: [localSif] });
  await sleep(600); // FileReader is async
  const fileState = await evaluate(`JSON.stringify({
    status: document.getElementById('status').textContent,
    resultsDisplay: document.getElementById('results').style.display,
    imgCount: document.querySelectorAll('#results img').length,
    imgOk: (()=>{var i=document.querySelector('#results img');return i?{complete:i.complete,w:i.naturalWidth,h:i.naturalHeight}:null})(),
    errorVisible: document.getElementById('errorBox').style.display,
    inputFileName: document.getElementById('fileInput').files && document.getElementById('fileInput').files[0] ? document.getElementById('fileInput').files[0].name : null
  })`);
  console.log('FILE_SELECT', fileState);
  await shot('04_file_select_sample.png');

  // 5) full-page tall screenshot of the loaded state for detail
  await send('Emulation.setDeviceMetricsOverride', {
    width: 1440, height: 2600, deviceScaleFactor: 1, mobile: false,
  });
  await sleep(300);
  await shot('05_fullstate.png');

  console.log('BROWSER_TEST_DONE');
  ws.close();
}

main().catch((e) => { console.error('BROWSER_TEST_FAIL', e); process.exit(1); });
