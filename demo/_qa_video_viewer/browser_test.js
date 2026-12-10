// QA: 真实 Edge(headless) + 原生 CDP，真点第五个视频按钮，验证视频 SIF 端到端播放/时间轴/语义面板。
// 无第三方依赖；独占 Edge 端口与临时 profile；不改动任何既有文件。
const fs = require('fs');
const os = require('os');
const path = require('path');
const { spawn, execFileSync } = require('child_process');

const ROOT = path.resolve(__dirname, '..', '..');
const QA = __dirname;
const SHOTS = path.join(QA, 'shots');
const LOGS = path.join(QA, 'logs');
const EDGE = 'C:/Program Files (x86)/Microsoft/Edge/Application/msedge.exe';
const PORT = 9361;
const sleep = (ms) => new Promise((r) => setTimeout(r, ms));
const nowIso = () => execFileSync('date', ['-Iseconds'], { encoding: 'utf8' }).trim();

async function waitFor(cond, timeoutMs, label) {
  const start = Date.now();
  while (Date.now() - start < timeoutMs) {
    try { const v = await cond(); if (v) return v; } catch (_) {}
    await sleep(200);
  }
  throw new Error('timeout waiting for ' + label);
}

async function main() {
  fs.mkdirSync(SHOTS, { recursive: true });
  fs.mkdirSync(LOGS, { recursive: true });
  const profile = fs.mkdtempSync(path.join(os.tmpdir(), 'sif-video-qa-'));
  const fileUrl = 'file:///' + path.join(ROOT, 'viewer', 'sif_viewer_video.html').replace(/\\/g, '/');
  const edge = spawn(EDGE, [
    '--headless=new',
    '--remote-debugging-port=' + PORT,
    '--user-data-dir=' + profile,
    '--no-first-run', '--no-default-browser-check', '--disable-gpu',
    '--autoplay-policy=no-user-gesture-required',
    '--window-size=1440,1300', fileUrl,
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
      return list.find((t) => t.type === 'page' && t.url.includes('sif_viewer_video.html'));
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
    const click = async (id) => {
      const rect = JSON.parse(await evaluate(`JSON.stringify((function(){
        var r=document.getElementById('${id}').getBoundingClientRect();
        return {x:r.left+r.width/2, y:r.top+r.height/2, w:r.width, h:r.height};
      })())`));
      console.log('CLICK_RECT', id, JSON.stringify(rect));
      for (const type of ['mousePressed', 'mouseReleased']) {
        await send('Input.dispatchMouseEvent', { type, x: rect.x, y: rect.y, button: 'left', buttons: type === 'mousePressed' ? 1 : 0, clickCount: 1 });
      }
      return rect;
    };

    await send('Page.enable');
    await send('Runtime.enable');
    await send('Log.enable');
    await send('Emulation.setDeviceMetricsOverride', { width: 1440, height: 1400, deviceScaleFactor: 1, mobile: false });
    await waitFor(async () => await evaluate("document.readyState === 'complete' && !!document.getElementById('demoVideoBtn')"), 15000, 'viewer DOM ready');

    const initial = JSON.parse(await evaluate(`JSON.stringify({
      title: document.title,
      status: document.getElementById('status').textContent,
      resultsDisplay: document.getElementById('results').style.display,
      demoBtn: !!document.getElementById('demoBtn'),
      demoAiBtn: !!document.getElementById('demoAiBtn'),
      demoHdBtn: !!document.getElementById('demoHdBtn'),
      demoMechBtn: !!document.getElementById('demoMechBtn'),
      demoVideoBtn: !!document.getElementById('demoVideoBtn'),
      videoButtonText: document.getElementById('demoVideoBtn').textContent,
      b64Panel: !!document.getElementById('b64Panel'),
      bboxToggle: !!document.getElementById('bboxToggle'),
      bboxLayer: !!document.getElementById('bboxLayer'),
      videoElement: !!document.getElementById('sifVideo'),
      videoPanelDisplay: document.getElementById('videoPanel').style.display,
      sceneCount: document.querySelectorAll('#videoScenes button').length
    })`));
    console.log('INITIAL', JSON.stringify(initial));
    const shot0 = await shot('01_initial.png');

    // 真点第五个按钮。
    await click('demoVideoBtn');
    await waitFor(async () => await evaluate(`(function(){
      var v=document.getElementById('sifVideo');
      return !!(v && v.readyState >= 2 && v.videoWidth === 1280 && v.videoHeight === 720 && isFinite(v.duration) && v.duration > 0);
    })()`), 20000, 'video metadata loaded');
    await sleep(250);
    const clicked = JSON.parse(await evaluate(`JSON.stringify({
      status: document.getElementById('status').textContent,
      resultsDisplay: document.getElementById('results').style.display,
      videoPanelDisplay: document.getElementById('videoPanel').style.display,
      imgWrapDisplay: document.getElementById('imgWrap').style.display,
      video: (function(){var v=document.getElementById('sifVideo');return {
        tag: v.tagName, srcScheme: v.src.split(':')[0], readyState: v.readyState,
        videoWidth: v.videoWidth, videoHeight: v.videoHeight,
        duration: v.duration, currentTime: v.currentTime, muted: v.muted
      };})(),
      meta: document.getElementById('videoMeta').textContent,
      sceneCount: document.querySelectorAll('#videoScenes button').length,
      sceneLabels: Array.prototype.map.call(document.querySelectorAll('#videoScenes button'), function(b){return b.textContent;}),
      sceneStarts: Array.prototype.map.call(document.querySelectorAll('#videoScenes button'), function(b){return b.getAttribute('data-start');}),
      semanticText: document.getElementById('secVideoSemantics').textContent.slice(0, 900),
      rawJsonHasVideoExt: /x_video_semantics/.test(document.getElementById('rawJson').textContent),
      errorBoxDisplay: document.getElementById('errorBox').style.display
    })`));
    console.log('VIDEO_CLICKED', JSON.stringify(clicked));

    // 真点第 3 个场景（convert，start_s=10.5）。
    const rect3 = JSON.parse(await evaluate(`JSON.stringify((function(){
      var b=document.querySelectorAll('#videoScenes button')[2].getBoundingClientRect();
      return {x:b.left+b.width/2, y:b.top+b.height/2};
    })())`));
    console.log('SCENE3_RECT', JSON.stringify(rect3));
    for (const type of ['mousePressed', 'mouseReleased']) {
      await send('Input.dispatchMouseEvent', { type, x: rect3.x, y: rect3.y, button: 'left', buttons: type === 'mousePressed' ? 1 : 0, clickCount: 1 });
    }
    await waitFor(async () => await evaluate("document.getElementById('sifVideo').currentTime >= 10.45"), 4000, 'scene3 seek');
    const sceneClick = JSON.parse(await evaluate(`JSON.stringify({
      currentTime: document.getElementById('sifVideo').currentTime,
      sceneCount: document.querySelectorAll('#videoScenes button').length,
      thirdStart: document.querySelectorAll('#videoScenes button')[2].getAttribute('data-start')
    })`));
    console.log('SCENE3_CLICK', JSON.stringify(sceneClick));

    // 为截图稳定，暂停并 seek 到 12s 附近，确保画面有内容。
    await evaluate(`(function(){var v=document.getElementById('sifVideo'); v.pause(); v.currentTime=12; return true;})()`);
    await waitFor(async () => await evaluate("(function(){var v=document.getElementById('sifVideo');return Math.abs(v.currentTime-12)<0.3 && v.readyState>=2;})()"), 8000, 'seek 12s for screenshot');
    await sleep(450);
    await send('Emulation.setDeviceMetricsOverride', { width: 1440, height: 1900, deviceScaleFactor: 1, mobile: false });
    await sleep(250);
    const shot1 = await shot('02_video_clicked.png');

    const checks = {
      fifth_button_present: initial.demoVideoBtn === true && /视频/.test(initial.videoButtonText),
      four_old_buttons_present: initial.demoBtn && initial.demoAiBtn && initial.demoHdBtn && initial.demoMechBtn,
      base64_panel_and_bbox_preserved: initial.b64Panel === true && initial.bboxToggle === true && initial.bboxLayer === true,
      initial_video_panel_hidden: initial.videoPanelDisplay === 'none' && initial.sceneCount === 0,
      video_element_present: clicked.video.tag === 'VIDEO',
      video_blob_src: clicked.video.srcScheme === 'blob' && /video\/mp4/.test(clicked.meta),
      video_readyState_ge_2: clicked.video.readyState >= 2,
      video_dimensions_1280x720: clicked.video.videoWidth === 1280 && clicked.video.videoHeight === 720,
      video_duration_about_28_5: Math.abs(clicked.video.duration - 28.5) < 0.6,
      timeline_5_scenes: clicked.sceneCount === 5 && clicked.sceneStarts.length === 5,
      scene3_starts_10_5: clicked.sceneStarts[2] === '10.5',
      scene3_click_seeks_to_10_5: sceneClick.currentTime >= 10.45 && sceneClick.currentTime < 11.5,
      status_parse_ok: /解析成功/.test(clicked.status) && /CRC32 OK/.test(clicked.status),
      semantic_panel_has_video_ext: /x_video_semantics|probe_tool|duration_s/.test(clicked.semanticText) && clicked.rawJsonHasVideoExt === true,
      no_error_box: clicked.errorBoxDisplay === 'none',
      no_js_errors: errors.length === 0,
      screenshots_nonempty: shot0.bytes > 0 && shot1.bytes > 0,
    };
    const evidence = {
      timestamp: nowIso(), checks, initial, clicked, sceneClick, errors,
      screenshots: [shot0, shot1], viewport: { width: 1440, height: 1900 },
      cdp_port: PORT, file_url: fileUrl,
    };
    fs.writeFileSync(path.join(LOGS, 'browser.json'), JSON.stringify(evidence, null, 2));
    console.log('CHECKS_TOTAL=' + Object.keys(checks).length);
    console.log('CHECKS_PASSED=' + Object.values(checks).filter(Boolean).length);
    console.log('CHECKS', JSON.stringify(checks));
    const ok = Object.values(checks).every(Boolean);
    console.log('BROWSER_EXIT=' + (ok ? '0' : '1'));
    ws.close();
    await cleanup();
    process.exit(ok ? 0 : 1);
  } catch (e) {
    console.error('BROWSER_TEST_FAIL', e);
    try {
      fs.mkdirSync(LOGS, { recursive: true });
      fs.writeFileSync(path.join(LOGS, 'browser.json'), JSON.stringify({ timestamp: nowIso(), fatal: String(e && e.stack || e), errors }, null, 2));
    } catch (_) {}
    if (ws) { try { ws.close(); } catch (_) {} }
    await cleanup();
    process.exit(1);
  }
}

main();
