#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""公平对比：同一份典型 AI 语义，紧凑 JSON vs 等价 SVG(XML) 承载。
测量：UTF-8 体积、gzip 体积、解析耗时、字段提取耗时。
纯评估脚本，不读写 SIF 核心代码/测试。所有数值来自本机实跑。
"""
import json
import time
import gzip
import xml.etree.ElementTree as ET
from statistics import median
from pathlib import Path

HERE = Path(__file__).resolve().parent

# 典型 AI 语义夹具：provenance / image_ref / caption / objects / faces / ocr / extensions
SEM = {
    "schema_version": "1.0.0",
    "provenance": {
        "pipeline_name": "svg-eval",
        "pipeline_version": "1.0.0",
        "recognition_time": "2026-12-12T05:00:00+08:00",
        "models": [
            {"name": "detector", "version": "3.1", "task": "detection", "confidence_threshold": 0.5},
            {"name": "ocr", "version": "2.0", "task": "ocr", "confidence_threshold": 0.6},
        ],
    },
    "image_ref": {"width": 640, "height": 480, "format": "png",
                  "sha256": "622cbd8de1dc523f1285206e616f9694824fd3beea570a777c8c11c9ebfc708e"},
    "caption": {"short": "街景中的行人与车辆", "detailed": "一名行人与一辆汽车位于街道上，背景为建筑与天空，自然光照明。",
                "tags": ["street", "outdoor", "person", "vehicle"], "confidence": 0.92},
    "objects": [
        {"id": "o1", "category": "person", "confidence": 0.94,
         "bbox_2d": {"coords_norm": [0.12, 0.18, 0.34, 0.82], "format": "xyxy"},
         "attributes": ["head", "body", "hands", "feet"]},
        {"id": "o2", "category": "vehicle", "confidence": 0.89,
         "bbox_2d": {"coords_norm": [0.45, 0.40, 0.78, 0.70], "format": "xyxy"},
         "attributes": ["body", "wheels", "windows"]},
        {"id": "o3", "category": "building", "confidence": 0.81,
         "bbox_2d": {"coords_norm": [0.05, 0.05, 0.95, 0.45], "format": "xyxy"},
         "attributes": ["body", "roof", "windows"]},
        {"id": "o4", "category": "background", "confidence": 0.87,
         "bbox_2d": {"coords_norm": [0.0, 0.0, 1.0, 1.0], "format": "xyxy"},
         "attributes": ["scene_type", "background_elements", "lighting", "color_tone"]},
    ],
    "faces": [
        {"id": "f1", "confidence": 0.91,
         "bbox_2d": {"coords_norm": [0.15, 0.19, 0.24, 0.30], "format": "xyxy"},
         "attributes": ["glasses", "mouth", "ears", "hairstyle"]},
    ],
    "ocr": [
        {"text": "STOP", "confidence": 0.97, "bbox_2d": {"coords_norm": [0.6, 0.1, 0.7, 0.15], "format": "xyxy"}},
        {"text": "MAIN ST", "confidence": 0.88, "bbox_2d": {"coords_norm": [0.5, 0.72, 0.68, 0.77], "format": "xyxy"}},
    ],
    "extensions": {
        "x_object_parts": {
            "_dict_version": "1.0.0",
            "o1": {"category": "person", "parts": {"head": "present", "body": "present", "hands": "present", "feet": "present"}},
            "o2": {"category": "vehicle", "parts": {"body": "present", "wheels": "present"}},
        }
    },
}

# --- JSON：对齐 SIF 现有紧凑序列化口径 ---
json_text = json.dumps(SEM, separators=(",", ":"), ensure_ascii=False)

# --- SVG：把语义编码为 SVG 元素（data-* 属性 + title/desc/text），即"SVG 即语义"方案 ---
SVG_NS = "http://www.w3.org/2000/svg"

def esc(s):
    return (str(s).replace("&", "&amp;").replace("<", "&lt;")
            .replace(">", "&gt;").replace('"', "&quot;"))

def fmt_box(b):
    x0, y0, x1, y1 = b["coords_norm"]
    return f'x="{x0:.3f}" y="{y0:.3f}" width="{x1-x0:.3f}" height="{y1-y0:.3f}"'

def semantic_to_svg(s):
    out = [f'<svg xmlns="{SVG_NS}" viewBox="0 0 1 1" data-schema="{s["schema_version"]}">']
    # provenance 审计信息：用 metadata 承载（视觉无关，但语义等价必须保留）
    p = s["provenance"]
    models = ";".join(f'{m["name"]}@{m["version"]}:{m["task"]}:{m["confidence_threshold"]}'
                      for m in p["models"])
    out.append(f'<metadata id="provenance" data-pipeline="{esc(p["pipeline_name"])}" '
               f'data-version="{p["pipeline_version"]}" data-time="{p["recognition_time"]}" '
               f'data-models="{esc(models)}"/>')
    cap = s["caption"]
    out.append(f'<title>{esc(cap["short"])}</title>')
    out.append(f'<desc data-confidence="{cap["confidence"]}" data-tags="{esc(" ".join(cap["tags"]))}">'
               f'{esc(cap["detailed"])}</desc>')
    ir = s["image_ref"]
    out.append(f'<rect id="image_ref" x="0" y="0" width="1" height="1" '
               f'data-format="{ir["format"]}" data-width="{ir["width"]}" '
               f'data-height="{ir["height"]}" data-sha256="{ir["sha256"]}"/>')
    for o in s["objects"]:
        attrs = " ".join(o["attributes"])
        out.append(f'<rect id="{o["id"]}" data-category="{o["category"]}" '
                   f'data-confidence="{o["confidence"]}" data-attributes="{attrs}" {fmt_box(o["bbox_2d"])}/>')
    for f in s["faces"]:
        attrs = " ".join(f["attributes"])
        out.append(f'<rect id="{f["id"]}" data-category="face" '
                   f'data-confidence="{f["confidence"]}" data-attributes="{attrs}" {fmt_box(f["bbox_2d"])}/>')
    for i, t in enumerate(s["ocr"]):
        out.append(f'<text id="ocr{i}" data-confidence="{t["confidence"]}" '
                   f'x="{t["bbox_2d"]["coords_norm"][0]:.3f}" y="{t["bbox_2d"]["coords_norm"][1]:.3f}">'
                   f'{esc(t["text"])}</text>')
    # extensions.x_object_parts 也要落到 SVG 里，否则语义不等价
    for oid, entry in s["extensions"]["x_object_parts"].items():
        if oid == "_dict_version":
            continue
        parts = " ".join(f'{k}={v}' for k, v in entry["parts"].items())
        out.append(f'<metadata id="parts-{oid}" data-category="{entry["category"]}" data-parts="{esc(parts)}"/>')
    out.append("</svg>")
    return "".join(out)

svg_text = semantic_to_svg(SEM)

# --- 计时工具：预热 + 多次取中位数 ---
def bench(fn, n=20000, warm=2000):
    for _ in range(warm):
        fn()
    ts = []
    for _ in range(n):
        t0 = time.perf_counter_ns()
        fn()
        ts.append(time.perf_counter_ns() - t0)
    return median(ts) / 1000.0  # µs

# 解析
json_parse_us = bench(lambda: json.loads(json_text))
svg_parse_us = bench(lambda: ET.fromstring(svg_text))

# 字段提取：遍历 objects 取 category + bbox（等价工作量）
def json_extract():
    d = json.loads(json_text)
    return [(o["category"], o["bbox_2d"]["coords_norm"]) for o in d["objects"]]

def svg_extract():
    root = ET.fromstring(svg_text)
    return [(el.get("data-category"), (float(el.get("x")), float(el.get("y")),
             float(el.get("width")), float(el.get("height"))))
            for el in root.iter(f"{{{SVG_NS}}}rect") if el.get("data-category")]

json_extract_us = bench(json_extract, n=10000, warm=1000)
svg_extract_us = bench(svg_extract, n=10000, warm=1000)

jb, sb = json_text.encode("utf-8"), svg_text.encode("utf-8")
report = {
    "fixture": "典型 AI 语义：4 objects + 1 face + 2 ocr + caption + provenance + x_object_parts",
    "method": "同一语义分别紧凑 JSON 与等价 SVG 元素承载；Python 3.13 标准库 json(C) vs xml.etree(C)，预热后 20000/10000 次取中位数",
    "json": {
        "bytes_utf8": len(jb),
        "bytes_gzip": len(gzip.compress(jb, 9)),
        "parse_us": round(json_parse_us, 3),
        "extract_us": round(json_extract_us, 3),
    },
    "svg": {
        "bytes_utf8": len(sb),
        "bytes_gzip": len(gzip.compress(sb, 9)),
        "parse_us": round(svg_parse_us, 3),
        "extract_us": round(svg_extract_us, 3),
    },
}
report["ratio"] = {
    "svg_vs_json_bytes": round(len(sb) / len(jb), 2),
    "svg_vs_json_gzip": round(len(gzip.compress(sb, 9)) / len(gzip.compress(jb, 9))),
    "svg_vs_json_parse": round(svg_parse_us / json_parse_us, 2),
    "svg_vs_json_extract": round(svg_extract_us / json_extract_us, 2),
}

out = HERE / "measure.json"
out.write_text(json.dumps(report, ensure_ascii=False, indent=2), encoding="utf-8")
print(json.dumps(report, ensure_ascii=False, indent=2))
print(f"\n报告已写入: {out}")
