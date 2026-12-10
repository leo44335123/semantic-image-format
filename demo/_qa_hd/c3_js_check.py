# -*- coding: utf-8 -*-
"""C3: independent extraction + node --check + embedded base64 byte equality."""
from __future__ import annotations

import base64
import hashlib
import json
import re
import subprocess
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
QA = ROOT / "demo" / "_qa_hd"
HTML = ROOT / "viewer" / "sif_viewer_hd.html"
SIF = ROOT / "demo" / "sample_hd.sif"
OUT_JS = QA / "logs" / "hd_extracted.js"
OUT_JSON = QA / "logs" / "c3.json"


def main() -> int:
    raw = HTML.read_bytes()
    text = raw.decode("utf-8")
    scripts = re.findall(r"<script>(.*?)</script>", text, re.DOTALL)
    print(f"script_blocks={len(scripts)} (require 1)")
    if len(scripts) != 1:
        print("C3_EXIT=1")
        return 1
    OUT_JS.write_text(scripts[0], encoding="utf-8", newline="")
    proc = subprocess.run(["node", "--check", str(OUT_JS)], capture_output=True, text=True)
    print(f"node_check_exit={proc.returncode}")
    print(f"node_check_stderr={proc.stderr.strip()!r}")

    m = re.search(r'  sample_hd: "([A-Za-z0-9+/=]+)"', text)
    if not m:
        print("sample_hd literal not found")
        print("C3_EXIT=1")
        return 1
    embedded = base64.b64decode(m.group(1), validate=True)
    disk = SIF.read_bytes()
    same = embedded == disk
    print(f"embedded_len={len(embedded)} disk_len={len(disk)} byte_equal={same}")
    print(f"embedded_sha256={hashlib.sha256(embedded).hexdigest()}")
    print(f"disk_sha256={hashlib.sha256(disk).hexdigest()}")

    result = {
        "script_blocks": len(scripts),
        "node_check_exit": proc.returncode,
        "node_check_stderr": proc.stderr.strip(),
        "embedded_len": len(embedded),
        "disk_len": len(disk),
        "byte_equal": same,
        "embedded_sha256": hashlib.sha256(embedded).hexdigest(),
        "disk_sha256": hashlib.sha256(disk).hexdigest(),
        "extracted_js": str(OUT_JS.relative_to(ROOT)).replace("\\", "/"),
    }
    OUT_JSON.write_text(json.dumps(result, ensure_ascii=False, indent=2), encoding="utf-8")
    ok = len(scripts) == 1 and proc.returncode == 0 and same
    print("C3_EXIT=" + ("0" if ok else "1"))
    return 0 if ok else 1


if __name__ == "__main__":
    raise SystemExit(main())
