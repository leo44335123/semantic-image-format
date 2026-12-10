// QA-T23: real Edge (headless) + CDP end-to-end test of the 4th demo button (mechanical).
// Owns its own Edge instance on a private port/profile. Tests the actual viewer file.
const fs = require('fs');
const os = require('os');
const path = require('path');
const { spawn, execFileSync } = require('child_process');

const ROOT = path.resolve(__dirname, '..', '..');
const QA = __dirname;
const SHOTS = path.join(QA, 'shots');
const EDGE = 'C:/Program Files (x86)/Microsoft/Edge/Application/msedge.exe';
const PORT = 9355;
const sleep = (ms) => new Promise((r) => setTimeout(r, ms));

async function waitFor(cond, timeoutMs, label) {
  const start = Date.now();
  while (Date.now() - start < timeoutMs) {
    try { const v = await cond(); if (v) return v; } catch (_) {}
    await sleep(250);
  }
  throw new Error('timeout waiting for ' + label);
}

async function main() {
  fs.mkdirSync(SHOTS, { recursive: true });
  const profile = fs.mkdtempSync(path.join(os.tmpdir(), 'sif-mech-qa-'));
  const fileUrl = 'file:///' + path.join(ROOT, 'viewer', 'sif_viewer_mech.html').replace(/\\/g, '/');
  const edge = spawn(EDGE, [
    '--headless=new',
    '--remote-debugging-port=' + PORT,
    '--user-data-dir=' + profile,
    '--no-first-run', '--no-default-browser-check', '--disable-gpu',
    '--window-size=1440,1200', fileUrl,
  ], { stdio: 'ignore', windowsHide: true });
  let edgeClosed = false;
  edge.on('close', () => { edgeClosed = true; });
  const cleanup = async () => {
    if (!edgeClosed) {
      try { execFileSync('taskkill', ['/PID', String(edge.pid), '/T', '/F'], { stdio: 'ignore' }); } catch (_) {}
      try { edge.kill(); } catch (_) {}
      await Promise.race([new Promise((r) => edge.once('close', r)), sleep(1500)]);
    }
    try { fs.rmSync(profile, { recursive: true, force: true, maxRetries: 3 }); } catch (_) {}
  };

  let ws;
  try {
    const target = await waitFor(async () => {
      const r = await fetch(`http://127.0.0.1:${PORT}/json/list`);
      const list = await r.json();
      return list.find((t) => t.type === 'page' && t.url.includes('sif_viewer_mech.html'));
    }, 30000, 'CDP page target');
    console.log('CDP_TARGET', JSON.stringify({ url: target.url, title: target.title }));

    ws = new WebSocket(target.webSocketDebuggerUrl);
    await new Promise((res, rej) => { ws.onopen = res; ws.onerror = rej; });
    let seq = 0;
    const pending = new Map();
    const errors = [];
    ws.onmessage = (ev) => {
      const msg = JSON.parse(ev.data);
      if (msg.method === 'Runtime.exceptionThrown') errors.push({ kind: 'exceptionThrown', text: msg.params.exceptionDetails.text });
      if (msg.method === 'Runtime.consoleAPICalled' && msg.params.type === 'error') errors.push({ kind: 'console.error', text: msg.params.args.map((a) => a.value || a.description).join(' ') });
      if (msg.method === 'Log.entryAdded' && msg.params.entry.level === 'error') errors.push({ kind: 'log.error', text: msg.params.entry.text });
      if (msg.id && pending.has(msg.id)) {
        const { resolve, reject } = pending.get(msg.id);
        pending.delete(msg.id);
        msg.error ? reject(new Error(JSON.stringify(msg.error))) : resolve(msg.result);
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
      const r = await send('Page.captureScreenshot', { format: 'png', captureBeyondViewport: true });
      const out = path.join(SHOTS, name);
      fs.writeFileSync(out, Buffer.from(r.data, 'base64'));
      const size = fs.statSync(out).size;
      console.log('SHOT', out.replace(/\\/g, '/'), size, 'bytes');
      return { path: path.relative(ROOT, out).replace(/\\/g, '/'), bytes: size };
    };

    await send('Page.enable');
    await send('Runtime.enable');
    await send('Log.enable');
    await send('Emulation.setDeviceMetricsOverride', { width: 1440, height: 1400, deviceScaleFactor: 1, mobile: false });
    await waitFor(async () => await evaluate("document.readyState === 'complete' && !!document.getElementById('demoMechBtn')"), 15000, 'viewer DOM ready');

    const initial = JSON.parse(await evaluate(`JSON.stringify({
      title: document.title,
      status: document.getElementById('status').textContent,
      resultsDisplay: document.getElementById('results').style.display,
      demoBtn: !!document.getElementById('demoBtn'),
      demoAiBtn: !!document.getElementById('demoAiBtn'),
      demoHdBtn: !!document.getElementById('demoHdBtn'),
      demoMechBtn: !!document.getElementById('demoMechBtn'),
      b64Panel: !!document.getElementById('b64Panel'),
      bboxCount: document.querySelectorAll('#bboxLayer .bbox').length
    })`));
    console.log('INITIAL', JSON.stringify(initial));
    const shot0 = await shot('01_initial.png');

    // Real mouse click via CDP Input domain on the 4th demo button.
    const rect = JSON.parse(await evaluate(`JSON.stringify((function(){
      var r=document.getElementById('demoMechBtn').getBoundingClientRect();
      return {x:r.left+r.width/2, y:r.top+r.height/2, w:r.width, h:r.height};
    })())`));
    console.log('CLICK_RECT', JSON.stringify(rect));
    for (const type of ['mousePressed', 'mouseReleased']) {
      await send('Input.dispatchMouseEvent', { type, x: rect.x, y: rect.y, button: 'left', buttons: type === 'mousePressed' ? 1 : 0, clickCount: 1 });
    }

    await waitFor(async () => await evaluate(`(function(){
      var i=document.querySelector('#results img');
      return !!(i && i.complete && i.naturalWidth === 512 && i.naturalHeight === 512);
    })()`), 15000, '512x512 image rendered');
    await sleep(300);
    const loaded = JSON.parse(await evaluate(`JSON.stringify({
      status: document.getElementById('status').textContent,
      resultsDisplay: document.getElementById('results').style.display,
      image: (function(){var i=document.querySelector('#results img');return i?{
        complete:i.complete, naturalWidth:i.naturalWidth, naturalHeight:i.naturalHeight
      }:null})(),
      bboxCount: document.querySelectorAll('#bboxLayer .bbox').length,
      bboxTitles: Array.prototype.map.call(document.querySelectorAll('#bboxLayer .bbox'), function(d){return d.title;}),
      firstBbox: (function(){var d=document.querySelector('#bboxLayer .bbox');return d?{
        left:d.style.left, top:d.style.top, width:d.style.width, height:d.style.height, title:d.title
      }:null})(),
      errorBoxDisplay: document.getElementById('errorBox').style.display,
      captionText: (document.getElementById('secCaption')||{}).textContent || document.body.innerText.slice(0,3000),
      bodyHasMech: /机械|sample_mech/.test(document.body.innerText)
    })`));
    console.log('DEMO_MECH_CLICK', JSON.stringify(loaded));

    await send('Emulation.setDeviceMetricsOverride', { width: 1440, height: 2800, deviceScaleFactor: 1, mobile: false });
    await sleep(250);
    const shot1 = await shot('02_demo_mech_clicked.png');

    // Run local intent slice on the loaded mechanical semantic to prove FastRead path works on new theme.
    const fast = JSON.parse(await evaluate(`JSON.stringify((function(){
      if(!currentSemantic) return {ok:false};
      var q='图片里有什么物体？';
      var it=classifyIntent(q);
      var s=sliceSemantic(currentSemantic, it, 0.7);
      var objs = s.fields && s.fields.objects;
      return {ok:true, intent:it, hasObjects: Array.isArray(objs), objCount: objs?objs.length:0};
    })())`));
    console.log('FASTREAD', JSON.stringify(fast));

    const checks = {
      fourth_button_present: initial.demoMechBtn === true,
      three_old_buttons_present: initial.demoBtn === true && initial.demoAiBtn === true && initial.demoHdBtn === true,
      base64_panel_present: initial.b64Panel === true,
      initial_no_image: initial.bboxCount === 0 && initial.resultsDisplay !== 'block',
      image_natural_512: !!loaded.image && loaded.image.naturalWidth === 512 && loaded.image.naturalHeight === 512,
      status_mentions_mech: /机械|mech/.test(loaded.status),
      bbox_count_6: loaded.bboxCount === 6,
      bbox_titles_have_gear: Array.isArray(loaded.bboxTitles) && loaded.bboxTitles.some((t) => /gear/i.test(t)),
      bbox_titles_have_ocr: Array.isArray(loaded.bboxTitles) && loaded.bboxTitles.some((t) => /GEAR|机械/.test(t)),
      no_error_box: loaded.errorBoxDisplay === 'none',
      no_js_errors: errors.length === 0,
      fastread_objects_route: fast.ok === true && fast.intent === 'objects' && fast.objCount === 4,
      screenshots_nonempty: shot0.bytes > 0 && shot1.bytes > 0,
    };
    const evidence = {
      checks, initial, loaded, fast, errors, screenshots: [shot0, shot1],
      viewport: { width: 1440, height: 2800 }, cdp_port: PORT, file_url: fileUrl,
    };
    fs.writeFileSync(path.join(QA, 'logs', 'browser.json'), JSON.stringify(evidence, null, 2));
    console.log('CHECKS', JSON.stringify(checks));
    const ok = Object.values(checks).every(Boolean);
    console.log('BROWSER_EXIT=' + (ok ? '0' : '1'));
    ws.close();
    await cleanup();
    process.exit(ok ? 0 : 1);
  } catch (e) {
    console.error('BROWSER_TEST_FAIL', e);
    if (ws) { try { ws.close(); } catch (_) {} }
    await cleanup();
    process.exit(1);
  }
}

main();
