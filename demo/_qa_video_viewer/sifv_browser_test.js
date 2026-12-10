// SIFv 独立验收：静态检查（含 DEMOS.sifv 与磁盘逐字节）+ Edge headless 原生 CDP 真点
// 真点 #demoSifvBtn 与 #b64SifvDemoBtn，验证 SIV magic / 播放 / 时间轴 / 语义面板。
// 无第三方依赖；独占端口与临时 profile；不改动任何既有 QA 脚本或基线文件。
const fs = require('fs');
const os = require('os');
const path = require('path');
const crypto = require('crypto');
const { spawn, execFileSync } = require('child_process');

const ROOT = path.resolve(__dirname, '..', '..');
const QA = __dirname;
const SHOTS = path.join(QA, 'shots');
const LOGS = path.join(QA, 'logs');
const EDGE = 'C:/Program Files (x86)/Microsoft/Edge/Application/msedge.exe';
const PORT = 9362;
const sleep = (ms) => new Promise((r) => setTimeout(r, ms));
const nowIso = () => execFileSync('date', ['-Iseconds'], { encoding: 'utf8' }).trim();
const sha = (buf) => crypto.createHash('sha256').update(buf).digest('hex');

async function waitFor(cond, timeoutMs, label) {
  const start = Date.now();
  while (Date.now() - start < timeoutMs) {
    try { const v = await cond(); if (v) return v; } catch (_) {}
    await sleep(200);
  }
  throw new Error('timeout waiting for ' + label);
}

function staticChecks() {
  const checks = {};
  const ev = {};
  const htmlRaw = fs.readFileSync(path.join(ROOT, 'viewer', 'sif_viewer_video.html'));
  const html = htmlRaw.toString('utf8').replace(/\r\n/g, '\n');
  const markers = [
    'id="demoSifvBtn"', 'id="b64SifvDemoBtn"', '0x89,0x53,0x49,0x56',
    'sifv: "', '895349560D0A1A0A', 'function findAnyMagicFromEnd(data){',
    'function loadSifvDemo(){', 'loadDemo("sifv")',
  ];
  const hits = {};
  markers.forEach((m) => { hits[m] = html.includes(m); });
  ev.markers = hits;
  checks['static_sifv_markers'] = Object.values(hits).every(Boolean);

  const m = html.match(/\n  sifv: "([A-Za-z0-9+/=]+)",\n/);
  const disk = fs.readFileSync(path.join(ROOT, 'demo', 'sample_video.sifv'));
  ev.disk = { bytes: disk.length, sha256: sha(disk) };
  ev.embedded = { b64_len: m ? m[1].length : 0, sha256: m ? sha(Buffer.from(m[1], 'base64')) : '' };
  checks['static_demos_sifv_byte_identical'] = !!m && Buffer.from(m[1], 'base64').equals(disk);

  const oldVideo = html.match(/\n  video: "([A-Za-z0-9+/=]+)",\n/);
  const diskSif = fs.readFileSync(path.join(ROOT, 'demo', 'sample_video.sif'));
  checks['static_legacy_video_base64_intact'] = !!oldVideo && Buffer.from(oldVideo[1], 'base64').equals(diskSif);

  const otherViewers = {
    'viewer/sif_viewer.html': 'cecb16a116fe49cc33ed3803fbe93a99893194d7daed785f491cec807bbfecf3',
    'viewer/sif_viewer_hd.html': '6051ebe3f30203673255033995ab70b7bbfe46079757387770947c201fa655b0',
    'viewer/sif_viewer_mech.html': '1d658919bfe7fc01a64fde52215e9c984720a84ef4c9a98e359414d2b713338b',
    'viewer/sif_viewer_panel.html': 'db860526b52c49f7425b8330e29ef5540283c80df226d59241986ac78ba12b0e',
  };
  ev.other_viewers = {};
  checks['static_other_four_viewers_unchanged'] = Object.entries(otherViewers).every(([rel, want]) => {
    const got = sha(fs.readFileSync(path.join(ROOT, rel)));
    ev.other_viewers[rel] = got;
    return got === want;
  });

  const scripts = html.match(/<script>([\s\S]*?)<\/script>/g) || [];
  const jsPath = path.join(QA, 'sifv_extracted.js');
  fs.writeFileSync(jsPath, scripts[0].replace(/^<script>|<\/script>$/g, ''), 'utf8');
  const nodeCheck = spawnSyncSafe('node', ['--check', jsPath]);
  ev.node_check = { scripts: scripts.length, exit: nodeCheck.status };
  checks['static_node_syntax'] = scripts.length === 1 && nodeCheck.status === 0;

  const netMarkers = ['fetch(', 'XMLHttpRequest', 'https://', 'http://', '<script src', 'WebSocket', 'sendBeacon'];
  const netHits = netMarkers.filter((x) => html.includes(x));
  ev.network_hits = netHits;
  checks['static_no_network'] = netHits.length === 0;
  ev.html = { bytes: htmlRaw.length, sha256: sha(htmlRaw), mtime: fs.statSync(path.join(ROOT, 'viewer', 'sif_viewer_video.html')).mtime.toISOString() };
  return { checks, ev };
}

