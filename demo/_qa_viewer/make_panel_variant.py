# -*- coding: utf-8 -*-
"""Derive viewer/sif_viewer_panel.html from sif_viewer.html by pure additive insertion.
Never modifies the source file. Each anchor must match exactly once (asserted).
"""
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
SRC = ROOT / "viewer" / "sif_viewer.html"
DST = ROOT / "viewer" / "sif_viewer_panel.html"

src = SRC.read_text(encoding="utf-8")

ANCHOR_HTML = '    <div id="status" class="status">\u7b49\u5f85\u6587\u4ef6\u2026</div>'
INSERT_HTML = '''    <div id="status" class="status">\u7b49\u5f85\u6587\u4ef6\u2026</div>
    <!-- ==== T2-PANEL BEGIN ==== -->
    <details id="b64Panel" open style="margin-top:10px">
      <summary class="hint" style="cursor:pointer">\u9762\u677f\u91cc\u9009\u4e0d\u4e86\u6587\u4ef6\uff1f\u7528 Base64 \u7c98\u8d34\u52a0\u8f7d\uff08\u70b9\u5f00\uff09</summary>
      <p class="hint" style="margin:8px 0 6px">\u5728\u672c\u5730\u7ec8\u7aef\u6267\u884c\uff1a<code>python -c "import base64,pathlib;print(base64.b64encode(pathlib.Path(r'\u4f60\u7684.sif\u8def\u5f84').read_bytes()).decode())"</code>\uff0c\u590d\u5236\u8f93\u51fa\u6574\u6bb5\u7c98\u5230\u4e0b\u9762\uff0c\u518d\u70b9\u300c\u52a0\u8f7d Base64\u300d\u3002\u7eaf\u672c\u5730\u89e3\u7801\uff0c\u4e0d\u4e0a\u4f20\u3002</p>
      <textarea id="b64Input" rows="4" style="width:100%;box-sizing:border-box;background:var(--panel2);border:1px solid var(--line);border-radius:6px;color:var(--fg);padding:8px;font-size:12px;font-family:monospace" placeholder="\u7c98\u8d34 .sif \u7684 Base64 \u6587\u672c\u2026"></textarea>
      <div class="row" style="margin-top:6px">
        <button class="btn sm" id="b64LoadBtn">\u52a0\u8f7d Base64</button>
        <button class="btn ghost sm" id="b64DemoBtn">\u586b\u5165\u5185\u7f6e\u793a\u4f8b Base64\uff08\u6d4b\u8bd5\u7528\uff09</button>
      </div>
    </details>
    <!-- ==== T2-PANEL END ==== -->'''

ANCHOR_FN = 'function init(){\n'
INSERT_FN = '''/* ==== T2-PANEL BEGIN ==== */
function loadBase64Text(){
  var raw = ($("b64Input").value || "").replace(/\\s+/g, "");
  if (!raw){ showError("not_sif", "\u975e\u5408\u6cd5 .sif\uff1aBase64 \u8f93\u5165\u4e3a\u7a7a"); return; }
  var bytes;
  try { bytes = b64ToBytes(raw); }
  catch(e){ showError("not_sif", "\u975e\u5408\u6cd5 .sif\uff1aBase64 \u89e3\u7801\u5931\u8d25\uff08"+e.message+"\uff09"); return; }
  handleBytes(bytes, "Base64 \u7c98\u8d34 \u00b7 "+bytes.length+" \u5b57\u8282");
}
/* ==== T2-PANEL END ==== */
function init(){
'''

ANCHOR_INIT = '  $("demoAiBtn").addEventListener("click", function(){ loadDemo("sample_ai"); });\n'
INSERT_INIT = ANCHOR_INIT + '''  // ==== T2-PANEL BEGIN ====
  $("b64LoadBtn").addEventListener("click", loadBase64Text);
  $("b64DemoBtn").addEventListener("click", function(){ $("b64Input").value = DEMOS.sample_ai; loadBase64Text(); });
  // ==== T2-PANEL END ====
'''

for name, anchor in (("HTML", ANCHOR_HTML), ("FN", ANCHOR_FN), ("INIT", ANCHOR_INIT)):
    count = src.count(anchor)
    assert count == 1, f"{name} anchor matched {count} times (expected 1)"

out = src.replace(ANCHOR_HTML, INSERT_HTML, 1)
out = out.replace(ANCHOR_FN, INSERT_FN, 1)
out = out.replace(ANCHOR_INIT, INSERT_INIT, 1)

assert out.count("T2-PANEL BEGIN") == 3
assert out.count("T2-PANEL END") == 3
assert out.count("b64LoadBtn") == 2  # HTML id + init() listener
DST.write_text(out, encoding="utf-8")
print("SRC", SRC, len(src.encode("utf-8")), "bytes (unchanged)")
print("DST", DST, len(out.encode("utf-8")), "bytes")
print("DELTA", len(out.encode("utf-8")) - len(src.encode("utf-8")), "bytes")
