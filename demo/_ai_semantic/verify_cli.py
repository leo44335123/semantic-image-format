#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""T46 CLI 端到端核对：模型字段原样保留 + data_status/自报声明 + 底图字节一致。"""
import hashlib
import json
from pathlib import Path

HERE = Path(__file__).resolve().parent


def load(name):
    return json.loads((HERE / name).read_text(encoding="utf-8"))


def main():
    model = load("model_semantic.json")
    result = load("roundtrip_semantic.json")
    checks = []
    for key in ("caption", "objects", "faces", "ocr"):
        checks.append((f"model.{key}.verbatim", model.get(key) == result.get(key)))
    checks.append((
        "model.extensions.x_object_parts.verbatim",
        model["extensions"]["x_object_parts"] == result["extensions"]["x_object_parts"],
    ))
    ai = result["extensions"]["x_ai_encoding"]
    checks += [
        ("x_ai_encoding.version", ai.get("version") == "1.0.0"),
        ("x_ai_encoding.intent_type", ai.get("intent_type") == "generation_intent"),
        ("x_ai_encoding.data_status", ai.get("data_status") == "real"),
        ("generation_intent.prompt", ai["generation_intent"].get("prompt") == "机械齿轮徽章，铜色"),
        ("generation_intent.model", ai["generation_intent"].get("model") == {"name": "AnyVendorGen", "version": "2.0"}),
        ("self_report_notice", "非视觉检测结果" in ai.get("semantic_source_notice", "")),
        ("decode_instruction_notice", "不得作识别证据" in ai["decode_profile"].get("decode_instruction", "")),
        ("example_notice_null", ai.get("example_notice") is None),
        ("schema_version", result.get("schema_version") == "1.0.0"),
        ("image_ref.sha256_measured", result["image_ref"].get("sha256") == hashlib.sha256((HERE / "roundtrip_image.png").read_bytes()).hexdigest()),
        ("image.bytes", (HERE / "roundtrip_image.png").read_bytes() == (HERE.parent / "base.png").read_bytes()),
    ]
    out = {
        "checks": [{"field": name, "pass": ok} for name, ok in checks],
        "passed": sum(1 for _, ok in checks if ok),
        "total": len(checks),
        "all_pass": all(ok for _, ok in checks),
        "image_sha256": hashlib.sha256((HERE / "roundtrip_image.png").read_bytes()).hexdigest(),
    }
    (HERE / "cli_roundtrip.json").write_text(
        json.dumps(out, ensure_ascii=False, indent=2), encoding="utf-8"
    )
    print(json.dumps(out, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
