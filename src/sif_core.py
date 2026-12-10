"""SIF v1 (Semantic Image Format) core codec.

Byte layout (all numbers are defined here and mirrored in ../SPEC.md):

    [0, M)                    original image bytes, never modified
    [M,   M+8)                trailer magic: 0x89 'S' 'I' 'F' 0x0D 0x0A 0x1A 0x0A
    [M+8, M+12)               payload_len, 4-byte big-endian unsigned int
    [M+12, M+12+len)          UTF-8 JSON of the T2 v1.0.0 semantic object
    [M+12+len, M+16+len)      CRC32 of the JSON bytes, 4-byte big-endian

Standard library only. No Pillow dependency.
"""

import json
import math
import re
import struct
import zlib

# ---- format constants (single source of truth) --------------------------------
MAGIC = b"\x89SIF\r\n\x1a\n"          # 895349460D0A1A0A
MAGIC_LEN = 8
LEN_FIELD_LEN = 4
CRC_FIELD_LEN = 4
HEADER_OVERHEAD = MAGIC_LEN + LEN_FIELD_LEN                     # 12
TRAILER_OVERHEAD = MAGIC_LEN + LEN_FIELD_LEN + CRC_FIELD_LEN     # 16

SCHEMA_VERSION_SUPPORTED = "1.0.0"
REQUIRED_TOP_LEVEL = ("schema_version", "provenance", "image_ref", "caption")
SEMVER_RE = re.compile(r"^\d+\.\d+\.\d+$")
SHA256_RE = re.compile(r"^[0-9a-f]{64}$")
HEX_COLOR_RE = re.compile(r"^#[0-9A-F]{6}$")
VALID_MODEL_TASKS = frozenset(
    ("caption", "detection", "ocr", "face", "person", "segmentation",
     "depth", "style", "relation", "classification")
)


# ---- exception taxonomy -------------------------------------------------------
class SIFError(Exception):
    """Base class for all SIF decode / encode errors."""


class NotSIFError(SIFError):
    """Trailer magic not found: the file is not a legal .sif at all."""

    def __init__(self, detail):
        super().__init__("非合法 .sif：" + detail)


class CorruptSIFError(SIFError):
    """Magic found, but length / CRC integrity check failed: file is damaged."""

    def __init__(self, detail):
        super().__init__("SIF 已损坏：" + detail)


class SchemaError(SIFError):
    """JSON is readable but the semantic object violates the T2 schema."""

    def __init__(self, detail):
        super().__init__("语义 schema 不合规：" + detail)


# ---- small validators ---------------------------------------------------------
def _is_number(value):
    return (
        isinstance(value, (int, float))
        and not isinstance(value, bool)
        and math.isfinite(float(value))
    )


def _is_confidence(value):
    return _is_number(value) and 0.0 <= float(value) <= 1.0


def _is_nonempty_str(value):
    return isinstance(value, str) and bool(value.strip())


def _validate_bbox(bbox, path, errors):
    if not isinstance(bbox, dict):
        errors.append(f"{path} 必须是 object")
        return
    coords = bbox.get("coords_norm")
    if not isinstance(coords, list) or len(coords) != 4 or not all(_is_number(v) for v in coords):
        errors.append(f"{path}.coords_norm 必须是 4 个数字的数组 [x_min,y_min,x_max,y_max]")
    else:
        if any(v < 0.0 or v > 1.0 for v in coords):
            errors.append(f"{path}.coords_norm 越界（必须 0.0~1.0）")
        if not (coords[0] <= coords[2] and coords[1] <= coords[3]):
            errors.append(f"{path}.coords_norm 顺序非法（需 x_min<=x_max 且 y_min<=y_max）")
    if "format" in bbox and bbox["format"] not in (None, "xyxy"):
        errors.append(f"{path}.format 必须为 xyxy")


def _validate_provenance(provenance, errors):
    if not isinstance(provenance, dict):
        errors.append("provenance 必须是 object")
        return
    for key in ("pipeline_name", "pipeline_version", "recognition_time"):
        if not _is_nonempty_str(provenance.get(key)):
            errors.append(f"provenance.{key} 必须是非空字符串")
    recognition_time = provenance.get("recognition_time")
    if isinstance(recognition_time, str) and "T" not in recognition_time:
        errors.append("provenance.recognition_time 必须是 ISO8601 带时区字符串")
    models = provenance.get("models")
    if not isinstance(models, list) or not models:
        errors.append("provenance.models 必须是非空 array")
    else:
        for index, model in enumerate(models):
            path = f"provenance.models[{index}]"
            if not isinstance(model, dict):
                errors.append(f"{path} 必须是 object")
                continue
            for key in ("name", "version", "task"):
                if not _is_nonempty_str(model.get(key)):
                    errors.append(f"{path}.{key} 必须是非空字符串")
            if isinstance(model.get("task"), str) and model["task"] not in VALID_MODEL_TASKS:
                errors.append(f"{path}.task 不是合法枚举值: {model['task']}")
            if not _is_confidence(model.get("confidence_threshold")):
                errors.append(f"{path}.confidence_threshold 必须是 0.0~1.0")
    if "global_confidence_threshold" in provenance:
        if not _is_confidence(provenance["global_confidence_threshold"]):
            errors.append("provenance.global_confidence_threshold 必须是 0.0~1.0")


