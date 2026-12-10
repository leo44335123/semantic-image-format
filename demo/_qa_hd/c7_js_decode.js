// C7: run the HD viewer's OWN JavaScript decodeSIF() in a Node VM and inspect its result.
const fs = require('fs');
const path = require('path');
const vm = require('vm');

const ROOT = path.resolve(__dirname, '..', '..');
const QA = path.join(__dirname);
const html = fs.readFileSync(path.join(ROOT, 'viewer', 'sif_viewer_hd.html'), 'utf8');
const script = html.match(/<script>([\s\S]*?)<\/script>/);
if (!script) throw new Error('no <script> block');

const sandbox = {
  console,
  TextDecoder,
  atob: (s) => Buffer.from(s, 'base64').toString('binary'),
};
vm.createContext(sandbox);
vm.runInContext(script[1], sandbox, { filename: 'sif_viewer_hd.html:<script>' });

const b64 = sandbox.DEMOS.sample_hd;
const bytes = sandbox.b64ToBytes(b64);
const disk = new Uint8Array(fs.readFileSync(path.join(ROOT, 'demo', 'sample_hd.sif')));
let same = bytes.length === disk.length;
for (let i = 0; same && i < bytes.length; i++) same = bytes[i] === disk[i];

const result = sandbox.decodeSIF(bytes);
const img = result.imageBytes;
const s = result.semantic;
const pngW = (img[16] << 24 | img[17] << 16 | img[18] << 8 | img[19]) >>> 0;
const pngH = (img[20] << 24 | img[21] << 16 | img[22] << 8 | img[23]) >>> 0;

const boxes = [];
for (const o of s.objects || []) boxes.push({ kind: 'object', ...o.bbox_2d });
for (const t of ((s.ocr || {}).texts) || []) boxes.push({ kind: 'ocr', ...t.bbox_2d });
const pct = boxes.map((b) => {
  const c = b.coords_norm;
  return { kind: b.kind, left: c[0] * 100, top: c[1] * 100, width: (c[2] - c[0]) * 100, height: (c[3] - c[1]) * 100 };
});
const near = (a, b) => typeof a === 'number' && Math.abs(a - b) < 1e-9;
const firstOk = pct.length > 0 && near(pct[0].left, 10) && near(pct[0].top, 11)
  && near(pct[0].width, 75) && near(pct[0].height, 62);

const checks = {
  embedded_equals_disk: same,
  image_is_512x512: pngW === 512 && pngH === 512,
  image_ref_512: s.image_ref && s.image_ref.width === 512 && s.image_ref.height === 512,
  bbox_count_5: boxes.length === 5,
  objects_3_ocr_2: (s.objects || []).length === 3 && (((s.ocr || {}).texts) || []).length === 2,
  first_box_pct_10_11_75_62: firstOk,
};
const evidence = {
  checks,
  png: { width: pngW, height: pngH, bytes: img.length },
  bbox_count: boxes.length,
  first_box_pct: pct[0],
  all_pct: pct,
};
fs.writeFileSync(path.join(QA, 'logs', 'c7.json'), JSON.stringify(evidence, null, 2));
console.log(JSON.stringify(evidence, null, 2));
const ok = Object.values(checks).every(Boolean);
console.log('C7_EXIT=' + (ok ? '0' : '1'));
process.exit(ok ? 0 : 1);
