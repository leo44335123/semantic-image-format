# -*- coding: utf-8 -*-
"""T23: 程序化绘制机械主题 512x512 PNG，派生遵循 T2 v1.0.0 的语义层，
用真实核心编码为 demo/sample_mech.sif，并从磁盘回读反查。

纪律：只读既有基线，全部写新文件；时间戳用 shell `date -Iseconds`；
所有识别字段均为示例/虚构。运行：python viewer/make_mech_sample.py
"""
from __future__ import annotations

import hashlib
import json
import math
import subprocess
import sys
from pathlib import Path

from PIL import Image, ImageDraw, ImageFont

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "src"))

from sif_core import decode_bytes, encode_bytes, validate_semantic  # noqa: E402

W = H = 512

# ---- 绘制常量（绘制与 bbox 共用同一组数值，保证语义坐标与画面一致）----
BG = (0xE8, 0xED, 0xF0)          # 浅灰蓝工业背景
BENCH = (0x5A, 0x66, 0x70)       # 深灰工作台 y>=400
GEAR1 = (0xE0, 0x7B, 0x39)       # 大齿轮 橙
GEAR2 = (0x7D, 0x88, 0x94)       # 小齿轮 钢灰
WRENCH = (0xB8, 0xC0, 0xC8)      # 扳手 银
BOLT = (0x90, 0x9A, 0xA4)        # 螺栓 灰
PLATE = (0x2F, 0x3A, 0x44)       # 铭牌 深蓝黑
INK = (0xF2, 0xF5, 0xF7)         # 铭牌字 白

GEAR1_C = (200, 210); GEAR1_ROUT = 108; GEAR1_RIN = 86; GEAR1_TEETH = 12; GEAR1_HOLE = 30
GEAR2_C = (372, 140); GEAR2_ROUT = 72; GEAR2_RIN = 56; GEAR2_TEETH = 9; GEAR2_HOLE = 20
BENCH_Y = 400
PLATE_BOX = (150, 420, 362, 492)  # 铭牌矩形
TXT_GEAR_BOX = (175, 430, 340, 458)
TXT_CN_BOX = (175, 460, 340, 488)


def shell_now() -> str:
    try:
        return subprocess.check_output(["date", "-Iseconds"], text=True).strip()
    except FileNotFoundError:
        return subprocess.check_output(["bash", "-lc", "date -Iseconds"], text=True).strip()


def draw_gear(d: ImageDraw.ImageDraw, cx, cy, r_out, r_in, teeth, fill, hole_r, bg):
    pts = []
    steps = teeth * 4
    for i in range(steps):
        ang = 2 * math.pi * i / steps
        r = r_out if (i % 4) in (0, 1) else r_in
        pts.append((cx + r * math.cos(ang), cy + r * math.sin(ang)))
    d.polygon(pts, fill=fill)
    d.ellipse([cx - hole_r, cy - hole_r, cx + hole_r, cy + hole_r], fill=bg)
    rr = r_in * 0.55
    d.ellipse([cx - rr, cy - rr, cx + rr, cy + rr], outline=bg, width=4)


def load_font(size: int, chinese: bool):
    if chinese:
        for p in ("C:/Windows/Fonts/msyh.ttc", "C:/Windows/Fonts/simhei.ttf", "C:/Windows/Fonts/simsun.ttc"):
            if Path(p).exists():
                return ImageFont.truetype(p, size)
    return ImageFont.truetype("arial.ttf", size) if Path("C:/Windows/Fonts/arial.ttf").exists() else ImageFont.load_default()