def _validate_image_ref(image_ref, errors):
    if not isinstance(image_ref, dict):
        errors.append("image_ref 必须是 object")
        return
    for key in ("width", "height"):
        value = image_ref.get(key)
        if not isinstance(value, int) or isinstance(value, bool) or value <= 0:
            errors.append(f"image_ref.{key} 必须是正整数")
    if "sha256" in image_ref and image_ref["sha256"] is not None:
        value = image_ref["sha256"]
        if not isinstance(value, str) or not SHA256_RE.match(value):
            errors.append("image_ref.sha256 必须是 64 位小写十六进制")


def _validate_caption(caption, errors):
    if not isinstance(caption, dict):
        errors.append("caption 必须是 object")
        return
    if not _is_nonempty_str(caption.get("short")):
        errors.append("caption.short 必须是非空字符串")
    if not _is_confidence(caption.get("confidence")):
        errors.append("caption.confidence 必须是 0.0~1.0")
    if "detailed" in caption and caption["detailed"] is not None:
        if not isinstance(caption["detailed"], str):
            errors.append("caption.detailed 必须是字符串")
    if "tags" in caption and caption["tags"] is not None:
        tags = caption["tags"]
        if not isinstance(tags, list) or not all(isinstance(tag, str) for tag in tags):
            errors.append("caption.tags 必须是字符串数组")


# ---- public validation --------------------------------------------------------
def validate_semantic(semantic):
    """Return a list of human-readable errors; empty list means schema-valid."""
    errors = []
    if not isinstance(semantic, dict):
        return ["语义层顶层必须是 JSON object"]

    for key in REQUIRED_TOP_LEVEL:
        if key not in semantic or semantic[key] is None:
            errors.append(f"缺少必填顶层字段: {key}")

    if "schema_version" in semantic:
        version = semantic["schema_version"]
        if not isinstance(version, str) or not SEMVER_RE.match(version):
            errors.append("schema_version 必须是 MAJOR.MINOR.PATCH 字符串，如 1.0.0")
        elif version.split(".")[0] != SCHEMA_VERSION_SUPPORTED.split(".")[0]:
            errors.append(f"schema_version 主版本不受支持: {version}")

    if "provenance" in semantic:
        _validate_provenance(semantic["provenance"], errors)
    if "image_ref" in semantic:
        _validate_image_ref(semantic["image_ref"], errors)
    if "caption" in semantic:
        _validate_caption(semantic["caption"], errors)

    objects = semantic.get("objects")
    if objects is not None:
        if not isinstance(objects, list):
            errors.append("objects 必须是 array")
        else:
            for index, obj in enumerate(objects):
                path = f"objects[{index}]"
                if not isinstance(obj, dict):
                    errors.append(f"{path} 必须是 object")
                    continue
                if not _is_nonempty_str(obj.get("category")):
                    errors.append(f"{path}.category 必须是非空字符串")
                if not _is_confidence(obj.get("confidence")):
                    errors.append(f"{path}.confidence 必须是 0.0~1.0")
                _validate_bbox(obj.get("bbox_2d"), f"{path}.bbox_2d", errors)

    ocr = semantic.get("ocr")
    if ocr is not None:
        if not isinstance(ocr, dict):
            errors.append("ocr 必须是 object")
        else:
            texts = ocr.get("texts")
            if not isinstance(texts, list) or not texts:
                errors.append("ocr.texts 必须是非空 array")
            else:
                for index, text in enumerate(texts):
                    path = f"ocr.texts[{index}]"
                    if not isinstance(text, dict):
                        errors.append(f"{path} 必须是 object")
                        continue
                    if not _is_nonempty_str(text.get("content")):
                        errors.append(f"{path}.content 必须是非空字符串")
                    if not _is_nonempty_str(text.get("language")):
                        errors.append(f"{path}.language 必须是 BCP-47 字符串")
                    if not _is_confidence(text.get("confidence")):
                        errors.append(f"{path}.confidence 必须是 0.0~1.0")
                    _validate_bbox(text.get("bbox_2d"), f"{path}.bbox_2d", errors)

    for group in ("persons", "faces"):
        items = semantic.get(group)
        if items is None:
            continue
        if not isinstance(items, list):
            errors.append(f"{group} 必须是 array")
            continue
        for index, item in enumerate(items):
            path = f"{group}[{index}]"
            if not isinstance(item, dict):
                errors.append(f"{path} 必须是 object")
                continue
            if not _is_confidence(item.get("confidence")):
                errors.append(f"{path}.confidence 必须是 0.0~1.0")
            _validate_bbox(item.get("bbox_2d"), f"{path}.bbox_2d", errors)

    visual_style = semantic.get("visual_style")
    if visual_style is not None:
        if not isinstance(visual_style, dict):
            errors.append("visual_style 必须是 object")
        else:
            colors = visual_style.get("dominant_colors")
            if colors is not None:
                if not isinstance(colors, list):
                    errors.append("visual_style.dominant_colors 必须是 array")
                else:
                    for index, color in enumerate(colors):
                        path = f"visual_style.dominant_colors[{index}]"
                        if not isinstance(color, dict):
                            errors.append(f"{path} 必须是 object")
                            continue
                        hex_value = color.get("hex")
                        if not isinstance(hex_value, str) or not HEX_COLOR_RE.match(hex_value):
                            errors.append(f"{path}.hex 必须是 #RRGGBB 大写十六进制")
                        if not _is_confidence(color.get("proportion")):
                            errors.append(f"{path}.proportion 必须是 0.0~1.0")

    return errors


