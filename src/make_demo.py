"""Build a minimal legal PNG from the standard library and a SIF v1 demo file.

All recognition fields below are explicitly FICTIONAL / EXAMPLE values. They
demonstrate the container and reader flow only; they are not real AI output.
The single real value is recognition_time, obtained from shell `date -Iseconds`.

Demo scene (changed from the earlier orange-cat scene at the owner's request):
a ceramic cup on a table; the drawing is still pure standard-library pixels.
"""

import hashlib
import json
import struct
import subprocess
import sys
import zlib
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parent
sys.path.insert(0, str(HERE))

from sif_core import encode_bytes  # noqa: E402

PNG_SIGNATURE = b"\x89PNG\r\n\x1a\n"


def shell_now():
    """Get an ISO8601 timestamp from shell `date -Iseconds`; never compute by hand."""
    try:
        return subprocess.check_output(["date", "-Iseconds"], text=True).strip()
    except FileNotFoundError:
        return subprocess.check_output(["bash", "-lc", "date -Iseconds"], text=True).strip()


def _png_chunk(chunk_type, data):
    return (
        struct.pack(">I", len(data))
        + chunk_type
        + data
        + struct.pack(">I", zlib.crc32(chunk_type + data) & 0xFFFFFFFF)
    )


def _ellipse(cx, cy, rx, ry, x, y):
    """Test whether pixel (x, y) is inside the ellipse; radii may be fractional."""
    return ((x - cx) / rx) ** 2 + ((y - cy) / ry) ** 2 <= 1.0


def make_minimal_png(width=64, height=64):
    """Legal 64x64 RGB PNG: cream wall, wooden table, saucer, ceramic cup, handle.

    Draw order (later layers overwrite earlier ones):
      wall -> table -> saucer -> handle -> cup body -> cup rim -> steam.
    Mirrors the previous cat scene's deterministic, no-dependency approach.
    """
    raw = bytearray()
    for y in range(height):
        raw.append(0)  # PNG filter type: None
        for x in range(width):
            # 1) warm cream wall
            color = (0xF2, 0xE8, 0xD5)
            # 2) wooden table in the lower third
            if y >= 43:
                color = (0xC8, 0xA9, 0x7E)
            # 3) saucer (shallow ellipse beneath the cup)
            if _ellipse(31, 48, 20, 4, x, y):
                color = (0xEF, 0xEA, 0xE0) if y <= 47 else (0xD8, 0xC9, 0xAE)
            # 4) handle: ring on the cup's right side (outer minus inner ellipse)
            if _ellipse(46, 32, 8.5, 8.5, x, y) and not _ellipse(46, 32, 4.5, 4.2, x, y):
                color = (0xF7, 0xF4, 0xEC)
            # 5) cup body (tapered cylinder)
            if 16 <= y <= 46:
                top_half, bottom_half = 14.0, 11.5
                t = (y - 16) / 30.0
                half = top_half + (bottom_half - top_half) * t
                if abs(x - 31) <= half:
                    color = (0xD9, 0xD2, 0xC4) if x >= 39 else (0xFA, 0xF7, 0xEF)
            # 6) cup rim (ellipse), with the inner opening slightly darker
            if _ellipse(31, 17, 14.5, 3.6, x, y):
                color = (0xED, 0xE6, 0xD8)
                if _ellipse(31, 17, 11.5, 2.2, x, y):
                    color = (0x8C, 0x6A, 0x4A)  # beverage surface
            # 7) steam: three thin translucent wisps above the rim
            if 4 <= y <= 12:
                for cx, phase in ((26, 0), (31, 1), (36, 2)):
                    wobble = 0 if (y + phase) % 3 else 1
                    if x == cx + wobble:
                        color = (0xE2, 0xDD, 0xD2)
            raw.extend(color)

    ihdr = struct.pack(">IIBBBBB", width, height, 8, 2, 0, 0, 0)
    idat = zlib.compress(bytes(raw), 9)
    return (
        PNG_SIGNATURE
        + _png_chunk(b"IHDR", ihdr)
        + _png_chunk(b"IDAT", idat)
        + _png_chunk(b"IEND", b"")
    )


