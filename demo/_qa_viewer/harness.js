/* QA-T15 independent dynamic harness.
 * Loads the script EXTRACTED FROM THE DELIVERED HTML into a VM, stubs a DOM,
 * and exercises the viewer's real functions. No implementer claim is trusted.
 */
"use strict";
const fs = require("fs");
const path = require("path");
const vm = require("vm");
const assert = require("assert");

const ROOT = path.resolve(__dirname, "..", "..");
const OUT = path.join(ROOT, "demo", "_qa_viewer");
const js = fs.readFileSync(path.join(OUT, "sif_viewer_extract.js"), "utf8");

class FakeEl {
  constructor(tag) {
    this.tagName = tag;
    this.className = "";
    this.style = {};
    this.children = [];
    this.handlers = {};
    this.attrs = {};
    this.checked = false;
    this.value = "";
    this._text = "";
    this._html = "";
    this.classList = { add() {}, remove() {} };
  }
  set innerHTML(v) { this._html = String(v); this.children = []; }
  get innerHTML() { return this._html; }
  set textContent(v) { this._text = String(v); }
  get textContent() { return this._text; }
  appendChild(c) { this.children.push(c); return c; }
  addEventListener(t, fn) { (this.handlers[t] ||= []).push(fn); }
  getAttribute(k) { return Object.prototype.hasOwnProperty.call(this.attrs, k) ? this.attrs[k] : null; }
  querySelectorAll() { return []; }
  select() {}
}
const elements = new Map();
const documentStub = {
  getElementById(id) {
    if (!elements.has(id)) elements.set(id, new FakeEl("div"));
    return elements.get(id);
  },
  createElement(tag) { return new FakeEl(tag); },
  addEventListener() {},
  body: new FakeEl("body"),
  execCommand() { return true; },
};

// Browser globals used by renderAll(): a browser always provides these.
const urlStub = { createObjectURL() { return "blob:qa-stub"; }, revokeObjectURL() {} };
class BlobStub { constructor(parts, opts) { this.parts = parts; this.type = opts && opts.type; } }
const sandbox = {
  console, atob: globalThis.atob, TextDecoder: globalThis.TextDecoder,
  document: documentStub, URL: urlStub, Blob: BlobStub,
};
const ctx = vm.createContext(sandbox);
vm.runInContext(js, ctx, { filename: "sif_viewer_extract.js" });
const api = vm.runInContext(
  "({DEMOS, decodeSIF, classifyIntent, sliceSemantic, renderAI, renderBboxes, renderFastResult, handleBytes, b64ToBytes})", ctx
);

const results = { timestamp: new Date().toISOString(), checks: [], failures: [] };
function check(id, name, fn) {
  try {
    const detail = fn();
    results.checks.push({ id, name, pass: true, detail: detail === undefined ? null : detail });
  } catch (e) {
    results.checks.push({ id, name, pass: false, detail: String(e && e.stack || e) });
    results.failures.push({ id, name, error: String(e && e.message || e) });
  }
}
const read = (p) => fs.readFileSync(path.join(ROOT, p));
const deep = (a, b) => assert.deepStrictEqual(JSON.parse(JSON.stringify(a)), JSON.parse(JSON.stringify(b)));

// ---- C4 / C5: embedded bytes and decode output -------------------------------
const demoSpecs = [
  { key: "sample", sif: "demo/sample.sif", sem: "demo/semantic.json" },
  { key: "sample_ai", sif: "demo/sample_ai.sif", sem: "demo/semantic_ai.json" },
];
const decoded = {};
for (const spec of demoSpecs) {
  const embedded = api.b64ToBytes(api.DEMOS[spec.key]);
  const disk = read(spec.sif);
  check(`C4-${spec.key}`, `embedded base64 === disk ${spec.sif}`, () => {
    assert.strictEqual(Buffer.from(embedded).compare(disk), 0);
    return { bytes: embedded.length };
  });
  check(`C5-${spec.key}`, `decodeSIF(embedded) image+semantic match disk`, () => {
    const r = api.decodeSIF(embedded);
    assert.strictEqual(Buffer.from(r.imageBytes).compare(read("demo/base.png")), 0);
    deep(r.semantic, JSON.parse(read(spec.sem).toString("utf8")));
    decoded[spec.key] = r;
    return {
      image_bytes: r.imageBytes.length,
      base_png_equal: true,
      semantic_equal: true,
      objects: (r.semantic.objects || []).length,
      ocr_texts: (r.semantic.ocr?.texts || []).length,
    };
  });
}

