/*
 * 真实浏览器端到端测试：Edge headless + 零依赖 CDP（Node 内置 net/http + 手写 WS 帧）。
 * 加载 viewer/sif_viewer.html（file://），执行图操作链路，验证 canvas 像素变换 + 下载字节。
 * 前置：Edge 已启动 --remote-debugging-port=9333。
 * 用法：node tools/cdp_ops_test.js
 */
"use strict";
const http = require("http");
const net = require("net");
const crypto = require("crypto");
const path = require("path");

function httpJson(url){
  return new Promise((resolve, reject) => {
    http.get(url, res => {
      let d = ""; res.on("data", c => d += c); res.on("end", () => { try { resolve(JSON.parse(d)); } catch (e) { reject(e); } });
    }).on("error", reject);
  });
}

// ---- 最小 WebSocket 客户端（客户端帧需掩码）----
class WS {
  constructor(url){ this.url = url; this.buf = Buffer.alloc(0); this.handlers = []; this.id = 0; this.pending = new Map(); }
  connect(){
    return new Promise((resolve, reject) => {
      const u = new URL(this.url);
      const key = crypto.randomBytes(16).toString("base64");
      this.sock = net.connect(Number(u.port), u.hostname, () => {
        const req = `GET ${u.pathname}${u.search} HTTP/1.1\r\nHost: ${u.host}\r\nUpgrade: websocket\r\nConnection: Upgrade\r\nSec-WebSocket-Key: ${key}\r\nSec-WebSocket-Version: 13\r\n\r\n`;
        this.sock.write(req);
      });
      let handshaken = false;
      this.sock.on("data", chunk => {
        this.buf = Buffer.concat([this.buf, chunk]);
        if (!handshaken){
          const idx = this.buf.indexOf("\r\n\r\n");
          if (idx < 0) return;
          const head = this.buf.subarray(0, idx).toString();
          if (!head.includes("101")) return reject(new Error("WS 握手失败: " + head.slice(0, 120)));
          this.buf = this.buf.subarray(idx + 4); handshaken = true; resolve();
        }
        this.parse();
      });
      this.sock.on("error", reject);
    });
  }
  parse(){
    while (this.buf.length >= 2){
      const b0 = this.buf[0], b1 = this.buf[1];
      let len = b1 & 0x7F, off = 2;
      if (len === 126){ if (this.buf.length < 4) return; len = this.buf.readUInt16BE(2); off = 4; }
      else if (len === 127){ if (this.buf.length < 10) return; len = Number(this.buf.readBigUInt64BE(2)); off = 10; }
      if (this.buf.length < off + len) return;
      const payload = this.buf.subarray(off, off + len); this.buf = this.buf.subarray(off + len);
      if ((b0 & 0x0F) === 1){
        try {
          const msg = JSON.parse(payload.toString());
          if (msg.id && this.pending.has(msg.id)){ this.pending.get(msg.id)(msg); this.pending.delete(msg.id); }
        } catch (e) {}
      }
    }
  }
  send(method, params){
    const id = ++this.id;
    const data = Buffer.from(JSON.stringify({ id, method, params: params || {} }));
    const mask = crypto.randomBytes(4);
    const masked = Buffer.alloc(data.length);
    for (let i = 0; i < data.length; i++) masked[i] = data[i] ^ mask[i % 4];
    let header;
    if (data.length < 126){ header = Buffer.alloc(6); header[0] = 0x81; header[1] = 0x80 | data.length; mask.copy(header, 2); }
    else if (data.length < 65536){ header = Buffer.alloc(8); header[0] = 0x81; header[1] = 0x80 | 126; header.writeUInt16BE(data.length, 2); mask.copy(header, 4); }
    else { throw new Error("帧过大"); }
    this.sock.write(Buffer.concat([header, masked]));
    return new Promise(resolve => this.pending.set(id, resolve));
  }
  close(){ this.sock.end(); }
}

