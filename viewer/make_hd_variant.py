# -*- coding: utf-8 -*-
"""T17: 从 viewer/sif_viewer_panel.html 精确派生 sif_viewer_hd.html。

四处改动，每处先断言锚点出现次数；任一锚点不唯一立即报错退出。
不改 Base64 粘贴区 / 三错误态 / bbox 渲染 / 意图路由。
运行：python viewer/make_hd_variant.py
"""
from __future__ import annotations

import base64
import difflib
import hashlib
import re
import subprocess
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
PANEL = ROOT / "viewer" / "sif_viewer_panel.html"
HD = ROOT / "viewer" / "sif_viewer_hd.html"
SIF = ROOT / "demo" / "sample_hd.sif"


def replace_once(data: bytes, old: bytes, new: bytes, label: str) -> bytes:
    count = data.count(old)
    if count != 1:
        raise SystemExit(f"[FAIL] 锚点 {label} 出现 {count} 次（要求恰好 1 次），已中止")
    print(f"[OK] 锚点唯一: {label} (count=1)")
    return data.replace(old, new, 1)


def main() -> None:
    src = PANEL.read_bytes()
    work = src
    b64 = base64.b64encode(SIF.read_bytes()).decode("ascii")

    # ---- 改动 1：demoAiBtn 之后插入第三个按钮 ----
    a1 = '      <button class="btn ghost sm" id="demoAiBtn">加载 sample_ai.sif（含 AI 意图）</button>\r\n'.encode()
    b1 = a1 + '      <button class="btn ghost sm" id="demoHdBtn">加载 sample_hd.sif（512×512 高清）</button>\r\n'.encode()
    work = replace_once(work, a1, b1, "1/4 demoAiBtn 按钮行")

    # ---- 改动 2：DEMOS 追加 sample_hd（base64 从磁盘注入）----
    pat = re.compile(rb'^  sample_ai: "[A-Za-z0-9+/=]+"\r\n', re.MULTILINE)
    hits = pat.findall(work)
    if len(hits) != 1:
        raise SystemExit(f"[FAIL] 锚点 2/4 sample_ai DEMOS 行出现 {len(hits)} 次，已中止")
    print("[OK] 锚点唯一: 2/4 sample_ai DEMOS 行 (count=1)")
    old_line = hits[0]
    new_line = old_line[:-2] + b',\r\n  sample_hd: "' + b64.encode("ascii") + b'"\r\n'
    work = replace_once(work, old_line, new_line, "2/4 sample_ai DEMOS 行")

    # ---- 改动 3：loadDemo label 映射补 sample_hd 分支 ----
    a3 = '    var label = (key === "sample" ? "demo/sample.sif" : "demo/sample_ai.sif")+"（内置示例/虚构）";'.encode()
    b3 = ('    var label = key === "sample_hd" ? "demo/sample_hd.sif（512×512 高清/示例虚构）" : '
          '(key === "sample" ? "demo/sample.sif" : "demo/sample_ai.sif")+"（内置示例/虚构）";').encode()
    work = replace_once(work, a3, b3, "3/4 loadDemo label 映射")

    # ---- 改动 4：init 补 demoHdBtn 事件 ----
    a4 = '  $("demoAiBtn").addEventListener("click", function(){ loadDemo("sample_ai"); });\r\n'.encode()
    b4 = a4 + '  $("demoHdBtn").addEventListener("click", function(){ loadDemo("sample_hd"); });\r\n'.encode()
    work = replace_once(work, a4, b4, "4/4 init demoAiBtn 监听行")

    HD.write_bytes(work)
    out = HD.read_bytes()
    print(f"[OK] 写入 {HD.relative_to(ROOT)} = {len(out)} B")

    # ---- 反向重建严格证明：除四处外与面板版逐字节相同 ----
    back = out
    back = replace_once(back, b1, a1, "反向-1")
    back = replace_once(back, new_line, old_line, "反向-2")
    back = replace_once(back, b3, a3, "反向-3")
    back = replace_once(back, b4, a4, "反向-4")
    if back != src:
        raise SystemExit("[FAIL] 反向重建与面板版不一致：存在第五处改动")
    print("[OK] 反向重建逐字节等于 sif_viewer_panel.html（无第五处改动）")

    # ---- 差异行号清单 ----
    old_lines = src.decode("utf-8").splitlines(keepends=True)
    new_lines = out.decode("utf-8").splitlines(keepends=True)
    opcodes = [op for op in difflib.SequenceMatcher(None, old_lines, new_lines).get_opcodes() if op[0] != "equal"]
    print(f"[OK] difflib 非相等 hunk 数 = {len(opcodes)}（要求 4）")
    if len(opcodes) != 4:
        raise SystemExit(f"[FAIL] 差异 hunk 数为 {len(opcodes)}，不是 4")
    for i, (tag, i1, i2, j1, j2) in enumerate(opcodes, 1):
        print(f"  hunk{i}: {tag} 面板版行 {i1+1}-{i2} / HD 版行 {j1+1}-{j2}")

    # ---- 内嵌 base64 与磁盘 SIF 逐字节相等 ----
    m = re.search(rb'  sample_hd: "([A-Za-z0-9+/=]+)"\r\n', out)
    assert m and len(m.groups()) == 1, "未找到 sample_hd base64"
    embedded = base64.b64decode(m.group(1))
    disk = SIF.read_bytes()
    assert embedded == disk, "内嵌 base64 解码后与磁盘 sample_hd.sif 不一致"
    print(f"[OK] 内嵌 base64 解码 {len(embedded)} B == 磁盘 sample_hd.sif {len(disk)} B，逐字节相等")

    # ---- 面板通道锚点仍在 ----
    for anchor, expected in (("b64Panel", 1), ("b64Input", 3), ("b64LoadBtn", 2)):
        actual = out.decode("utf-8").count(anchor)
        assert actual == expected, f"{anchor}: {actual} != {expected}"
        print(f"[OK] 面板锚点 {anchor} = {actual}（与面板版相同）")

    # ---- node --check 抽取脚本语法 ----
    scripts = re.findall(rb"<script>(.*?)</script>", out, re.DOTALL)
    assert len(scripts) == 1, f"script 块数量 {len(scripts)}"
    with tempfile.NamedTemporaryFile(suffix=".js", delete=False) as tmp:
        tmp.write(scripts[0])
        tmp_name = tmp.name
    try:
        proc = subprocess.run(["node", "--check", tmp_name], capture_output=True, text=True)
        print(f"[OK] node --check 退出码 = {proc.returncode}; stderr={proc.stderr.strip()!r}")
        if proc.returncode != 0:
            raise SystemExit("[FAIL] node --check 未通过")
    finally:
        Path(tmp_name).unlink(missing_ok=True)

    print(f"[OK] HD HTML SHA256 = {hashlib.sha256(out).hexdigest()}")


if __name__ == "__main__":
    main()
