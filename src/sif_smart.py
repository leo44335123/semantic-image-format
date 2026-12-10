"""SIF 智能编码库（Smart Encoding Library）v1.0.0 —— 纯叠加统一入口。

把项目已有的能力收拢成一套稳定、好用的高层 API：

    from sif_smart import SmartSIF

    lib = SmartSIF()
    lib.sif_to_png("demo/sample_mech.sif", "out.png")       # .sif -> 常规 PNG
    lib.png_to_sif("photo.png", "photo.sif", caption="...")  # 常规图片 -> .sif
    lib.encode(image_bytes, semantic)                        # 编码（可带 AI 意图）
    lib.decode(sif_bytes)                                    # 解码
    lib.describe("demo/sample_mech.sif")                     # 语义摘要
    lib.answer("demo/sample_mech.sif", "图里有什么物体？")   # FastRead 智能问答
    lib.info()                                               # 库能力清单

设计纪律（与 SIF 项目一贯一致）：
  * 纯叠加：只 import 既有模块（sif_core / ai_encoding / fast_read / sif_cli），
    不修改任何一个基线文件；移除本文件后所有既有 SHA256 不变。
  * 零网络：不接任何大模型 API，不做真实像素识别。
  * 诚实边界：png_to_sif 自动生成的语义层是「占位骨架」，明确标注
    data_status=example + 示例/虚构，caption 为待补全占位；真实识别结果
    必须由外部提供 semantic JSON（--semantic）覆盖。
  * 时间源统一走 shell `date -Iseconds`（复用 make_demo.shell_now），不手算。
  * 底图零改动：sif_to_png 对「底图本身已是合法 PNG」的情况直接字节透传，
    只有非 PNG 底图（JPEG/WebP 等）才经 Pillow 转码为 PNG。

标准库 + Pillow（仅格式转码需要）。无 numpy 依赖。
"""

import hashlib
import io
import json
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
if str(HERE) not in sys.path:
    sys.path.insert(0, str(HERE))

from sif_core import (  # noqa: E402
    MAGIC,
    SIFError,
    decode_bytes,
    encode_bytes,
    validate_semantic,
)
from ai_encoding import (  # noqa: E402
    decode_ai_intent_text,
    encode_ai_intent,
    get_ai_encoding,
)
from build_prompt import build_prompt  # noqa: E402
from fast_read import (  # noqa: E402
    classify_intent,
    render_fast_prompt,
    slice_semantic,
)

LIB_VERSION = "1.0.0"
PNG_MAGIC = b"\x89PNG\r\n\x1a\n"
EXAMPLE_NOTICE = (
    "示例/虚构：本语义层由 SIF 智能编码库自动生成的占位骨架，"
    "未经过任何真实 AI 像素识别；识别字段为待补全占位，不代表真实识别结果。"
)


# ---- 内部工具 -----------------------------------------------------------------
def _shell_now():
    """统一时间源：shell date -Iseconds（经 make_demo.shell_now，不手算）。"""
    from make_demo import shell_now

    return shell_now()


def _sha256(data):
    return hashlib.sha256(data).hexdigest()


def _is_png(data):
    return isinstance(data, (bytes, bytearray)) and bytes(data[:8]) == PNG_MAGIC


def _load_image(data):
    """bytes -> (PIL.Image, width, height, source_format)。"""
    try:
        from PIL import Image
    except ImportError as exc:  # pragma: no cover
        raise RuntimeError("格式转码需要 Pillow（已是 PNG 的底图透传不需要）") from exc
    image = Image.open(io.BytesIO(data))
    image.load()
    return image, image.width, image.height, (image.format or "").lower()


def _png_bytes(pixels_or_image, width=None, height=None):
    """RGB/RGBA bytes 或 PIL.Image -> 合法 PNG bytes（无损，不改像素）。"""
    from PIL import Image

    if isinstance(pixels_or_image, Image.Image):
        image = pixels_or_image.convert("RGB")
    else:
        if width is None or height is None:
            raise ValueError("bytes 输入必须给 width/height")
        image = Image.frombytes("RGB", (width, height), bytes(pixels_or_image))
    buf = io.BytesIO()
    image.save(buf, format="PNG", optimize=False)
    return buf.getvalue()


