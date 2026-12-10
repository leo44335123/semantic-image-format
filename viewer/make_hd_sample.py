# -*- coding: utf-8 -*-
"""T17: 从 demo/semantic.json + demo/base512.png 可复现派生 512x512 高清 SIF 示例。

读磁盘 injection，不手写 base64 / 哈希；不修改任何既有文件。
运行：python viewer/make_hd_sample.py
"""
from __future__ import annotations

import copy
import hashlib
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "src"))

from sif_core import decode_bytes, encode_bytes, validate_semantic  # noqa: E402

EXPECTED_BASE512_SHA = "59ecdd0e9a6d35f5f2d5f5ec06bb0ea896e349f81174905553f40203af42584c"
SCALE = 8

HD_NOTICE = {
    "data_status": "示例/虚构",
    "note": (
        "本文件为 demo/semantic.json 的 512×512 高清派生示例；"
        "底图 base512.png 是 base.png 的 8 倍最近邻放大，"
        "coords_norm 原样复用、coords_px 精确 ×8；"
        "所有识别字段仍为示例/虚构，不代表真实 AI 识别结果。"
    ),
    "derived_from": "demo/semantic.json",
}


def all_bboxes(semantic: dict):
    """按稳定顺序 yield 所有 bbox_2d（3 objects + 2 OCR）。"""
    for obj in semantic["objects"]:
        yield obj["id"], obj["bbox_2d"]
    for item in semantic["ocr"]["texts"]:
        yield item["id"], item["bbox_2d"]


def main() -> None:
    src_path = ROOT / "demo" / "semantic.json"
    img_path = ROOT / "demo" / "base512.png"
    out_json = ROOT / "demo" / "semantic_hd.json"
    out_sif = ROOT / "demo" / "sample_hd.sif"

    original = json.loads(src_path.read_bytes().decode("utf-8"))
    baseline = copy.deepcopy(original)
    image_bytes = img_path.read_bytes()
    sha = hashlib.sha256(image_bytes).hexdigest()
    assert sha == EXPECTED_BASE512_SHA, f"base512.png SHA256 不符: {sha}"
    print(f"[OK] base512.png SHA256 实测 = {sha}")

    # image_ref 三项更新（format 原样保留）
    original["image_ref"]["width"] = 512
    original["image_ref"]["height"] = 512
    original["image_ref"]["sha256"] = sha
    original["image_ref"]["uri"] = "demo/base512.png"

    # coords_px 精确 ×8；coords_norm 一个字节都不改
    bbox_ids = []
    px_count = 0
    for ident, bbox in all_bboxes(original):
        old_px = list(bbox["coords_px"])
        old_norm = copy.deepcopy(bbox["coords_norm"])
        new_px = [round(v * SCALE) for v in old_px]
        assert all(isinstance(v, int) and v == round(o * SCALE) for v, o in zip(new_px, old_px))
        bbox["coords_px"] = new_px
        assert bbox["coords_norm"] == old_norm
        bbox_ids.append(ident)
        px_count += len(new_px)
        print(f"[OK] {ident}: coords_px {old_px} -> {new_px}; coords_norm 原样")

    # 深比较：派生前后所有 coords_norm 完全相等（按 id 对齐）
    orig_boxes = dict(all_bboxes(baseline))
    for ident, bbox in all_bboxes(original):
        assert bbox["coords_norm"] == orig_boxes[ident]["coords_norm"], ident
    assert len(bbox_ids) == 5, f"bbox 数量应为 5，实得 {len(bbox_ids)}"
    print(f"[OK] coords_norm 深比较相等：{len(bbox_ids)} 个 bbox / {px_count} 个 coords_px 已 ×8")

    # extensions 追加 x_hd_notice，x_demo_notice 与其余语义字段原样
    assert "x_hd_notice" not in original["extensions"]
    original["extensions"]["x_hd_notice"] = copy.deepcopy(HD_NOTICE)
    assert original["extensions"]["x_demo_notice"] == baseline["extensions"]["x_demo_notice"]
    for key in ("schema_version", "semantic_id", "provenance", "caption",
                "visual_style", "spatial_relations", "depth"):
        assert original[key] == baseline[key], key
    # objects / ocr 内含 coords_px 改动，逐字段核对其余内容
    for (oid, new_box), (_, old_box) in zip(all_bboxes(original), all_bboxes(baseline)):
        assert new_box["format"] == old_box["format"]
        assert new_box["coords_norm"] == old_box["coords_norm"]
    assert [o["id"] for o in original["objects"]] == [o["id"] for o in baseline["objects"]]
    assert [o["category"] for o in original["objects"]] == [o["category"] for o in baseline["objects"]]
    assert [o["confidence"] for o in original["objects"]] == [o["confidence"] for o in baseline["objects"]]
    assert [o.get("attributes") for o in original["objects"]] == [o.get("attributes") for o in baseline["objects"]]
    assert original["ocr"]["detected_languages"] == baseline["ocr"]["detected_languages"]
    for new_t, old_t in zip(original["ocr"]["texts"], baseline["ocr"]["texts"]):
        for k in ("id", "content", "language", "confidence", "text_type"):
            assert new_t[k] == old_t[k], (k, new_t["id"])
    print("[OK] caption/类别/置信度/OCR/风格/关系/depth/x_demo_notice 原样保留")

    errors = validate_semantic(original)
    assert errors == [], f"validate_semantic 报错: {errors}"
    print("[OK] validate_semantic(semantic_hd.json) = []")

    # 保持源文件风格：CRLF、indent=2、无文件末尾换行
    text = json.dumps(original, ensure_ascii=False, indent=2).replace("\n", "\r\n")
    out_json.write_bytes(text.encode("utf-8"))
    assert json.loads(out_json.read_bytes().decode("utf-8")) == original
    print(f"[OK] 写入 {out_json.relative_to(ROOT)} = {out_json.stat().st_size} B")

    # 用真实核心编码，并落盘
    sif_bytes = encode_bytes(image_bytes, original)
    out_sif.write_bytes(sif_bytes)
    print(f"[OK] 写入 {out_sif.relative_to(ROOT)} = {out_sif.stat().st_size} B")

    # 从磁盘回读再用 decode_bytes 反查
    decoded_image, decoded_semantic = decode_bytes(out_sif.read_bytes())
    assert decoded_image == img_path.read_bytes(), "底图字节不一致"
    assert decoded_semantic == json.loads(out_json.read_bytes().decode("utf-8")), "语义层深比较不一致"
    assert validate_semantic(decoded_semantic) == []
    assert decoded_semantic["image_ref"]["width"] == 512
    assert decoded_semantic["image_ref"]["height"] == 512
    assert len(list(all_bboxes(decoded_semantic))) == 5
    print("[OK] decode_bytes 反查：底图逐字节相等 / 语义深比较相等 / 512x512 / 5 个 bbox / schema 合法")
    print(f"[OK] sample_hd.sif SHA256 = {hashlib.sha256(out_sif.read_bytes()).hexdigest()}")


if __name__ == "__main__":
    main()
