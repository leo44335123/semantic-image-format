# -*- coding: utf-8 -*-
"""视频版查看器独立静态核验：基线哈希、反向 hunk 还原、DEMOS base64、Node 语法、零网络。"""
from __future__ import annotations

import base64
import hashlib
import importlib.util
import json
import re
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
QA = Path(__file__).resolve().parent

CHECKS: dict[str, bool] = {}
EV: dict = {}

BASELINES = {
    "src/sif_core.py": "e7d8962fdf4c99706558b8c8ee056ef68ae5888bde5ca49051a4c5bd94f69eed",
    "src/sif_video.py": "65a41cd5afa670633a27979e8e7ca171ca6894c79c1f472b1e22e6a51c4813cd",
    "src/sif_video_cli.py": "0c59c6c7be6adb6cf3774004ea350a489d9e87df44bc6ac3c791b5f3c915007b",
    "demo/sample_video.sif": "16440f2729b84cd79692bbbdab4beff20b03daa10e8384a506bf347c6c9f5884",
    "viewer/sif_viewer_mech.html": "1d658919bfe7fc01a64fde52215e9c984720a84ef4c9a98e359414d2b713338b",
    "viewer/sif_viewer_hd.html": "6051ebe3f30203673255033995ab70b7bbfe46079757387770947c201fa655b0",
}


def sha(raw: bytes) -> str:
    return hashlib.sha256(raw).hexdigest()


def now_iso() -> str:
    return subprocess.check_output(["date", "-Iseconds"], text=True).strip()


def load_builder():
    path = ROOT / "viewer" / "make_video_variant.py"
    spec = importlib.util.spec_from_file_location("make_video_variant", path)
    assert spec and spec.loader
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


def main() -> None:
    # C1 基线哈希（既有文件一个字节都不能改）
    mismatches = []
    actual = {}
    for rel, expected in BASELINES.items():
        got = sha((ROOT / rel).read_bytes())
        actual[rel] = got
        if got != expected:
            mismatches.append({"file": rel, "expected": expected, "got": got})
    CHECKS["C1_baselines_unchanged"] = not mismatches
    EV["baseline_mismatches"] = mismatches
    EV["baseline_sha256"] = actual

    # C2 用派生脚本重建并比对磁盘输出；反向移除 4 处 hunk 逐字节还原 mech 源
    mod = load_builder()
    src, out, b64, hunks = mod.build()
    expected_raw = out.replace("\n", "\r\n").encode("utf-8")
    video_raw = (ROOT / "viewer" / "sif_viewer_video.html").read_bytes()
    CHECKS["C2_generated_matches_disk"] = video_raw == expected_raw
    back = out
    reverse_ok = len(hunks) == 4
    for tag, old, new in reversed(hunks):
        if back.count(new) != 1:
            reverse_ok = False
            break
        back = back.replace(new, old, 1)
    reverse_ok = reverse_ok and back == src
    CHECKS["C3_reverse_4_hunks_restores_mech"] = reverse_ok
    EV["hunks"] = [h[0] for h in hunks]
    EV["generated_sha256"] = sha(video_raw)
    EV["mech_source_sha256"] = sha((ROOT / "viewer" / "sif_viewer_mech.html").read_bytes())

    # C4 DEMOS.video base64 与磁盘 sample_video.sif 逐字节一致
    html = video_raw.decode("utf-8").replace("\r\n", "\n")
    m = re.search(r'\n  video: "([A-Za-z0-9+/=]+)",\n', html)
    injected = base64.b64decode(m.group(1)) if m else b""
    disk_sif = (ROOT / "demo" / "sample_video.sif").read_bytes()
    CHECKS["C4_demos_video_matches_disk"] = bool(m) and injected == disk_sif and m.group(1) == b64
    EV["video_b64_len"] = len(m.group(1)) if m else 0
    EV["sif_bytes"] = len(disk_sif)

    # C5 五个按钮、事件绑定、视频 UI 与视频语义代码齐全
    markers = (
        'id="demoBtn"', 'id="demoAiBtn"', 'id="demoHdBtn"', 'id="demoMechBtn"', 'id="demoVideoBtn"',
        'loadDemo("video")', 'video/mp4', 'id="sifVideo"', 'id="videoScenes"', 'id="secVideoSemantics"',
        'x_video_semantics', 'readU32BE', 'crc32(payload)', 'decodeSIF(bytes)',
    )
    hits = {x: x in html for x in markers}
    CHECKS["C5_video_ui_and_bindings"] = all(hits.values()) and html.count("<video ") == 1
    EV["markers"] = hits

    # C6 Node 语法检查（抽取唯一 script）
    scripts = re.findall(r"<script>(.*?)</script>", html, re.S)
    js = QA / "extracted.js"
    js.write_text(scripts[0], encoding="utf-8")
    nr = subprocess.run(["node", "--check", str(js)], capture_output=True, text=True)
    CHECKS["C6_node_syntax"] = len(scripts) == 1 and nr.returncode == 0
    EV["node_check"] = {"scripts": len(scripts), "exit": nr.returncode, "stderr": nr.stderr[:300]}

    # C7 零网络请求标记
    net_markers = ["fetch(", "XMLHttpRequest", "https://", "http://", "<script src", 'type="module"', "WebSocket", "sendBeacon"]
    net_hits = [x for x in net_markers if x in html]
    CHECKS["C7_no_network_markers"] = not net_hits
    EV["network_hits"] = net_hits

    out_obj = {
        "timestamp": now_iso(),
        "checks": CHECKS,
        "checks_total": len(CHECKS),
        "checks_passed": sum(1 for v in CHECKS.values() if v),
        "evidence": EV,
    }
    (QA / "logs").mkdir(parents=True, exist_ok=True)
    (QA / "logs" / "static.json").write_text(json.dumps(out_obj, ensure_ascii=False, indent=2), encoding="utf-8")
    for k, v in CHECKS.items():
        print(("PASS " if v else "FAIL ") + k)
    print(f"CHECKS_TOTAL={len(CHECKS)} CHECKS_PASSED={out_obj['checks_passed']}")
    ok = all(CHECKS.values())
    print("STATIC_EXIT=" + ("0" if ok else "1"))
    sys.exit(0 if ok else 1)


if __name__ == "__main__":
    main()