# ---- 语义骨架生成 --------------------------------------------------------------
def make_blank_semantic(image_bytes, *, caption=None, uri=None, example=True):
    """从常规图片字节生成一份 schema 合法的最小语义层骨架。

    - image_ref 自动填真实 width/height/format/sha256（这些是客观元数据，非识别结果）。
    - caption 默认为占位文本，明确标注示例/虚构；调用方可传真实 caption 覆盖。
    - objects/ocr 等识别字段一律不臆造，留待外部 semantic 覆盖。
    - example=True 时挂 x_smart_encoding 声明块；False 仅用于「调用方保证真实」的场景。
    """
    image, width, height, src_fmt = _load_image(image_bytes)
    fmt = src_fmt if src_fmt else "png"
    if caption is None:
        caption = (
            "[示例/虚构·待补全] 常规图片转 .sif 时未附加识别语义；"
            "请用 --semantic 提供真实识别结果，或人工补全 caption/objects/ocr。"
        )
    sem = {
        "schema_version": "1.0.0",
        "provenance": {
            "pipeline_name": "sif_smart.blank_semantic/1.0.0",
            "pipeline_version": LIB_VERSION,
            "recognition_time": _shell_now(),
            "global_confidence_threshold": 0.5,
            "models": [
                {
                    "name": "[示例/虚构] no-recognition-placeholder",
                    "version": "example-only",
                    "task": "caption",
                    "confidence_threshold": 0.5,
                }
            ],
        },
        "image_ref": {
            "width": width,
            "height": height,
            "format": fmt,
            "sha256": _sha256(image_bytes),
        },
        "caption": {
            "short": caption,
            "confidence": 0.0,
            "tags": [],
        },
    }
    if uri:
        sem["image_ref"]["uri"] = str(uri)
    errors = validate_semantic(sem)
    if errors:
        raise SIFError("生成的语义骨架未通过 schema 校验：" + "；".join(errors))
    if example:
        ext = {
            "x_smart_encoding": {
                "version": LIB_VERSION,
                "data_status": "example",
                "notice": EXAMPLE_NOTICE,
                "time_source": "shell date -Iseconds",
                "converted_at": _shell_now(),
                "source_format": fmt,
            }
        }
        sem["extensions"] = ext
    return sem


