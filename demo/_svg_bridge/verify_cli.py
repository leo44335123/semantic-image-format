#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""CLI 端到端往返逐字段核对（纯标准库，数据来自真实落盘文件）。"""
import hashlib
import json
from pathlib import Path

HERE = Path(__file__).resolve().parent


def load(name):
    return json.loads((HERE / name).read_text(encoding="utf-8"))


def close(a, b):
    return abs(float(a) - float(b)) < 1e-9


def bbox(obj):
    return obj["bbox_2d"]["coords_norm"]


def compare(original, result, image_ok):
    checks = []
    oc, rc = original["caption"], result["caption"]
    for key in ("short", "detailed", "tags"):
        checks.append((f"caption.{key}", oc.get(key) == rc.get(key)))
    checks.append(("caption.confidence", close(oc["confidence"], rc["confidence"])))

    oo, ro = original.get("objects", []), result.get("objects", [])
    checks.append(("objects.count", len(oo) == len(ro)))
    for i, (a, b) in enumerate(zip(oo, ro)):
        for key in ("id", "category", "attributes"):
            checks.append((f"objects[{i}].{key}", a.get(key) == b.get(key)))
        checks.append((f"objects[{i}].confidence", close(a["confidence"], b["confidence"])))
        checks.append((f"objects[{i}].bbox_2d.coords_norm",
                       all(close(x, y) for x, y in zip(bbox(a), bbox(b)))))

    fo, fr = original.get("faces", []), result.get("faces", [])
    checks.append(("faces.count", len(fo) == len(fr)))

    to = original.get("ocr", {}).get("texts", [])
    tr = result.get("ocr", {}).get("texts", [])
    checks.append(("ocr.texts.count", len(to) == len(tr)))
    for i, (a, b) in enumerate(zip(to, tr)):
        for key in ("id", "content", "language"):
            checks.append((f"ocr.texts[{i}].{key}", a.get(key) == b.get(key)))
        checks.append((f"ocr.texts[{i}].confidence", close(a["confidence"], b["confidence"])))
        checks.append((f"ocr.texts[{i}].bbox_2d.coords_norm",
                       all(close(x, y) for x, y in zip(bbox(a), bbox(b)))))

    checks.append(("image.bytes", image_ok))
    ext = result.get("extensions", {}).get("x_svg_roundtrip", {})
    checks.append(("extensions.x_svg_roundtrip.schema", ext.get("schema") == "sif-svg-v1"))
    checks.append(("extensions.x_svg_roundtrip.direction", ext.get("direction") == "import"))
    return checks


def main():
    original = load("cli_original.json")
    out = {}
    for label, sem_name, png_name in [
        ("embedded", "cli_back_embedded.json", "cli_back_embedded.png"),
        ("explicit", "cli_back_explicit.json", "cli_back_explicit.png"),
    ]:
        result = load(sem_name)
        image_ok = ((HERE / "cli_original.png").read_bytes()
                    == (HERE / png_name).read_bytes())
        checks = compare(original, result, image_ok)
        original_sha = hashlib.sha256((HERE / "cli_original.png").read_bytes()).hexdigest()
        out[label] = {
            "checks": [{"field": name, "pass": ok} for name, ok in checks],
            "passed": sum(1 for _, ok in checks if ok),
            "total": len(checks),
            "image_sha256": original_sha,
            "image_bytes_match": image_ok,
        }
    out["all_pass"] = all(v["passed"] == v["total"] for k, v in out.items() if k != "all_pass")
    (HERE / "cli_roundtrip.json").write_text(
        json.dumps(out, ensure_ascii=False, indent=2), encoding="utf-8"
    )
    print(json.dumps(out, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
