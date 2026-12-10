# -*- coding: utf-8 -*-
"""从 viewer/sif_viewer_mech.html 精确派生 sif_viewer_video.html（视频版查看器）。

四处 hunk：DEMOS.video、第五个按钮+视频 UI、loadDemo 视频分支+辅助函数、事件绑定。
在 LF 空间注入，写回转 CRLF；不改动 mech 源一个字节；反向移除四处 hunk 可逐字节还原源。
运行：python viewer/make_video_variant.py
"""
from __future__ import annotations

import base64
import hashlib
import subprocess
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
SRC = ROOT / "viewer" / "sif_viewer_mech.html"
OUT = ROOT / "viewer" / "sif_viewer_video.html"
SIF = ROOT / "demo" / "sample_video.sif"

SRC_SHA = "1d658919bfe7fc01a64fde52215e9c984720a84ef4c9a98e359414d2b713338b"
SIF_SHA = "16440f2729b84cd79692bbbdab4beff20b03daa10e8384a506bf347c6c9f5884"


def now_iso() -> str:
    return subprocess.check_output(["date", "-Iseconds"], text=True).strip()


def sha(raw: bytes) -> str:
    return hashlib.sha256(raw).hexdigest()


def apply_once(text: str, old: str, new: str, tag: str) -> str:
    assert text.count(old) == 1, f"{tag}: 期望唯一锚点，实得 {text.count(old)} 处"
    return text.replace(old, new, 1)


