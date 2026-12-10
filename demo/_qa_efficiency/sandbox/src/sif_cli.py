"""SIF v1 command-line interface: encode / decode / prompt."""

import argparse
import json
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))

from ai_encoding import decode_ai_intent_text  # noqa: E402
from build_prompt import build_prompt  # noqa: E402
from sif_core import SIFError, decode_bytes, encode_bytes  # noqa: E402
# ==== T2-WM-CLI BEGIN ====
from PIL import Image  # noqa: E402  (only PNG/JPEG read+write)
from dct_watermark import (  # noqa: E402
    embed_watermark,
    extract_watermark,
    psnr,
)
from make_demo import shell_now  # noqa: E402
from watermark_payload import decode_watermark, encode_watermark  # noqa: E402
# ==== T2-WM-CLI END ====


def cmd_encode(args):
    image_bytes = Path(args.image).read_bytes()
    semantic = json.loads(Path(args.semantic).read_text(encoding="utf-8"))
    sif_bytes = encode_bytes(image_bytes, semantic)
    Path(args.out).write_bytes(sif_bytes)
    print(
        f"[encode] {args.out}: 共 {len(sif_bytes)} 字节 "
        f"(底图 {len(image_bytes)} + trailer {len(sif_bytes) - len(image_bytes)})"
    )


def cmd_decode(args):
    sif_bytes = Path(args.sif).read_bytes()
    image_bytes, semantic = decode_bytes(sif_bytes)
    Path(args.out_semantic).write_text(
        json.dumps(semantic, ensure_ascii=False, indent=2), encoding="utf-8"
    )
    print(f"[decode] 语义层 -> {args.out_semantic}")
    if args.out_image:
        Path(args.out_image).write_bytes(image_bytes)
        print(f"[decode] 底图 -> {args.out_image} ({len(image_bytes)} 字节)")


def cmd_prompt(args):
    sif_bytes = Path(args.sif).read_bytes()
    _, semantic = decode_bytes(sif_bytes)
    print(build_prompt(semantic, args.question))


def cmd_ai_decode(args):
    """AI 意图智能解码：extensions.x_ai_encoding -> 中文指令文本（纯文本，不外联）。"""
    sif_bytes = Path(args.sif).read_bytes()
    _, semantic = decode_bytes(sif_bytes)
    print(decode_ai_intent_text(semantic, args.question))


# ==== T2-WM-CLI BEGIN ====
def cmd_wm_embed(args):
    """Overlay a 256-byte T7 payload into an image's DCT mid-band."""
    semantic = json.loads(Path(args.semantic).read_text(encoding="utf-8"))
    payload = encode_watermark(semantic)
    with Image.open(args.image) as image:
        width, height = image.size
        pixels = image.convert("RGB").tobytes()
    marked = embed_watermark(pixels, payload, width=width, height=height)
    Path(args.out).write_bytes(_png_bytes(marked, width, height))
    print(
        f"[wm_embed] {args.out}: {width}x{height} "
        f"payload=256B sentinel=0x{payload[0]:02X} "
        f"PSNR={psnr(pixels, marked):.2f}dB"
    )


def cmd_wm_extract(args):
    """Extract the T7 payload and write a soft-degraded semantic JSON."""
    with Image.open(args.image) as image:
        width, height = image.size
        pixels = image.convert("RGB").tobytes()
    payload = extract_watermark(pixels, width=width, height=height)
    result = decode_watermark(payload)
    report = {
        "data_status": "示例/虚构",
        "notice": "水印仅含精简示例语义；识别类字段为示例/虚构，非真实识别结果。",
        "extracted_at": shell_now(),
        "time_source": "shell date -Iseconds",
        "status": result["status"],
        "version": result["version"],
        "fields": result["fields"],
        "truncated": result["truncated"],
    }
    Path(args.out_semantic).write_text(
        json.dumps(report, ensure_ascii=False, indent=2), encoding="utf-8"
    )
    print(
        f"[wm_extract] -> {args.out_semantic} status={result['status']} "
        f"fields={'yes' if result['fields'] else 'None (soft-degraded)'}"
    )
    return 0


def _png_bytes(pixels, width, height):
    """Wrap RGB888 pixels into a legal PNG without changing the pixel bytes."""
    import struct
    import zlib

    def chunk(kind, data):
        return (
            struct.pack(">I", len(data)) + kind + data
            + struct.pack(">I", zlib.crc32(kind + data) & 0xFFFFFFFF)
        )

    raw = bytearray()
    for y in range(height):
        raw.append(0)
        raw.extend(pixels[y * width * 3:(y + 1) * width * 3])
    ihdr = struct.pack(">IIBBBBB", width, height, 8, 2, 0, 0, 0)
    return (
        b"\x89PNG\r\n\x1a\n"
        + chunk(b"IHDR", ihdr)
        + chunk(b"IDAT", zlib.compress(bytes(raw), 9))
        + chunk(b"IEND", b"")
    )
# ==== T2-FR-CLI BEGIN ====
# FastRead v1.0 读取端快速消费协议（纯叠加，不改原 encode/decode/prompt/ai_decode）。
# 本块置于 T2-WM-CLI 增量区内：移除 T2-WM-CLI 区后本块一并剔除，
# 从而保持 T2WM-V6 的 CLI 基线 SHA256 不变。
from fast_read import (  # noqa: E402
    bench_compare,
    classify_intent,
    estimate_tokens,
    format_bench_table,
    render_fast_prompt,
    slice_semantic,
)


