"""Build the T2 watermark demo: 512x512 base, invisible watermark, JPEG round trip.

The base image is drawn with the standard library only (same approach as
make_demo.py). Pillow 13.0.0 is used ONLY for JPEG/PNG encode+decode.
All recognition fields are explicitly FICTIONAL / EXAMPLE. The only real value
is the timestamp, obtained from shell `date -Iseconds`.
"""

import hashlib
import io
import json
import struct
import sys
import zlib
from pathlib import Path

from PIL import Image

HERE = Path(__file__).resolve().parent
ROOT = HERE.parent
sys.path.insert(0, str(HERE))

from dct_watermark import (  # noqa: E402
    bit_error_count,
    embed_watermark,
    extract_watermark,
    psnr,
)
from make_demo import _ellipse, build_demo_semantic, shell_now  # noqa: E402
from watermark_payload import decode_watermark, encode_watermark  # noqa: E402

PNG_SIGNATURE = b"\x89PNG\r\n\x1a\n"
SIZE = 512
JPEG_QUALITIES = (75, 50)


def _png_chunk(chunk_type, data):
    return (
        struct.pack(">I", len(data))
        + chunk_type
        + data
        + struct.pack(">I", zlib.crc32(chunk_type + data) & 0xFFFFFFFF)
    )


def make_base512_png(width=SIZE, height=SIZE):
    """Standard-library 512x512 RGB PNG: cream wall, cup, saucer, table.

    Same scene as make_demo.make_minimal_png, drawn on an 8x logical grid so the
    two demos share one visual theme. Later layers overwrite earlier ones.
    """
    scale = width // 64
    raw = bytearray()
    for y in range(height):
        raw.append(0)  # PNG filter type: None
        sy = y // scale
        for x in range(width):
            sx = x // scale
            color = (0xF2, 0xE8, 0xD5)  # cream wall
            if sy >= 43:
                color = (0xC8, 0xA9, 0x7E)  # wooden table
            if _ellipse(31, 48, 20, 4, sx, sy):
                color = (0xEF, 0xEA, 0xE0) if sy <= 47 else (0xD8, 0xC9, 0xAE)
            if _ellipse(46, 32, 8.5, 8.5, sx, sy) and not _ellipse(46, 32, 4.5, 4.2, sx, sy):
                color = (0xF7, 0xF4, 0xEC)  # handle
            if 16 <= sy <= 46:
                t = (sy - 16) / 30.0
                half = 14.0 + (11.5 - 14.0) * t
                if abs(sx - 31) <= half:
                    color = (0xD9, 0xD2, 0xC4) if sx >= 39 else (0xFA, 0xF7, 0xEF)
            if _ellipse(31, 17, 14.5, 3.6, sx, sy):
                color = (0xED, 0xE6, 0xD8)
                if _ellipse(31, 17, 11.5, 2.2, sx, sy):
                    color = (0x8C, 0x6A, 0x4A)  # beverage surface
            if 4 <= sy <= 12:
                for steam_x, phase in ((26, 0), (31, 1), (36, 2)):
                    wobble = 0 if (sy + phase) % 3 else 1
                    if sx == steam_x + wobble:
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


def pixels_to_png(pixels, width=SIZE, height=SIZE):
    raw = bytearray()
    for y in range(height):
        raw.append(0)
        raw.extend(pixels[y * width * 3:(y + 1) * width * 3])
    ihdr = struct.pack(">IIBBBBB", width, height, 8, 2, 0, 0, 0)
    return (
        PNG_SIGNATURE
        + _png_chunk(b"IHDR", ihdr)
        + _png_chunk(b"IDAT", zlib.compress(bytes(raw), 9))
        + _png_chunk(b"IEND", b"")
    )


def build_wm_semantic(image_bytes):
    """T2-schema semantic with a single OCR entry (T7 section 7.1 scenario)."""
    semantic = build_demo_semantic(image_bytes)
    semantic["image_ref"]["width"] = SIZE
    semantic["image_ref"]["height"] = SIZE
    # T7 section 7.1 sample scenario uses only the Chinese OCR keyword "杯子".
    semantic["ocr"]["texts"] = [
        item for item in semantic["ocr"]["texts"] if item["content"] == "\u676f\u5b50"
    ]
    semantic["extensions"]["x_demo_notice"]["note"] += (
        " 本水印载荷中的 caption/OCR/物体类别均为示例/虚构，非真实识别结果。"
    )
    return semantic


