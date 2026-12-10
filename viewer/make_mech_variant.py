# -*- coding: utf-8 -*-
"""T23: 从 viewer/sif_viewer_hd.html 精确派生 sif_viewer_mech.html。

四处 hunk：DEMOS.mech、第四个按钮、loadDemo 标签分支、事件绑定。
在 LF 空间处理，写回时转 CRLF（与源文件行尾一致）；不改动源 HTML 一个字节；
反向替换可逐字节还原源文件的特性作为证据。
运行：python viewer/make_mech_variant.py
"""
from __future__ import annotations

import base64
import hashlib
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
SRC = ROOT / "viewer" / "sif_viewer_hd.html"
OUT = ROOT / "viewer" / "sif_viewer_mech.html"
SIF = ROOT / "demo" / "sample_mech.sif"

SRC_SHA = "6051ebe3f30203673255033995ab70b7bbfe46079757387770947c201fa655b0"
MECH_SHA = "b0b473c9edfd0a53cf93aef0e42b1dd1a73a14e592105cbceab2bbb9cd287857"


def apply_once(text: str, old: str, new: str, tag: str) -> str:
    assert text.count(old) == 1, f"{tag}: 期望唯一锚点，实得 {text.count(old)} 处"
    return text.replace(old, new, 1)


def main() -> None:
    raw = SRC.read_bytes()
    assert hashlib.sha256(raw).hexdigest() == SRC_SHA, "源 HTML 哈希不符"
    # 归一到 LF 空间（源文件全 CRLF）
    src = raw.decode("utf-8").replace("\r\n", "\n")
    assert "\r" not in src
    sif_bytes = SIF.read_bytes()
    assert hashlib.sha256(sif_bytes).hexdigest() == MECH_SHA, "sample_mech.sif 哈希不符"
    b64 = base64.b64encode(sif_bytes).decode("ascii")
    out = src

    # hunk 1: DEMOS 增加 mech 项（插在 sample_hd 行之前；sample_hd 原为末项无逗号，
    # 若插在其后会缺逗号 → 语法错误。插在前面并自带逗号，保持 sample_hd 仍为末项。）
    anchor = '  sample_hd: "'
    assert out.count(anchor) == 1
    line_start = out.index(anchor)
    out = out[:line_start] + f'  mech: "{b64}",\n' + out[line_start:]

    # hunk 2: 第四个按钮
    btn_old = '      <button class="btn ghost sm" id="demoHdBtn">加载 sample_hd.sif（512×512 高清）</button>'
    btn_new_line = '      <button class="btn ghost sm" id="demoMechBtn">加载 sample_mech.sif（机械主题）</button>'
    out = apply_once(out, btn_old, btn_old + "\n" + btn_new_line, "H2-btn")

    # hunk 3: loadDemo 标签分支
    lab_old = '    var label = key === "sample_hd" ? "demo/sample_hd.sif（512×512 高清/示例虚构）" : (key === "sample" ? "demo/sample.sif" : "demo/sample_ai.sif")+"（内置示例/虚构）";'
    lab_new = '    var label = key === "sample_hd" ? "demo/sample_hd.sif（512×512 高清/示例虚构）" : (key === "mech" ? "demo/sample_mech.sif（机械主题/示例虚构）" : (key === "sample" ? "demo/sample.sif" : "demo/sample_ai.sif"))+"（内置示例/虚构）";'
    out = apply_once(out, lab_old, lab_new, "H3-label")

    # hunk 4: 事件绑定
    ev_old = '  $("demoHdBtn").addEventListener("click", function(){ loadDemo("sample_hd"); });'
    ev_new_line = '  $("demoMechBtn").addEventListener("click", function(){ loadDemo("mech"); });'
    out = apply_once(out, ev_old, ev_old + "\n" + ev_new_line, "H4-event")

    assert not OUT.exists(), f"拒绝覆盖既有文件：{OUT}"
    OUT.write_bytes(out.replace("\n", "\r\n").encode("utf-8"))
    print(f"[OK] 写入 viewer/sif_viewer_mech.html = {OUT.stat().st_size} B")

    # 反向去掉四处新增 → 逐字节还原源（LF 空间比较）
    back = out.replace(f'  mech: "{b64}",\n', "", 1)
    back = back.replace("\n" + btn_new_line, "", 1)
    back = back.replace(lab_new, lab_old, 1)
    back = back.replace("\n" + ev_new_line, "", 1)
    assert back == src, "反向替换未能逐字节还原源 HTML"
    print("[OK] 反向移除四处 hunk 后逐字节等于 HD 版源（叠加不覆盖证据）")

    assert b64 == base64.b64encode(SIF.read_bytes()).decode("ascii")
    print(f"[OK] 注入 base64 长度={len(b64)}；SHA256(源)={SRC_SHA} 未变")
    print(f"[OK] sif_viewer_mech.html SHA256 = {hashlib.sha256(OUT.read_bytes()).hexdigest()}")


if __name__ == "__main__":
    main()
