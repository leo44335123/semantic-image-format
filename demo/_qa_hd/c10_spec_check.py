# -*- coding: utf-8 -*-
"""C10: T17 manifest verification + R1-R5 / rule-table / boundary-statement audit."""
from __future__ import annotations

import json
import subprocess
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
SPEC = ROOT / "data" / "T17_HD示例规范.md"
MANIFEST = ROOT / "DELIVERABLES_T17.sha256"
BASE = ROOT / "demo" / "semantic.json"
HD = ROOT / "demo" / "semantic_hd.json"


def boxes(sem):
    out = []
    for o in sem.get("objects", []):
        out.append((o.get("id"), o["bbox_2d"]["coords_px"]))
    for t in sem.get("ocr", {}).get("texts", []):
        out.append((t.get("id"), t["bbox_2d"]["coords_px"]))
    return out


def main() -> int:
    spec = SPEC.read_text(encoding="utf-8")
    proc = subprocess.run(["sha256sum", "-c", "DELIVERABLES_T17.sha256"],
                          cwd=ROOT, capture_output=True, text=True)
    print(proc.stdout.strip())
    print(proc.stderr.strip())
    checks = {"manifest_6_ok": proc.returncode == 0 and proc.stdout.count(": OK") == 6}
    for r in ("R1", "R2", "R3", "R4", "R5"):
        checks[f"spec_{r}"] = f"| {r} |" in spec
    checks["boundary_8x_no_detail"] = "8× 像素放大不会增加真实细节" in spec
    checks["derived_rule_norm_unchanged"] = (
        "coords_norm" in spec and ("完全相同" in spec or "复用" in spec)
    )
    checks["derived_rule_px_times8"] = "round(v*8)" in spec

    base = json.loads(BASE.read_text(encoding="utf-8"))
    hd = json.loads(HD.read_text(encoding="utf-8"))
    bmap = dict(boxes(base))
    hmap = dict(boxes(hd))
    missing = []
    for bid, bp in bmap.items():
        hp = hmap.get(bid)
        compact = lambda v: json.dumps(v, separators=(",", ":"))
        row = f"| {bid} | `{compact(bp)}` | `{compact(hp)}` |"
        if hp is None or row not in spec:
            missing.append(row)
    checks["rule_table_matches_5_boxes"] = not missing and len(bmap) == 5
    print("missing_rule_rows=" + json.dumps(missing, ensure_ascii=False))
    print("C10_CHECKS=" + json.dumps(checks, ensure_ascii=False))
    (ROOT / "demo" / "_qa_hd" / "logs" / "c10.json").write_text(
        json.dumps({"checks": checks, "manifest_stdout": proc.stdout,
                    "missing_rule_rows": missing}, ensure_ascii=False, indent=2),
        encoding="utf-8")
    ok = all(checks.values())
    print("C10_EXIT=" + ("0" if ok else "1"))
    return 0 if ok else 1


if __name__ == "__main__":
    raise SystemExit(main())