def build_demo_semantic(image_bytes):
    """Construct the fictional T2 v1.0.0 semantic object for the demo image."""
    now = shell_now()
    sha256 = hashlib.sha256(image_bytes).hexdigest()
    return {
        "schema_version": "1.0.0",
        "semantic_id": "a1b2c3d4-0000-4000-8000-000000000002",
        "provenance": {
            "pipeline_name": "[示例/虚构] sif-demo-pipeline",
            "pipeline_version": "1.0.0",
            "recognition_time": now,
            "global_confidence_threshold": 0.5,
            "models": [
                {
                    "name": "[示例/虚构] demo-caption-model",
                    "version": "example-only",
                    "task": "caption",
                    "confidence_threshold": 0.5,
                },
                {
                    "name": "[示例/虚构] demo-detection-model",
                    "version": "example-only",
                    "task": "detection",
                    "confidence_threshold": 0.5,
                },
                {
                    "name": "[示例/虚构] demo-ocr-model",
                    "version": "example-only",
                    "task": "ocr",
                    "confidence_threshold": 0.6,
                },
            ],
        },
        "image_ref": {
            "width": 64,
            "height": 64,
            "format": "png",
            "sha256": sha256,
            "uri": "demo/base.png",
        },
        "caption": {
            "short": "一只白色陶瓷杯放在木桌上，杯碟相衬，杯口升起热气",
            "detailed": (
                "[示例/虚构] 室内桌面场景：一只白色陶瓷杯居中放在浅木色桌面上，"
                "下方有一只浅色杯碟，右侧是环形杯把，杯口可见饮品液面，上方三缕热气。"
                "本图由标准库代码绘制，不存在真实拍摄对象。"
            ),
            "tags": ["indoor", "cup", "table", "saucer", "steam"],
            "confidence": 0.93,
        },
        "objects": [
            {
                "id": "obj-cup-01",
                "category": "cup",
                "confidence": 0.95,
                "bbox_2d": {
                    "format": "xyxy",
                    "coords_norm": [0.10, 0.11, 0.85, 0.73],
                    "coords_px": [6, 7, 55, 47],
                },
                "attributes": ["ceramic", "white", "with_handle"],
            },
            {
                "id": "obj-table-01",
                "category": "table",
                "confidence": 0.89,
                "bbox_2d": {
                    "format": "xyxy",
                    "coords_norm": [0.0, 0.67, 1.0, 1.0],
                    "coords_px": [0, 43, 63, 63],
                },
            },
            {
                "id": "obj-saucer-01",
                "category": "saucer",
                "confidence": 0.82,
                "bbox_2d": {
                    "format": "xyxy",
                    "coords_norm": [0.17, 0.69, 0.80, 0.81],
                    "coords_px": [11, 44, 51, 52],
                },
            },
        ],
        "ocr": {
            "detected_languages": ["en", "zh-CN"],
            "texts": [
                {
                    "id": "txt-01",
                    "content": "MUG",
                    "language": "en",
                    "confidence": 0.91,
                    "bbox_2d": {
                        "format": "xyxy",
                        "coords_norm": [0.30, 0.34, 0.50, 0.45],
                        "coords_px": [19, 22, 32, 29],
                    },
                    "text_type": "label",
                },
                {
                    "id": "txt-02",
                    "content": "杯子",
                    "language": "zh-CN",
                    "confidence": 0.88,
                    "bbox_2d": {
                        "format": "xyxy",
                        "coords_norm": [0.35, 0.50, 0.55, 0.61],
                        "coords_px": [22, 32, 35, 39],
                    },
                    "text_type": "label",
                },
            ],
        },
        "visual_style": {
            "dominant_colors": [
                {"hex": "#F2E8D5", "name": "warm_cream", "proportion": 0.34},
                {"hex": "#FAF7EF", "name": "ceramic_white", "proportion": 0.26},
                {"hex": "#C8A97E", "name": "warm_beige", "proportion": 0.24},
                {"hex": "#8C6A4A", "name": "beverage_brown", "proportion": 0.16},
            ],
            "color_space": "sRGB",
            "category": "illustration",
            "mood": ["cozy", "calm"],
            "lighting": "daylight",
            "tone": "warm",
            "confidence": 0.80,
        },
        "spatial_relations": [
            {
                "subject_id": "obj-cup-01",
                "predicate": "on",
                "object_id": "obj-saucer-01",
                "confidence": 0.92,
            },
            {
                "subject_id": "obj-cup-01",
                "predicate": "above",
                "object_id": "obj-table-01",
                "confidence": 0.93,
            },
        ],
        "depth": {
            "depth_order": ["obj-cup-01", "obj-saucer-01", "obj-table-01"],
            "method": "monocular_estimation",
            "confidence": 0.70,
        },
        "extensions": {
            "x_demo_notice": {
                "data_status": "示例/虚构",
                "note": (
                    "本语义层所有识别字段（类别/坐标/置信度/OCR 文字/颜色/关系/风格）"
                    "均为示例/虚构，仅演示 SIF v1 格式与读取流程，"
                    "不代表任何真实 AI 识别结果。"
                ),
                "time_source": "shell date -Iseconds",
            }
        },
    }


def main():
    demo_dir = ROOT / "demo"
    demo_dir.mkdir(parents=True, exist_ok=True)

    image_bytes = make_minimal_png()
    semantic = build_demo_semantic(image_bytes)
    sif_bytes = encode_bytes(image_bytes, semantic)

    base_path = demo_dir / "base.png"
    semantic_path = demo_dir / "semantic.json"
    sif_path = demo_dir / "sample.sif"
    base_path.write_bytes(image_bytes)
    semantic_path.write_text(
        json.dumps(semantic, ensure_ascii=False, indent=2), encoding="utf-8"
    )
    sif_path.write_bytes(sif_bytes)

    print(f"[make_demo] 底图      -> {base_path} ({len(image_bytes)} 字节)")
    print(f"[make_demo] 语义示例  -> {semantic_path}")
    print(f"[make_demo] SIF 文件  -> {sif_path} ({len(sif_bytes)} 字节)")
    print(f"[make_demo] trailer   = {len(sif_bytes) - len(image_bytes)} 字节")
    print(f"[make_demo] 识别时间  = {semantic['provenance']['recognition_time']} (shell date -Iseconds)")
    print("[make_demo] 声明：全部识别字段为示例/虚构，非真实 AI 识别结果")


if __name__ == "__main__":
    main()
