# -*- coding: utf-8 -*-
"""QA-T23 独立静态核验：基线不变、selftest、解码往返、DEMOS base64 一致、Node 语法、无网络。"""
from __future__ import annotations

import base64
import hashlib
import json
import re
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "src"))
from sif_core import decode_bytes, validate_semantic  # noqa: E402

CHECKS: dict[str, bool] = {}
EV: dict = {}

BASELINES = {
    "src/sif_core.py": "e7d8962fdf4c99706558b8c8ee056ef68ae5888bde5ca49051a4c5bd94f69eed",
    "src/sif_cli.py": "bf0f739178f29bc7a154e11a0b152e3fa7f93c098a6fe3211c0078c6d344e496",
    "src/selftest.py": "e7f5e241d604da6e423c9c212e0070f128c4c6f8aa86214b41d70481860a14f8",
    "SPEC.md": "f8a5260c806ccd5009248a00f60bce61ca353a48243eaec2c55daa89cd42c61e",
    "demo/sample.sif": "4aec4bc1d8463a892a2b241f0c3a9862d0e2c9d4c1fda981dab7c6e977dcb508",
    "demo/sample_ai.sif": "b73b0838e83921e549e74b7a14f2891a1a230f541b61d12475dc0cb317c9677b",
    "demo/sample_hd.sif": "1051537774e7b5369d100659d6dc0df83fb4cb477269be144f66a4a7fe175363",
    "viewer/sif_viewer.html": "cecb16a116fe49cc33ed3803fbe93a99893194d7daed785f491cec807bbfecf3",
    "viewer/sif_viewer_panel.html": "",  # 记录但以磁盘实测为准
    "viewer/sif_viewer_hd.html": "6051ebe3f30203673255033995ab70b7bbfe46079757387770947c201fa655b0",
}
FROZEN = {
    "demo/base_mech.png": "ec06d806ff6cf3f229deb439ec965dae12261364341969da412c25ea4d977aa2",
    "demo/semantic_mech.json": None,
    "demo/sample_mech.sif": "b0b473c9edfd0a53cf93aef0e42b1dd1a73a14e592105cbceab2bbb9cd287857",
    "viewer/sif_viewer_mech.html": "1d658919bfe7fc01a64fde52215e9c984720a84ef4c9a98e359414d2b713338b",
}


def sha(p: Path) -> str:
    return hashlib.sha256(p.read_bytes()).hexdigest()


def main() -> None:
    # C1 基线哈希（有权威值的逐字比对）
    mismatches = []
    for rel, expected in BASELINES.items():
        p = ROOT / rel
        got = sha(p)
        if expected and got != expected:
            mismatches.append({"file": rel, "expected": expected, "got": got})
    CHECKS["C1_baselines_unchanged"] = not mismatches
    EV["baseline_mismatches"] = mismatches

    # C2 selftest 47 PASS
    r = subprocess.run([sys.executable, "src/selftest.py"], cwd=ROOT, capture_output=True, text=True)
    npass = r.stdout.count("[PASS]")
    nfail = r.stdout.count("[FAIL]")
    CHECKS["C2_selftest_47_pass"] = r.returncode == 0 and npass == 47 and nfail == 0
    EV["selftest"] = {"exit": r.returncode, "pass": npass, "fail": nfail}

    # C3 新 SIF 解码往返 + schema + 内容
    sif = (ROOT / "demo/sample_mech.sif").read_bytes()
    img, sem = decode_bytes(sif)
    CHECKS["C3_decode_roundtrip"] = (
        sha(ROOT / "demo/base_mech.png") == hashlib.sha256(img).hexdigest()
        and sem == json.loads((ROOT / "demo/semantic_mech.json").read_bytes().decode("utf-8"))
        and validate_semantic(sem) == []
        and len(sem["objects"]) == 4 and len(sem["ocr"]["texts"]) == 2
        and sem["image_ref"]["width"] == 512 and sem["image_ref"]["height"] == 512
    )
    EV["decode"] = {"objects": len(sem["objects"]), "ocr": len(sem["ocr"]["texts"]),
                    "caption_short": sem["caption"]["short"]}

    # C4 查看器 DEMOS.mech base64 与磁盘逐字节一致
    html = (ROOT / "viewer/sif_viewer_mech.html").read_bytes().decode("utf-8").replace("\r\n", "\n")
    m = re.search(r'\n  mech: "([A-Za-z0-9+/=]+)",\n', html)
    injected = base64.b64decode(m.group(1)) if m else b""
    CHECKS["C4_demos_mech_matches_disk"] = bool(m) and injected == sif
    EV["mech_b64_len"] = len(m.group(1)) if m else 0

    # C5 四个按钮 + 事件绑定齐全
    CHECKS["C5_four_buttons_and_binding"] = all(x in html for x in (
        'id="demoBtn"', 'id="demoAiBtn"', 'id="demoHdBtn"', 'id="demoMechBtn"',
        'loadDemo("mech")', '机械主题/示例虚构'))

    # C6 Node 语法检查（抽取唯一 script）
    scripts = re.findall(r"<script>(.*?)</script>", html, re.S)
    js = ROOT / "demo/_qa_mech" / "extracted.js"
    js.write_text(scripts[0], encoding="utf-8")
    nr = subprocess.run(["node", "--check", str(js)], capture_output=True, text=True)
    CHECKS["C6_node_syntax"] = len(scripts) == 1 and nr.returncode == 0
    EV["node_check"] = {"scripts": len(scripts), "exit": nr.returncode, "stderr": nr.stderr[:300]}

    # C7 无网络请求标记
    net_markers = ["fetch(", "XMLHttpRequest", "https://", "http://", "<script src", "type=\"module\"", "WebSocket", "sendBeacon"]
    hits = [x for x in net_markers if x in html]
    CHECKS["C7_no_network"] = not hits
    EV["network_hits"] = hits

    # C8 冻结文件哈希落盘一致
    fz_mis = []
    for rel, expected in FROZEN.items():
        got = sha(ROOT / rel)
        if expected and got != expected:
            fz_mis.append({"file": rel, "expected": expected, "got": got})
    CHECKS["C8_frozen_hashes"] = not fz_mis
    EV["frozen_mismatches"] = fz_mis

    out = {"checks": CHECKS, "evidence": EV}
    (ROOT / "demo/_qa_mech/logs/static.json").write_text(json.dumps(out, ensure_ascii=False, indent=2), encoding="utf-8")
    for k, v in CHECKS.items():
        print(("PASS " if v else "FAIL ") + k)
    ok = all(CHECKS.values())
    print("STATIC_EXIT=" + ("0" if ok else "1"))
    sys.exit(0 if ok else 1)


if __name__ == "__main__":
    main()