def _roundtrip_line(label, payload, extract_source):
    extracted = extract_watermark(extract_source)
    result = decode_watermark(extracted)
    bit_errors = bit_error_count(payload, extracted)
    rs_fixed = result["fields"]["rs_corrected_symbols"] if result["fields"] else None
    caption = result["fields"]["caption"]["short"] if result["fields"] else None
    return (
        f"[{label}] bit_errors={bit_errors} status={result['status']} "
        f"rs_corrected={rs_fixed} caption={caption!r}"
    )


def main():
    demo_dir = ROOT / "demo"
    demo_dir.mkdir(parents=True, exist_ok=True)
    started = shell_now()

    base_bytes = make_base512_png()
    base_path = demo_dir / "base512.png"
    base_path.write_bytes(base_bytes)

    semantic = build_wm_semantic(base_bytes)
    payload = encode_watermark(semantic)

    with Image.open(io.BytesIO(base_bytes)) as image:
        base_pixels = image.convert("RGB").tobytes()
    marked_pixels = embed_watermark(base_pixels, payload)
    marked_png = pixels_to_png(marked_pixels)
    marked_path = demo_dir / "watermarked.png"
    marked_path.write_bytes(marked_png)

    lines = [
        f"T2 watermark JPEG round trip, started_at={started} (shell date -Iseconds)",
        f"base512.png sha256={hashlib.sha256(base_bytes).hexdigest()}",
        f"payload bytes=256 sentinel=0x{payload[0]:02X} "
        f"sha256={hashlib.sha256(payload).hexdigest()}",
        f"PSNR(base vs watermarked)={psnr(base_pixels, marked_pixels):.2f} dB",
        _roundtrip_line("watermarked.png", payload, marked_pixels),
    ]

    with Image.open(io.BytesIO(marked_png)) as image:
        jpeg_source = image.convert("RGB")
    for quality in JPEG_QUALITIES:
        buffer = io.BytesIO()
        jpeg_source.save(buffer, format="JPEG", quality=quality)
        jpeg_bytes = buffer.getvalue()
        jpeg_path = demo_dir / f"watermarked_q{quality}.jpg"
        jpeg_path.write_bytes(jpeg_bytes)
        with Image.open(io.BytesIO(jpeg_bytes)) as image:
            roundtrip_pixels = image.convert("RGB").tobytes()
        lines.append(
            f"[q{quality}] jpeg_bytes={len(jpeg_bytes)} "
            f"sha256={hashlib.sha256(jpeg_bytes).hexdigest()}"
        )
        lines.append(_roundtrip_line(f"JPEG q{quality}", payload, roundtrip_pixels))

    extracted = extract_watermark(marked_pixels)
    decoded = decode_watermark(extracted)
    report = {
        "data_status": "示例/虚构",
        "notice": "本文件所有识别类内容均为示例/虚构，来自 demo/semantic.json 的示例语义。",
        "generated_at": shell_now(),
        "time_source": "shell date -Iseconds",
        "payload_sha256": hashlib.sha256(payload).hexdigest(),
        "base_sha256": hashlib.sha256(base_bytes).hexdigest(),
        "psnr_db": round(psnr(base_pixels, marked_pixels), 2),
        "status": decoded["status"],
        "version": decoded["version"],
        "fields": decoded["fields"],
        "truncated": decoded["truncated"],
    }
    extracted_path = demo_dir / "wm_extracted.json"
    extracted_path.write_text(
        json.dumps(report, ensure_ascii=False, indent=2), encoding="utf-8"
    )

    lines.append(f"finished_at={shell_now()} (shell date -Iseconds)")
    log_path = demo_dir / "wm_\u5f80\u8fd4\u5b9e\u6d4b.txt"
    log_path.write_text("\n".join(lines) + "\n", encoding="utf-8")

    for line in lines:
        print(f"[make_wm_demo] {line}")
    print(f"[make_wm_demo] base      -> {base_path}")
    print(f"[make_wm_demo] watermark -> {marked_path}")
    print(f"[make_wm_demo] extracted -> {extracted_path}")
    print(f"[make_wm_demo] log       -> {log_path}")


if __name__ == "__main__":
    main()