// ---- C6: three error classes, via decodeSIF AND the UI handler ---------------
const errorCases = [
  ["not_sif.bin", "not_sif", "非合法 .sif：", "非合法 .sif"],
  ["bad_len.sif", "corrupt", "SIF 已损坏：", "SIF 已损坏"],
  ["bad_crc.sif", "corrupt", "CRC32 不匹配", "SIF 已损坏"],
  ["short_trailer.sif", "corrupt", "trailer 长度", "SIF 已损坏"],
  ["bad_schema.sif", "schema", "缺少必填顶层字段: caption", "语义 schema 不合规"],
  ["bad_json.sif", "schema", "JSON 解析失败", "语义 schema 不合规"],
];
for (const [file, wantKind, wantText, wantTitle] of errorCases) {
  check(`C6-${file}`, `decodeSIF error taxonomy: ${file}`, () => {
    const bytes = new Uint8Array(read(path.join("demo", "_qa_viewer", "errors", file)));
    let err = null;
    try { api.decodeSIF(bytes); } catch (e) { err = e; }
    assert.ok(err, "decodeSIF did not throw");
    assert.strictEqual(err.kind, wantKind, `kind=${err.kind}`);
    assert.ok(err.message.includes(wantText), `message=${err.message}`);
    assert.ok(/[\u4e00-\u9fa5]/.test(err.message), "message is not Chinese");
    return { kind: err.kind, message: err.message };
  });
  check(`C6UI-${file}`, `handleBytes shows Chinese error box: ${file}`, () => {
    const bytes = new Uint8Array(read(path.join("demo", "_qa_viewer", "errors", file)));
    api.handleBytes(bytes, file);
    const title = documentStub.getElementById("errorTitle").textContent;
    const msg = documentStub.getElementById("errorMsg").textContent;
    const box = documentStub.getElementById("errorBox");
    assert.strictEqual(title, wantTitle, `title=${title}`);
    assert.ok(msg.length > 0 && box.className.includes(`kind-${wantKind}`));
    assert.strictEqual(documentStub.getElementById("results").style.display, "none");
    return { title, msg, className: box.className };
  });
}
check("C6-valid", "valid sample decodes without error and UI renders", () => {
  const bytes = new Uint8Array(read("demo/sample.sif"));
  api.handleBytes(bytes, "sample.sif");
  assert.strictEqual(documentStub.getElementById("results").style.display, "block");
  assert.ok(documentStub.getElementById("status").textContent.includes("解析成功"));
  assert.ok(documentStub.getElementById("rawJson").textContent.length > 100);
  return { status: documentStub.getElementById("status").textContent };
});

// ---- C7: real bbox rendering, percentage math and toggle --------------------
check("C7-bbox-count", "renderBboxes draws 3 objects + 2 OCR boxes", () => {
  const toggle = documentStub.getElementById("bboxToggle");
  toggle.checked = true;
  api.renderBboxes(decoded.sample.semantic, 64, 64);
  const layer = documentStub.getElementById("bboxLayer");
  assert.strictEqual(layer.children.length, 5);
  assert.strictEqual(documentStub.getElementById("bboxCount").textContent, "5 个框");
  assert.ok(layer.children.some((c) => c.className.includes("obj")));
  assert.ok(layer.children.some((c) => c.className.includes("ocr")));
  return { boxes: layer.children.length, label: documentStub.getElementById("bboxCount").textContent };
});
check("C7-coords-percent", "coords_norm converted to correct percentages", () => {
  const toggle = documentStub.getElementById("bboxToggle");
  toggle.checked = true;
  api.renderBboxes(decoded.sample.semantic, 64, 64);
  const first = documentStub.getElementById("bboxLayer").children[0];
  const exp = { left: "10%", top: "11%", width: "75%", height: "62%" };
  for (const [k, v] of Object.entries(exp)) assert.strictEqual(first.style[k], v, `${k}=${first.style[k]}`);
  assert.ok(first.title.includes("coords_norm"), first.title);
  return { style: { left: first.style.left, top: first.style.top, width: first.style.width, height: first.style.height }, title: first.title };
});
check("C7-toggle", "bbox toggle hides/shows the layer", () => {
  const toggle = documentStub.getElementById("bboxToggle");
  const layer = documentStub.getElementById("bboxLayer");
  toggle.checked = false; api.renderBboxes(decoded.sample.semantic, 64, 64);
  assert.strictEqual(layer.style.display, "none");
  toggle.checked = true; api.renderBboxes(decoded.sample.semantic, 64, 64);
  assert.strictEqual(layer.style.display, "block");
  return { hidden: "none", shown: "block" };
});
check("C7-px-fallback", "coords_px fallback converts against image size", () => {
  const s = { objects: [{ category: "px-only", confidence: 0.9, bbox_2d: { coords_px: [16, 8, 48, 40] } }] };
  api.renderBboxes(s, 64, 64);
  const box = documentStub.getElementById("bboxLayer").children[0];
  assert.strictEqual(box.style.left, "25%");
  assert.strictEqual(box.style.top, "12.5%");
  assert.strictEqual(box.style.width, "50%");
  assert.strictEqual(box.style.height, "50%");
  assert.ok(box.title.includes("coords_px"));
  return { style: box.style, title: box.title };
});