function spawnSyncSafe(cmd, args) {
  return require('child_process').spawnSync(cmd, args, { encoding: 'utf8' });
}

async function main() {
  fs.mkdirSync(SHOTS, { recursive: true });
  fs.mkdirSync(LOGS, { recursive: true });
  const st = staticChecks();
  console.log('STATIC_CHECKS', JSON.stringify(st.checks));

  const profile = fs.mkdtempSync(path.join(os.tmpdir(), 'sif-sifv-qa-'));
  const fileUrl = 'file:///' + path.join(ROOT, 'viewer', 'sif_viewer_video.html').replace(/\\/g, '/');
  const edge = spawn(EDGE, [
    '--headless=new', '--remote-debugging-port=' + PORT, '--user-data-dir=' + profile,
    '--no-first-run', '--no-default-browser-check', '--disable-gpu',
    '--autoplay-policy=no-user-gesture-required', '--window-size=1440,1400', fileUrl,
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
    console.log('CDP_TARGET', target.url);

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
    const shot = async (name) => {
      const r = await send('Page.captureScreenshot', { format: 'png', captureBeyondViewport: true });
      const out = path.join(SHOTS, name);
      fs.writeFileSync(out, Buffer.from(r.data, 'base64'));
      return { path: path.relative(ROOT, out).replace(/\\/g, '/'), bytes: fs.statSync(out).size };
    };

    await send('Page.enable'); await send('Runtime.enable'); await send('Log.enable');
    await send('Emulation.setDeviceMetricsOverride', { width: 1440, height: 1500, deviceScaleFactor: 1, mobile: false });
    await waitFor(async () => await evaluate("document.readyState === 'complete' && !!document.getElementById('demoSifvBtn')"), 15000, 'DOM ready');
    const initial = JSON.parse(await evaluate(`JSON.stringify({
      sifvBtn: !!document.getElementById('demoSifvBtn'),
      sifvBtnText: document.getElementById('demoSifvBtn').textContent,
      b64SifvBtn: !!document.getElementById('b64SifvDemoBtn'),
      legacyVideoBtn: !!document.getElementById('demoVideoBtn'),
      oldFour: ['demoBtn','demoAiBtn','demoHdBtn','demoMechBtn'].every(function(id){return !!document.getElementById(id);}),
      videoPanelDisplay: document.getElementById('videoPanel').style.display,
      sceneCount: document.querySelectorAll('#videoScenes button').length
    })`));
    console.log('INITIAL', JSON.stringify(initial));

    // 真点第六个按钮：SIFv
    await click('demoSifvBtn');
    await waitFor(async () => await evaluate(`(function(){
      var v=document.getElementById('sifVideo');
      return !!(v && v.readyState >= 2 && v.videoWidth === 1280 && v.videoHeight === 720 && isFinite(v.duration) && v.duration > 0);
    })()`), 20000, 'sifv video metadata');
    await sleep(250);
    const clicked = JSON.parse(await evaluate(`JSON.stringify({
      status: document.getElementById('status').textContent,
      videoPanelDisplay: document.getElementById('videoPanel').style.display,
      imgWrapDisplay: document.getElementById('imgWrap').style.display,
      video: (function(){var v=document.getElementById('sifVideo');return {tag:v.tagName,srcScheme:v.src.split(':')[0],readyState:v.readyState,videoWidth:v.videoWidth,videoHeight:v.videoHeight,duration:v.duration,muted:v.muted};})(),
      meta: document.getElementById('videoMeta').textContent,
      sceneCount: document.querySelectorAll('#videoScenes button').length,
      sceneStarts: Array.prototype.map.call(document.querySelectorAll('#videoScenes button'), function(b){return b.getAttribute('data-start');}),
      semanticText: document.getElementById('secVideoSemantics').textContent.slice(0, 500),
      rawJsonHasVideoExt: /x_video_semantics/.test(document.getElementById('rawJson').textContent),
      errorBoxDisplay: document.getElementById('errorBox').style.display
    })`));
    console.log('SIFV_CLICKED', JSON.stringify(clicked));

    // 真点第 3 个场景，验证时间轴跳转
    const rect3 = JSON.parse(await evaluate(`JSON.stringify((function(){
      var b=document.querySelectorAll('#videoScenes button')[2].getBoundingClientRect();
      return {x:b.left+b.width/2, y:b.top+b.height/2};
    })())`));
    for (const type of ['mousePressed', 'mouseReleased']) {
      await send('Input.dispatchMouseEvent', { type, x: rect3.x, y: rect3.y, button: 'left', buttons: type === 'mousePressed' ? 1 : 0, clickCount: 1 });
    }
    await waitFor(async () => await evaluate("document.getElementById('sifVideo').currentTime >= 10.45"), 4000, 'scene3 seek');
    const seek = JSON.parse(await evaluate("JSON.stringify({t:document.getElementById('sifVideo').currentTime})"));

    // 真点 Base64 面板的 SIFv 按钮
    await click('b64SifvDemoBtn');
    await waitFor(async () => await evaluate("(function(){var v=document.getElementById('sifVideo');return v.readyState>=2 && v.videoWidth===1280;})()"), 15000, 'b64 sifv loaded');
    await sleep(200);
    const b64 = JSON.parse(await evaluate(`JSON.stringify({
      status: document.getElementById('status').textContent,
      textareaFilled: document.getElementById('b64Input').value.length > 500000,
      videoPanelDisplay: document.getElementById('videoPanel').style.display,
      sceneCount: document.querySelectorAll('#videoScenes button').length,
      errorBoxDisplay: document.getElementById('errorBox').style.display
    })`));
    console.log('B64_SIFV_CLICKED', JSON.stringify(b64));

    await evaluate("(function(){var v=document.getElementById('sifVideo'); v.pause(); v.currentTime=12; return true;})()");
    await waitFor(async () => await evaluate("Math.abs(document.getElementById('sifVideo').currentTime-12)<0.3"), 8000, 'seek 12');
    await sleep(350);
    const shot1 = await shot('03_sifv_clicked.png');

    const checks = Object.assign({}, st.checks, {
      cdp_sifv_button_present: initial.sifvBtn === true && /sifv/i.test(initial.sifvBtnText),
      cdp_b64_sifv_button_present: initial.b64SifvBtn === true,
      cdp_legacy_video_button_intact: initial.legacyVideoBtn === true && initial.oldFour === true,
      cdp_initial_video_panel_hidden: initial.videoPanelDisplay === 'none' && initial.sceneCount === 0,
      cdp_status_shows_siv_magic: /895349560D0A1A0A\/SIV/.test(clicked.status) && /解析成功/.test(clicked.status) && /CRC32 OK/.test(clicked.status),
      cdp_video_blob_playable: clicked.video.tag === 'VIDEO' && clicked.video.srcScheme === 'blob' && clicked.video.readyState >= 2 && /video\/mp4/.test(clicked.meta),
      cdp_video_dimensions_1280x720: clicked.video.videoWidth === 1280 && clicked.video.videoHeight === 720,
      cdp_video_duration_28_5: Math.abs(clicked.video.duration - 28.5) < 0.6,
      cdp_timeline_5_scenes: clicked.sceneCount === 5 && clicked.sceneStarts[2] === '10.5',
      cdp_scene3_seek: seek.t >= 10.45 && seek.t < 11.5,
      cdp_semantic_panel_video_ext: /x_video_semantics|probe_tool|duration_s/.test(clicked.semanticText) && clicked.rawJsonHasVideoExt === true,
      cdp_no_error_box: clicked.errorBoxDisplay === 'none' && b64.errorBoxDisplay === 'none',
      cdp_b64_sifv_button_works: b64.textareaFilled === true && b64.videoPanelDisplay === 'block' && b64.sceneCount === 5 && /895349560D0A1A0A\/SIV/.test(b64.status),
      cdp_no_js_errors: errors.length === 0,
      cdp_screenshot_nonempty: shot1.bytes > 0,
    });
    const evidence = {
      timestamp: nowIso(), checks, static: st.ev, initial, clicked, seek, b64, errors,
      screenshot: shot1, cdp_port: PORT, file_url: fileUrl,
    };
    fs.writeFileSync(path.join(LOGS, 'sifv_browser.json'), JSON.stringify(evidence, null, 2));
    const total = Object.keys(checks).length;
    const passed = Object.values(checks).filter(Boolean).length;
    console.log('CHECKS_TOTAL=' + total);
    console.log('CHECKS_PASSED=' + passed);
    console.log('CHECKS', JSON.stringify(checks));
    const ok = total === passed;
    console.log('SIFV_BROWSER_EXIT=' + (ok ? '0' : '1'));
    ws.close(); await cleanup();
    process.exit(ok ? 0 : 1);
  } catch (e) {
    console.error('SIFV_BROWSER_FAIL', e);
    try { fs.writeFileSync(path.join(LOGS, 'sifv_browser.json'), JSON.stringify({ timestamp: nowIso(), fatal: String(e && e.stack || e), static: st.ev }, null, 2)); } catch (_) {}
    if (ws) { try { ws.close(); } catch (_) {} }
    await cleanup();
    process.exit(1);
  }
}

main();