def draw_scene() -> Image.Image:
    img = Image.new("RGB", (W, H), BG)
    d = ImageDraw.Draw(img)
    # 工作台
    d.rectangle([0, BENCH_Y, W, H], fill=BENCH)
    # 螺栓（工作台上散落）
    for (bx, by, br) in ((70, 452, 16), (440, 455, 14), (400, 470, 10)):
        hexpts = [(bx + br * math.cos(2 * math.pi * i / 6), by + br * math.sin(2 * math.pi * i / 6)) for i in range(6)]
        d.polygon(hexpts, fill=BOLT)
        d.ellipse([bx - 5, by - 5, bx + 5, by + 5], fill=BENCH)
    # 大齿轮 / 小齿轮
    draw_gear(d, *GEAR1_C, GEAR1_ROUT, GEAR1_RIN, GEAR1_TEETH, GEAR1, GEAR1_HOLE, BG)
    draw_gear(d, *GEAR2_C, GEAR2_ROUT, GEAR2_RIN, GEAR2_TEETH, GEAR2, GEAR2_HOLE, BG)
    # 扳手：斜杆 + 两端开口环
    x1, y1, x2, y2 = 300, 350, 466, 232
    d.line([x1, y1, x2, y2], fill=WRENCH, width=20)
    for (hx, hy) in ((x1, y1), (x2, y2)):
        d.ellipse([hx - 18, hy - 18, hx + 18, hy + 18], fill=WRENCH)
        d.ellipse([hx - 9, hy - 9, hx + 9, hy + 9], fill=BG)
    # 铭牌 + 文字
    d.rounded_rectangle(PLATE_BOX, radius=10, fill=PLATE)
    f_en = load_font(22, chinese=False)
    f_cn = load_font(20, chinese=True)
    d.text((178, 431), "GEAR", font=f_en, fill=INK)
    d.text((178, 460), "机械", font=f_cn, fill=INK)
    return img


def bbox(px):
    return {"format": "xyxy", "coords_norm": [round(v / 512, 4) for v in px], "coords_px": px}


def build_semantic(image_bytes: bytes) -> dict:
    sha = hashlib.sha256(image_bytes).hexdigest()
    return {
        "schema_version": "1.0.0",
        "semantic_id": "a1b2c3d4-0000-4000-8000-000000000003",
        "provenance": {
            "pipeline_name": "[示例/虚构] sif-demo-pipeline",
            "pipeline_version": "1.0.0",
            "recognition_time": shell_now(),
            "global_confidence_threshold": 0.5,
            "models": [
                {"name": "[示例/虚构] demo-caption-model", "version": "example-only", "task": "caption", "confidence_threshold": 0.5},
                {"name": "[示例/虚构] demo-detection-model", "version": "example-only", "task": "detection", "confidence_threshold": 0.5},
                {"name": "[示例/虚构] demo-ocr-model", "version": "example-only", "task": "ocr", "confidence_threshold": 0.6},
            ],
        },
        "image_ref": {"width": 512, "height": 512, "format": "png", "sha256": sha, "uri": "demo/base_mech.png"},
        "caption": {
            "short": "一组橙色与钢灰齿轮、一把扳手放在工作台上，下方铭牌写着 GEAR 与机械",
            "detailed": "[示例/虚构] 工业风格扁平场景：中央一枚十二齿橙色大齿轮，右上九齿钢灰小齿轮与之相邻，一把银色开口扳手斜搁于右下，深灰工作台上有三颗六角螺栓，底部深蓝黑铭牌以白字写着 GEAR 和「机械」。本图由标准库代码绘制，不存在真实拍摄对象。",
            "tags": ["industrial", "gear", "wrench", "bolt", "workbench", "mechanical"],
            "confidence": 0.92,
        },
        "objects": [
            {"id": "obj-gear-big", "category": "gear", "confidence": 0.95,
             "bbox_2d": bbox([92, 102, 308, 318]), "attributes": ["metal", "orange", "12-teeth"]},
            {"id": "obj-gear-small", "category": "gear", "confidence": 0.90,
             "bbox_2d": bbox([300, 68, 444, 212]), "attributes": ["metal", "steel-gray", "9-teeth"]},
            {"id": "obj-wrench", "category": "wrench", "confidence": 0.86,
             "bbox_2d": bbox([282, 214, 484, 368]), "attributes": ["metal", "silver", "open-end"]},
            {"id": "obj-workbench", "category": "workbench", "confidence": 0.88,
             "bbox_2d": bbox([0, 400, 504, 504])},
        ],
        "ocr": {
            "detected_languages": ["en", "zh-CN"],
            "texts": [
                {"id": "txt-gear", "content": "GEAR", "language": "en", "confidence": 0.94,
                 "bbox_2d": bbox(list(TXT_GEAR_BOX)), "text_type": "label"},
                {"id": "txt-cn", "content": "机械", "language": "zh-CN", "confidence": 0.89,
                 "bbox_2d": bbox(list(TXT_CN_BOX)), "text_type": "label"},
            ],
        },
        "visual_style": {
            "dominant_colors": [
                {"hex": "#E8EDF0", "name": "industrial_light_gray", "proportion": 0.42},
                {"hex": "#5A6670", "name": "workbench_dark_gray", "proportion": 0.24},
                {"hex": "#E07B39", "name": "gear_orange", "proportion": 0.18},
                {"hex": "#7D8894", "name": "steel_gray", "proportion": 0.16},
            ],
            "color_space": "sRGB", "category": "illustration",
            "mood": ["industrial", "precise"], "lighting": "flat", "tone": "cool", "confidence": 0.8,
        },
        "spatial_relations": [
            {"subject_id": "obj-gear-big", "predicate": "near", "object_id": "obj-gear-small", "confidence": 0.87},
            {"subject_id": "obj-gear-big", "predicate": "above", "object_id": "obj-workbench", "confidence": 0.91},
        ],
        "depth": {
            "depth_order": ["obj-gear-small", "obj-gear-big", "obj-wrench", "obj-workbench"],
            "method": "monocular_estimation", "confidence": 0.7,
        },
        "extensions": {
            "x_demo_notice": {
                "data_status": "示例/虚构",
                "note": "本语义层所有识别字段均为示例/虚构，仅演示 SIF v1 格式与读取流程，不代表任何真实 AI 识别结果。",
                "time_source": "shell date -Iseconds",
            },
            "x_mech_notice": {
                "data_status": "示例/虚构",
                "note": "本文件为机械主题新增示例（T23），与杯子/sample_hd 示例并列；底图由标准库/PIL 程序化绘制，坐标为绘图常量复用，不代表真实 AI 识别结果。",
                "theme": "mechanical",
            },
        },
    }