// ---- C8: AI block display vs honest soft-degrade -----------------------------
check("C8-ai-full", "sample_ai renders generation_intent + decode_profile + example banner", () => {
  const html = api.renderAI(decoded.sample_ai.semantic);
  const ai = decoded.sample_ai.semantic.extensions.x_ai_encoding;
  // The page renders the *content* of generation_intent under 「原始生成意图」,
  // not the literal key name; asserting the literal would test the wrong thing.
  for (const needle of ["【数据声明】示例/虚构", "原始生成意图", "decode_profile", "未调用任何外部服务", "decode_instruction", "negative_prompt", "cfg_scale", "sampler"]) {
    assert.ok(html.includes(needle), `missing ${needle}`);
  }
  assert.ok(html.includes(String(ai.generation_intent.seed)), "seed missing");
  assert.ok(html.includes(String(ai.generation_intent.steps)), "steps missing");
  return { length: html.length, has_banner: true, has_gi: true, has_dp: true, seed: ai.generation_intent.seed };
});
check("C8-ai-degrade", "sample without x_ai_encoding soft-degrades without fabrication", () => {
  const html = api.renderAI(decoded.sample.semantic);
  assert.ok(html.includes("已软降级"), "no degrade notice");
  assert.ok(html.includes("不展示、不伪造生成参数字段"), "no anti-fabrication statement");
  assert.ok(!html.includes("seed</th>"), "fabricated seed row");
  assert.ok(!html.includes("sampler</th>"), "fabricated sampler row");
  return { length: html.length, soft_degrade: true, fabricated_fields: 0 };
});

// ---- C9: intent routing + slices, exported for Python cross-check ------------
const questions = [
  "请描述这张图片的内容",
  "讲讲这张图片",
  "图中有哪些物体",
  "有多少个物品",
  "what objects are in the picture",
  "上面写了什么文字",
  "招牌上写的啥字",
  "what does it say",
  "碟子上面的位置关系是什么",
  "left of the cup 在哪里",
  "图片来源与使用的模型",
  "谁画的这张图",
  "置信度如何",
  "有多可靠",
  "how sure are you",
  "一个完全无关的问题xyz123",
];
const jsSlices = {};
for (const [key, r] of Object.entries(decoded)) {
  jsSlices[key] = {};
  for (const q of questions) {
    const intent = api.classifyIntent(q);
    const sliced = api.sliceSemantic(r.semantic, intent, 0.7);
    // Keep the exact JS serialization so Python can locate token-diff causes.
    sliced._js_fields_json = JSON.stringify(sliced.fields);
    jsSlices[key][q] = sliced;
  }
}
fs.writeFileSync(path.join(OUT, "js_intents.json"),
  JSON.stringify({ questions, results: jsSlices }, null, 2), "utf8");
check("C9-questions", `classifyIntent + sliceSemantic ran on ${questions.length} questions x 2 semantics`, () => {
  const intents = new Set();
  for (const q of questions) intents.add(api.classifyIntent(q));
  assert.ok(intents.size >= 6, `only ${intents.size} distinct intents`);
  return { question_count: questions.length, distinct_intents: [...intents] };
});

// ---- C11: honest labelling in rendered slice markup --------------------------
check("C11-badges", "slice badges mark example / estimate / no-API", () => {
  const html = api.renderFastResult(jsSlices.sample["请描述这张图片的内容"]);
  for (const needle of ["【数据声明】", "示例/虚构", "token 非真实计数", "未调用任何 API", "估算 token"]) {
    assert.ok(html.includes(needle), `missing ${needle}`);
  }
  return { length: html.length, badges: 3 };
});

fs.writeFileSync(path.join(OUT, "harness_results.json"), JSON.stringify(results, null, 2), "utf8");
console.log(JSON.stringify({ total: results.checks.length, failed: results.failures.length, failures: results.failures, checks: results.checks.map(c => `${c.id}:${c.pass ? "PASS" : "FAIL"}`) }, null, 2));
process.exit(results.failures.length ? 1 : 0);