def build() -> tuple[str, str, str, list[tuple[str, str, str]]]:
    """返回 (mech_lf, video_lf, base64, hunks)，只读取磁盘、不写文件。"""
    raw = SRC.read_bytes()
    assert sha(raw) == SRC_SHA, "源 sif_viewer_mech.html 哈希不符（禁止改动既有文件）"
    src = raw.decode("utf-8").replace("\r\n", "\n")
    assert "\r" not in src

    sif_bytes = SIF.read_bytes()
    assert sha(sif_bytes) == SIF_SHA, "sample_video.sif 哈希不符（禁止改动既有文件）"
    b64 = base64.b64encode(sif_bytes).decode("ascii")

    btn_old = '''    <div class="row" style="margin-top:10px">
      <span class="hint">内置示例（示例/虚构）：</span>
      <button class="btn ghost sm" id="demoBtn">加载 sample.sif</button>
      <button class="btn ghost sm" id="demoAiBtn">加载 sample_ai.sif（含 AI 意图）</button>
      <button class="btn ghost sm" id="demoHdBtn">加载 sample_hd.sif（512×512 高清）</button>
      <button class="btn ghost sm" id="demoMechBtn">加载 sample_mech.sif（机械主题）</button>
    </div>'''
    btn_new = btn_old[:-len("    </div>")] + '''      <button class="btn ghost sm" id="demoVideoBtn">加载 sample_video.sif（视频版）</button>
    </div>
    <div id="videoPanel" style="display:none;margin-top:12px;border-top:1px solid var(--line);padding-top:12px">
      <div class="row" style="margin-bottom:8px">
        <span class="hint">视频播放（本地 Blob · video/mp4）</span>
        <span class="hint" id="videoMeta"></span>
      </div>
      <video id="sifVideo" controls muted playsinline style="width:100%;max-height:420px;background:#000;border-radius:8px"></video>
      <div style="margin-top:10px">
        <div class="hint" style="margin-bottom:6px">场景时间轴（点击跳转）：</div>
        <div id="videoScenes" class="row"></div>
      </div>
      <div style="margin-top:10px">
        <div class="hint" style="margin-bottom:6px">语义面板 · extensions.x_video_semantics：</div>
        <div id="secVideoSemantics" style="font-size:12px;color:var(--muted)"></div>
      </div>
    </div>'''

    demo_old = 'function loadDemo(key){\n  try {\n    var bytes = b64ToBytes(DEMOS[key]);\n    var label = key === "sample_hd" ? "demo/sample_hd.sif（512×512 高清/示例虚构）" : (key === "mech" ? "demo/sample_mech.sif（机械主题/示例虚构）" : (key === "sample" ? "demo/sample.sif" : "demo/sample_ai.sif"))+"（内置示例/虚构）";\n    handleBytes(bytes, label);\n  } catch(e){ showError("not_sif", "非合法 .sif：内置示例解码失败（"+e.message+"）"); }\n}'
    demo_new = '''var currentVideoUrl = null;
function loadDemo(key){
  try {
    var bytes = b64ToBytes(DEMOS[key]);
    var label = key === "video" ? "demo/sample_video.sif（视频版/示例虚构）" : (key === "sample_hd" ? "demo/sample_hd.sif（512×512 高清/示例虚构）" : (key === "mech" ? "demo/sample_mech.sif（机械主题/示例虚构）" : (key === "sample" ? "demo/sample.sif" : "demo/sample_ai.sif"))+"（内置示例/虚构）");
    if (key === "video"){ loadVideoDemo(bytes, label); return; }
    handleBytes(bytes, label);
  } catch(e){ showError("not_sif", "非合法 .sif：内置示例解码失败（"+e.message+"）"); }
}
function loadVideoDemo(bytes, name){
  hideError();
  try {
    var result = decodeSIF(bytes);
    var sem = result.semantic;
    var xv = sem && sem.extensions && sem.extensions.x_video_semantics;
    if (!xv || !Array.isArray(xv.scenes)) throw SchemaError("缺少 extensions.x_video_semantics.scenes（视频 SIF）");
    currentSemantic = sem;
    setStatus(name+" · "+bytes.length+" 字节 · 解析成功（magic@尾部 / payload_len / CRC32 OK / schema OK / video/mp4）", "ok");
    renderVideoResult(result, xv);
  } catch(err){
    currentSemantic = null;
    $("results").style.display = "none";
    $("videoPanel").style.display = "none";
    showError(err.kind || "schema", err.message, name+" · "+bytes.length+" 字节");
    setStatus(name+" · 解析失败");
  }
}
function renderVideoResult(result, xv){
  var v = $("sifVideo");
  var ref = xv.video_ref || {};
  if (currentVideoUrl) URL.revokeObjectURL(currentVideoUrl);
  currentVideoUrl = URL.createObjectURL(new Blob([result.imageBytes], { type:"video/mp4" }));
  v.src = currentVideoUrl;
  v.muted = true;
  v.load();
  try { var p = v.play(); if (p && p.catch) p.catch(function(){}); } catch(e){}
  var ir = result.semantic.image_ref || {};
  $("videoMeta").textContent = "mime video/mp4 · "+result.imageBytes.length+" 字节 · 声明 "+ir.width+"×"+ir.height+" · duration "+(ref.duration_s || "?")+"s · fps "+(ref.fps || "?")+" · codec "+(ref.codec || "?");
  var host = $("videoScenes");
  host.innerHTML = "";
  xv.scenes.forEach(function(sc, idx){
    var b = document.createElement("button");
    b.className = "btn ghost sm";
    b.type = "button";
    b.setAttribute("data-scene-index", String(idx));
    b.setAttribute("data-start", String(sc.start_s));
    b.textContent = (idx+1)+". "+sc.label+" ("+sc.start_s+"s–"+sc.end_s+"s)";
    b.title = sc.summary || "";
    b.addEventListener("click", function(){
      v.currentTime = Number(sc.start_s);
      try { var pp = v.play(); if (pp && pp.catch) pp.catch(function(){}); } catch(e){}
    });
    host.appendChild(b);
  });
  $("secVideoSemantics").innerHTML =
    "<div>version: "+esc(xv.version)+" · data_status: "+esc(xv.data_status)+" · notice: "+esc(xv.notice)+"</div>"+
    "<div>probe_tool: "+esc(xv.probe_tool)+" · time_source: "+esc(xv.time_source || "")+"</div>"+
    "<div>duration_s: "+esc(ref.duration_s)+" · fps: "+esc(ref.fps)+" · codec: "+esc(ref.codec)+" · pixel_format: "+esc(ref.pixel_format)+" · bitrate_kb_s: "+esc(ref.bitrate_kb_s)+" · frame_count: "+esc(ref.frame_count)+"</div>"+
    "<div>container: "+esc(ref.container)+" · frame_count_source: "+esc(ref.frame_count_source)+"</div>"+
    "<pre style='white-space:pre-wrap;word-break:break-word;max-height:220px;overflow:auto'>"+esc(JSON.stringify(xv, null, 2))+"</pre>";
  $("rawJson").textContent = JSON.stringify(result.semantic, null, 2);
  $("fastResult").innerHTML = "";
  $("imgWrap").style.display = "none";
  $("results").style.display = "block";
  $("videoPanel").style.display = "block";
}'''

    ev_old = '  $("demoMechBtn").addEventListener("click", function(){ loadDemo("mech"); });'
    ev_new = ev_old + '\n  $("demoVideoBtn").addEventListener("click", function(){ loadDemo("video"); });'

    hunks = [
        ("H1-DEMOS-video", '  sample_hd: "', f'  video: "{b64}",\n  sample_hd: "'),
        ("H2-button-and-video-ui", btn_old, btn_new),
        ("H3-loadDemo-video-branch", demo_old, demo_new),
        ("H4-event-binding", ev_old, ev_new),
    ]
    out = src
    for tag, old, new in hunks:
        out = apply_once(out, old, new, tag)
    return src, out, b64, hunks


def main() -> None:
    src, out, b64, hunks = build()
    raw_out = out.replace("\n", "\r\n").encode("utf-8")

    # 反向移除四处 hunk → 逐字节还原 mech 源（LF 空间比较）
    back = out
    for tag, old, new in reversed(hunks):
        assert back.count(new) == 1, f"reverse {tag}: 新增块不唯一"
        back = back.replace(new, old, 1)
    assert back == src, "反向移除四处 hunk 后未能逐字节还原 mech 源"

    if OUT.exists():
        existing = OUT.read_bytes()
        assert existing == raw_out, f"既有 {OUT} 内容不同，拒绝覆盖"
        print(f"[OK] 既有输出字节一致，未改写：{OUT.name}")
    else:
        OUT.write_bytes(raw_out)
        print(f"[OK] 写入 viewer/sif_viewer_video.html = {len(raw_out)} B")

    assert b64 == base64.b64encode(SIF.read_bytes()).decode("ascii")
    print(f"[OK] 注入 base64 长度={len(b64)}；mech 源 SHA256={SRC_SHA} 未变")
    print(f"[OK] 反向移除 4 处 hunk 后逐字节等于 mech 源（叠加不覆盖证据）")
    print(f"[OK] sif_viewer_video.html SHA256 = {sha(raw_out)}")
    print(f"[OK] timestamp = {now_iso()}")


if __name__ == "__main__":
    main()