def main() -> None:
    out_png = ROOT / "demo" / "base_mech.png"
    out_json = ROOT / "demo" / "semantic_mech.json"
    out_sif = ROOT / "demo" / "sample_mech.sif"
    for p in (out_png, out_json, out_sif):
        assert not p.exists(), f"拒绝覆盖既有文件：{p}"

    img = draw_scene()
    img.save(out_png, format="PNG")
    image_bytes = out_png.read_bytes()
    sha = hashlib.sha256(image_bytes).hexdigest()
    print(f"[OK] 写入 demo/base_mech.png = {len(image_bytes)} B, SHA256={sha}")

    sem = build_semantic(image_bytes)
    errs = validate_semantic(sem)
    assert errs == [], f"validate_semantic 报错: {errs}"
    print("[OK] validate_semantic(semantic_mech) = []")

    text = json.dumps(sem, ensure_ascii=False, indent=2).replace("\n", "\r\n")
    out_json.write_bytes(text.encode("utf-8"))
    assert json.loads(out_json.read_bytes().decode("utf-8")) == sem
    print(f"[OK] 写入 demo/semantic_mech.json = {out_json.stat().st_size} B")

    sif_bytes = encode_bytes(image_bytes, sem)
    out_sif.write_bytes(sif_bytes)
    print(f"[OK] 写入 demo/sample_mech.sif = {out_sif.stat().st_size} B")

    # 磁盘回读反查
    dec_img, dec_sem = decode_bytes(out_sif.read_bytes())
    assert dec_img == image_bytes, "底图字节不一致"
    assert dec_sem == json.loads(out_json.read_bytes().decode("utf-8")), "语义层深比较不一致"
    assert validate_semantic(dec_sem) == []
    assert dec_sem["image_ref"]["sha256"] == sha
    assert len(dec_sem["objects"]) == 4 and len(dec_sem["ocr"]["texts"]) == 2
    assert dec_sem["extensions"]["x_mech_notice"]["theme"] == "mechanical"
    print("[OK] decode_bytes 反查：底图逐字节相等 / 语义深比较相等 / 4 objects + 2 OCR / schema 合法")
    print(f"[OK] sample_mech.sif SHA256 = {hashlib.sha256(out_sif.read_bytes()).hexdigest()}")


if __name__ == "__main__":
    main()