# ---- codec --------------------------------------------------------------------
def encode_bytes(image_bytes, semantic):
    """Append a SIF v1 trailer to image_bytes; return the complete .sif bytes."""
    if not isinstance(image_bytes, (bytes, bytearray)):
        raise TypeError("image_bytes 必须是 bytes")
    errors = validate_semantic(semantic)
    if errors:
        raise SchemaError("；".join(errors))
    payload = json.dumps(
        semantic, ensure_ascii=False, separators=(",", ":"), allow_nan=False
    ).encode("utf-8")
    checksum = zlib.crc32(payload) & 0xFFFFFFFF
    return (
        bytes(image_bytes)
        + MAGIC
        + struct.pack(">I", len(payload))
        + payload
        + struct.pack(">I", checksum)
    )


def decode_bytes(sif_bytes):
    """Locate the trailer from the tail, verify it, return (image_bytes, semantic)."""
    if not isinstance(sif_bytes, (bytes, bytearray)):
        raise TypeError("sif_bytes 必须是 bytes")
    data = bytes(sif_bytes)

    # Reverse search from the end: the image itself may legitimately contain bytes
    # resembling a magic, so the LAST occurrence is the trailer locator.
    magic_at = data.rfind(MAGIC)
    if magic_at < 0:
        raise NotSIFError("未找到 trailer magic（需在文件尾追加 SIF v1 trailer）")

    trailer = data[magic_at:]
    if len(trailer) < TRAILER_OVERHEAD:
        raise CorruptSIFError(f"trailer 长度 {len(trailer)} 小于固定开销 {TRAILER_OVERHEAD} 字节")

    payload_len = struct.unpack(">I", trailer[MAGIC_LEN:HEADER_OVERHEAD])[0]
    expected_len = TRAILER_OVERHEAD + payload_len
    if len(trailer) != expected_len:
        raise CorruptSIFError(
            f"payload_len={payload_len} 与 trailer 实际长度 {len(trailer)} 不符（应为 {expected_len}）"
        )

    payload = trailer[HEADER_OVERHEAD:HEADER_OVERHEAD + payload_len]
    stored_crc = struct.unpack(
        ">I", trailer[HEADER_OVERHEAD + payload_len:expected_len]
    )[0]
    computed_crc = zlib.crc32(payload) & 0xFFFFFFFF
    if stored_crc != computed_crc:
        raise CorruptSIFError(
            f"CRC32 不匹配（文件 {stored_crc:08x} / 计算 {computed_crc:08x}）"
        )

    try:
        semantic = json.loads(payload.decode("utf-8"))
    except (UnicodeDecodeError, json.JSONDecodeError) as exc:
        raise SchemaError(f"JSON 解析失败：{exc}") from exc

    if not isinstance(semantic, dict):
        raise SchemaError("语义层顶层必须是 JSON object")

    errors = validate_semantic(semantic)
    if errors:
        raise SchemaError("；".join(errors))

    return data[:magic_at], semantic
