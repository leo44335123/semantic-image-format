/*
 * 查看器图操作对齐测试（Node，零依赖）。
 * 从 viewer/sif_viewer.html 抽取脚本并在沙箱执行，验证纯函数口径与 Rust 库一致：
 *   - SHA-256 标准向量（对齐 Rust sha256_known_vector）
 *   - bbox crop/rotate/flip 变换（对齐 Rust tests/image_ops.rs 断言）
 *   - encodeSIF -> decodeSIF 往返字节一致
 *   - writeHistory last/full/none 三策略（对齐 T38）
 *   - mergePatch 底图零改动、跳过 image_ref/extensions
 * 用法：node tools/test_viewer_ops.js
 * 纪律：只读 HTML，不改查看器。
 */
"use strict";
const fs = require("fs");
const path = require("path");
const vm = require("vm");

const ROOT = path.resolve(__dirname, "..");
const html = fs.readFileSync(path.join(ROOT, "viewer/sif_viewer.html"), "utf8");
const script = html.match(/<script>([\s\S]*)<\/script>/)[1];

let pass = 0, fail = 0;
function check(name, cond, extra){
  if (cond) { pass++; console.log("PASS " + name); }
  else { fail++; console.log("FAIL " + name + (extra !== undefined ? " :: " + extra : "")); }
}

const sandbox = {
  TextEncoder, TextDecoder, console, Math, Promise, Uint8Array, Array, Object,
  Number, String, JSON, Boolean, RegExp, Date, Error, isFinite, parseFloat, parseInt,
  Image: function(){}, Blob: function(){}, FileReader: function(){},
  URL: { createObjectURL: function(){ return ""; }, revokeObjectURL: function(){} },
  document: { addEventListener: function(){}, getElementById: function(){ return null; }, createElement: function(){ return {}; } },
  navigator: {}, setTimeout: setTimeout,
};
vm.createContext(sandbox);
vm.runInContext(script, sandbox, { timeout: 5000 });

check("sha256('abc')", sandbox.sha256Hex(new TextEncoder().encode("abc")) === "ba7816bf8f01cfea414140de5dae2223b00361a396177a9cb410ff61f20015ad");
check("sha256('')", sandbox.sha256Hex(new TextEncoder().encode("")) === "e3b0c44298fc1c149afbf4c8996fb92427ae41e4649b934ca495991b7852b855");

const sifBytes = new Uint8Array(fs.readFileSync(path.join(ROOT, "demo/sample.sif")));
const decoded = sandbox.decodeSIF(sifBytes);
check("decodeSIF(sample.sif) 成功", !!decoded && !!decoded.semantic);
const baseSha = sandbox.sha256Hex(decoded.imageBytes);
check("sha256(base.png)=622cbd8d…", baseSha === "622cbd8de1dc523f1285206e616f9694824fd3beea570a777c8c11c9ebfc708e", baseSha);
check("image_ref.sha256 与实测一致", decoded.semantic.image_ref.sha256 === baseSha);

function tf(op, params){
  const o = { bbox_2d: { coords_norm: [0.1, 0.2, 0.3, 0.6] } };
  const n = sandbox.applyBboxOps(o, op, params);
  return { n, coords: o.bbox_2d.coords_norm };
}
let r = tf("rotate", { deg: 90 });
check("rotate 90 => [0.4,0.1,0.8,0.3]", JSON.stringify(r.coords) === JSON.stringify([0.4, 0.1, 0.8, 0.3]), JSON.stringify(r.coords));
check("rotate 90 bbox_count=1", r.n === 1, r.n);
r = tf("crop", { window: [0, 0, 0.5, 0.5] });
check("crop 左上窗 => [0.2,0.4,0.6,1]", JSON.stringify(r.coords) === JSON.stringify([0.2, 0.4, 0.6, 1]), JSON.stringify(r.coords));
r = tf("flip", { axis: "h" });
check("flip h => [0.7,0.2,0.9,0.6]", JSON.stringify(r.coords) === JSON.stringify([0.7, 0.2, 0.9, 0.6]), JSON.stringify(r.coords));
r = tf("flip", { axis: "v" });
check("flip v => [0.1,0.4,0.3,0.8]", JSON.stringify(r.coords) === JSON.stringify([0.1, 0.4, 0.3, 0.8]), JSON.stringify(r.coords));
r = tf("rotate", { deg: 180 });
check("rotate 180 => [0.7,0.4,0.9,0.8]", JSON.stringify(r.coords) === JSON.stringify([0.7, 0.4, 0.9, 0.8]), JSON.stringify(r.coords));
r = tf("rotate", { deg: 270 });
check("rotate 270 => [0.2,0.7,0.6,0.9]", JSON.stringify(r.coords) === JSON.stringify([0.2, 0.7, 0.6, 0.9]), JSON.stringify(r.coords));

const encoded = sandbox.encodeSIF(decoded.imageBytes, decoded.semantic);
const round = sandbox.decodeSIF(encoded);
check("encodeSIF 往返底图字节一致", Buffer.compare(Buffer.from(round.imageBytes), Buffer.from(decoded.imageBytes)) === 0);
check("encodeSIF 往返语义一致", JSON.stringify(round.semantic) === JSON.stringify(decoded.semantic));
const payloadLen = new TextEncoder().encode(JSON.stringify(decoded.semantic)).length;
check("encodeSIF 总长 = base+16+payload", encoded.length === decoded.imageBytes.length + 16 + payloadLen, encoded.length);

const extLast = {}, extFull = {}, extNone = { x_image_ops: [{ op: "old" }] };
const rec = { op: "test" };
sandbox.writeHistory(extLast, rec, "last");
sandbox.writeHistory(extFull, rec, "full");
sandbox.writeHistory(extFull, rec, "full");
sandbox.writeHistory(extNone, rec, "none");
check("history last 只 1 条", extLast.x_image_ops.length === 1);
check("history full 累积 2 条", extFull.x_image_ops.length === 2);
check("history none 移除字段", extNone.x_image_ops === undefined);

const merged = sandbox.mergePatch(decoded.semantic, '{"caption":{"short":"新标题"},"image_ref":{"width":9999}}');
check("mergePatch 改 caption", merged.caption.short === "新标题");
check("mergePatch 跳过 image_ref", merged.image_ref.width === decoded.semantic.image_ref.width);

console.log("\n===== RESULT: " + pass + " PASS / " + fail + " FAIL =====");
if (fail > 0) process.exit(1);