# ---- 主类 ----------------------------------------------------------------------
class SmartSIF:
    """SIF 智能编码库统一门面。所有方法零网络、不接真实大模型。"""

    VERSION = LIB_VERSION

    # ---- 编解码核心 ----
    def encode(self, image_bytes, semantic, *, ai_intent=None):
        """编码：image_bytes + semantic -> .sif bytes。

        ai_intent 为 (generation_intent, decode_profile) 二元组时，自动经
        ai_encoding 挂载 x_ai_encoding 智能意图块（不修改入参 semantic）。
        """
        if ai_intent is not None:
            gen_intent, decode_profile = ai_intent
            semantic = encode_ai_intent(
                semantic,
                gen_intent,
                decode_profile,
                data_status="example",
                example_notice=EXAMPLE_NOTICE,
            )
        return encode_bytes(image_bytes, semantic)

    def decode(self, sif_bytes):
        """解码：.sif bytes -> (image_bytes, semantic dict)。"""
        return decode_bytes(sif_bytes)

    def validate(self, semantic):
        """校验语义层，返回错误列表（空 = 合法）。"""
        return validate_semantic(semantic)

    # ---- 格式转换 ----
    def sif_to_png(self, sif_path, out_png, *, overwrite=False):
        """.sif -> 常规 PNG。返回 dict 说明（含是否零改动透传）。

        底图已是合法 PNG -> 字节透传（sha256 与原底图一致）；
        否则（JPEG/WebP…）经 Pillow 无损像素转码为 PNG。
        """
        sif_path = Path(sif_path)
        out_png = Path(out_png)
        self._guard_out(out_png, overwrite)
        image_bytes, semantic = decode_bytes(sif_path.read_bytes())
        if _is_png(image_bytes):
            png_bytes = bytes(image_bytes)
            passthrough = True
        else:
            image, width, height, _ = _load_image(image_bytes)
            png_bytes = _png_bytes(image)
            passthrough = False
        out_png.write_bytes(png_bytes)
        return {
            "out": str(out_png),
            "png_bytes": len(png_bytes),
            "passthrough": passthrough,
            "base_sha256": _sha256(image_bytes),
            "png_sha256": _sha256(png_bytes),
            "image_ref": semantic.get("image_ref"),
            "caption_short": (semantic.get("caption") or {}).get("short"),
        }

    def png_to_sif(self, image_path, out_sif, *, caption=None, semantic=None, overwrite=False):
        """常规图片（PNG/JPEG/WebP…）-> .sif。返回 dict 说明。

        semantic 为 dict 时优先使用（视为调用方提供的真实识别结果，原样校验）；
        否则用 make_blank_semantic 生成占位骨架（诚实标注，不臆造识别字段）。
        """
        image_path = Path(image_path)
        out_sif = Path(out_sif)
        self._guard_out(out_sif, overwrite)
        image_bytes = image_path.read_bytes()
        image, width, height, fmt = _load_image(image_bytes)
        if semantic is None:
            sem = make_blank_semantic(
                image_bytes, caption=caption, uri=str(image_path), example=True
            )
            source = "auto_placeholder"
        else:
            if not isinstance(semantic, dict):
                raise TypeError("semantic 必须是 dict 或 JSON 文件路径字符串")
            sem = json.loads(json.dumps(semantic, ensure_ascii=False))
            errors = validate_semantic(sem)
            if errors:
                raise SIFError("传入的 semantic 未通过 schema 校验：" + "；".join(errors))
            source = "caller_provided"
        sif_bytes = encode_bytes(image_bytes, sem)
        out_sif.write_bytes(sif_bytes)
        return {
            "out": str(out_sif),
            "sif_bytes": len(sif_bytes),
            "image_bytes": len(image_bytes),
            "trailer_bytes": len(sif_bytes) - len(image_bytes),
            "width": width,
            "height": height,
            "source_format": fmt,
            "semantic_source": source,
            "has_ai_encoding": get_ai_encoding(sem) is not None,
            "image_sha256": _sha256(image_bytes),
        }

    # ---- 智能读取 ----
    def describe(self, sif_path):
        """.sif -> 人类可读语义摘要（走 build_prompt，无问题模式）。"""
        _, semantic = decode_bytes(Path(sif_path).read_bytes())
        return build_prompt(semantic, None)

    def answer(self, sif_path, question, *, min_confidence=0.7, max_tokens=None):
        """.sif + 问题 -> FastRead 极简提示词（字段切片，不读像素）。"""
        _, semantic = decode_bytes(Path(sif_path).read_bytes())
        intent = classify_intent(question)
        sliced = slice_semantic(
            semantic, intent, min_confidence=min_confidence, max_tokens=max_tokens
        )
        return render_fast_prompt(sliced)

    def intent(self, sif_path, question=None):
        """.sif -> AI 生成意图智能解码文本（缺块软降级，零外联）。"""
        _, semantic = decode_bytes(Path(sif_path).read_bytes())
        return decode_ai_intent_text(semantic, question)

    def inspect(self, sif_path):
        """.sif -> 结构化元信息（含完整性、语义字段计数、AI 意图状态）。"""
        raw = Path(sif_path).read_bytes()
        image_bytes, semantic = decode_bytes(raw)
        caption = semantic.get("caption") or {}
        return {
            "file": str(sif_path),
            "sif_bytes": len(raw),
            "image_bytes": len(image_bytes),
            "trailer_bytes": len(raw) - len(image_bytes),
            "magic_ok": raw.rfind(MAGIC) == len(image_bytes),
            "schema_version": semantic.get("schema_version"),
            "image_ref": semantic.get("image_ref"),
            "caption_short": caption.get("short"),
            "caption_confidence": caption.get("confidence"),
            "objects_count": len(semantic.get("objects") or []),
            "ocr_texts_count": len((semantic.get("ocr") or {}).get("texts") or []),
            "persons_count": len(semantic.get("persons") or []),
            "has_ai_encoding": get_ai_encoding(semantic) is not None,
            "validation_errors": validate_semantic(semantic),
        }

    def info(self):
        """库能力清单（供 CLI info 子命令与自测使用）。"""
        return {
            "library": "sif_smart",
            "version": LIB_VERSION,
            "capabilities": [
                "encode", "decode", "validate", "sif_to_png", "png_to_sif",
                "describe", "answer", "intent", "inspect", "info",
            ],
            "network_calls": 0,
            "real_pixel_recognition": False,
            "honesty_notice": EXAMPLE_NOTICE,
            "source": "pure overlay on sif_core / ai_encoding / fast_read / build_prompt",
        }

    # ---- 内部 ----
    @staticmethod
    def _guard_out(path, overwrite):
        if path.exists() and not overwrite:
            raise FileExistsError(f"输出文件已存在（如需覆盖请 overwrite=True）：{path}")


# ---- 模块级便捷函数（无需实例化） ---------------------------------------------
_DEFAULT = SmartSIF()
encode = _DEFAULT.encode
decode = _DEFAULT.decode
validate = _DEFAULT.validate
sif_to_png = _DEFAULT.sif_to_png
png_to_sif = _DEFAULT.png_to_sif
describe = _DEFAULT.describe
answer = _DEFAULT.answer
intent = _DEFAULT.intent
inspect = _DEFAULT.inspect
info = _DEFAULT.info


__all__ = [
    "SmartSIF", "LIB_VERSION", "make_blank_semantic",
    "encode", "decode", "validate", "sif_to_png", "png_to_sif",
    "describe", "answer", "intent", "inspect", "info",
]