async function main(){
  const tabs = await httpJson("http://127.0.0.1:9333/json/list");
  let page = tabs.find(t => t.type === "page");
  if (!page) page = await httpJson("http://127.0.0.1:9333/json/new?about:blank");
  const ws = new WS(page.webSocketDebuggerUrl);
  await ws.connect();
  const results = [];
  let seq = 0;
  async function evaluate(expr){
    const r = await ws.send("Runtime.evaluate", { expression: expr, awaitPromise: true, returnByValue: true });
    if (r.result && r.result.exceptionDetails) throw new Error(JSON.stringify(r.result.exceptionDetails));
    return r.result && r.result.result && r.result.result.value;
  }
  function check(name, ok, detail){ results.push({ name, pass: !!ok, detail }); console.log((ok ? "PASS " : "FAIL ") + name + (detail !== undefined ? " :: " + detail : "")); }

  const htmlPath = path.resolve(__dirname, "../viewer/sif_viewer.html").replace(/\\/g, "/");
  await ws.send("Page.enable");
  await ws.send("Page.navigate", { url: "file:///" + htmlPath });
  await new Promise(r => setTimeout(r, 1200));

  // 加载内置 sample.sif（走真实 DOM 点击）
  const loaded = await evaluate(`(function(){ document.getElementById('demoBtn').click();
    return { status: document.getElementById('status').textContent,
             results: document.getElementById('results').style.display,
             imgMeta: document.getElementById('imgMeta').textContent }; })()`);
  check("页面加载 + demo.sif 解析", loaded && loaded.results === "block", JSON.stringify(loaded));

  // 校验 SHA-256 在真实浏览器可用
  const sha = await evaluate(`sha256Hex(new TextEncoder().encode('abc'))`);
  check("浏览器内 sha256('abc')", sha === "ba7816bf8f01cfea414140de5dae2223b00361a396177a9cb410ff61f20015ad", sha);

  // 执行 rescale 64->128（真实 canvas 像素变换 + encode + 回读）
  const rescale = await evaluate(`(function(){
    document.querySelector('[data-op="rescale"]').click();
    document.querySelector('[data-f="width"]').value='128';
    document.querySelector('[data-f="height"]').value='128';
    document.getElementById('opNote').value='CDP 实测 rescale';
    return runImageOp();
  })()`);
  await new Promise(r => setTimeout(r, 500));
  const afterRescale = await evaluate(`(function(){
    var s=window.currentSemantic; var o=document.getElementById('opOutput');
    return { wh:[s.image_ref.width,s.image_ref.height], sha:s.image_ref.sha256,
      ops:(s.extensions.x_image_ops||[]).length, op0:(s.extensions.x_image_ops||[])[0],
      output:o.textContent, dlDisabled:document.getElementById('opDownloadBtn').disabled,
      total:window.opResultBytes?window.opResultBytes.length:0 };
  })()`);
  check("rescale 输出尺寸 128×128", afterRescale.wh && afterRescale.wh[0] === 128 && afterRescale.wh[1] === 128, JSON.stringify(afterRescale.wh));
  check("rescale 写 1 条 x_image_ops(last)", afterRescale.ops === 1, afterRescale.ops);
  check("rescale 记录 op=rescale", afterRescale.op0 && afterRescale.op0.op === "rescale", JSON.stringify(afterRescale.op0 && afterRescale.op0.op));
  check("rescale 启用下载按钮", afterRescale.dlDisabled === false);
  check("rescale 产物字节 > 0", afterRescale.total > 0, afterRescale.total);

  // 验证导出字节可被 decodeSIF 回读且 sha 与 image_ref 一致（通过 URL 让浏览器重新解码 opResultBytes）
  const roundtrip = await evaluate(`(function(){
    var r = decodeSIF(window.opResultBytes);
    var computed = sha256Hex(r.imageBytes);
    return { ok: computed === r.semantic.image_ref.sha256, computed: computed.slice(0,16),
             declared: r.semantic.image_ref.sha256.slice(0,16), fmt: r.semantic.image_ref.format };
  })()`);
  check("导出 .sif 回读 image_ref.sha256 一致", roundtrip.ok, JSON.stringify(roundtrip));

  // 执行 flip h（验证 bbox 变换 + last 覆盖）
  const flip = await evaluate(`(function(){
    document.querySelector('[data-op="flip"]').click();
    return runImageOp();
  })()`);
  await new Promise(r => setTimeout(r, 400));
  const afterFlip = await evaluate(`(function(){
    var s=window.currentSemantic; var ops=s.extensions.x_image_ops||[];
    return { count:ops.length, op:ops[0]&&ops[0].op, sync:ops[0]&&ops[0].synced_image_ref,
             image_ref:s.image_ref };
  })()`);
  check("flip 后 last 仍 1 条（覆盖）", afterFlip.count === 1, afterFlip.count);
  check("flip 记录 op=flip", afterFlip.op === "flip", afterFlip.op);
  check("synced_image_ref 与 image_ref 对齐", afterFlip.sync && afterFlip.sync.sha256 === afterFlip.image_ref.sha256 && afterFlip.sync.width === afterFlip.image_ref.width, JSON.stringify({sync:afterFlip.sync,ir:afterFlip.image_ref}));

  // crop（窗口 [0,0,.5,.5] -> 64×64，bbox 应重映射）
  await evaluate(`(function(){
    document.getElementById('opResetBtn').click();
    document.querySelector('[data-op="crop"]').click();
    [['x0','0'],['y0','0'],['x1','0.5'],['y1','0.5'],['width','64'],['height','64']].forEach(function(kv){
      document.querySelector('[data-f="'+kv[0]+'"]').value=kv[1]; });
    return runImageOp();
  })()`);
  await new Promise(r => setTimeout(r, 400));
  const crop = await evaluate(`(function(){
    var s=window.currentSemantic, ops=s.extensions.x_image_ops||[];
    return { op:ops[0]&&ops[0].op, policy:ops[0]&&ops[0].bbox_policy, count:ops[0]&&ops[0].bbox_count,
             wh:[s.image_ref.width,s.image_ref.height] }; })()`);
  check("crop op + bbox 重映射", crop.op === "crop" && crop.policy === "coords_norm_remapped", JSON.stringify(crop));
  check("crop 输出 64×64", crop.wh && crop.wh[0] === 64 && crop.wh[1] === 64, JSON.stringify(crop.wh));

  // rotate 90（尺寸不变 64×64，正方形）
  await evaluate(`(function(){
    document.getElementById('opResetBtn').click();
    document.querySelector('[data-op="rotate"]').click();
    document.querySelector('[data-f="deg"]').value='90';
    return runImageOp();
  })()`);
  await new Promise(r => setTimeout(r, 400));
  const rot = await evaluate(`(function(){
    var s=window.currentSemantic, ops=s.extensions.x_image_ops||[];
    return { op:ops[0]&&ops[0].op, deg:ops[0]&&ops[0].params&&ops[0].params.deg }; })()`);
  check("rotate 90 记录", rot.op === "rotate" && rot.deg === 90, JSON.stringify(rot));

  // update（底图零改动：sha256 应与原始一致）
  const beforeSha = await evaluate(`window.currentSemantic.image_ref.sha256`);
  const updBefore = await evaluate(`(function(){
    document.getElementById('opResetBtn').click();
    document.querySelector('[data-op="update"]').click();
    document.querySelector('[data-f="patch"]').value='{"caption":{"short":"网页更新标题","detailed":"CDP 实测","tags":["test"],"confidence":0.9}}';
    return { active: window.opActive, patch: document.querySelector('[data-f="patch"]').value };
  })()`);
  check("update 前 opActive=update", updBefore.active === "update", JSON.stringify(updBefore));
  await evaluate(`runImageOp()`);
  await new Promise(r => setTimeout(r, 300));
  const upd = await evaluate(`(function(){
    var s=window.currentSemantic, ops=s.extensions.x_image_ops||[];
    return { op:ops[0]&&ops[0].op, baseUnchanged:ops[0]&&ops[0].bbox_policy,
             caption:s.caption.short, sha:s.image_ref.sha256,
             opOutput:document.getElementById('opOutput').textContent }; })()`);
  check("update 改 caption", upd.caption === "网页更新标题", JSON.stringify(upd));
  check("update 底图 sha256 零改动", upd.sha === beforeSha, upd.sha + " vs " + beforeSha);

  // full 策略连续 3 次 -> 3 条；none -> 0 条
  await evaluate(`(function(){
    document.getElementById('opResetBtn').click();
    document.getElementById('opHistory').value='full';
    document.querySelector('[data-op="flip"]').click();
    return runImageOp();
  })()`);
  await new Promise(r => setTimeout(r, 300));
  await evaluate(`runImageOp()`); await new Promise(r => setTimeout(r, 300));
  await evaluate(`runImageOp()`); await new Promise(r => setTimeout(r, 300));
  const fullCount = await evaluate(`(window.currentSemantic.extensions.x_image_ops||[]).length`);
  check("full 策略累积（1 次 flip + 3 次 run = 4 条）", fullCount === 4, fullCount);
  await evaluate(`(function(){ document.getElementById('opHistory').value='none'; return runImageOp(); })()`);
  await new Promise(r => setTimeout(r, 300));
  const noneField = await evaluate(`window.currentSemantic.extensions.x_image_ops`);
  check("none 策略移除 x_image_ops", noneField === undefined, String(noneField));

  // 还原
  await evaluate(`document.getElementById('opHistory').value='last'; document.getElementById('opResetBtn').click()`);
  const reset = await evaluate(`(function(){ return { disabled:document.getElementById('opDownloadBtn').disabled, status:document.getElementById('status').textContent }; })()`);
  check("还原原始禁用下载", reset.disabled === true);

  const failed = results.filter(r => !r.pass);
  console.log("\n===== BROWSER E2E: " + (results.length - failed.length) + " PASS / " + failed.length + " FAIL =====");
  ws.close();
  if (failed.length) process.exit(1);
}
main().catch(e => { console.error("CDP ERROR:", e.message); process.exit(2); });
