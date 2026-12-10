# -*- coding: utf-8 -*-
"""C6: independently prove HD HTML is a 4-hunk additive derivation of the panel version."""
from __future__ import annotations

import difflib
import json
import re
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
PANEL = ROOT / "viewer" / "sif_viewer_panel.html"
HD = ROOT / "viewer" / "sif_viewer_hd.html"
OUT = ROOT / "demo" / "_qa_hd" / "logs" / "c6.json"

A1 = '      <button class="btn ghost sm" id="demoAiBtn">加载 sample_ai.sif（含 AI 意图）</button>\r\n'.encode()
B1 = A1 + '      <button class="btn ghost sm" id="demoHdBtn">加载 sample_hd.sif（512×512 高清）</button>\r\n'.encode()
A3 = '    var label = (key === "sample" ? "demo/sample.sif" : "demo/sample_ai.sif")+"（内置示例/虚构）";'.encode()
B3 = ('    var label = key === "sample_hd" ? "demo/sample_hd.sif（512×512 高清/示例虚构）" : '
      '(key === "sample" ? "demo/sample.sif" : "demo/sample_ai.sif")+"（内置示例/虚构）";').encode()
A4 = '  $("demoAiBtn").addEventListener("click", function(){ loadDemo("sample_ai"); });\r\n'.encode()
B4 = A4 + '  $("demoHdBtn").addEventListener("click", function(){ loadDemo("sample_hd"); });\r\n'.encode()
LINE_AI = re.compile(rb'^  sample_ai: "[A-Za-z0-9+/=]+",?\r\n', re.MULTILINE)
LINE_HD = re.compile(rb'^  sample_hd: "[A-Za-z0-9+/=]+"\r\n', re.MULTILINE)


def one(data: bytes, needle: bytes, label: str) -> None:
    n = data.count(needle)
    print(f"anchor[{label}] count={n} (require 1)")
    if n != 1:
        raise AssertionError(f"{label}: count={n}")


def main() -> int:
    src = PANEL.read_bytes()
    hd = HD.read_bytes()
    checks = {}
    back = hd
    one(back, B1, "HD button line")
    back = back.replace(B1, A1, 1)
    ai_panel = LINE_AI.findall(src)
    ai_hd = LINE_AI.findall(hd)
    hd_line = LINE_HD.findall(hd)
    print(f"DEMOS lines panel_ai={len(ai_panel)} hd_ai={len(ai_hd)} hd_hd={len(hd_line)}")
    checks["demos_lines_unique"] = len(ai_panel) == len(ai_hd) == len(hd_line) == 1
    if not checks["demos_lines_unique"]:
        print("C6_EXIT=1")
        return 1
    back = back.replace(ai_hd[0] + hd_line[0], ai_panel[0], 1)
    one(back, B3, "loadDemo label")
    back = back.replace(B3, A3, 1)
    one(back, B4, "init listener")
    back = back.replace(B4, A4, 1)
    checks["reverse_rebuild_byte_equal"] = (back == src)
    print(f"reverse_rebuild_byte_equal={checks['reverse_rebuild_byte_equal']} "
          f"panel={len(src)}B hd={len(hd)}B rebuilt={len(back)}B")

    old_lines = src.decode("utf-8").splitlines(keepends=True)
    new_lines = hd.decode("utf-8").splitlines(keepends=True)
    ops = [op for op in difflib.SequenceMatcher(None, old_lines, new_lines).get_opcodes()
           if op[0] != "equal"]
    print(f"non_equal_hunks={len(ops)} (require 4)")
    for i, (tag, i1, i2, j1, j2) in enumerate(ops, 1):
        print(f"  hunk{i}: {tag} panel_lines[{i1+1}..{i2}] hd_lines[{j1+1}..{j2}]")
    checks["hunks_exactly_4"] = len(ops) == 4

    ptext, htext = src.decode("utf-8"), hd.decode("utf-8")
    anchors = {}
    for a in ("b64Panel", "b64Input", "b64LoadBtn", "demoBtn", "demoAiBtn", "demoHdBtn"):
        anchors[a] = {"panel": ptext.count(a), "hd": htext.count(a)}
    print("anchors=" + json.dumps(anchors, ensure_ascii=False))
    checks["panel_anchors_preserved"] = (
        anchors["b64Panel"] == {"panel": 1, "hd": 1}
        and anchors["b64Input"] == {"panel": 3, "hd": 3}
        and anchors["b64LoadBtn"] == {"panel": 2, "hd": 2}
        and anchors["demoBtn"]["panel"] == anchors["demoBtn"]["hd"]
        and anchors["demoAiBtn"]["panel"] == anchors["demoAiBtn"]["hd"]
    )
    # 2 occurrences in HD are expected: the button id + the init listener.
    checks["hd_button_added_only"] = anchors["demoHdBtn"] == {"panel": 0, "hd": 2}

    all_ok = all(checks.values())
    OUT.write_text(json.dumps({
        "checks": checks,
        "hunks": [{"tag": o[0], "panel": [o[1] + 1, o[2]], "hd": [o[3] + 1, o[4]]} for o in ops],
        "anchors": anchors,
        "panel_sha256": __import__("hashlib").sha256(src).hexdigest(),
        "hd_sha256": __import__("hashlib").sha256(hd).hexdigest(),
    }, ensure_ascii=False, indent=2), encoding="utf-8")
    print("C6_EXIT=" + ("0" if all_ok else "1"))
    return 0 if all_ok else 1


if __name__ == "__main__":
    raise SystemExit(main())