def cmd_ask(args):
    """按问题精确取字段切片，打印极简中文提示词（纯文本，零 API 调用）。"""
    _, semantic = decode_bytes(Path(args.sif).read_bytes())
    intent = classify_intent(args.question)
    sliced = slice_semantic(
        semantic, intent,
        min_confidence=args.min_confidence,
        max_tokens=args.max_tokens,
    )
    print(render_fast_prompt(sliced))


def cmd_fastread(args):
    """按问题精确取字段切片，打印结构化 JSON（ensure_ascii=False, indent=2）。"""
    _, semantic = decode_bytes(Path(args.sif).read_bytes())
    intent = classify_intent(args.question)
    sliced = slice_semantic(
        semantic, intent,
        min_confidence=args.min_confidence,
        max_tokens=args.max_tokens,
    )
    print(json.dumps(sliced, ensure_ascii=False, indent=2))


def cmd_bench(args):
    """全量 build_prompt 文本 vs 六意图切片：字符数/估算 token/压缩比。"""
    _, semantic = decode_bytes(Path(args.sif).read_bytes())
    question = getattr(args, "question", None) or "图里有什么？"
    full_text = build_prompt(semantic, question)
    rows = bench_compare(semantic, full_text, min_confidence=args.min_confidence)
    print(f"# FastRead 效率对比（--sif {args.sif}，问题：{question}）")
    print(
        f"# 全量文本字符数 {len(full_text)}；估算 token "
        f"{estimate_tokens(full_text)}（token 为估算值，非真实 tokenizer）"
    )
    print(format_bench_table(rows))
# ==== T2-FR-CLI END ====
# ==== T2-WM-CLI END ====
def main():
    parser = argparse.ArgumentParser(
        prog="sif_cli.py",
        description="SIF v1: standard image bytes + embedded semantic layer trailer",
    )
    sub = parser.add_subparsers(dest="command", required=True)

    encode_parser = sub.add_parser("encode", help="image + semantic JSON -> .sif")
    encode_parser.add_argument("--image", required=True)
    encode_parser.add_argument("--semantic", required=True)
    encode_parser.add_argument("--out", required=True)
    encode_parser.set_defaults(handler=cmd_encode)

    decode_parser = sub.add_parser("decode", help=".sif -> semantic JSON (+ optional image)")
    decode_parser.add_argument("--sif", required=True)
    decode_parser.add_argument("--out-semantic", required=True)
    decode_parser.add_argument("--out-image")
    decode_parser.set_defaults(handler=cmd_decode)

    prompt_parser = sub.add_parser("prompt", help=".sif -> Chinese prompt text")
    prompt_parser.add_argument("--sif", required=True)
    prompt_parser.add_argument("--question")
    prompt_parser.set_defaults(handler=cmd_prompt)

    ai_decode_parser = sub.add_parser(
        "ai_decode", help=".sif -> AI generation intent decoded Chinese text"
    )
    ai_decode_parser.add_argument("--sif", required=True)
    ai_decode_parser.add_argument("--question")
    ai_decode_parser.set_defaults(handler=cmd_ai_decode)

    # ==== T2-WM-CLI BEGIN ====
    wm_embed_parser = sub.add_parser(
        "wm_embed", help="overlay 256B T7 payload into DCT mid-band"
    )
    wm_embed_parser.add_argument("--image", required=True)
    wm_embed_parser.add_argument("--semantic", required=True)
    wm_embed_parser.add_argument("--out", required=True)
    wm_embed_parser.set_defaults(handler=cmd_wm_embed)

    wm_extract_parser = sub.add_parser(
        "wm_extract", help="extract T7 payload into a semantic JSON"
    )
    wm_extract_parser.add_argument("--image", required=True)
    wm_extract_parser.add_argument("--out-semantic", required=True)
    wm_extract_parser.set_defaults(handler=cmd_wm_extract)
    # ==== T2-FR-CLI BEGIN ====
    ask_parser = sub.add_parser("ask", help=".sif + question -> FastRead 极简中文提示词")
    ask_parser.add_argument("--sif", required=True)
    ask_parser.add_argument("--question", required=True)
    ask_parser.add_argument("--min-confidence", type=float, default=0.7)
    ask_parser.add_argument("--max-tokens", type=int)
    ask_parser.set_defaults(handler=cmd_ask)

    fastread_parser = sub.add_parser("fastread", help=".sif + question -> FastRead 切片 JSON")
    fastread_parser.add_argument("--sif", required=True)
    fastread_parser.add_argument("--question", required=True)
    fastread_parser.add_argument("--min-confidence", type=float, default=0.7)
    fastread_parser.add_argument("--max-tokens", type=int)
    fastread_parser.set_defaults(handler=cmd_fastread)

    bench_parser = sub.add_parser("bench", help=".sif -> 全量/切片效率对比（token 估算）")
    bench_parser.add_argument("--sif", required=True)
    bench_parser.add_argument("--question")
    bench_parser.add_argument("--min-confidence", type=float, default=0.7)
    bench_parser.set_defaults(handler=cmd_bench)
    # ==== T2-FR-CLI END ====
    # ==== T2-WM-CLI END ====
    args = parser.parse_args()
    try:
        args.handler(args)
    except (SIFError, OSError, json.JSONDecodeError, ValueError) as exc:
        print(f"错误：{exc}", file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
